# WhatsApp End-to-End Ticket Booking — Complete Process Guide

Full documentation for building a complete ticket booking experience on WhatsApp using the Tickets99 API ecosystem.

---

## Table of Contents

1. [How It Works — The Big Picture](#how-it-works--the-big-picture)
2. [Complete Booking Flow (Step by Step)](#complete-booking-flow-step-by-step)
3. [All APIs Used](#all-apis-used)
4. [Conversation Example](#conversation-example)
5. [Architecture & File Structure](#architecture--file-structure)
6. [OTP Verification — How It Works](#otp-verification--how-it-works)
7. [Payment — How It Works](#payment--how-it-works)
8. [Recurring Events — How They Work](#recurring-events--how-they-work)
9. [WhatsApp Message Types Used](#whatsapp-message-types-used)
10. [Environment Variables Needed](#environment-variables-needed)
11. [Prerequisites & Setup Checklist](#prerequisites--setup-checklist)
12. [Implementation Phases](#implementation-phases)
13. [Edge Cases & Error Handling](#edge-cases--error-handling)
14. [Limitations & Challenges](#limitations--challenges)

---

## How It Works — The Big Picture

```
┌─────────────┐     ┌──────────────┐     ┌────────────────────┐     ┌─────────────────┐
│   User on   │────▶│  Meta Cloud   │────▶│   Our FastAPI      │────▶│  Tickets99 APIs  │
│  WhatsApp   │◀────│  API (webhook)│◀────│   Server           │◀────│  (tsecure/secure)│
└─────────────┘     └──────────────┘     │                    │     └─────────────────┘
                                          │  booking state     │
                                          │  machine handles   │     ┌─────────────────┐
                                          │  the conversation  │────▶│  Razorpay API    │
                                          │                    │◀────│  (payment link)  │
                                          └────────────────────┘     └─────────────────┘
```

**In simple terms:**
1. User sends a WhatsApp message
2. Meta delivers it to our server via webhook
3. Our server processes it (booking state machine), calls Tickets99 APIs as needed
4. Our server sends a reply back to the user via Meta's WhatsApp API
5. For payment, we create a Razorpay payment link and send it to the user
6. After payment, Razorpay notifies our server, we confirm with Tickets99 and send the ticket/QR

**Two Tickets99 servers are involved:**
| Server | URL | Purpose |
|--------|-----|---------|
| API Server | `tsecure.tickets99.com` | Events, tickets, auth, cart |
| Checkout Server | `secure.tickets99.com` | Payment, orders, confirmation |

---

## Complete Booking Flow (Step by Step)

The booking is a **10-step conversational flow**. Each step calls specific APIs and asks the user for input.

### Step 1: Browse Events

**What happens:** User says "book tickets". We fetch the event list and show it as a WhatsApp interactive list.

**API called:**
```
POST https://tsecure.tickets99.com/api/event/getalleventlistforweb?lang=en
```

**What user sees:** An interactive list with event names, dates, and prices. User taps to select.

---

### Step 2: Select Event

**What happens:** User taps an event from the list. We save their selection and fetch the full event details.

**API called:**
```
GET https://tsecure.tickets99.com/api/event/geteventoverviewbyeventid?encrypteventid={EncryptEventId}&lang=en
```

**Key data we get:** `IsRecurringEvent` flag — tells us if we need to show date/time selection.

---

### Step 3: Date Selection (Recurring Events Only)

**What happens:** If the event is recurring (multiple dates/times), we show available dates.

**API called:**
```
POST https://tsecure.tickets99.com/api/event/getreccuringeventdates
Body: EventId={EncryptEventId}&lang=en
```

**Response gives us:** List of dates, each with timeslots. Each timeslot has an `EncryptedSubEventId`.

**What user sees:** WhatsApp buttons with available dates (e.g., "Mar 22, Sat", "Mar 23, Sun").

---

### Step 4: Timeslot Selection (Recurring Events Only)

**What happens:** After choosing a date, user picks a time slot.

**What we save:** The `EncryptedSubEventId` for the chosen date+time. This ID is needed for fetching tickets.

---

### Step 5: Ticket Selection

**What happens:** We fetch available ticket types for the event (and specific date/slot if recurring).

**API called:**
```
POST https://tsecure.tickets99.com/api/master/Getticketdetailsbyeventid
Body: eventid={EncryptEventId}&encrypteventid={EncryptEventId}&SubEventId={EncryptedSubEventId}
```

**Response gives us:** Ticket types with names, prices, availability, tax info. For example:
- Student Pass — Rs 199 (45 available)
- General Pass — Rs 399 (20 available)
- VIP Pass — Rs 999 (5 available)

**What user sees:** Numbered list of ticket types. User replies with number + quantity.

---

### Step 6: Collect Attendee Details

**What happens:** Based on the event's `OptionViewType` (regular/student/corporate), we ask for different fields.

| Event Type | Fields Asked |
|------------|-------------|
| **Regular** | Name, Email, Phone |
| **Student** | Name, Email, Phone, College, Year, Student ID |
| **Corporate** | Name, Email, Phone, Company, Designation |

**Note:** Phone number is already known from WhatsApp (extracted from webhook). We still confirm it.

---

### Step 7: OTP Verification

**What happens:** We verify the user's identity using Tickets99's OTP system. This is important because:
1. It authenticates the user with Tickets99
2. It gives us a **bearer token** needed for cart/payment APIs

**Two API calls:**

**Send OTP:**
```
POST https://tsecure.tickets99.com/api/account/companyregistration
Body: FirstName=&CountryCode=91&MobileNumber=9876543210&TermsConditions=True
```
- No authentication needed
- Tickets99 sends an OTP via SMS to the user's phone

**Verify OTP (after user replies with the code):**
```
POST https://tsecure.tickets99.com/api/account/verifycompanyverificationcode
Body: MobileNumber=9876543210&VerificationCode=482910&CountryCode=91&DeviceType=web
```
- No authentication needed
- Returns: `LoginKey` (this IS the bearer token), `LoginId`, `CompanyId`

**After verification:** We have a bearer token that authorizes all subsequent API calls on behalf of this user.

---

### Step 8: Create Cart

**What happens:** We submit the user's selections (event, date/slot, tickets, attendee details) to create a cart.

**API called:**
```
POST https://tsecure.tickets99.com/api/marketplace/saveusercartitemsfromapp
Authorization: bearer {LoginKey from OTP verification}
Body: JSON payload with event + ticket + attendee data
```

**Response gives us:** `session_id` — a unique cart session used for all payment APIs. Also returns `checkout_url`.

**Important:** Cart session expires in ~20 minutes. User must complete payment within this window.

---

### Step 9: Payment

**This is the most complex step. Here's what happens in order:**

#### 9a. Get Payment Summary
```
POST https://secure.tickets99.com/v1/purchase/getpaymentsummarybysession
Body: session_id={session_id}&payment_method=razorpay
```
Returns: Subtotal, platform fee, tax, total amount.

#### 9b. Create Order
```
POST https://secure.tickets99.com/v1/purchase/savecheckoutdata
Body: Attendee details + session_id + payment info
```
Returns: `razorpay_orderid`, `razorpaykey`, `amount` (in paise)

#### 9c. Create Razorpay Payment Link
```
POST https://api.razorpay.com/v1/payment_links
Auth: Basic {RAZORPAY_KEY_ID}:{RAZORPAY_KEY_SECRET}
Body: {
    "amount": 41209,              (in paise = Rs 412.09)
    "currency": "INR",
    "description": "College Fest — 2x Student Pass",
    "customer": { "name": "Vishnu", "email": "...", "contact": "..." },
    "notify": { "sms": true, "email": true },
    "callback_url": "https://our-server.com/api/razorpay/callback",
    "callback_method": "get"
}
```
Returns: `short_url` like `https://rzp.io/i/abc123` — this is what we send to the user.

#### 9d. User Pays
User taps the Razorpay link on WhatsApp → opens in browser → pays via UPI / Card / Net Banking.

#### 9e. Razorpay Webhook
After payment, Razorpay sends a webhook to our server:
```
POST https://our-server.com/api/razorpay/webhook
Body: { "event": "payment.captured", "payload": { "payment": { "entity": { "id": "pay_xxx", "order_id": "order_xxx" } } } }
```

---

### Step 10: Confirmation

**What happens after payment webhook:**

#### 10a. Confirm with Tickets99
```
POST https://secure.tickets99.com/v1/purchase/updateorderstatusbypayment
Body: razorpay_orderid={order_id}&TransactionId={payment_id}&razorpay_signature={signature}
```
Returns: Order confirmation with check-in data.

#### 10b. Send Confirmation on WhatsApp
We send the user:
1. A text message: "Payment successful! Your tickets are confirmed. Reference: TKT-XXXX"
2. An image message: QR code for venue check-in (generated from the confirmation data)
3. Booking details: Event name, date, time, number of tickets

---

## All APIs Used

### Tickets99 API Server (`tsecure.tickets99.com`)

| # | Endpoint | Method | Auth | Purpose |
|---|----------|--------|------|---------|
| 1 | `/api/event/getalleventlistforweb?lang=en` | POST | Bearer token | List all events |
| 2 | `/api/event/geteventoverviewbyeventid?encrypteventid={id}&lang=en` | GET | Bearer + headers | Full event details |
| 3 | `/api/event/getreccuringeventdates` | POST | Bearer + headers | Dates/timeslots for recurring events |
| 4 | `/api/master/Getticketdetailsbyeventid` | POST | Bearer + headers | Ticket types, prices, availability |
| 5 | `/api/master/getdonationdetailsbyeventid` | POST | Bearer + headers | Donation options (optional) |
| 6 | `/api/marketplace/getproductsbyeventid` | POST | Bearer + headers | Marketplace products (optional) |
| 7 | `/api/marketplace/saveusercartitemsfromapp` | POST | Bearer | Create cart, get session_id |
| 8 | `/api/account/companyregistration` | POST | **None** | Send OTP to phone |
| 9 | `/api/account/verifycompanyverificationcode` | POST | **None** | Verify OTP, get bearer token |

### Tickets99 Checkout Server (`secure.tickets99.com`)

| # | Endpoint | Method | Auth | Purpose |
|---|----------|--------|------|---------|
| 10 | `/v1/purchase/getcartitemsbysession` | POST | None | Get cart details (20-min expiry) |
| 11 | `/v1/purchase/getpaymentsummarybysession` | POST | None | Calculate fees per payment method |
| 12 | `/v1/purchase/savecheckoutdata` | POST | None | Create order, get Razorpay order ID |
| 13 | `/v1/purchase/updateorderstatusbypayment` | POST | None | Confirm payment, finalize order |

### Razorpay API (`api.razorpay.com`)

| # | Endpoint | Method | Auth | Purpose |
|---|----------|--------|------|---------|
| 14 | `/v1/payment_links` | POST | Basic Auth | Create payment link for WhatsApp |

### Meta WhatsApp API (`graph.facebook.com`)

| # | Endpoint | Method | Auth | Purpose |
|---|----------|--------|------|---------|
| 15 | `/{version}/{phone_number_id}/messages` | POST | Bearer | Send messages to user |

---

## Conversation Example

```
User: Hi!

Bot:  Hey! I'm the Tickets99 assistant.
      I can help you find and book event tickets right here on WhatsApp!
      Say "book tickets" to get started, or ask me anything about events.

User: I want to book tickets

Bot:  [INTERACTIVE LIST - "View Events" button]
      Here are some upcoming events:

      1. College Fest 2026
         Mar 22 | Hyderabad | Rs 199+

      2. Tech Summit India
         Mar 15 | Bangalore | Rs 499

      3. Music Night Live
         Apr 5 | Mumbai | Free

      4. BIRDS OF PARADISE
         Jun 22 | Bangalore | Rs 250

      5. Startup Meetup
         Apr 12 | Delhi | Rs 149

User: (taps "College Fest 2026")

Bot:  College Fest 2026

      A multi-day college festival with workshops,
      competitions, and performances.

      This event has multiple dates available.
      Which date works for you?

      [Mar 22, Sat]  [Mar 23, Sun]  [Mar 29, Sat]

User: (taps "Mar 22, Sat")

Bot:  Available time slots for March 22:

      [9:00 AM - 12:00 PM]  [2:00 PM - 5:00 PM]

User: (taps "9:00 AM - 12:00 PM")

Bot:  Here are the ticket options for College Fest 2026
      (Mar 22, 9:00 AM - 12:00 PM):

      1. Student Pass — Rs 199
         Entry + lunch included
         45 tickets left

      2. General Pass — Rs 399
         Entry + lunch + event kit
         20 tickets left

      Reply with the ticket number (e.g., "1")

User: 1

Bot:  Student Pass — Rs 199 each.
      How many tickets do you need? (1-10)

User: 2

Bot:  To proceed with your booking, I need to verify your phone number.
      I'll send an OTP to +91 98765 43210.

      [Send OTP]  [Cancel Booking]

User: (taps "Send OTP")

Bot:  OTP sent to +91 98765 43210.
      Please enter the 6-digit code you received via SMS.

User: 482910

Bot:  Verified!

      Since this is a Student event, I need a few details.
      What's your full name?

User: Vishnu Kumar

Bot:  Your email address?

User: vishnu@gmail.com

Bot:  Which college/university?

User: JNTU Hyderabad

Bot:  Which year are you in?

User: 3rd year

Bot:  Your student ID/roll number?

User: 21A51A0512

Bot:  *Booking Summary*
      ─────────────────────────────
      Event:    College Fest 2026
      Date:     Mar 22, 2026 | 9:00 AM
      Ticket:   Student Pass x 2
      ─────────────────────────────
      Subtotal:      Rs 398.00
      Platform Fee:  Rs  11.94
      GST (18%):     Rs   2.15
      *Total:        Rs 412.09*
      ─────────────────────────────
      Name:     Vishnu Kumar
      Email:    vishnu@gmail.com
      College:  JNTU Hyderabad
      Year:     3rd year
      ID:       21A51A0512
      ─────────────────────────────

      [Pay Rs 412.09]  [Cancel]

User: (taps "Pay Rs 412.09")

Bot:  Here's your payment link:
      https://rzp.io/i/abc123xyz

      Tap to pay via UPI, Card, or Net Banking.
      Link expires in 15 minutes.

      (User taps link → pays in browser)

Bot:  Payment successful!

      Your tickets are confirmed!
      Booking Ref: TKT-4821

      Confirmation sent to vishnu@gmail.com.

      [QR CODE IMAGE]
      Show this QR code at the venue entrance.

      Enjoy College Fest! Have a great time!
```

---

## Architecture & File Structure

### New Files to Create

```
backend/
├── tickets99_api.py        # Centralized client for ALL Tickets99 API calls
├── razorpay_handler.py     # Razorpay payment link creation + webhook handler
└── whatsapp_handler.py     # REWRITE — full WhatsApp booking state machine
```

### Files to Modify

```
backend/
├── config.py               # Add WhatsApp, Razorpay, API settings
├── main.py                 # Add Razorpay webhook endpoint
├── booking_handler.py      # Refactor to use shared tickets99_api.py
└── .env                    # Add all new credentials
```

### `tickets99_api.py` — Centralized API Client

This file wraps ALL Tickets99 API calls. Both the web widget (`booking_handler.py`) and WhatsApp handler (`whatsapp_handler.py`) use it.

```
tickets99_api.py
├── fetch_events()              — List events
├── get_event_overview()        — Full event details
├── get_recurring_dates()       — Dates/timeslots for recurring events
├── get_ticket_details()        — Ticket types + prices
├── get_donation_details()      — Donation options (optional)
├── get_products()              — Marketplace products (optional)
├── send_otp()                  — Send OTP to phone
├── verify_otp()                — Verify OTP, return bearer token
├── save_cart()                 — Create cart, return session_id
├── get_cart_details()          — Get cart contents
├── get_payment_summary()       — Fee calculation
├── create_order()              — Create Razorpay order
└── confirm_payment()           — Confirm payment, finalize order
```

### `whatsapp_handler.py` — State Machine

The WhatsApp handler manages a multi-step booking conversation. State is stored per phone number.

```
State Machine Steps:
┌──────────────┐
│ browse_events │  ← User says "book tickets"
└──────┬───────┘
       ▼
┌──────────────┐
│ select_event  │  ← User taps event from list
└──────┬───────┘
       ▼
┌──────────────┐
│event_overview │  ← Fetch details, check if recurring
└──────┬───────┘
       │
       ├── (recurring) ──────────────────┐
       │                                  ▼
       │                          ┌──────────────┐
       │                          │ select_date   │
       │                          └──────┬───────┘
       │                                  ▼
       │                          ┌──────────────┐
       │                          │ select_slot   │
       │                          └──────┬───────┘
       │                                  │
       ◀──────── (not recurring) ─────────┘
       │
       ▼
┌──────────────┐
│select_tickets │  ← Show ticket types, user picks type + quantity
└──────┬───────┘
       ▼
┌──────────────────┐
│ collect_details   │  ← Name, email, college, etc. (dynamic per event type)
└──────┬───────────┘
       ▼
┌──────────────┐
│  send_otp     │  ← Send OTP to user's phone via Tickets99 API
└──────┬───────┘
       ▼
┌──────────────┐
│ verify_otp    │  ← User enters OTP code, we verify and get bearer token
└──────┬───────┘
       ▼
┌──────────────┐
│ create_cart   │  ← Submit all selections, get cart session_id
└──────┬───────┘
       ▼
┌──────────────┐
│ show_summary  │  ← Show price breakdown with fees
└──────┬───────┘
       ▼
┌──────────────┐
│   payment     │  ← Create Razorpay payment link, send to user
└──────┬───────┘
       ▼
┌──────────────┐
│  awaiting_pay │  ← Waiting for Razorpay webhook
└──────┬───────┘
       ▼
┌──────────────┐
│   confirm     │  ← Payment confirmed, send ticket + QR code
└──────────────┘
```

### `razorpay_handler.py` — Payment

Handles two things:
1. **Creating payment links** — using Razorpay Payment Links API
2. **Processing webhooks** — Razorpay notifies us when payment is done

```
razorpay_handler.py
├── create_payment_link()        — POST to Razorpay, get short URL
├── verify_webhook_signature()   — Validate Razorpay webhook is authentic
└── handle_payment_webhook()     — Process payment, confirm with Tickets99, notify user
```

---

## OTP Verification — How It Works

```
┌──────────┐                    ┌──────────────┐                 ┌──────────────┐
│   User   │                    │  Our Server   │                 │  Tickets99   │
│(WhatsApp)│                    │  (FastAPI)    │                 │  API Server  │
└────┬─────┘                    └──────┬───────┘                 └──────┬───────┘
     │                                 │                                │
     │  "Send OTP"                     │                                │
     │────────────────────────────────▶│                                │
     │                                 │  POST /companyregistration     │
     │                                 │  {phone: 9876543210}           │
     │                                 │───────────────────────────────▶│
     │                                 │                                │
     │                                 │  {Status: true, sent}          │
     │                                 │◀───────────────────────────────│
     │  "OTP sent! Enter the code"     │                                │
     │◀────────────────────────────────│                                │
     │                                 │                                │
     │                          ┌──────┴──────┐                        │
     │   (receives SMS: 482910) │  SMS from   │                        │
     │◀─────────────────────────│  Tickets99  │                        │
     │                          └─────────────┘                        │
     │                                 │                                │
     │  "482910"                       │                                │
     │────────────────────────────────▶│                                │
     │                                 │  POST /verifycompanyverify...  │
     │                                 │  {phone, otp: 482910}          │
     │                                 │───────────────────────────────▶│
     │                                 │                                │
     │                                 │  {LoginKey: "bearer_token",    │
     │                                 │   LoginId: "encrypted_id",     │
     │                                 │   CompanyId: "encrypted_id"}   │
     │                                 │◀───────────────────────────────│
     │                                 │                                │
     │  "Verified! Let's continue"     │  (saves token for cart/pay)   │
     │◀────────────────────────────────│                                │
```

**Key points:**
- OTP is sent by Tickets99 via SMS (not by us)
- Both OTP APIs need NO authentication — anyone can request/verify
- After verification, we get `LoginKey` which IS a bearer token
- This token is used for all subsequent API calls (cart, payment, etc.)
- The user's phone number is extracted from the WhatsApp webhook, so we already have it

---

## Payment — How It Works

### Why Razorpay Payment Links?

On a website, Razorpay uses a JavaScript SDK (popup checkout). This doesn't work on WhatsApp.

**Solution:** Razorpay's **Payment Links API** creates a URL that users can tap. It opens a payment page in their browser where they can pay via UPI, card, or net banking.

### Payment Flow Diagram

```
┌──────────┐          ┌──────────────┐          ┌────────────┐          ┌──────────┐
│   User   │          │  Our Server   │          │  Tickets99  │          │ Razorpay │
│(WhatsApp)│          │  (FastAPI)    │          │  Checkout   │          │   API    │
└────┬─────┘          └──────┬───────┘          └──────┬─────┘          └────┬─────┘
     │                       │                         │                      │
     │  (taps "Pay")         │                         │                      │
     │──────────────────────▶│                         │                      │
     │                       │                         │                      │
     │                       │  getpaymentsummarybysession                   │
     │                       │────────────────────────▶│                      │
     │                       │  {subtotal, fees, total}│                      │
     │                       │◀────────────────────────│                      │
     │                       │                         │                      │
     │                       │  savecheckoutdata        │                      │
     │                       │────────────────────────▶│                      │
     │                       │  {razorpay_orderid,     │                      │
     │                       │   razorpaykey, amount}  │                      │
     │                       │◀────────────────────────│                      │
     │                       │                         │                      │
     │                       │  POST /v1/payment_links                       │
     │                       │───────────────────────────────────────────────▶│
     │                       │  {short_url: "rzp.io/i/abc"}                  │
     │                       │◀──────────────────────────────────────────────│
     │                       │                         │                      │
     │  "Pay here: rzp.io/i/abc"                       │                      │
     │◀──────────────────────│                         │                      │
     │                       │                         │                      │
     │  (taps link → pays in browser via UPI/card)                           │
     │──────────────────────────────────────────────────────────────────────▶│
     │                       │                         │                      │
     │                       │  WEBHOOK: payment.captured                    │
     │                       │◀──────────────────────────────────────────────│
     │                       │                         │                      │
     │                       │  updateorderstatusbypayment                   │
     │                       │────────────────────────▶│                      │
     │                       │  {order confirmed, QR}  │                      │
     │                       │◀────────────────────────│                      │
     │                       │                         │                      │
     │  "Payment confirmed!  │                         │                      │
     │   Here's your QR code"│                         │                      │
     │◀──────────────────────│                         │                      │
```

### Razorpay Payment Links API

```
POST https://api.razorpay.com/v1/payment_links
Authorization: Basic base64({key_id}:{key_secret})
Content-Type: application/json

{
    "amount": 41209,
    "currency": "INR",
    "accept_partial": false,
    "description": "College Fest 2026 — 2x Student Pass",
    "customer": {
        "name": "Vishnu Kumar",
        "email": "vishnu@gmail.com",
        "contact": "+919876543210"
    },
    "notify": {
        "sms": false,
        "email": false
    },
    "reminder_enable": false,
    "notes": {
        "t99_order_id": "razorpay_orderid_from_tickets99",
        "session_id": "cart_session_id",
        "wa_phone": "919876543210"
    },
    "callback_url": "https://our-server.com/api/razorpay/callback",
    "callback_method": "get",
    "expire_by": 1740000000
}
```

**Response:**
```json
{
    "id": "plink_abc123",
    "short_url": "https://rzp.io/i/abc123xyz",
    "status": "created"
}
```

We send `short_url` to the user on WhatsApp.

### Alternative: Use Tickets99 Checkout URL

If Razorpay API credentials are not available, there's a simpler fallback:

The `saveusercartitemsfromapp` API returns a `checkout_url`. We can send this URL directly to the user. They'll complete payment on the Tickets99 website. This works but the experience is less seamless (user leaves WhatsApp → goes to a full web page).

---

## Recurring Events — How They Work

Some events happen on multiple dates with multiple time slots. The API handles this with a two-level hierarchy.

### How to Detect

In the event overview response:
```json
{
    "IsRecurringEvent": true
}
```

### How to Get Dates & Slots

```
POST https://tsecure.tickets99.com/api/event/getreccuringeventdates
Body: EventId={EncryptEventId}&lang=en

Response:
{
    "RecurringEventList": [
        {
            "EventDate": "Mar 22, 2026",
            "SubEvents": [
                {
                    "SubEventName": "Morning Session",
                    "StartTime": "9:00 AM",
                    "EndTime": "12:00 PM",
                    "EncryptedSubEventId": "abc123encrypted==",
                    "AvailableTickets": 50
                },
                {
                    "SubEventName": "Afternoon Session",
                    "StartTime": "2:00 PM",
                    "EndTime": "5:00 PM",
                    "EncryptedSubEventId": "def456encrypted==",
                    "AvailableTickets": 30
                }
            ]
        },
        {
            "EventDate": "Mar 23, 2026",
            "SubEvents": [...]
        }
    ]
}
```

### Usage in Ticket Details

When fetching tickets for a recurring event, include the `SubEventId`:
```
POST /api/master/Getticketdetailsbyeventid
Body: eventid={EncryptEventId}&encrypteventid={EncryptEventId}&SubEventId={EncryptedSubEventId}
```

For non-recurring events, `SubEventId` is empty/omitted.

---

## WhatsApp Message Types Used

| Step | Message Type | Why |
|------|-------------|-----|
| Event browsing | **Interactive List** | Shows up to 10 events with details, user taps to select |
| Date selection | **Reply Buttons** (max 3) | Quick tap for dates, no typing needed |
| Timeslot selection | **Reply Buttons** (max 3) | Quick tap for time slots |
| Ticket selection | **Text message** | More than 3 options possible, user types number |
| Detail collection | **Text message** | User types name, email, etc. |
| OTP prompt | **Reply Buttons** | "Send OTP" / "Cancel" |
| Booking summary | **Reply Buttons** | "Pay Rs XXX" / "Cancel" |
| Payment link | **Text message** | Contains the Razorpay URL |
| Confirmation | **Text + Image** | Confirmation text + QR code image |

### Interactive List Message (for events)
```json
{
    "messaging_product": "whatsapp",
    "to": "919876543210",
    "type": "interactive",
    "interactive": {
        "type": "list",
        "body": { "text": "Here are some upcoming events:" },
        "action": {
            "button": "View Events",
            "sections": [{
                "title": "Available Events",
                "rows": [
                    { "id": "evt_1", "title": "College Fest 2026", "description": "Mar 22 | Hyderabad | Rs 199+" },
                    { "id": "evt_2", "title": "Tech Summit", "description": "Mar 15 | Bangalore | Rs 499" }
                ]
            }]
        }
    }
}
```

### Reply Button Message (for confirmations)
```json
{
    "messaging_product": "whatsapp",
    "to": "919876543210",
    "type": "interactive",
    "interactive": {
        "type": "button",
        "body": { "text": "Your total is Rs 412.09. Proceed with payment?" },
        "action": {
            "buttons": [
                { "type": "reply", "reply": { "id": "pay_yes", "title": "Pay Rs 412.09" } },
                { "type": "reply", "reply": { "id": "pay_no", "title": "Cancel" } }
            ]
        }
    }
}
```

---

## Environment Variables Needed

Add these to `backend/.env`:

```env
# ─── Existing ───
EVENTS_API_TOKEN=<bearer token for event listing>
EVENTS_API_USER_ID=/QJ9j35jT1FYjhNPvP/n5w==

# ─── WhatsApp Business API ───
WHATSAPP_ACCESS_TOKEN=<permanent token from Meta System User>
WHATSAPP_PHONE_NUMBER_ID=<from Meta App Dashboard>
WHATSAPP_VERIFY_TOKEN=tickets99_whatsapp_verify

# ─── Tickets99 API Servers ───
TICKETS99_API_BASE=https://tsecure.tickets99.com
TICKETS99_CHECKOUT_BASE=https://secure.tickets99.com

# ─── Razorpay ───
RAZORPAY_KEY_ID=<from Razorpay Dashboard>
RAZORPAY_KEY_SECRET=<from Razorpay Dashboard>
RAZORPAY_WEBHOOK_SECRET=<from Razorpay Dashboard → Webhooks>

# ─── Server ───
PUBLIC_BASE_URL=<your ngrok or production URL, e.g., https://abc123.ngrok-free.app>
```

---

## Prerequisites & Setup Checklist

### Before any coding:

- [ ] **Meta Business Account** — create at business.facebook.com
- [ ] **Meta App with WhatsApp** — create app at developers.facebook.com, add WhatsApp product
- [ ] **WhatsApp phone number** — use Meta's test number for dev, or register a real number
- [ ] **Permanent access token** — create System User, generate token with `whatsapp_business_messaging` permission
- [ ] **Razorpay account** — sign up at razorpay.com (you may already have one)
- [ ] **Razorpay API keys** — Dashboard → Settings → API Keys → generate key_id + key_secret
- [ ] **Razorpay webhook** — Dashboard → Settings → Webhooks → add `https://your-url/api/razorpay/webhook`
- [ ] **ngrok** — install for local testing: `ngrok http 8000`
- [ ] **Webhook URL in Meta** — set `https://your-ngrok-url/api/whatsapp/webhook` in WhatsApp > Configuration

### After setup:

- [ ] Webhook verification works (Meta sends GET, server responds with challenge)
- [ ] Test message sends correctly (POST to graph.facebook.com returns 200)
- [ ] Tickets99 OTP APIs work (companyregistration + verifycompanyverificationcode)
- [ ] Razorpay payment link creation works (POST to api.razorpay.com returns short_url)

---

## Implementation Phases

### Phase 1: Foundation (tickets99_api.py + config)
- Create centralized API client wrapping all Tickets99 endpoints
- Add all new settings to config.py
- Set up .env with credentials
- Refactor existing booking_handler.py to use shared API client

### Phase 2: WhatsApp Handler (whatsapp_handler.py)
- Replace placeholder with full state machine
- Implement all booking steps: browse → select → dates → tickets → details
- Add OTP send/verify steps
- Add WhatsApp message sending (text, list, buttons, image)

### Phase 3: Payment (razorpay_handler.py)
- Implement cart creation + payment summary
- Implement Razorpay payment link creation
- Add Razorpay webhook handler
- Add payment confirmation → Tickets99 order update

### Phase 4: Testing & Polish
- Test full flow with ngrok + Meta test number
- Handle edge cases (expired OTP, failed payment, timeout)
- Add proper error messages for every failure point
- Test with recurring vs non-recurring events

---

## Edge Cases & Error Handling

| Scenario | How to Handle |
|----------|--------------|
| API token expired | Detect 401 response, prompt user to contact support |
| OTP expired | Tell user "OTP expired. Shall I send a new one?" with button |
| Wrong OTP (3 attempts) | Cancel booking, suggest trying again later |
| Cart session expired (>20 min) | Tell user "Session expired. Let me restart your booking." |
| Payment failed | Send "Payment failed. Try again?" with button, recreate payment link |
| Payment timeout (15 min) | Send "Payment link expired. Want a new one?" |
| User sends random text mid-flow | Re-prompt with expected input (e.g., "Please enter a number 1-10") |
| User says "cancel" | Abort flow, clear state, return to general chat |
| No events available | "No events found right now. Check back later!" |
| Razorpay webhook not received | Poll Razorpay API after 5 minutes as fallback |
| WhatsApp API rate limit (429) | Queue messages, retry with exponential backoff |
| Recurring event with no available slots | Skip to next date or show "sold out" |

---

## Limitations & Challenges

### 1. WhatsApp Interactive Message Limits
- **List messages**: Max 10 items per section, 1 section recommended
- **Reply buttons**: Max 3 buttons
- **Button title**: Max 20 characters
- If there are more than 3 dates or 3 timeslots, we need to paginate or use text input

### 2. Cart Session Expiry (~20 minutes)
- Between creating the cart and completing payment, there's a ~20 minute window
- If the user takes too long, the cart expires and we need to recreate it
- Mitigation: Create cart only after collecting all details, just before payment

### 3. Bearer Token Expiry
- The system bearer token (EVENTS_API_TOKEN) for event listing may expire
- The user's OTP-based token has its own expiry
- Need to detect 401 errors and handle re-authentication

### 4. Razorpay Payment Links vs Direct Integration
- Payment Links require Razorpay API credentials (key_id + key_secret)
- These may be the same as Tickets99's Razorpay credentials, or separate
- Need to confirm with Tickets99 team which approach to use

### 5. QR Code Delivery
- After payment confirmation, Tickets99 API may return check-in data
- We need to generate a QR code image from this data
- Then send it as a WhatsApp image message
- Alternative: Send the tickets99.com booking confirmation URL

### 6. Multiple Attendees
- For >1 ticket, we may need details for each attendee
- Current flow collects one set of details
- Enhancement: Loop through attendee collection for each ticket

### 7. WhatsApp 24-Hour Window
- If we don't reply within 24 hours of the user's message, we can't send messages
- Exception: Template messages (pre-approved by Meta) can be sent anytime
- For payment confirmation (which may come hours later), we may need a template message
