"""WhatsApp Business API handler — full end-to-end ticket booking.

Handles:
  - Webhook verification (GET)
  - Incoming message processing (POST)
  - Booking state machine (browse → select → tickets → OTP → cart → payment)
  - WhatsApp message sending (text, interactive list, buttons, image)
"""

import asyncio
import json
import re
import time
from datetime import datetime
from pathlib import Path

import httpx

from config import settings
from conversation_manager import get_or_create_session, add_message
from intent_classifier import classify_intent
from rag_chain import generate_response
import tickets99_api
import user_store
from user_store import build_profile_context

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

CANCEL_WORDS = {"cancel", "stop", "nevermind", "never mind", "quit", "exit", "abort"}

# Message deduplication — prevent processing same webhook twice
_processed_msgs: dict[str, float] = {}  # msg_id -> timestamp
_DEDUP_TTL = 60  # seconds
PAGE_SIZE = 10  # WhatsApp list supports max 10 rows
MAX_TICKETS = 10


# ---------------------------------------------------------------------------
# Attendee field definitions per category
# ---------------------------------------------------------------------------

CATEGORY_FIELDS = {
    "student": [
        {"key": "name", "prompt": "What's your full name?", "type": "text"},
        {"key": "email", "prompt": "Your email address?", "type": "email"},
        {"key": "phone", "prompt": "Your phone number? (10-digit)", "type": "phone"},
        {"key": "college", "prompt": "Which college/university?", "type": "text"},
        {"key": "year", "prompt": "Which year are you in? (e.g., 2nd year, Final year)", "type": "text"},
        {"key": "student_id", "prompt": "Your student ID/roll number?", "type": "text"},
    ],
    "regular": [
        {"key": "name", "prompt": "What's your full name?", "type": "text"},
        {"key": "email", "prompt": "Your email address?", "type": "email"},
        {"key": "phone", "prompt": "Your phone number? (10-digit)", "type": "phone"},
    ],
    "corporate": [
        {"key": "name", "prompt": "What's your full name?", "type": "text"},
        {"key": "email", "prompt": "Your work email address?", "type": "email"},
        {"key": "phone", "prompt": "Your phone number? (10-digit)", "type": "phone"},
        {"key": "company", "prompt": "Company name?", "type": "text"},
        {"key": "designation", "prompt": "Your designation/role?", "type": "text"},
    ],
}
DEFAULT_CATEGORY = "regular"

# ---------------------------------------------------------------------------
# WhatsApp HTTP client (for sending messages)
# ---------------------------------------------------------------------------

_wa_client: httpx.AsyncClient | None = None


def _get_wa_client() -> httpx.AsyncClient:
    global _wa_client
    if _wa_client is None or _wa_client.is_closed:
        _wa_client = httpx.AsyncClient(timeout=30)
    return _wa_client


def _wa_url() -> str:
    ver = settings.whatsapp_api_version or "v21.0"
    pid = settings.whatsapp_phone_number_id
    return f"https://graph.facebook.com/{ver}/{pid}/messages"


# ---------------------------------------------------------------------------
# Send helpers
# ---------------------------------------------------------------------------

async def send_text(to: str, body: str) -> bool:
    """Send a plain text message."""
    return await _wa_send({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": body},
    })


async def send_buttons(to: str, body: str, buttons: list[dict]) -> bool:
    """Send interactive reply buttons (max 3).
    buttons: [{"id": "btn_1", "title": "Yes"}]
    """
    return await _wa_send({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {"text": body},
            "action": {
                "buttons": [
                    {"type": "reply", "reply": {"id": b["id"], "title": b["title"][:20]}}
                    for b in buttons[:3]
                ],
            },
        },
    })


async def send_list(to: str, body: str, button_text: str, rows: list[dict]) -> bool:
    """Send an interactive list message (max 10 rows).
    rows: [{"id": "evt_1", "title": "Event Name", "description": "Details"}]
    """
    return await _wa_send({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "body": {"text": body},
            "action": {
                "button": button_text[:20],
                "sections": [{"title": "Results", "rows": rows[:10]}],
            },
        },
    })


async def send_list_sections(
    to: str, body: str, button_text: str, sections: list[dict],
) -> bool:
    """Send an interactive list with multiple sections.
    sections: [{"title": "Morning", "rows": [{"id": ..., "title": ..., "description": ...}]}]
    """
    return await _wa_send({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "body": {"text": body},
            "action": {
                "button": button_text[:20],
                "sections": sections[:10],
            },
        },
    })


async def send_image(to: str, image_url: str, caption: str = "") -> bool:
    """Send an image message (e.g. QR code)."""
    payload: dict = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "image",
        "image": {"link": image_url},
    }
    if caption:
        payload["image"]["caption"] = caption
    return await _wa_send(payload)


async def send_location(to: str, lat: float, lon: float, name: str = "", address: str = "") -> bool:
    """Send a location pin message."""
    loc: dict = {"latitude": str(lat), "longitude": str(lon)}
    if name:
        loc["name"] = name
    if address:
        loc["address"] = address
    return await _wa_send({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "location",
        "location": loc,
    })


async def _mark_read_and_typing(phone: str, message_id: str) -> None:
    """Mark message as read + show typing indicator."""
    if not settings.whatsapp_access_token or not settings.whatsapp_phone_number_id:
        return
    client = _get_wa_client()
    headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}"}
    url = _wa_url()
    try:
        await client.post(url, json={
            "messaging_product": "whatsapp",
            "status": "read",
            "message_id": message_id,
            "typing_indicator": {"type": "text"},
        }, headers=headers)
    except Exception as e:
        print(f"  [WA] mark_read_and_typing error: {e}")


async def _wa_send(payload: dict) -> bool:
    if not settings.whatsapp_access_token or not settings.whatsapp_phone_number_id:
        print(f"  [WA] Skipping send — no WhatsApp credentials configured")
        return False
    try:
        client = _get_wa_client()
        resp = await client.post(
            _wa_url(),
            json=payload,
            headers={"Authorization": f"Bearer {settings.whatsapp_access_token}"},
        )
        if resp.status_code != 200:
            print(f"  [WA] API error {resp.status_code}: {resp.text[:200]}")
            return False
        return True
    except Exception as e:
        print(f"  [WA] Send error: {e}")
        return False


# ---------------------------------------------------------------------------
# Webhook verification (GET)
# ---------------------------------------------------------------------------

async def verify_webhook(request) -> "Response":
    from fastapi import Response
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token == settings.whatsapp_verify_token:
        print("  [WA] Webhook verified")
        return Response(content=challenge, media_type="text/plain")

    return Response(content="Forbidden", status_code=403)


# ---------------------------------------------------------------------------
# Incoming message handler (POST)
# ---------------------------------------------------------------------------

async def handle_message(body: dict) -> dict:
    """Process incoming WhatsApp webhook payload."""
    try:

        # Extract message from webhook structure
        entry = body.get("entry", [{}])[0]
        changes = entry.get("changes", [{}])[0]
        value = changes.get("value", {})

        # Ignore status updates (delivered, read, sent) — these are NOT user messages
        if value.get("statuses"):
            return {"status": "status_update"}

        messages = value.get("messages", [])

        if not messages:
            return {"status": "no_message"}

        msg = messages[0]
        msg_id = msg.get("id", "")

        # Deduplicate — Meta may send the same webhook multiple times
        now = time.time()
        if msg_id and msg_id in _processed_msgs:
            return {"status": "duplicate"}
        if msg_id:
            _processed_msgs[msg_id] = now
            # Cleanup old entries
            cutoff = now - _DEDUP_TTL
            for k in [k for k, v in _processed_msgs.items() if v < cutoff]:
                _processed_msgs.pop(k, None)

        phone = msg.get("from", "")
        msg_type = msg.get("type", "")
        text = ""

        # Extract text based on message type
        if msg_type == "text":
            text = msg.get("text", {}).get("body", "").strip()
        elif msg_type == "interactive":
            interactive = msg.get("interactive", {})
            itype = interactive.get("type", "")
            if itype == "list_reply":
                text = interactive.get("list_reply", {}).get("id", "")
            elif itype == "button_reply":
                text = interactive.get("button_reply", {}).get("id", "")

        if not text:
            # Silently ignore non-text messages (images, stickers, reactions, etc.)
            # Don't send a reply — it confuses users
            return {"status": "unsupported_type"}

        print(f"  [WA] From {phone}: {text}")

        # Mark as read + show typing indicator
        await _mark_read_and_typing(phone, msg_id)

        # Process and reply
        replies = await _process_message(phone, text)
        for i, reply in enumerate(replies):
            # Show typing before each message (natural feel)
            if i > 0:
                await _mark_read_and_typing(phone, msg_id)
                await asyncio.sleep(0.8)

            if reply["type"] == "text":
                await send_text(phone, reply["body"])
            elif reply["type"] == "buttons":
                await send_buttons(phone, reply["body"], reply["buttons"])
            elif reply["type"] == "list":
                await send_list(phone, reply["body"], reply["button_text"], reply["rows"])
            elif reply["type"] == "image":
                await send_image(phone, reply["url"], reply.get("caption", ""))
            elif reply["type"] == "list_sections":
                await send_list_sections(
                    phone, reply["body"], reply["button_text"], reply["sections"])
            elif reply["type"] == "location":
                await send_location(
                    phone,
                    reply["latitude"], reply["longitude"],
                    reply.get("name", ""), reply.get("address", ""),
                )

        return {"status": "ok"}

    except Exception as e:
        print(f"  [WA] Error: {e}")
        return {"status": "error", "message": str(e)}


# ---------------------------------------------------------------------------
# User lookup — call skip_registration API on first message
# ---------------------------------------------------------------------------

async def _lookup_user_by_phone(phone: str) -> dict | None:
    """Look up a WhatsApp user — checks MongoDB first, then skip_registration API.

    Returns a profile dict if the user exists, or None.
    """
    # Try user_store (MongoDB → API → create minimal)
    try:
        user = await user_store.identify_user(phone)
        if user and user.get("name"):
            print(f"  [WA] Recognized user: {user['name']} ({phone})")
            return {
                "name": user["name"],
                "email": user.get("email", ""),
                "phone": user.get("phone", _strip_country_code(phone)),
                "company": user.get("company", ""),
                "designation": user.get("designation", ""),
                "login_id": user.get("login_id", ""),
                "company_contact_id": user.get("company_contact_id", ""),
            }
        return None
    except Exception:
        # MongoDB down — fall back to direct API call
        stripped = _strip_country_code(phone)
        try:
            reg = await tickets99_api.skip_registration(stripped)
            if not reg or reg.get("IsNewUser", True) or reg.get("StatusId") != 2:
                return None
            api_name = f"{(reg.get('Name') or '')} {(reg.get('lastname') or '')}".strip()
            if not api_name:
                return None
            print(f"  [WA] Recognized user (API fallback): {api_name} ({stripped})")
            return {
                "name": api_name,
                "email": (reg.get("EmailId") or "").strip(),
                "phone": (reg.get("Number") or stripped).strip(),
                "company": (reg.get("CompanyName") or "").strip(),
                "designation": (reg.get("JobTitle") or "").strip(),
                "login_id": reg.get("LoginId", ""),
                "company_contact_id": reg.get("CompanyContactId", ""),
            }
        except Exception as e:
            print(f"  [WA] _lookup_user_by_phone error: {e}")
            return None


# ---------------------------------------------------------------------------
# Message processing — routes to booking or general chat
# ---------------------------------------------------------------------------

async def _process_message(phone: str, text: str) -> list[dict]:
    """Route message to booking state machine or general RAG chat.
    Returns list of message dicts to send.
    """
    brand = "ticket99"
    session_id = f"wa_{phone}"
    session = get_or_create_session(session_id)
    add_message(session_id, "user", text)

    lower = text.lower().strip()

    # --- Recognize user on first message via skip_registration API ---
    greeting_msg: list[dict] = []
    if not session.get("_wa_identified"):
        session["_wa_identified"] = True
        profile = await _lookup_user_by_phone(phone)
        if profile:
            session["wa_user_profile"] = profile
            first_name = profile["name"].split()[0]
            greeting_msg = [{"type": "text",
                "body": (
                    f"Hi {first_name}! 👋 Welcome back to Tickets99.\n\n"
                    f"What would you like to do today?\n"
                    f"• Type *book tickets* to browse & book an event\n"
                    f"• Or ask me anything about our events!"
                )}]

    # Check for active booking flow
    wa_booking = session.get("wa_booking")
    if wa_booking and wa_booking.get("active"):
        # Cancel check
        if lower in CANCEL_WORDS:
            session.pop("wa_booking", None)
            reply = "Booking cancelled. No worries — feel free to ask me anything!"
            add_message(session_id, "assistant", reply)
            return [{"type": "text", "body": reply}]

        replies = await _handle_booking_step(session, phone, text)
        for r in replies:
            body = r.get("body", r.get("caption", ""))
            if body:
                add_message(session_id, "assistant", body)
        return greeting_msg + replies

    # Check if user wants to start booking
    intent, _ = classify_intent(text)
    if intent in ("booking", "attendee"):
        replies = await _start_booking(session, phone)
        for r in replies:
            body = r.get("body", r.get("caption", ""))
            if body:
                add_message(session_id, "assistant", body)
        return greeting_msg + replies

    # Build user context for LLM personalization
    user_context = ""
    try:
        db_user = await user_store.find_by_phone(phone)
        if db_user:
            user_context = build_profile_context(db_user)
        await user_store.update_last_seen(phone)
    except Exception:
        pass  # MongoDB down — LLM works without personalization

    # General RAG response
    reply = await generate_response(brand, text, session_id, user_context=user_context)

    # LLM detected indirect booking intent — strip tag and start booking flow
    if "[START_BOOKING]" in reply:
        clean_reply = reply.replace("[START_BOOKING]", "").strip()
        if clean_reply:
            add_message(session_id, "assistant", clean_reply)
            greeting_msg.append({"type": "text", "body": clean_reply})
        replies = await _start_booking(session, phone)
        for r in replies:
            body = r.get("body", r.get("caption", ""))
            if body:
                add_message(session_id, "assistant", body)
        return greeting_msg + replies

    add_message(session_id, "assistant", reply)
    return greeting_msg + [{"type": "text", "body": reply}]


# ---------------------------------------------------------------------------
# Booking flow — Start
# ---------------------------------------------------------------------------

async def _start_booking(session: dict, phone: str) -> list[dict]:
    """Initialize booking and show event list."""
    events = await tickets99_api.fetch_events()

    if not events:
        return [{"type": "text", "body":
            "I'd love to help you book tickets, but I couldn't fetch events right now. "
            "Please try again later or browse at https://www.tickets99.com"}]

    # Carry over user profile from first-message lookup (if recognized)
    profile = session.get("wa_user_profile") or {}
    prefill = {k: v for k, v in profile.items()
               if k in ("name", "email", "phone", "company", "designation") and v}

    session["wa_booking"] = {
        "active": True,
        "step": "select_event",
        "events": events,
        "page": 0,
        "selected_event": None,
        "event_overview": None,
        "is_recurring": False,
        "recurring_dates": [],
        "selected_date_idx": None,
        "selected_date": "",
        "date_page": 0,
        "slot_page": 0,
        "selected_slot": None,
        "sub_event_id": "0",              # numeric SubEventId (for ticket details API)
        "encrypted_sub_event_id": "0",    # EncryptedSubEventId (for cart/checkout APIs)
        "ticket_types": [],
        "selected_ticket": None,
        "num_tickets": 1,
        "category": DEFAULT_CATEGORY,
        "field_index": 0,
        "details": prefill,
        "user_phone": _strip_country_code(phone),
        "user_token": "",
        "user_login_id": "",
        "user_company_id": "",
        "cart_session_id": "",
        "checkout_url": "",
        "otp_attempts": 0,
        "otp_registration_id": "",
        "otp_random_key": "",
        "otp_is_new_user": False,
        "skip_reg_data": profile if prefill else None,
        "skip_reg_login_id": profile.get("login_id", ""),
        "skip_reg_company_contact_id": profile.get("company_contact_id", ""),
    }

    return _build_event_list(events, page=0)


def _build_event_list(events: list[dict], page: int) -> list[dict]:
    """Build a WhatsApp interactive list of events."""
    start = page * PAGE_SIZE
    end = min(start + PAGE_SIZE, len(events))
    page_events = events[start:end]

    rows = []
    for i, ev in enumerate(page_events, start=start):
        name = (ev.get("EventName") or "Unnamed Event")[:24]
        date = ev.get("FromDate", "")
        price = _price_str(ev)
        loc = (ev.get("EventLocation") or "Online")[:40]
        desc = f"{date} | {price}\n{loc}"[:72]
        rows.append({"id": f"evt_{i}", "title": name, "description": desc})

    body = f"Here are available events ({start+1}-{end} of {len(events)})."
    if end < len(events):
        body += '\nType "more" to see the next page.'
    body += '\nType "cancel" to exit.'

    return [{"type": "list", "body": body, "button_text": "View Events", "rows": rows}]


# ---------------------------------------------------------------------------
# Booking flow — Back navigation
# ---------------------------------------------------------------------------

async def _go_back(state: dict) -> list[dict]:
    """Navigate one step back in the booking flow. Returns messages for the previous step."""
    step = state["step"]

    if step == "select_event":
        return [{"type": "text", "body": "You're already at the first step. Type *cancel* to exit."}]

    if step == "select_date":
        state["step"] = "select_event"
        state["selected_event"] = None
        state["event_overview"] = None
        state["is_recurring"] = False
        state["recurring_dates"] = []
        return _build_event_list(state["events"], state["page"])

    if step == "select_slot":
        state["step"] = "select_date"
        state["selected_date_idx"] = None
        state["selected_date"] = ""
        state["selected_slot"] = None
        name = state["selected_event"].get("EventName", "this event")
        return _build_date_selection(name, state["recurring_dates"], state.get("date_page", 0))

    if step == "select_tickets":
        if state["is_recurring"]:
            # Go back to slot selection (or date if single slot)
            date_entry = state["recurring_dates"][state["selected_date_idx"]]
            slots = date_entry.get("slots", [])
            if len(slots) > 1:
                state["step"] = "select_slot"
                state["slot_page"] = 0
                return _build_slot_selection(state["selected_date"], slots, page=0)
            else:
                state["step"] = "select_date"
                name = state["selected_event"].get("EventName", "this event")
                return _build_date_selection(name, state["recurring_dates"], state.get("date_page", 0))
        else:
            # Non-recurring — back to event selection
            state["step"] = "select_event"
            state["selected_event"] = None
            state["event_overview"] = None
            return _build_event_list(state["events"], state["page"])

    if step == "ask_quantity":
        state["step"] = "select_tickets"
        state["selected_ticket"] = None
        return _build_ticket_list(state)

    if step == "collect_details":
        fi = state.get("field_index", 0)
        if fi > 0:
            state["field_index"] = fi - 1
            fields = CATEGORY_FIELDS.get(state["category"], CATEGORY_FIELDS[DEFAULT_CATEGORY])
            hint = '\n\n_(Type "back" to go back)_'
            return [{"type": "text", "body": fields[fi - 1]["prompt"] + hint}]
        else:
            # Back to quantity
            state["step"] = "ask_quantity"
            return _build_quantity_prompt(state)

    return [{"type": "text", "body": "Can't go back from this step. Type *cancel* to exit."}]


# ---------------------------------------------------------------------------
# Booking flow — Step router
# ---------------------------------------------------------------------------

async def _handle_booking_step(session: dict, phone: str, text: str) -> list[dict]:
    """Process current booking step."""
    state = session["wa_booking"]
    step = state["step"]
    lower = text.lower().strip()

    # Universal "back" keyword — before dispatching to step handler
    if lower == "back":
        return await _go_back(state)

    if step == "select_event":
        return await _step_select_event(state, text, lower)
    elif step == "select_date":
        return await _step_select_date(state, text, lower)
    elif step == "select_slot":
        return await _step_select_slot(state, text, lower)
    elif step == "select_tickets":
        return await _step_select_tickets(state, text, lower)
    elif step == "ask_quantity":
        return await _step_ask_quantity(state, text, lower)
    elif step == "confirm_details":
        return await _step_confirm_details(state, text, lower)
    elif step == "collect_details":
        return _step_collect_details(state, text)
    elif step == "send_otp":
        return await _step_send_otp(state, phone, text, lower)
    elif step == "verify_otp":
        return await _step_verify_otp(state, phone, text)
    elif step == "create_cart":
        return await _step_create_cart(state, session, phone)
    elif step == "confirm":
        return await _step_confirm(state, session, phone, lower)
    else:
        session.pop("wa_booking", None)
        return [{"type": "text", "body": "Something went wrong. Say \"book tickets\" to start over."}]


# ---------------------------------------------------------------------------
# Step: Select Event
# ---------------------------------------------------------------------------

async def _step_select_event(state: dict, text: str, lower: str) -> list[dict]:
    events = state["events"]

    # "more" for pagination
    if lower == "more":
        state["page"] += 1
        max_page = (len(events) - 1) // PAGE_SIZE
        if state["page"] > max_page:
            state["page"] = max_page
        return _build_event_list(events, state["page"])

    # Parse interactive list selection (id like "evt_3") or plain number
    idx = _parse_event_selection(text, len(events))
    if idx is None:
        return [{"type": "text", "body": "Please select an event from the list, or type \"more\" to see more."}]

    event = events[idx]
    state["selected_event"] = event
    enc_id = event.get("EncryptEventId", event.get("EventId", ""))

    # --- Check if user is a returning user for this event (skip_registration API) ---
    unique_code = (event.get("UniqueCode") or "").strip()
    user_phone = state["user_phone"]
    recognized_greeting: list[dict] = []
    if unique_code and user_phone:
        try:
            stripped_phone = _strip_country_code(user_phone)
            reg = await tickets99_api.skip_registration(stripped_phone, unique_code)
            if reg and not reg.get("IsNewUser", True) and reg.get("StatusId") == 2:
                api_name = f"{(reg.get('Name') or '')} {(reg.get('lastname') or '')}".strip()
                if api_name:
                    state["skip_reg_data"] = reg
                    state["skip_reg_login_id"] = str(reg.get("LoginId", ""))
                    state["skip_reg_company_contact_id"] = str(reg.get("CompanyContactId", ""))
                    state["details"] = {
                        "name": api_name,
                        "email": (reg.get("EmailId") or "").strip(),
                        "phone": (reg.get("Number") or stripped_phone).strip(),
                    }
                    company = (reg.get("CompanyName") or "").strip()
                    designation = (reg.get("JobTitle") or "").strip()
                    if company:
                        state["details"]["company"] = company
                    if designation:
                        state["details"]["designation"] = designation
                    first = api_name.split()[0]
                    recognized_greeting = [{"type": "text",
                        "body": f"Hey {first}! Good to see you again. "
                                f"Let's get you booked for *{event.get('EventName', '')}*."}]
                    print(f"  [WA] Recognized {first} for event {unique_code}")

                    # Cache event-specific data in MongoDB
                    try:
                        full_phone = f"91{stripped_phone}" if not stripped_phone.startswith("91") else stripped_phone
                        await user_store.upsert_from_api(full_phone, reg)
                    except Exception:
                        pass
        except Exception as e:
            print(f"  [WA] skip_registration at event select: {e}")

    # Try to get event overview for recurring check
    token = settings.events_api_token
    login_id = settings.events_api_user_id
    overview = await tickets99_api.get_event_overview(enc_id, token, login_id)

    if overview:
        state["event_overview"] = overview
        is_recurring = overview.get("isRecurringEvent", overview.get("IsRecurringEvent", False))
        state["is_recurring"] = bool(is_recurring)
    else:
        state["is_recurring"] = False

    name = event.get("EventName", "this event")

    if state["is_recurring"]:
        # Fetch recurring dates (flat array) and group by EventDate
        raw_slots = await tickets99_api.get_recurring_dates(enc_id, token, login_id)
        grouped = _group_slots_by_date(raw_slots)
        state["recurring_dates"] = grouped  # [{date, slots: [...]}, ...]

        if grouped:
            state["step"] = "select_date"
            return recognized_greeting + _build_date_selection(name, grouped)
        # No dates returned — fall through to tickets

    # Non-recurring or no dates — go to ticket selection
    ticket_msgs = await _fetch_and_show_tickets(state, enc_id, token, login_id, name)
    return recognized_greeting + ticket_msgs


def _group_slots_by_date(flat_slots: list[dict]) -> list[dict]:
    """Group a flat array of slot dicts into [{date, slots: [...]}].

    API returns: [{ScheduleId, SubEventId, EventDate, StartTime, EndTime, EncryptedSubEventId}, ...]
    We group by EventDate and return: [{date: "26 Feb 2026", slots: [slot1, slot2, ...]}, ...]
    """
    from collections import OrderedDict
    grouped: OrderedDict[str, list[dict]] = OrderedDict()
    for slot in flat_slots:
        date_key = slot.get("EventDate", "")
        if date_key:
            grouped.setdefault(date_key, []).append(slot)
    return [{"date": date, "slots": slots} for date, slots in grouped.items()]


def _build_date_selection(event_name: str, dates: list[dict], page: int = 0) -> list[dict]:
    """Show available dates as a WhatsApp interactive list with pagination.

    `dates` is the grouped list: [{date: "26 Feb 2026", slots: [...]}, ...]
    Each page shows up to PAGE_SIZE (10) dates.
    """
    total = len(dates)
    start = page * PAGE_SIZE
    end = min(start + PAGE_SIZE, total)
    page_dates = dates[start:end]

    body = (
        f"📅 *{event_name}*\n"
        f"This event has multiple dates.\n\n"
        f"Select a date ({start+1}-{end} of {total}):"
    )
    if end < total:
        body += '\nType "more" for more dates.'
    body += '\nType "back" to go back.'

    rows = []
    for i, d in enumerate(page_dates, start=start):
        slot_count = len(d["slots"])
        rows.append({
            "id": f"date_{i}",
            "title": d["date"][:24],
            "description": f"{slot_count} time slot{'s' if slot_count != 1 else ''} available",
        })

    return [{"type": "list", "body": body, "button_text": "View Dates", "rows": rows}]


# ---------------------------------------------------------------------------
# Step: Select Date (recurring)
# ---------------------------------------------------------------------------

async def _step_select_date(state: dict, text: str, lower: str) -> list[dict]:
    grouped_dates = state["recurring_dates"]  # [{date, slots: [...]}, ...]

    # Pagination
    if lower == "more":
        state["date_page"] = state.get("date_page", 0) + 1
        max_page = (len(grouped_dates) - 1) // PAGE_SIZE
        if state["date_page"] > max_page:
            state["date_page"] = max_page
        name = state["selected_event"].get("EventName", "this event")
        return _build_date_selection(name, grouped_dates, state["date_page"])

    idx = _parse_index(text, len(grouped_dates))
    if idx is None:
        return [{"type": "text", "body":
            f"Please pick a date (1-{len(grouped_dates)}) or type \"more\" for more dates."}]

    selected = grouped_dates[idx]
    state["selected_date_idx"] = idx
    state["selected_date"] = selected["date"]
    slots = selected.get("slots", [])

    # If there are multiple timeslots for this date, ask
    if len(slots) > 1:
        state["step"] = "select_slot"
        state["slot_page"] = 0
        return _build_slot_selection(selected["date"], slots, page=0)

    # Single slot — use it directly
    if slots:
        _set_slot(state, slots[0])
    else:
        state["sub_event_id"] = "0"
        state["encrypted_sub_event_id"] = "0"

    # Fetch tickets (pass NUMERIC sub_event_id for ticket details API)
    enc_id = state["selected_event"].get("EncryptEventId", "")
    token = settings.events_api_token
    login_id = settings.events_api_user_id
    name = state["selected_event"].get("EventName", "this event")
    return await _fetch_and_show_tickets(state, enc_id, token, login_id, name)


def _classify_slot_period(start_time: str) -> str:
    """Classify a slot's start time into Morning/Afternoon/Evening."""
    t = start_time.strip().upper()
    # Parse hour from "3:00 AM", "12:30 PM" etc.
    try:
        parts = t.replace(":", " ").split()
        hour = int(parts[0])
        ampm = parts[-1]
        if ampm == "PM" and hour != 12:
            hour += 12
        elif ampm == "AM" and hour == 12:
            hour = 0
    except (ValueError, IndexError):
        return "🕐 Other"
    if hour < 12:
        return "🌅 Morning"
    elif hour < 17:
        return "🌞 Afternoon"
    else:
        return "🌆 Evening"


def _build_slot_selection(date_str: str, slots: list[dict], page: int = 0) -> list[dict]:
    """Show time slots as interactive list with pagination.

    WhatsApp lists allow max 10 rows total across all sections.
    We paginate in groups of PAGE_SIZE (10) and group by period within each page.
    """
    total = len(slots)
    start = page * PAGE_SIZE
    end = min(start + PAGE_SIZE, total)
    page_slots = slots[start:end]

    body = (
        f"📅 *{date_str}*\n\n"
        f"⏰ Select a time slot ({start+1}-{end} of {total}):"
    )
    if end < total:
        body += '\nType "more" for more slots.'
    body += '\nType "back" to go back.'

    # Group this page's slots by period for sections
    from collections import OrderedDict
    sections: OrderedDict[str, list[dict]] = OrderedDict()
    for i, s in enumerate(page_slots, start=start):
        st = s.get("StartTime", "")
        et = s.get("EndTime", "")
        period = _classify_slot_period(st)
        label = f"{st} - {et}" if st else f"Slot {i+1}"
        sections.setdefault(period, []).append({
            "id": f"slot_{i}",
            "title": label[:24],
            "description": "",
        })

    wa_sections = [{"title": name[:24], "rows": rows}
                   for name, rows in sections.items()]

    return [{"type": "list_sections", "body": body, "button_text": "View Slots",
             "sections": wa_sections}]


def _set_slot(state: dict, slot: dict) -> None:
    """Store selected slot with both numeric and encrypted SubEventId."""
    state["selected_slot"] = slot
    state["sub_event_id"] = str(slot.get("SubEventId", "0"))
    state["encrypted_sub_event_id"] = slot.get("EncryptedSubEventId", "0")


# ---------------------------------------------------------------------------
# Step: Select Slot (recurring)
# ---------------------------------------------------------------------------

async def _step_select_slot(state: dict, text: str, lower: str) -> list[dict]:
    date_entry = state["recurring_dates"][state["selected_date_idx"]]
    slots = date_entry.get("slots", [])

    # Pagination
    if lower == "more":
        state["slot_page"] = state.get("slot_page", 0) + 1
        max_page = (len(slots) - 1) // PAGE_SIZE
        if state["slot_page"] > max_page:
            state["slot_page"] = max_page
        return _build_slot_selection(state["selected_date"], slots, state["slot_page"])

    idx = _parse_index(text, len(slots))
    if idx is None:
        return [{"type": "text", "body":
            f"Please pick a time slot (1-{len(slots)}) or type \"more\" for more slots."}]

    _set_slot(state, slots[idx])

    enc_id = state["selected_event"].get("EncryptEventId", "")
    token = settings.events_api_token
    login_id = settings.events_api_user_id
    name = state["selected_event"].get("EventName", "this event")
    return await _fetch_and_show_tickets(state, enc_id, token, login_id, name)


# ---------------------------------------------------------------------------
# Fetch and show tickets (shared helper)
# ---------------------------------------------------------------------------

async def _fetch_and_show_tickets(
    state: dict, enc_id: str, token: str, login_id: str, event_name: str
) -> list[dict]:
    """Fetch ticket types and show to user."""
    ticket_data = await tickets99_api.get_ticket_details(
        enc_id, token, login_id, sub_event_id=state.get("sub_event_id", "0"),
    )

    # Flatten nested ticket categories
    tickets = []
    if ticket_data:
        for item in ticket_data:
            if "Tickets" in item:
                tickets.extend(item["Tickets"])
            elif "TicketId" in item:
                tickets.append(item)

    if not tickets:
        # Fallback — skip ticket selection, go to details
        state["step"] = "collect_details"
        state["field_index"] = 0
        category = (state["selected_event"].get("OptionViewType") or DEFAULT_CATEGORY).lower()
        if category not in CATEGORY_FIELDS:
            category = DEFAULT_CATEGORY
        state["category"] = category
        fields = CATEGORY_FIELDS[category]
        return [{"type": "text", "body":
            f"Great choice — *{event_name}*!\n\n"
            f"I couldn't fetch ticket types, but let's collect your details.\n"
            f"{fields[0]['prompt']}"}]

    state["ticket_types"] = tickets
    state["step"] = "select_tickets"

    return _build_ticket_list(state)


def _build_ticket_list(state: dict) -> list[dict]:
    """Build a WhatsApp interactive list of ticket types."""
    tickets = state["ticket_types"]
    event_name = state["selected_event"].get("EventName", "this event")

    # Build header — include date/slot for recurring events
    header = f"🎫 Tickets for *{event_name}*"
    if state.get("selected_date"):
        header += f"\n📅 {state['selected_date']}"
        slot = state.get("selected_slot")
        if slot:
            header += f" | ⏰ {slot.get('StartTime', '')} - {slot.get('EndTime', '')}"

    body = header + "\n\nSelect a ticket type:"
    if len(tickets) > 10:
        body += '\nType "more" for more options.'
    body += '\nType "back" to go back.'

    rows = []
    for i, t in enumerate(tickets[:10]):
        name = t.get("TicketName", "Ticket")
        price = t.get("TicketPrice", 0)
        avail = t.get("AvailableQuantity", "?")
        cur = tickets99_api.currency_symbol(state["selected_event"])
        desc = f"{cur}{price:,.0f}"
        if avail != "?":
            desc += f" · {avail} left"
        rows.append({
            "id": f"tkt_{i}",
            "title": name[:24],
            "description": desc[:72],
        })

    return [{"type": "list", "body": body, "button_text": "View Tickets", "rows": rows}]


def _build_quantity_prompt(state: dict) -> list[dict]:
    """Ask user to type the number of tickets."""
    ticket = state["selected_ticket"]
    max_qty = min(ticket.get("MaximumTicketsPerOrder", MAX_TICKETS), MAX_TICKETS)
    name = ticket.get("TicketName", "Ticket")

    body = f"*{name}*\nHow many tickets? (1-{max_qty})"

    return [{"type": "text", "body": body}]


# ---------------------------------------------------------------------------
# Step: Select Tickets
# ---------------------------------------------------------------------------

async def _step_select_tickets(state: dict, text: str, lower: str) -> list[dict]:
    tickets = state["ticket_types"]

    # Parse interactive list selection (tkt_N) or plain number
    idx = _parse_ticket_selection(text, len(tickets))
    if idx is None:
        return [{"type": "text", "body": "Please select a ticket from the list."}]

    ticket = tickets[idx]
    state["selected_ticket"] = ticket
    max_qty = min(ticket.get("MaximumTicketsPerOrder", MAX_TICKETS), MAX_TICKETS)

    if max_qty == 1:
        # Only 1 allowed — skip quantity step, auto-advance
        state["num_tickets"] = 1
        # Feed "1" into ask_quantity to trigger the normal flow (details/confirm)
        state["step"] = "ask_quantity"
        return await _step_ask_quantity(state, "1", "1")

    state["step"] = "ask_quantity"
    return _build_quantity_prompt(state)


# ---------------------------------------------------------------------------
# Step: Ask Quantity
# ---------------------------------------------------------------------------

async def _step_ask_quantity(state: dict, text: str, lower: str) -> list[dict]:
    max_qty = min(
        state["selected_ticket"].get("MaximumTicketsPerOrder", MAX_TICKETS),
        MAX_TICKETS,
    )

    try:
        num = int(text.strip())
    except ValueError:
        return [{"type": "text", "body": f"Please type a number between 1 and {max_qty}."}]

    if num < 1 or num > max_qty:
        return [{"type": "text", "body": f"Please choose between 1 and {max_qty}."}]
    state["num_tickets"] = num

    category = (state["selected_event"].get("OptionViewType") or DEFAULT_CATEGORY).lower()
    if category not in CATEGORY_FIELDS:
        category = DEFAULT_CATEGORY
    state["category"] = category

    # --- Returning user: details already prefilled from event selection ---
    details = state.get("details", {})
    if details.get("name") and details.get("email") and state.get("skip_reg_data"):
        # Already recognized at event selection — go straight to confirm
        state["step"] = "confirm_details"
        full_name = details["name"]
        email = details["email"]
        phone_val = details.get("phone", state["user_phone"])
        company = details.get("company", "")
        designation = details.get("designation", "")

        lines = [
            f"{full_name.split()[0]}, I already have your details:",
            f"  Name: {full_name}",
            f"  Email: {email}",
            f"  Phone: {phone_val}",
        ]
        if company:
            lines.append(f"  Company: {company}")
        if designation:
            lines.append(f"  Designation: {designation}")
        lines.append("\nShall I use these?")

        return [{"type": "buttons",
                 "body": "\n".join(lines),
                 "buttons": [
                     {"id": "confirm_yes", "title": "Yes, continue"},
                     {"id": "confirm_edit", "title": "Edit details"},
                 ]}]

    # New user or skip_registration unavailable — normal detail collection
    state["step"] = "collect_details"
    state["field_index"] = 0
    fields = CATEGORY_FIELDS[category]

    intro = ""
    if category != "regular":
        intro = f"Since this is a {category.capitalize()} event, I'll need a few details.\n"

    hint = '\n\n_(Type "back" to go back)_'
    return [{"type": "text", "body": f"{intro}{fields[0]['prompt']}{hint}"}]


# ---------------------------------------------------------------------------
# Step: Confirm Details (returning user)
# ---------------------------------------------------------------------------

async def _step_confirm_details(state: dict, text: str, lower: str) -> list[dict]:
    """Handle response to prefilled details confirmation."""
    if lower in ("yes", "confirm_yes", "yes, continue", "correct", "ok", "y"):
        # Accept prefilled details — proceed to OTP
        state["step"] = "send_otp"
        phone = state["user_phone"]

        # Persist confirmed details to MongoDB
        try:
            full_phone = f"91{phone}" if not phone.startswith("91") else phone
            await user_store.update_user_details(full_phone, state.get("details", {}))
        except Exception:
            pass

        return [{"type": "buttons",
                 "body": f"Great! I'll send an OTP to +91 {phone} for verification.",
                 "buttons": [
                     {"id": "otp_send", "title": "Send OTP"},
                     {"id": "otp_cancel", "title": "Cancel"},
                 ]}]

    if lower in ("no", "edit", "confirm_edit", "edit details", "change", "n"):
        # Clear prefilled details — start normal collection
        state["details"] = {}
        state["step"] = "collect_details"
        state["field_index"] = 0
        fields = CATEGORY_FIELDS.get(state["category"], CATEGORY_FIELDS[DEFAULT_CATEGORY])
        hint = '\n\n_(Type "back" to go back)_'
        return [{"type": "text", "body":
            f"No problem, let's fill in your details.\n{fields[0]['prompt']}{hint}"}]

    # Unrecognized — re-prompt
    return [{"type": "buttons",
             "body": "Please choose one of the options below:",
             "buttons": [
                 {"id": "confirm_yes", "title": "Yes, continue"},
                 {"id": "confirm_edit", "title": "Edit details"},
             ]}]


# ---------------------------------------------------------------------------
# Step: Collect Details (dynamic fields)
# ---------------------------------------------------------------------------

def _step_collect_details(state: dict, text: str) -> list[dict]:
    fields = CATEGORY_FIELDS.get(state["category"], CATEGORY_FIELDS[DEFAULT_CATEGORY])
    fi = state["field_index"]
    current = fields[fi]

    # Note: "back" is handled globally in _handle_booking_step → _go_back()

    # Validate
    val = text.strip()
    if not val:
        return [{"type": "text", "body": "That doesn't look right. Please try again."}]
    if current["type"] == "email" and ("@" not in val or "." not in val.split("@")[-1]):
        return [{"type": "text", "body": "Please enter a valid email (e.g. name@example.com)."}]
    if current["type"] == "phone":
        digits = "".join(c for c in val if c.isdigit())
        if not (10 <= len(digits) <= 15):
            return [{"type": "text", "body": "Please enter a valid phone number (10-15 digits)."}]

    state["details"][current["key"]] = val
    fi += 1
    state["field_index"] = fi

    if fi < len(fields):
        hint = '\n\n_(Type "back" to go back)_'
        return [{"type": "text", "body": fields[fi]["prompt"] + hint}]

    # All fields collected — move to OTP
    state["step"] = "send_otp"
    phone = state["user_phone"]
    return [{"type": "buttons",
             "body": f"Quick verification needed!\nI'll send an OTP to +91 {phone}.",
             "buttons": [
                 {"id": "otp_send", "title": "Send OTP"},
                 {"id": "otp_cancel", "title": "Cancel"},
             ]}]


# ---------------------------------------------------------------------------
# Step: Send OTP
# ---------------------------------------------------------------------------

async def _step_send_otp(state: dict, phone: str, text: str, lower: str) -> list[dict]:
    if lower in ("cancel", "otp_cancel"):
        return [{"type": "text", "body": "Booking cancelled. Feel free to ask anything!"}]

    user_phone = state["user_phone"]
    result = await tickets99_api.send_otp(user_phone)

    if result.get("StatusId") == 1:
        state["otp_registration_id"] = result.get("RegistrationIdString", "")
        state["otp_random_key"] = result.get("RandomKey", "")
        state["otp_is_new_user"] = result.get("IsNewUser", False)
        state["step"] = "verify_otp"
        state["otp_attempts"] = 0
        return [{"type": "text", "body":
            f"OTP sent to +91 {user_phone}.\nPlease enter the verification code:"}]

    return [{"type": "text", "body":
        f"Couldn't send OTP: {result.get('StatusMessage', 'Unknown error')}.\n"
        "Let me use the checkout link instead."}] + await _fallback_checkout_url(state)


# ---------------------------------------------------------------------------
# Step: Verify OTP
# ---------------------------------------------------------------------------

async def _step_verify_otp(state: dict, phone: str, text: str) -> list[dict]:
    otp = text.strip()

    # Handle resend button
    if otp.lower() in ("otp_resend", "resend"):
        state["step"] = "send_otp"
        return await _step_send_otp(state, phone, "send", "send")

    # Basic validation
    if not otp.isdigit() or len(otp) < 4:
        return [{"type": "text", "body": "Please enter the numeric OTP code you received via SMS."}]

    # Step 2: Verify OTP with RegistrationId + RandomKey
    result = await tickets99_api.verify_otp(
        registration_id=state.get("otp_registration_id", ""),
        random_key=state.get("otp_random_key", ""),
        otp=otp,
        is_new_user=state.get("otp_is_new_user", False),
    )

    if result.get("StatusId") == 1:
        login_key = result.get("LoginKey", "")
        login_id = result.get("LoginId", "")
        company_id = result.get("CompanyId", "")

        # Step 3: Exchange LoginId + LoginKey for bearer access_token
        token_result = await tickets99_api.get_auth_token(login_id, login_key)
        access_token = token_result.get("access_token", "")

        if access_token:
            state["user_token"] = access_token
            state["user_login_id"] = token_result.get("LoginId", login_id)
            state["user_company_id"] = token_result.get("CompanyId", company_id)
        else:
            # Fallback: use LoginKey as token
            state["user_token"] = login_key
            state["user_login_id"] = login_id
            state["user_company_id"] = company_id

        state["step"] = "create_cart"
        return [{"type": "text", "body": "Verified! Creating your booking..."}] + \
               await _step_create_cart(state, None, phone)

    state["otp_attempts"] += 1
    if state["otp_attempts"] >= 3:
        return [{"type": "text", "body":
            "Too many failed attempts. Let me give you the checkout link instead."}] + \
            await _fallback_checkout_url(state)

    return [{"type": "buttons",
             "body": "Invalid OTP. Please try again or resend.",
             "buttons": [
                 {"id": "otp_resend", "title": "Resend OTP"},
                 {"id": "otp_cancel", "title": "Cancel"},
             ]}]


# ---------------------------------------------------------------------------
# Step: Create Cart
# ---------------------------------------------------------------------------

async def _step_create_cart(state: dict, session: dict | None, phone: str) -> list[dict]:
    event = state["selected_event"]
    ticket = state.get("selected_ticket", {})
    enc_id = event.get("EncryptEventId", event.get("EventId", ""))

    token = state["user_token"] or settings.events_api_token
    login_id = state["user_login_id"] or settings.events_api_user_id
    company_id = state["user_company_id"] or ""

    cart_items = []
    if ticket:
        price = ticket.get("TicketPrice", 0)
        qty = state["num_tickets"]
        cart_items.append({
            "item_id": ticket.get("TicketId", ""),
            "item_type": 2,
            "quantity": qty,
            "price": price,
            "total": price * qty,
        })

    result = await tickets99_api.save_cart(
        token=token,
        login_id=login_id,
        company_id=company_id,
        event_id=enc_id,
        sub_event_id=state.get("encrypted_sub_event_id", state.get("sub_event_id", "0")),
        cart_items=cart_items,
    )

    cart_session = result.get("session_id", "")
    checkout_url = result.get("checkout_url", "")

    if not cart_session and not checkout_url:
        return await _fallback_checkout_url(state)

    state["cart_session_id"] = cart_session
    state["checkout_url"] = checkout_url
    state["step"] = "confirm"

    # Build summary
    return _build_summary(state)


def _build_summary(state: dict) -> list[dict]:
    """Build booking summary with confirm/cancel buttons."""
    event = state["selected_event"]
    ticket = state.get("selected_ticket", {})
    details = state["details"]
    num = state["num_tickets"]
    cur = tickets99_api.currency_symbol(event)
    price = ticket.get("TicketPrice", 0)
    total = price * num

    lines = [
        "*Booking Summary*",
        "─" * 25,
        f"Event: {event.get('EventName', '')}",
    ]
    # For recurring events, show selected date + slot
    if state.get("selected_date"):
        lines.append(f"📅 Date: {state['selected_date']}")
        slot = state.get("selected_slot")
        if slot:
            lines.append(f"⏰ Time: {slot.get('StartTime', '')} - {slot.get('EndTime', '')}")
    else:
        lines.append(f"Date: {event.get('FromDate', '')}")
    if ticket:
        tname = ticket.get("TicketName", "Ticket")
        if total > 0:
            lines.append(f"Ticket: {tname} x {num} = {cur}{total:,.0f}")
        else:
            lines.append(f"Ticket: {tname} x {num} (Free)")

    for key, val in details.items():
        if key.startswith("_"):
            continue
        label = key.replace("_", " ").title()
        lines.append(f"{label}: {val}")

    lines.append("─" * 25)

    body = "\n".join(lines)

    if total > 0:
        pay_label = f"Pay {cur}{total:,.0f}"
    else:
        pay_label = "Confirm"

    return [{"type": "buttons", "body": body, "buttons": [
        {"id": "confirm_yes", "title": pay_label[:20]},
        {"id": "confirm_no", "title": "Cancel"},
    ]}]


# ---------------------------------------------------------------------------
# Event details helpers (for confirmation messages)
# ---------------------------------------------------------------------------

def _strip_html(html: str) -> str:
    """Remove HTML tags for WhatsApp plain text."""
    if not html:
        return ""
    clean = re.sub(r"<[^>]+>", "", html)
    clean = clean.replace("&nbsp;", " ").replace("&amp;", "&")
    return clean.strip()


async def _fetch_event_overview(state: dict) -> dict:
    """Fetch event overview, reusing cached version if available."""
    overview = state.get("event_overview")
    if overview:
        return overview
    event = state["selected_event"]
    enc_id = event.get("EncryptEventId", event.get("EventId", ""))
    token = state.get("user_token") or settings.events_api_token
    login_id = state.get("user_login_id") or settings.events_api_user_id
    overview = await tickets99_api.get_event_overview(enc_id, token, login_id)
    return overview or {}


def _build_event_details_block(overview: dict) -> tuple[str, list[dict]]:
    """Build event details text block + location pin reply from overview data.

    Returns (text_block, extra_replies) where extra_replies may contain a
    location pin dict. Kept minimal — location pin is sent separately.
    """
    if not overview:
        return "", []

    lines = []

    # Date
    date_str = overview.get("eventstartdate", "")
    if date_str:
        lines.append(f"📅 {date_str}")

    # Location name only (maps link sent as separate location pin)
    location = overview.get("eventlocation", "")
    if location:
        lines.append(f"📍 {location}")

    text_block = "\n".join(lines)

    # Location pin as separate message
    extra_replies: list[dict] = []
    lat = overview.get("latitude", "")
    lon = overview.get("longitude", "")
    if lat and lon:
        try:
            extra_replies.append({
                "type": "location",
                "latitude": float(lat),
                "longitude": float(lon),
                "name": overview.get("eventname", ""),
                "address": location,
            })
        except (ValueError, TypeError):
            pass

    return text_block, extra_replies


# ---------------------------------------------------------------------------
# Step: Confirm → Send checkout URL
# ---------------------------------------------------------------------------

async def _step_confirm(state: dict, session: dict, phone: str, lower: str) -> list[dict]:
    if lower in ("no", "n", "nah", "nope", "confirm_no", "cancel"):
        session.pop("wa_booking", None)
        return [{"type": "text", "body": "Booking cancelled. Feel free to ask anything!"}]

    if lower not in ("yes", "y", "yeah", "yep", "sure", "ok", "okay", "confirm",
                     "proceed", "confirm_yes", "pay") and not lower.startswith("pay"):
        return [{"type": "text", "body": "Please reply Yes to confirm or No to cancel."}]

    event = state["selected_event"]
    enc_id = event.get("EncryptEventId", event.get("EventId", ""))
    token = state["user_token"] or settings.events_api_token
    login_id = state["user_login_id"] or settings.events_api_user_id
    company_id = state["user_company_id"] or ""
    cart_session = state.get("cart_session_id", "")
    # Use encrypted sub_event_id for cart/checkout APIs
    sub_event_id = state.get("encrypted_sub_event_id", state.get("sub_event_id", "0"))
    details = state["details"]
    email = details.get("email", "")

    # --- Step 1: Get cart items to verify cart is still valid ---
    cart_data = {}
    if cart_session:
        cart_data = await tickets99_api.get_cart_items_by_session(
            session_id=cart_session,
            event_id=enc_id,
            login_id=login_id,
            token=token,
            sub_event_id=sub_event_id,
        )
        if not cart_data or not cart_data.get("cartitems"):
            print("  [WA] Cart expired or empty — falling back to checkout URL")
            return await _fallback_checkout_url(state)

    # --- Step 2: Get payment summary ---
    payment_summary = {}
    if cart_session:
        payment_summary = await tickets99_api.get_payment_summary(
            session_id=cart_session,
            event_id=enc_id,
            login_id=login_id,
            token=token,
            email=email,
            sub_event_id=sub_event_id,
        )

    # --- Step 3: Create order (savecheckoutdata) ---
    name_parts = details.get("name", "").split(None, 1)
    first_name = name_parts[0] if name_parts else ""
    last_name = name_parts[1] if len(name_parts) > 1 else ""
    user_phone = details.get("phone", state.get("user_phone", ""))

    order_result = await tickets99_api.create_order(
        session_id=cart_session,
        event_id=enc_id,
        login_id=login_id,
        company_id=company_id,
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone=user_phone,
        token=token,
        sub_event_id=sub_event_id,
        company_name=details.get("company", ""),
        designation=details.get("designation", ""),
    )

    print(f"  [WA] create_order result: statusid={order_result.get('statusid')}, "
          f"ordergenerated={order_result.get('isordergenerated')}, "
          f"paymentcollected={order_result.get('ispaymentcollected')}, "
          f"total={order_result.get('totalamounttopay')}")

    if not order_result or order_result.get("statusid") != 1:
        # Order creation failed — fall back to checkout URL
        print(f"  [WA] Order creation failed: {order_result.get('statusmessage', 'Unknown')}")
        checkout_url = state.get("checkout_url", "") or tickets99_api.build_booking_url(event)
        await _save_booking(state, phone)
        session.pop("wa_booking", None)
        return [{"type": "text", "body":
            f"Complete your booking here:\n{checkout_url}\n\n"
            f"This link expires in 10 minutes."}]

    order_id = order_result.get("orderid", "")
    total_to_pay = order_result.get("totalamounttopay", 0)
    is_order_generated = order_result.get("isordergenerated", False)
    is_payment_collected = order_result.get("ispaymentcollected", False)

    await _save_booking(state, phone, order_id=order_id)

    # Fetch event overview for details in confirmation message
    overview = await _fetch_event_overview(state)
    event_details_block, location_replies = _build_event_details_block(overview)

    session.pop("wa_booking", None)

    # --- Free ticket: order complete! ---
    user_first = first_name or details.get("name", "").split()[0] if details.get("name") else ""
    if is_order_generated and is_payment_collected and total_to_pay == 0:
        ticket_name = state.get("selected_ticket", {}).get("TicketName", "Ticket")
        num = state["num_tickets"]
        greeting = f"{user_first}, your" if user_first else "Your"

        lines = [
            f"🎉 *Booking Confirmed!*",
            f"",
            f"{greeting} booking is all set.",
            f"",
            f"*{event.get('EventName', '')}*",
            f"🎫 {ticket_name} × {num}",
        ]
        if event_details_block:
            lines.append(event_details_block)
        lines += [
            f"",
            f"🆔 Order: {order_id}",
        ]
        if email:
            lines.append(f"📩 Confirmation sent to {email}")
        lines += [
            f"",
            f"See you there! 🙌",
        ]

        msg = "\n".join(lines)
        return [{"type": "text", "body": msg}] + location_replies

    # --- Paid ticket: try payment link API, fall back to checkout URL ---
    cur = tickets99_api.currency_symbol(event)

    # Try the single-API payment link (addcontactaseventattendeetickectcheckin)
    ticket = state.get("selected_ticket", {})
    plink_result = await tickets99_api.create_order_with_payment_link(
        token=token,
        event_id=enc_id,
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone=user_phone,
        cart_items=[{
            "item_id": ticket.get("TicketId", ticket.get("ItemId", 0)),
            "item_type": 2,
            "item_name": ticket.get("TicketName", "Ticket"),
            "price": float(ticket.get("Price", ticket.get("TicketPrice", 0))),
            "quantity": state["num_tickets"],
        }],
        total_amount=float(total_to_pay),
        sub_event_id=sub_event_id,
        company_name=details.get("company", ""),
        job_title=details.get("designation", ""),
    )

    if plink_result and plink_result.get("StatusId") == 1:
        # Payment link created successfully
        plink_order_id = plink_result.get("OrderId", order_id)
        qr_image = plink_result.get("QRImage", "")
        attendee_id = plink_result.get("UniqueAttendeeId", "")
        plink_amount = plink_result.get("totalcartamount", total_to_pay)
        greeting = f"{user_first}, your" if user_first else "Your"

        lines = [
            f"🎫 *Booking Created!*",
            f"",
            f"{greeting} booking is ready for payment.",
            f"",
            f"*{event.get('EventName', '')}*",
            f"💰 Amount: {cur}{plink_amount:,.2f}",
        ]
        if event_details_block:
            lines.append(event_details_block)
        lines += [
            f"",
            f"🆔 Order: {plink_order_id}",
        ]
        if attendee_id:
            lines.append(f"🎟 Attendee: {attendee_id}")
        lines += [
            f"",
            f"📩 Payment link sent to:",
        ]
        if email:
            lines.append(f"  • {email}")
        if user_phone:
            lines.append(f"  • +91 {user_phone}")
        lines += [
            f"",
            f"Complete payment to receive your ticket & QR code.",
        ]

        msg = "\n".join(lines)
        replies: list[dict] = [{"type": "text", "body": msg}]

        # Send QR code image if available
        if qr_image:
            replies.append({
                "type": "image",
                "url": qr_image,
                "caption": f"QR Code — {plink_order_id}",
            })

        replies += location_replies
        return replies

    # Payment link API failed — fall back to checkout URL
    print(f"  [WA] Payment link API failed, falling back to checkout URL. "
          f"StatusId={plink_result.get('StatusId')}, "
          f"StatusMessage={plink_result.get('StatusMessage', 'N/A')}")

    checkout_url = state.get("checkout_url", "") or tickets99_api.build_booking_url(event)
    greeting = f"{user_first}, your" if user_first else "Your"

    lines = [
        f"🎫 *Order Created!*",
        f"",
        f"{greeting} order is ready for payment.",
        f"",
        f"*{event.get('EventName', '')}*",
        f"💰 Amount: {cur}{total_to_pay:,.0f}",
    ]
    if event_details_block:
        lines.append(event_details_block)
    lines += [
        f"",
        f"🆔 Order: {order_id}",
        f"",
        f"Complete your payment here:",
        f"{checkout_url}",
        f"",
        f"⏱ Link expires in 10 minutes.",
    ]
    if email:
        lines.append(f"📩 Confirmation will be sent to {email}")

    msg = "\n".join(lines)
    return [{"type": "text", "body": msg}] + location_replies


# ---------------------------------------------------------------------------
# Fallback — just send checkout URL
# ---------------------------------------------------------------------------

async def _fallback_checkout_url(state: dict) -> list[dict]:
    """When OTP/cart fails, fall back to direct booking URL."""
    url = tickets99_api.build_booking_url(state["selected_event"])
    state["step"] = "done"
    return [{"type": "text", "body":
        f"You can complete your booking directly here:\n{url}\n\n"
        "Select your tickets and pay on the website."}]


# ---------------------------------------------------------------------------
# Save booking record
# ---------------------------------------------------------------------------

async def _save_booking(state: dict, phone: str, order_id: str = "") -> None:
    """Save booking to MongoDB (primary) and bookings.json (backup)."""
    import random
    ref = f"TKT-{random.randint(1000, 9999)}"
    event = state["selected_event"]
    ticket = state.get("selected_ticket", {})

    booking = {
        "reference": ref,
        "channel": "whatsapp",
        "phone": phone,
        "event_id": event.get("EventId"),
        "event_name": event.get("EventName"),
        "ticket_name": ticket.get("TicketName", ""),
        "num_tickets": state["num_tickets"],
        "details": {k: v for k, v in state["details"].items() if not k.startswith("_")},
        "checkout_url": state.get("checkout_url", ""),
        "order_id": order_id,
        "cart_session_id": state.get("cart_session_id", ""),
        "timestamp": datetime.now().isoformat(),
    }

    # Write to MongoDB first
    try:
        await user_store.add_booking(phone, booking.copy())
    except Exception as e:
        print(f"  [WA] MongoDB booking save failed: {e}")

    # JSON file as backup
    bookings_file = Path(__file__).resolve().parent / "bookings.json"
    existing = []
    if bookings_file.exists():
        try:
            existing = json.loads(bookings_file.read_text(encoding="utf-8"))
        except Exception:
            existing = []
    existing.append(booking)
    bookings_file.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  [WA] Booking saved: {ref} — {event.get('EventName', '?')}")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _strip_country_code(phone: str) -> str:
    """Strip leading country code (91) from Indian number."""
    if phone.startswith("91") and len(phone) > 10:
        return phone[2:]
    return phone


def _parse_event_selection(text: str, total: int) -> int | None:
    """Parse event selection from interactive list id ('evt_3') or plain number."""
    # Interactive list reply — id like "evt_3"
    m = re.match(r"evt_(\d+)", text.strip())
    if m:
        idx = int(m.group(1))
        if 0 <= idx < total:
            return idx

    # Date/slot button id
    m = re.match(r"date_(\d+)", text.strip())
    if m:
        idx = int(m.group(1))
        if 0 <= idx < total:
            return idx

    # Plain number
    try:
        num = int(text.strip())
        if 1 <= num <= total:
            return num - 1
    except ValueError:
        pass

    return None


def _parse_index(text: str, total: int) -> int | None:
    """Parse a 1-based index or button id like 'date_0', 'slot_0'."""
    for prefix in ("date_", "slot_", "evt_"):
        m = re.match(rf"{prefix}(\d+)", text.strip())
        if m:
            idx = int(m.group(1))
            if 0 <= idx < total:
                return idx

    try:
        num = int(text.strip())
        if 1 <= num <= total:
            return num - 1
    except ValueError:
        pass

    return None


def _parse_ticket_selection(text: str, total: int) -> int | None:
    """Parse ticket selection from interactive list id ('tkt_3') or plain number."""
    m = re.match(r"tkt_(\d+)", text.strip(), re.IGNORECASE)
    if m:
        idx = int(m.group(1))
        if 0 <= idx < total:
            return idx
    return _parse_index(text, total)


def _price_str(event: dict) -> str:
    cur = tickets99_api.currency_symbol(event)
    mn = event.get("MinAmount", 0)
    mx = event.get("MaxAmount", 0)
    if mn == 0 and mx == 0:
        return "Free"
    if mn == mx:
        return f"{cur}{mn:,.0f}"
    return f"{cur}{mn:,.0f}-{cur}{mx:,.0f}"


def _validate_field(field_type: str, value: str) -> bool:
    value = value.strip()
    if not value:
        return False
    if field_type == "email":
        return "@" in value and "." in value.split("@")[-1]
    if field_type == "phone":
        digits = "".join(c for c in value if c.isdigit())
        return 10 <= len(digits) <= 15
    return True
