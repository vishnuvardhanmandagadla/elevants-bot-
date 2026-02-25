# WhatsApp Integration Guide — Tickets99 Chatbot

Complete guide to enabling ticket booking via WhatsApp using the Meta WhatsApp Business Platform (Cloud API).

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Prerequisites](#prerequisites)
3. [Meta Business Setup (Step-by-Step)](#meta-business-setup)
4. [Environment Configuration](#environment-configuration)
5. [Making Your Server Publicly Accessible](#making-your-server-publicly-accessible)
6. [Webhook Setup](#webhook-setup)
7. [Implementation Plan](#implementation-plan)
8. [WhatsApp Message Types](#whatsapp-message-types)
9. [Booking Flow on WhatsApp](#booking-flow-on-whatsapp)
10. [Testing](#testing)
11. [Production Deployment Checklist](#production-deployment-checklist)
12. [Costs](#costs)
13. [Troubleshooting](#troubleshooting)

---

## Architecture Overview

```
User (WhatsApp) → Meta Cloud API → Webhook (POST /api/whatsapp/webhook) → FastAPI
                                                                            │
                                                                            ├─ Intent Classifier
                                                                            ├─ Booking Handler (same state machine as web)
                                                                            ├─ RAG Pipeline (for general queries)
                                                                            │
                                                                            ▼
                                                                   Send reply via
                                                              Meta Cloud API (graph.facebook.com)
                                                                            │
                                                                            ▼
                                                                   User sees reply on WhatsApp
```

The booking state machine (`booking_handler.py`) is already channel-agnostic. The WhatsApp handler just needs to:
1. Parse incoming webhook messages
2. Map phone number → session ID
3. Call the same `_handle_chat` logic
4. Send the response back via the WhatsApp Cloud API

---

## Prerequisites

| Requirement | Details |
|-------------|---------|
| Meta Business Account | https://business.facebook.com — free to create |
| WhatsApp Business Platform app | Created in Meta App Dashboard |
| Verified business phone number | A number not already on WhatsApp (Meta provides a test number for dev) |
| HTTPS public URL | Required for webhook — use ngrok for dev, real domain for production |
| Python packages | `httpx` (already installed) |

---

## Meta Business Setup

### Step 1: Create a Meta App

1. Go to https://developers.facebook.com/apps/
2. Click **Create App**
3. Select **Business** type
4. Fill in app name (e.g., "Tickets99 WhatsApp Bot")
5. Select your Meta Business Account
6. Click **Create App**

### Step 2: Add WhatsApp Product

1. In your app dashboard, click **Add Product**
2. Find **WhatsApp** and click **Set Up**
3. You'll see the **WhatsApp > Getting Started** page

### Step 3: Get API Credentials

On the Getting Started page, you'll find:

| Credential | Where to find | What it is |
|------------|---------------|------------|
| **Phone Number ID** | WhatsApp > Getting Started | ID of your bot's phone number |
| **WhatsApp Business Account ID** | WhatsApp > Getting Started | Your WABA ID |
| **Temporary Access Token** | WhatsApp > Getting Started | 24-hour token for testing |
| **Permanent Access Token** | System Users (see below) | Production token that doesn't expire |

### Step 4: Create a Permanent Access Token (for production)

1. Go to **Business Settings** > **System Users**
2. Click **Add** > name it "WhatsApp Bot" > role **Admin**
3. Click **Generate New Token**
4. Select your WhatsApp app
5. Add permissions: `whatsapp_business_messaging`, `whatsapp_business_management`
6. Copy the token — this is your permanent `WHATSAPP_ACCESS_TOKEN`

### Step 5: Register a Phone Number (production)

For testing, Meta provides a test phone number. For production:

1. Go to **WhatsApp > Getting Started > Add Phone Number**
2. Enter a phone number (must NOT be registered on WhatsApp already)
3. Verify via SMS or voice call
4. Display name will go through Meta review (24-48 hours)

---

## Environment Configuration

Add these to `backend/.env`:

```env
# WhatsApp Business API
WHATSAPP_ACCESS_TOKEN=your_permanent_access_token_here
WHATSAPP_PHONE_NUMBER_ID=your_phone_number_id_here
WHATSAPP_VERIFY_TOKEN=tickets99_whatsapp_verify
WHATSAPP_API_VERSION=v21.0
```

Add these to `backend/config.py` Settings class:

```python
# WhatsApp Business API
whatsapp_access_token: str = ""
whatsapp_phone_number_id: str = ""
whatsapp_verify_token: str = "tickets99_whatsapp_verify"
whatsapp_api_version: str = "v21.0"
```

---

## Making Your Server Publicly Accessible

### For Development: ngrok

```bash
# Install ngrok (https://ngrok.com/download)
ngrok http 8000
```

This gives you a URL like `https://abc123.ngrok-free.app`. Use this as your webhook URL.

### For Production

Your server needs:
- A domain name (e.g., `api.tickets99.com`)
- SSL certificate (Let's Encrypt is free)
- Reverse proxy (nginx or Caddy)

Example nginx config:
```nginx
server {
    listen 443 ssl;
    server_name api.tickets99.com;

    ssl_certificate /etc/letsencrypt/live/api.tickets99.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.tickets99.com/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

---

## Webhook Setup

### Configure in Meta App Dashboard

1. Go to **WhatsApp > Configuration**
2. Click **Edit** under Webhook
3. **Callback URL**: `https://your-domain.com/api/whatsapp/webhook`
4. **Verify Token**: `tickets99_whatsapp_verify` (must match your `.env`)
5. Click **Verify and Save**
6. Subscribe to webhook field: **messages**

### How Verification Works

Meta sends a GET request to your webhook URL:
```
GET /api/whatsapp/webhook?hub.mode=subscribe&hub.verify_token=tickets99_whatsapp_verify&hub.challenge=1234567890
```

Your server must respond with the `hub.challenge` value. This is already implemented in `whatsapp_handler.py`.

---

## Implementation Plan

### Files to modify:

#### 1. `backend/whatsapp_handler.py` — Full implementation

Replace the current placeholder with:

```python
"""WhatsApp Business API handler — webhook + message sending."""

import json
import httpx
from fastapi import Request, Response

from config import settings
from conversation_manager import get_or_create_session, add_message
from intent_classifier import classify_intent
from booking_handler import start_booking, handle_booking_step
from rag_chain import generate_response

# Persistent HTTP client for outbound WhatsApp API calls
_wa_client: httpx.AsyncClient | None = None


def _get_wa_client() -> httpx.AsyncClient:
    global _wa_client
    if _wa_client is None or _wa_client.is_closed:
        _wa_client = httpx.AsyncClient(timeout=30)
    return _wa_client


# --- Webhook verification (GET) ---

async def verify_webhook(request: Request) -> Response:
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token == settings.whatsapp_verify_token:
        print("  [WhatsApp] Webhook verified")
        return Response(content=challenge, media_type="text/plain")

    return Response(content="Forbidden", status_code=403)


# --- Incoming message handler (POST) ---

async def handle_message(request: Request) -> dict:
    try:
        body = await request.json()

        # Extract message from webhook payload
        entry = body.get("entry", [{}])[0]
        changes = entry.get("changes", [{}])[0]
        value = changes.get("value", {})
        messages = value.get("messages", [])

        if not messages:
            return {"status": "no_message"}

        msg = messages[0]
        phone = msg.get("from", "")          # sender's phone number
        text = msg.get("text", {}).get("body", "").strip()
        msg_type = msg.get("type", "")

        # Handle interactive replies (list/button selections)
        if msg_type == "interactive":
            interactive = msg.get("interactive", {})
            if interactive.get("type") == "list_reply":
                text = interactive["list_reply"].get("title", "")
            elif interactive.get("type") == "button_reply":
                text = interactive["button_reply"].get("title", "")

        if not text:
            await send_text(phone, "Sorry, I can only handle text messages right now.")
            return {"status": "unsupported_type"}

        print(f"  [WhatsApp] From {phone}: {text}")

        # Use phone number as session ID (prefixed to avoid collision)
        brand = "ticket99"  # default brand for WhatsApp
        session_id = f"wa_{phone}"
        session = get_or_create_session(session_id)
        add_message(session_id, "user", text)

        # --- Booking flow intercept (same logic as web) ---
        booking_state = session.get("booking_state")

        if booking_state and booking_state.get("active"):
            result = await handle_booking_step(session, text, brand)
            reply = result["message"]
            if result.get("completed") and result.get("data"):
                _save_booking_wa(result["data"])
        elif classify_intent(text)[0] == "booking":
            result = await start_booking(session, brand)
            reply = result["message"]
        else:
            reply = await generate_response(brand, text, session_id)

        add_message(session_id, "assistant", reply)
        await send_text(phone, reply)

        return {"status": "ok"}

    except Exception as e:
        print(f"  [WhatsApp] Error: {e}")
        return {"status": "error", "message": str(e)}


# --- Send message via WhatsApp Cloud API ---

async def send_text(to: str, body: str) -> bool:
    """Send a plain text message."""
    url = (
        f"https://graph.facebook.com/{settings.whatsapp_api_version}"
        f"/{settings.whatsapp_phone_number_id}/messages"
    )
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": body},
    }
    return await _send(url, payload)


async def send_interactive_buttons(to: str, body: str, buttons: list[dict]) -> bool:
    """Send a message with reply buttons (max 3 buttons)."""
    url = (
        f"https://graph.facebook.com/{settings.whatsapp_api_version}"
        f"/{settings.whatsapp_phone_number_id}/messages"
    )
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {"text": body},
            "action": {
                "buttons": [
                    {"type": "reply", "reply": {"id": b["id"], "title": b["title"]}}
                    for b in buttons[:3]
                ]
            },
        },
    }
    return await _send(url, payload)


async def send_interactive_list(to: str, body: str, button_text: str, sections: list[dict]) -> bool:
    """Send a list message (up to 10 items per section)."""
    url = (
        f"https://graph.facebook.com/{settings.whatsapp_api_version}"
        f"/{settings.whatsapp_phone_number_id}/messages"
    )
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "body": {"text": body},
            "action": {
                "button": button_text,
                "sections": sections,
            },
        },
    }
    return await _send(url, payload)


async def _send(url: str, payload: dict) -> bool:
    """Send a request to the WhatsApp Cloud API."""
    try:
        client = _get_wa_client()
        resp = await client.post(
            url,
            json=payload,
            headers={"Authorization": f"Bearer {settings.whatsapp_access_token}"},
        )
        if resp.status_code != 200:
            print(f"  [WhatsApp] API error {resp.status_code}: {resp.text}")
            return False
        return True
    except Exception as e:
        print(f"  [WhatsApp] Send error: {e}")
        return False


def _save_booking_wa(booking_data: dict) -> None:
    """Save WhatsApp booking (reuses same bookings.json)."""
    import json
    from pathlib import Path
    bookings_file = Path(__file__).resolve().parent / "bookings.json"
    existing = []
    if bookings_file.exists():
        try:
            existing = json.loads(bookings_file.read_text(encoding="utf-8"))
        except Exception:
            existing = []
    booking_data["channel"] = "whatsapp"
    existing.append(booking_data)
    bookings_file.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  [WhatsApp] Booking saved: {booking_data.get('reference', '?')}")
```

#### 2. `backend/config.py` — Add WhatsApp settings

```python
# Add to Settings class:
whatsapp_access_token: str = ""
whatsapp_phone_number_id: str = ""
whatsapp_verify_token: str = "tickets99_whatsapp_verify"
whatsapp_api_version: str = "v21.0"
```

#### 3. `backend/.env` — Add WhatsApp credentials

```env
WHATSAPP_ACCESS_TOKEN=your_token_here
WHATSAPP_PHONE_NUMBER_ID=your_phone_number_id_here
WHATSAPP_VERIFY_TOKEN=tickets99_whatsapp_verify
```

---

## WhatsApp Message Types

WhatsApp supports rich interactive messages that make the booking flow better than plain text:

### 1. Text Messages (basic)
```
Bot: Great choice — BIRDS OF PARADISE FOUNDATION! How many tickets? (1-10)
```

### 2. Reply Buttons (for Yes/No confirmations)
Up to 3 buttons. Perfect for the confirmation step.
```
Bot: Shall I proceed with your booking?
    [Yes, confirm] [No, cancel]
```

### 3. List Messages (for event selection)
Up to 10 items with titles and descriptions. Perfect for showing events.
```
Bot: Here are available events:
    [View Events]  ← user taps this

    ┌──────────────────────────┐
    │ 1. BIRDS OF PARADISE     │
    │    Jun 22 | ₹250         │
    │                          │
    │ 2. Tech Conference 2026  │
    │    Mar 15 | ₹499         │
    │                          │
    │ 3. College Fest           │
    │    Mar 22 | ₹199         │
    └──────────────────────────┘
```

### 4. Template Messages (for booking confirmations)
Pre-approved message templates for sending booking confirmations. Must be submitted to Meta for approval.

Example template to register:
```
Name: booking_confirmation
Body: "Your booking is confirmed! 🎫

Event: {{1}}
Tickets: {{2}}
Reference: {{3}}

Complete payment here: {{4}}"
```

---

## Booking Flow on WhatsApp

```
User: I want to book tickets

Bot:  [LIST MESSAGE]
      Here are available events! Tap below to browse.
      [View Events]
         → 1. BIRDS OF PARADISE FOUNDATION — Jun 22 | ₹250
         → 2. Tech Conference 2026 — Mar 15 | ₹499
         → 3. College Fest — Mar 22 | ₹199
         → (up to 10 items)

User: (taps "BIRDS OF PARADISE FOUNDATION")

Bot:  Great choice! How many tickets? (1-10)

User: 2

Bot:  What's your full name?

User: Vishnu Kumar

Bot:  Your email address?

User: vishnu@gmail.com

Bot:  Your phone number? (10-digit)

User: 9876543210

Bot:  [BUTTON MESSAGE]
      Here's your booking summary:
      ─────────────────────
      Event: BIRDS OF PARADISE FOUNDATION
      Date: Jun 22 | 10:00AM - 6:30PM
      Tickets: 2 × ₹250 = ₹500
      Name: Vishnu Kumar
      Email: vishnu@gmail.com
      Phone: 9876543210
      ─────────────────────

      [Yes, confirm]  [No, cancel]

User: (taps "Yes, confirm")

Bot:  Awesome! Complete your payment here:
      https://tickets.birdsofparadisefarm.com

      Booking Reference: TKT-4821
```

---

## Testing

### 1. Test with Meta's Test Number (no approval needed)

1. Go to **WhatsApp > Getting Started** in Meta App Dashboard
2. Use the provided test phone number
3. Add your personal WhatsApp number to the "To" list
4. Send a test message from the dashboard first to start the conversation
5. Then message the test number from your WhatsApp

### 2. Test with ngrok

```bash
# Terminal 1: Start your server
cd backend
python main.py

# Terminal 2: Start ngrok
ngrok http 8000
```

Copy the ngrok HTTPS URL and set it as your webhook URL in Meta App Dashboard:
```
https://abc123.ngrok-free.app/api/whatsapp/webhook
```

### 3. Test Checklist

- [ ] Webhook verification (GET) succeeds
- [ ] Send "hello" → get greeting response
- [ ] Send "book tickets" → get event list
- [ ] Select event → get ticket count prompt
- [ ] Complete full booking flow → get payment URL
- [ ] Send "cancel" mid-flow → booking cancelled
- [ ] Send regular question after booking → RAG works normally
- [ ] Check `bookings.json` has `"channel": "whatsapp"` entry

---

## Production Deployment Checklist

- [ ] **Meta Business verification** — verify your business in Meta Business Settings
- [ ] **Phone number approved** — display name reviewed and approved by Meta
- [ ] **Permanent access token** — System User token (not temporary 24h token)
- [ ] **HTTPS domain** — real domain with SSL (not ngrok)
- [ ] **Webhook subscribed** — callback URL set and "messages" field subscribed
- [ ] **Message templates approved** — submit booking_confirmation template to Meta
- [ ] **Error handling** — retry logic for failed API calls
- [ ] **Rate limiting** — WhatsApp has limits (80 messages/second for business tier)
- [ ] **Logging** — log all incoming/outgoing messages for debugging
- [ ] **Session cleanup** — WhatsApp sessions should expire (already handled by conversation_manager)
- [ ] **Multi-brand routing** — decide if WhatsApp uses ticket99 only or both brands
- [ ] **Opt-in compliance** — users must opt-in to receive messages (WhatsApp policy)

---

## Costs

| Item | Cost | Notes |
|------|------|-------|
| Meta Business Platform | Free | Setup and API access |
| Business-initiated conversations | $0.0147/conv (India) | Bot messages first within 24h |
| User-initiated conversations | $0.0047/conv (India) | User messages first within 24h |
| Service conversations | Free | Replying within 24h to user message |
| ngrok (dev) | Free | Free tier has limits |
| Production hosting | Varies | Your existing server works |

A "conversation" = all messages exchanged within a 24-hour window. So a full booking flow (10+ messages) counts as 1 conversation (~$0.005-0.015).

**Estimated monthly cost**: 1,000 bookings/month = ~$5-15/month in WhatsApp fees.

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Webhook verification fails | Check `WHATSAPP_VERIFY_TOKEN` matches in `.env` and Meta dashboard |
| Messages not arriving | Ensure "messages" webhook field is subscribed in Meta dashboard |
| 401 Unauthorized on send | Access token expired — generate a new System User token |
| Messages delayed | Meta may batch webhook deliveries — check server logs |
| "This message is from an unverified business" | Complete Meta Business verification |
| Rate limited (429) | Reduce message frequency or upgrade messaging tier |
| Bot replies to its own messages | Filter out `statuses` webhooks — only process `messages` |

---

## Reference Links

- [WhatsApp Cloud API Docs](https://developers.facebook.com/docs/whatsapp/cloud-api)
- [Webhook Setup Guide](https://developers.facebook.com/docs/whatsapp/cloud-api/guides/set-up-webhooks)
- [Interactive Messages](https://developers.facebook.com/docs/whatsapp/cloud-api/guides/send-messages#interactive-messages)
- [Message Templates](https://developers.facebook.com/docs/whatsapp/cloud-api/guides/send-message-templates)
- [Pricing](https://developers.facebook.com/docs/whatsapp/pricing)
- [Meta Business Verification](https://www.facebook.com/business/help/2058515294227817)
