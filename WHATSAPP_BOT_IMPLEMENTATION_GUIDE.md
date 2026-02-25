# WhatsApp Ticket Booking Bot - Implementation Possibilities & Technical Guide

## For: Understanding all possibilities and choosing the right approach

---

## 3 Ways to Build This

### Option 1: Python + WhatsApp Business API (RECOMMENDED)

```
[WhatsApp User] <---> [Twilio/WhatsApp Business API] <---> [Python Flask/FastAPI Server] <---> [Tickets99 APIs]
                                                                      |
                                                                      v
                                                              [Razorpay Payment Link]
                                                                      |
                                                                      v
                                                              [QR Code via WhatsApp]
```

**Pros:**
- Full control over conversation flow
- Server-side API calls (NO CORS issues)
- Can use AI (Claude/GPT) for natural language understanding
- Can integrate with Razorpay Payment Links API directly
- Production-ready, scalable

**Cons:**
- Needs WhatsApp Business API approval ($)
- Needs hosting (AWS/Render/Railway)
- Need Razorpay merchant account with Payment Links feature

**Stack:** Python + FastAPI + Twilio WhatsApp + Razorpay SDK + Claude API

---

### Option 2: n8n Workflow Automation (LOW-CODE)

```
[WhatsApp User] <---> [n8n Webhook] <---> [n8n HTTP Nodes (API calls)] <---> [Tickets99 APIs]
                                                   |
                                                   v
                                           [Razorpay Node / HTTP]
                                                   |
                                                   v
                                           [WhatsApp Send Node]
```

**Pros:**
- Visual workflow builder — no heavy coding
- Self-hosted or cloud
- Easy to modify flows
- Built-in HTTP request nodes
- Can integrate with AI nodes (Claude, OpenAI)

**Cons:**
- Complex flows can get messy visually
- Limited custom logic
- Harder to debug edge cases

**Stack:** n8n + WhatsApp Business Cloud API + HTTP Request nodes

---

### Option 3: Direct Web Checkout Link (SIMPLEST)

```
[WhatsApp User] <---> [Bot/Manual] <---> [Just send checkout_url]
                                                 |
                                                 v
                                  User opens link in browser
                                  Completes payment on tickets99.com
                                  Gets email confirmation + QR
```

**How it works:**
1. Call `saveusercartitemsfromapp` API to create a cart
2. Response includes `checkout_url`:
   ```
   https://www.tickets99.com/buy/believeit-event/ticket?session=uzspvvnf-rCSjaBxxqbaoQ==&app=fd3b&sei=0
   ```
3. Send this URL via WhatsApp
4. User opens it in browser → pays on tickets99.com → gets QR via email

**Pros:**
- Simplest implementation — 1 API call + 1 WhatsApp message
- No Razorpay integration needed (tickets99.com handles it)
- Works immediately

**Cons:**
- User leaves WhatsApp to complete payment
- Less control over the UX
- QR comes via email, not WhatsApp

---

## Detailed Architecture: Option 1 (Python + WhatsApp)

### Project Structure

```
whatsapp-ticket-bot/
├── app/
│   ├── main.py                 # FastAPI entry point
│   ├── config.py               # API keys, base URLs
│   ├── tickets99/
│   │   ├── auth.py             # Login, token management
│   │   ├── events.py           # Event listing, details
│   │   ├── tickets.py          # Ticket/donation/product listing
│   │   ├── cart.py             # Cart management
│   │   ├── checkout.py         # Order creation
│   │   └── payment.py          # Razorpay integration
│   ├── whatsapp/
│   │   ├── handler.py          # Incoming message handler
│   │   ├── sender.py           # Send messages/images
│   │   └── templates.py        # Message templates
│   ├── ai/
│   │   └── intent.py           # Claude/GPT intent detection
│   ├── qr/
│   │   └── generator.py        # QR code generation
│   └── models/
│       └── session.py          # User session state
├── requirements.txt
├── Dockerfile
└── .env
```

### config.py

```python
# Tickets99 API
T99_BASE_URL = "https://tsecure.tickets99.com"
T99_CHECKOUT_URL = "https://secure.tickets99.com"

# Razorpay
RAZORPAY_KEY_ID = "rzp_live_Rp7JvLLvgPWBDR"   # from API response per event
RAZORPAY_SECRET = "your_razorpay_secret"

# WhatsApp (Twilio)
TWILIO_ACCOUNT_SID = "your_sid"
TWILIO_AUTH_TOKEN = "your_token"
TWILIO_WHATSAPP_NUMBER = "whatsapp:+14155238886"

# AI (for natural language)
CLAUDE_API_KEY = "your_claude_key"
```

### Conversation Flow State Machine

```
              START
                |
                v
        [GREETING] ──────> "Hi! I can help you book tickets."
                |            Call getupcompingeventdetailsbyeventId (featured events)
                |            Show 5-10 featured events
                |            "Search for events, browse by location, or pick one below."
                v
    ┌── [DISCOVER_EVENTS] ─────────────────────────────────┐
    |         |                                              |
    |  User says "search"    User says "browse   User says "my events"
    |  or types keyword      by location/city"   or "my bookings"
    |         |                    |                    |
    |         v                    v                    v
    | [SEARCH_EVENT]      [BROWSE_LOCATION]    [MY_EVENTS]
    | Call getallevent... Call geteventdata...  Call geteventsof...
    | Show results        Show countries        Show user's events
    | Supports pagination  → cities → categories
    |         |            → then call search      |
    |         v                    |                |
    └─────> [SELECT_EVENT] <──────┘────────────────┘
                |
                v    User picks event number
                |    Call geteventoverviewbyeventid (full details)
                |    Call geteventfeaturedspeakersforapi (optional)
                |    Call geteventpremiumsponsorsforwebsite (optional)
                v
        [EVENT_DETAILS] ──> Show event info, organizer, speakers, sponsors, ratings
                |             Check availability flags
                |             Check IsRecurringEvent
                v
    ┌── [IS_RECURRING?] ──┐
    |        YES           |  NO
    v                      v
[SELECT_DATE] ───>  [SELECT_TICKETS]
    |                      |
    v                      |
[SELECT_TIMESLOT]          |
    |                      |
    v                      |
[SELECT_TICKETS] <─────────┘
    |
    v
[ASK_DONATIONS] ──> Optional
    |
    v
[ASK_PRODUCTS] ──> Optional
    |
    v
[CONFIRM_CART] ───> Show cart summary
    |                 "Total: ₹1.00. Proceed to pay?"
    v
[COLLECT_INFO] ──> Name, email, phone (if not from login)
    |
    v
[SAVE_CART] ──────> Call saveusercartitemsfromapp
    |
    v
[CREATE_ORDER] ──> Call savecheckoutdata
    |                Returns razorpay_orderid + checkoutattendeeid
    v
[SEND_PAYMENT] ──> Create Razorpay Payment Link
    |                Send link via WhatsApp
    v
[WAIT_PAYMENT] ──> Listen for Razorpay webhook
    |                "Payment received!"
    v
[CONFIRM_ORDER] ─> Call updateorderstatusbypayment
    |
    v
[SEND_QR] ────────> Generate QR from checkoutattendeeid
    |                Send QR image via WhatsApp
    v
[DONE] ───────────> "Show this QR at the venue. Enjoy!"
```

### Key Python Functions

```python
# auth.py
async def login(username, password) -> dict:
    """Returns access_token, LoginId, CompanyId"""

async def refresh_token_if_needed(session) -> str:
    """Checks expiry, refreshes silently"""


# events.py — COMPLETE EVENT DISCOVERY MODULE

async def get_locations(token, login_id) -> list:
    """Get Countries → Cities → Categories hierarchy for filtering
    API: POST /v1/geteventdatabycountries
    Returns: [{country, events_count, cities: [{city, events_count, categories: [{category, category_id, events_count}]}]}]"""

async def get_event_categories(token, company_id, login_id) -> dict:
    """Get filter categories and event types
    API: POST /api/company/getcategoryandtypesforeventfilterapi
    Returns: {Categories: [{CategoryName, EventCategoryId}], EventTypes: [{EventTypeId, TypeName}]}"""

async def get_upcoming_events(token, country="", city="", category="") -> list:
    """Get featured/upcoming events (great for initial greeting)
    API: GET /api/event/getupcompingeventdetailsbyeventId?country=&city=&category=
    Returns: [{EventName, EventVenue, EventStartDate, EventEndDate, UniqueCode, EventId, EventImagePath}]"""

async def search_events(token, search="", location="", event_type="upcoming", page=1, page_size=15, currency="INR", login_id="") -> list:
    """Main event listing with search, filters, and pagination
    API: POST /api/event/getalleventlistforweb
    Params: Eventtype, SearchBox, location, PageNumber, PageSize, Currency, Userloginid, IsFromMobile
    Returns: [{EventId, EventName, UniqueCode, EventLocation, FromDate, Todate, MinAmount, MaxAmount, CurrencySign, EventType, IsFavourite, CNAMEURL}]"""

async def get_user_events(token, company_id, login_id) -> list:
    """Get user's registered/booked events for 'my events' / 'my bookings'
    API: POST /api/company/geteventsofattendeefordashboard
    Returns: Same format as search_events"""

async def get_event_details(token, event_id, login_id) -> dict:
    """Full event overview — organizer, pricing, speakers, sponsors, availability flags
    API: GET /api/event/geteventoverviewbyeventid?eventid=&userloginid=
    Returns: {eventname, eventlocation, eventdescription, IsRecurringEvent, isticketpurchaseavailable,
              isdonationsavailable, minprice, maxprice, organizercompanyname, organizername, organizeremailid,
              EventArtists[], eventspeakers[], eventsponsors[], eventoffers[], averagerating, totalratingscount}"""

async def get_event_by_code(token, unique_code, login_id, company_id) -> dict:
    """Look up event by unique code (e.g., from shared URL like believeit-event.tickets99.com)
    API: POST /api/master/getexhibitordetailsbyeventcodeapi
    Params: EventUniqueCode, UserLoginId, CompanyId"""

async def get_event_speakers(token, event_id) -> list:
    """Get featured speakers for an event
    API: GET /api/event/geteventfeaturedspeakersforapi?EventId=
    Returns: [{SpeakerName, SpeakerDesignation, SpeakerImage, SpeakerDescription}]"""

async def get_event_sponsors(token, event_id) -> list:
    """Get premium sponsors for an event
    API: GET /api/event/geteventpremiumsponsorsforwebsite?EventID=
    Returns: [{SponsorName, SponsorLogo, SponsorLevel, SponsorWebsite}]"""

async def get_recurring_dates(token, event_id) -> list:
    """Returns dates + timeslots with EncryptedSubEventId
    API: POST /api/event/getreccuringeventdates"""

async def toggle_favorite(token, event_id, login_id, is_favorite) -> dict:
    """Add/remove event from favorites
    API: POST /api/master/makefavoriteorunfavoriteAPI
    Params: EventId, Userloginid, isFavorite (true/false)"""


# tickets.py
async def get_tickets(token, event_id, sub_event_id="0", login_id="") -> list:
    """Returns ticket types with prices and availability"""

async def get_donations(token, event_id) -> list:
    """Returns donation options"""

async def get_products(token, event_id, login_id) -> list:
    """Returns product/merchandise list"""


# cart.py
async def save_cart(token, login_id, company_id, event_id, sub_event_id, cart_items) -> dict:
    """Creates cart session, returns session_id and checkout_url"""
    # cart_items = [{"item_id": 73603, "item_type": 2, "quantity": 1, "price": 1.0}]


# checkout.py
async def get_payment_summary(token, session_id, event_id, login_id, email, payment_method="razorpay") -> dict:
    """Returns payment breakdown"""

async def create_order(token, session_id, event_id, login_id, company_id, user_info, sub_event_id="0") -> dict:
    """Creates order, returns razorpay_orderid, checkoutattendeeid, razorpaykey"""

async def confirm_payment(token, order_id, amount, transaction_id, payment_from=2) -> dict:
    """Confirms payment after Razorpay success"""


# payment.py
def create_razorpay_payment_link(amount, currency, description, customer, order_id=None) -> str:
    """Creates Razorpay Payment Link, returns short_url"""

def verify_razorpay_webhook(payload, signature) -> bool:
    """Verifies Razorpay webhook signature"""
```

---

## Payment Integration Options for WhatsApp

### 1. Razorpay Payment Links (BEST)

```python
import razorpay

client = razorpay.Client(auth=(key_id, secret))

link = client.payment_link.create({
    "amount": amount_in_paise,
    "currency": "INR",
    "description": f"{ticket_name} - {event_name}",
    "customer": {
        "name": name,
        "email": email,
        "contact": f"+91{phone}"
    },
    "notify": {
        "sms": False,
        "email": False,
        "whatsapp": True       # Razorpay sends payment link via WhatsApp!
    },
    "reminder_enable": True,
    "callback_url": f"{YOUR_SERVER}/webhook/razorpay",
    "callback_method": "get"
})

payment_url = link["short_url"]   # https://rzp.io/i/abc123
# Send this via WhatsApp to user
```

### 2. Razorpay UPI QR Code

```python
# Generate a UPI QR code for instant payment
qr = client.qrcode.create({
    "type": "upi_qr",
    "name": event_name,
    "usage": "single_use",
    "fixed_amount": True,
    "payment_amount": amount_in_paise,
    "description": f"Order #{order_id}",
    "close_by": int(time.time()) + 600,  # 10 min expiry
})

qr_image_url = qr["image_url"]
# Send QR image via WhatsApp — user scans with any UPI app
```

### 3. Direct UPI Deep Link

```python
# Build UPI intent URL
upi_link = (
    f"upi://pay?"
    f"pa={upi_vpa}"            # UPI VPA from event config
    f"&pn={event_name}"
    f"&am={amount}"
    f"&cu=INR"
    f"&tr={order_id}"
    f"&tn=Ticket+for+{event_name}"
)
# Send via WhatsApp — user taps to open UPI app
```

### 4. Stripe Payment Link

```python
import stripe
stripe.api_key = "sk_live_..."

link = stripe.PaymentLink.create(
    line_items=[{
        "price_data": {
            "currency": "inr",
            "product_data": {"name": f"{ticket_name} - {event_name}"},
            "unit_amount": amount_in_paise,
        },
        "quantity": 1,
    }],
    after_completion={"type": "redirect", "redirect": {"url": f"{YOUR_SERVER}/success"}},
)
# link.url = "https://buy.stripe.com/..."
```

### 5. Tickets99 Web Checkout (Zero Integration)

```python
# Just send the checkout_url from saveusercartitemsfromapp response
checkout_url = cart_response["checkout_url"]
# "https://www.tickets99.com/buy/believeit-event/ticket?session=xyz==&app=fd3b&sei=0"
send_whatsapp_message(user_phone, f"Complete your payment here: {checkout_url}")
```

---

## WhatsApp Business API Options

### Option A: Twilio WhatsApp (Easiest to Start)

```python
from twilio.rest import Client

client = Client(TWILIO_SID, TWILIO_TOKEN)

# Send text
client.messages.create(
    body="Your ticket is booked! 🎫",
    from_="whatsapp:+14155238886",
    to=f"whatsapp:+91{user_phone}"
)

# Send image (QR code)
client.messages.create(
    body="Show this QR at the venue",
    media_url=["https://your-server.com/qr/order123.png"],
    from_="whatsapp:+14155238886",
    to=f"whatsapp:+91{user_phone}"
)
```

### Option B: WhatsApp Business Cloud API (Meta Direct)

```python
import requests

# Send text
requests.post(
    f"https://graph.facebook.com/v18.0/{PHONE_NUMBER_ID}/messages",
    headers={"Authorization": f"Bearer {ACCESS_TOKEN}"},
    json={
        "messaging_product": "whatsapp",
        "to": f"91{user_phone}",
        "type": "text",
        "text": {"body": "Your ticket is booked! 🎫"}
    }
)

# Send image
requests.post(
    f"https://graph.facebook.com/v18.0/{PHONE_NUMBER_ID}/messages",
    headers={"Authorization": f"Bearer {ACCESS_TOKEN}"},
    json={
        "messaging_product": "whatsapp",
        "to": f"91{user_phone}",
        "type": "image",
        "image": {
            "link": "https://your-server.com/qr/order123.png",
            "caption": "Show this QR at the venue for check-in"
        }
    }
)
```

### Option C: WhatsApp Web.js (Free, Unofficial)

```javascript
const { Client } = require('whatsapp-web.js');
const client = new Client();

client.on('message', async msg => {
    // Handle incoming messages
    if (msg.body.startsWith('book')) {
        // Process booking...
        const media = MessageMedia.fromFilePath('./qr-code.png');
        await msg.reply(media, null, { caption: 'Your QR code!' });
    }
});
```

**Warning:** Unofficial API — can be banned. Only for personal/testing use.

---

## AI Integration (Natural Language Understanding)

### Using Claude API for Intent Detection

```python
import anthropic

client = anthropic.Anthropic(api_key=CLAUDE_API_KEY)

def detect_intent(user_message, conversation_history, current_state):
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=500,
        system="""You are a ticket booking assistant. Based on the user message and current state,
        return a JSON with: {"intent": "...", "data": {...}}

        Possible intents:
        - greeting: user says hi/hello. data: {}
        - search_event: user wants to find an event. data: {"query": "search text"}
        - browse_location: user wants events by location. data: {"country": "India", "city": "Hyderabad"}
        - browse_category: user wants events by category. data: {"category": "Music"}
        - my_events: user wants to see their bookings. data: {}
        - select_event: user picked an event. data: {"index": 1}
        - event_details: user wants more info on selected event. data: {}
        - event_from_url: user shared an event URL. data: {"unique_code": "believeit-event"}
        - select_date: user picked a date. data: {"date": "2026-02-25"}
        - select_timeslot: user picked a timeslot. data: {"index": 0}
        - select_tickets: user wants tickets. data: {"ticket_id": 73603, "quantity": 2}
        - add_donation: user wants to donate. data: {"donation_id": 73864, "amount": 500}
        - confirm_cart: user confirms the cart. data: {}
        - provide_info: user gave personal info. data: {"name": "...", "email": "...", "phone": "..."}
        - next_page: user wants more results. data: {}
        - go_back: user wants to go back to previous step. data: {}
        - cancel: user wants to cancel. data: {}
        - help: user needs help. data: {}
        """,
        messages=[
            {"role": "user", "content": f"State: {current_state}\nHistory: {conversation_history}\nMessage: {user_message}"}
        ]
    )
    return json.loads(response.content[0].text)
```

---

## Complete Example Conversation

```
User: Hi

Bot:  Welcome to Tickets99! Here are featured events:

      1. BELIEVE THIS IS IT CONVENTION 2025
         Gorakhpur, UP | Dec 31, 2025 - Jun 30, 2026
         ₹0 - ₹60,000

      2. Tech Summit 2026
         HICC, Hyderabad | Mar 15, 2026
         ₹500 - ₹5,000

      3. Classical Music Night
         Ravindra Bharathi, Hyderabad | Mar 25, 2026
         ₹500 - ₹2,000

      Reply with event number, "search <keyword>", or "events in <city>".

User: I want to book tickets for the Believe IT convention

Bot:  BELIEVE THIS IS IT CONVENTION 2025

      Gorakhpur Convention Center
      Gorakhpur, Uttar Pradesh, India
      Dec 31, 2025 - Jun 30, 2026 | 9:00 AM - 6:00 PM

      The biggest convention of the year...

      Organized by: EventTitans Pvt Ltd
      Rating: 4.5/5 (1684 ratings)
      Price Range: FREE - ₹60,000

      Speakers: John Doe (CEO, TechCorp), Jane Smith
      Sponsors: MegaCorp (Platinum)

      1. View & Buy Tickets
      2. View Donation Options
      3. Share Event

User: 1

User: Yes show me tickets

Bot:  🎟 Available Tickets:

      1. Delegate Pass - ₹1.00 (6845 left)
      2. VIP Delegate Group of 5 - ₹1,100 (403 left)
      3. DELEGATE REGISTRATION - ₹200 +18% GST
      4. Raffle Ticket - ₹2,000
      5. DONOR TICKET - FREE

      How many of which? (e.g. "2 Delegate Pass")

User: 1 Delegate Pass please

Bot:  Your cart:
      🎟 Delegate Pass x 1 = ₹1.00

      Total: ₹1.00

      Ready to pay? I'll send you a payment link.

User: Yes, go ahead

Bot:  📝 I need a few details:
      Name: (from your profile: Shankar Guttula)
      Email: events@eventtitans.com
      Phone: 6303449205

      Is this correct? Or type new details.

User: Yes that's correct

Bot:  🔄 Creating your order...

      ✅ Order created! Order ID: ORD-1234567890

      💳 Pay ₹1.00 via this link:
      https://rzp.io/i/abc123

      ⏰ Link expires in 10 minutes.
      Tap the link to pay securely via UPI, Card, or Net Banking.

[User taps link, pays via Razorpay]

[Razorpay webhook hits your server]

Bot:  ✅ Payment Received!

      🎫 BOOKING CONFIRMED
      Event: BELIEVE THIS IS IT CONVENTION 2025
      Ticket: Delegate Pass x 1
      Amount: ₹1.00
      Payment ID: pay_SJwxyz123456

      [QR CODE IMAGE]

      📱 Show this QR code at the venue entrance for check-in.
      A confirmation email has been sent to events@eventtitans.com.

      Enjoy the event! 🎉
```

---

## Webhook Setup (Payment Confirmation)

```python
from fastapi import FastAPI, Request
import hmac, hashlib

app = FastAPI()

@app.post("/webhook/razorpay")
async def razorpay_webhook(request: Request):
    body = await request.body()
    signature = request.headers.get("X-Razorpay-Signature")

    # Verify signature
    expected = hmac.new(
        RAZORPAY_SECRET.encode(),
        body,
        hashlib.sha256
    ).hexdigest()

    if signature != expected:
        return {"status": "invalid"}

    payload = await request.json()
    event = payload["event"]

    if event == "payment_link.paid":
        payment = payload["payload"]["payment"]["entity"]
        order_id = payment["order_id"]
        payment_id = payment["id"]
        amount = payment["amount"] / 100

        # 1. Confirm with Tickets99 backend
        await confirm_payment(token, order_id, amount, payment_id)

        # 2. Generate QR code
        qr_image = generate_qr(checkout_attendee_id)

        # 3. Send confirmation via WhatsApp
        await send_booking_confirmation(user_phone, order_details, qr_image)

    return {"status": "ok"}
```

---

## Deployment Options

| Platform | Cost | Best For |
|----------|------|----------|
| **Railway.app** | $5/mo | Quick deploy, auto HTTPS |
| **Render.com** | Free tier | Hobby projects |
| **AWS Lambda** | Pay per use | Serverless, scalable |
| **DigitalOcean** | $5/mo | Full control VPS |
| **Self-hosted** | Free | n8n + Python on your machine |

---

## Summary: Fastest Path to Working

1. **Quick Demo (1 hour):** Use Option 3 — just call `saveusercartitemsfromapp` and send the `checkout_url` via WhatsApp. User completes payment on tickets99.com.

2. **Full Bot (1-2 weeks):** Use Option 1 — Python + FastAPI + Twilio WhatsApp + Razorpay Payment Links + Claude AI for natural language.

3. **Low-Code (3-5 days):** Use Option 2 — n8n workflows with HTTP nodes for API calls + WhatsApp Business API node.
