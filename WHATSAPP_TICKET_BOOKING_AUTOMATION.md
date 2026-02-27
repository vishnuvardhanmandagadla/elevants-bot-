# WhatsApp Ticket Booking Automation - Complete API Flow & Implementation Guide

---

## 🛠 Session Updates — Feb 27, 2026 (Part 3)

### Topic: Recurring Event Fix — Date/Slot Separation, Grouped Dates, Numeric SubEventId

---

### What Changed

#### 1. Recurring Dates: Flat Array → Grouped by Day
- **Before:** API returns flat array of 222 entries (every date × time slot combo). Code showed ALL 222 as "dates".
- **Now:** `_group_dates_by_day()` groups by `EventDate` → ~13 unique dates, each with 17 slots.
- User sees: "27 Feb 2026 (17 time slots)" instead of 222 separate rows.

#### 2. Separate Date → Time Slot Steps
- **Step 1:** Pick a date (paginated, 10 per page, unique dates only)
- **Step 2:** Pick a time slot for that date (paginated, 10 per page since 17 slots > 10 max)
- **Step 3:** Ticket selection (same as before)
- If a date has only 1 slot, slot selection is skipped automatically.

#### 3. SubEventId: Encrypted → Numeric
- **Before:** `_extract_sub_event_id()` returned `EncryptedSubEventId` (e.g. `sBjIwFSyVQa1Nn-U0FaYxA==`). API rejected it: `"Input string was not in a correct format."`
- **Now:** Returns numeric `SubEventId` (e.g. `82809`). API accepts it.
- Documented in `RECURRING_EVENT_WHATSAPP_BOT.md` Step 5: _"SubEventId here is the **numeric** SubEventId, NOT the encrypted one."_

#### 4. Slot Pagination + Back Navigation
- `_build_slot_selection()` now supports pagination (10 per page + "More Slots" / "Back to Dates")
- Back from tickets → slot selection (if multiple slots) or date selection (if single slot)
- Back from slots → date selection

---

## 🛠 Session Updates — Feb 27, 2026 (Part 2)

### Topic: Interactive Tickets, Stock Validation, Booking Timeout, Token Auto-Refresh, Back Navigation, CTA URL Payments, Paginated Date Lists

---

### 📊 Current WhatsApp Booking Flow (Complete)

```
┌─────────────────────────────────────────────────────────────────┐
│                    USER SENDS MESSAGE                           │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                    ┌──────▼──────┐
                    │ First msg?  │──Yes──► _lookup_user_by_phone()
                    │ (per session)│        ├─ MongoDB lookup
                    └──────┬──────┘        ├─ skip_registration API
                           │               └─ Greeting: "Hi {name}!"
                           │                  [BUTTONS: Book Tickets | Events List]
                           │
                    ┌──────▼──────────┐
                    │ wa_booking      │──Yes──┐
                    │  active?        │       │
                    └──────┬──────────┘       │
                           │            ┌─────▼──────────┐
                           │            │ TTL expired?   │──Yes──► "Session expired"
                           │            │ (>15 min)      │         (auto-clear state)
                           │            └─────┬──────────┘
                           │                  │ No
                           │            ┌─────▼──────────┐
                           │            │ Cancel word    │──Yes──► "Booking cancelled"
                           │            │ or btn_cancel? │
                           │            └─────┬──────────┘
                           │                  │ No
                           │            ┌─────▼──────────┐
                           │            │ _handle_       │
                           │            │ booking_step() │
                           │            └────────────────┘
                           │ No
                    ┌──────▼──────┐
                    │  Intent =   │──Yes──► _start_booking()
                    │  "booking"? │        (fetch events, show list)
                    └──────┬──────┘
                           │ No
                    ┌──────▼──────┐
                    │ Event       │──Yes──► get_cached_events()
                    │ inquiry?    │        format_events_for_llm()
                    └──────┬──────┘        inject into LLM context
                           │
                    ┌──────▼──────┐
                    │  RAG Pipeline│
                    │  (Ollama LLM)│
                    └──────┬──────┘
                           │
                    ┌──────▼──────┐
                    │ Send reply  │
                    └─────────────┘
```

---

### 📊 Booking State Machine (Complete Flow with Back Navigation)

```
_start_booking()
       │
       ▼
┌──────────────┐     ┌──────────────┐
│ select_event │────►│ Event Overview│ (API: geteventoverviewbyeventid)
│  [LIST msg]  │     │ isRecurring? │
│  + [BUTTONS  │     └──────┬───────┘
│   More/Cancel│            │
│   if >10]    │            │
└──────────────┘   ┌────────┼─────────────┐
                   │ Yes                   │ No
                   ▼                       ▼
          ┌────────────────┐     ┌─────────────────┐
          │  select_date   │     │  select_tickets  │◄── "back"
          │ [LIST msg]     │     │ [BUTTONS ≤3]     │    from qty
          │ UNIQUE DATES   │     │ [LIST 4+]        │
   ┌──────│ (grouped by    │     │ Sold-out filtered│
   │      │  EventDate)    │     └────────┬─────────┘
   │      │ 10/page +      │              │
   │      │ "More Dates"   │              │
   │      └───────┬────────┘              │
   │              │                       │
   │  "back" ◄────┤                       │
   │  to events   │                       │
   │      ┌───────▼────────┐              │
   │      │ Multiple slots?│              │
   │      │  for this date?│              │
   │      └───┬────────┬───┘              │
   │      Yes │        │ No (1 slot)      │
   │          ▼        │                  │
   │   ┌─────────────┐ │                  │
   │   │ select_slot │ │                  │
   │   │ [LIST msg]  │ │ (skip slot step) │
   │   │ 10/page +   │ │                  │
   │   │ "More Slots"│ │                  │
   │   │ "back" →    │ │                  │
   │   │  dates      │ │                  │
   │   └──────┬──────┘ │                  │
   │          │        │                  │
   │          ▼        ▼                  │
   │   ┌──────────────────┐               │
   │   │  select_tickets  │◄──────────────┘
   │   │ [BUTTONS/LIST]   │  "back" → slots (if >1) or dates
   │   │ Sold-out filtered│
   │   └────────┬─────────┘
   │            │
   │     ┌──────▼──────┐
   │     │ ask_quantity │◄── "back" from details/confirm
   │     │ [BUTTONS 1-3]│
   │     │ [TEXT 4+]    │
   │     └──────┬──────┘
   │            │
   │  "back" ◄──┤ (re-shows tickets)
   │  to tickets│
   │            │
   │     ┌──────▼──────────┐     ┌──────────────────┐
   │     │ Returning user? │─Yes─► confirm_details   │
   │     │ (skip_reg API)  │     │ [BUTTONS msg]     │
   │     └──────┬──────────┘     │ "Use saved info?" │
   │            │ No             └────────┬──────────┘
   │            │                         │
   │     ┌──────▼──────┐                  │
   │     │ collect_    │◄─────────────────┘ (if "Edit" or new user)
   │     │ details     │
   │     │ [TEXT msgs] │  name → email → phone → [company → designation]
   │     │ "back" goes │  ("back" = previous field, or back to qty)
   │     └──────┬──────┘
   │            │
   │     ┌──────▼──────┐
   │     │  send_otp   │  (API: companyregistration)
   │     │ [BUTTONS]   │  [Send OTP | Cancel]
   │     └──────┬──────┘
   │            │
   │     ┌──────▼──────┐
   │     │ verify_otp  │  (API: verifycompanyverificationcode)
   │     │ [TEXT msg]   │  → get_auth_token → bearer token
   │     └──────┬──────┘  (3 attempts max → fallback to CTA URL)
   │            │
   │     ┌──────▼──────┐
   │     │ create_cart │  (API: saveusercartitemsfromapp)
   │     │ [auto]      │  → session_id + checkout_url
   │     └──────┬──────┘
   │            │
   │     ┌──────▼──────────┐
   │     │    confirm       │
   │     │ [BUTTONS msg]    │  [Pay ₹X | Cancel]
   │     │ "back" → qty    │
   │     └──────┬───────────┘
   │            │ Yes
   │     ┌──────▼──────────────────────────────────────────┐
   │     │ _step_create_order                               │
   │     │  1. getcartitemsbysession (verify cart)           │
   │     │  2. getpaymentsummarybysession (fee breakdown)   │
   │     │  3. savecheckoutdata (create order)               │
   │     └──────┬──────────────────────────────────────┬────┘
   │            │                                      │
   │     ┌──────▼──────┐                        ┌──────▼──────────┐
   │     │ FREE ticket │                        │ PAID ticket     │
   │     │ Order done! │                        │ [CTA URL msg]   │
   │     │ [TEXT msg]  │                        │ "Pay Now" button │
   │     │ [LOCATION]  │                        │ [LOCATION]       │
   │     └─────────────┘                        └─────────────────┘
   │
   │  At any step: "cancel"/"stop"/"exit"/"btn_cancel" → Booking cancelled
   │  At any step: "back"/"go back"/"previous"/"btn_back" → Previous step
   └──────────────────────────────────────────────────────────────────────
```

---

### 📱 WhatsApp Message Types Used

| Step | Message Type | Description | Max Items | User Input |
|------|-------------|-------------|-----------|------------|
| Event list | **Interactive List** | Tappable dropdown rows | 10 per list + **"More Events" button** | Tap row or `evt_N` |
| Date selection | **Interactive List** | Unique dates (grouped by day), 10/page + **"More Dates"** btn | 10 per list | Tap row or `date_N` |
| Slot selection | **Buttons** (1-3) or **List** (4+) | Time slots for selected date, 10/page + **"More Slots"** btn | 3 / 10 | Tap or `slot_N` |
| Ticket selection | **Buttons** (1-3) or **List** (4+) | Sold-out tickets auto-filtered | 3 / 10 | Tap or `tkt_N` |
| Quantity | **Buttons** (max 1-3) or **Text** (4+) | Quick-tap for small ranges | 3 | Tap `qty_N` or type number |
| Confirm details | **Buttons** | "Yes, continue" / "Edit details" | 2 | Tap button |
| Collect details | **Text** | Sequential field prompts ("back" = prev field) | -- | Type value |
| OTP prompt | **Buttons** | "Send OTP" / "Cancel" | 2 | Tap button |
| OTP verify | **Text** | Enter code, or [Resend / Cancel] buttons on fail | -- | Type code |
| Booking summary | **Buttons** | "Pay ₹X" or "Confirm" / "Cancel" | 2 | Tap button |
| Free ticket done | **Text** + **Location** | Confirmation + tappable map pin | -- | Read-only |
| Paid ticket | **CTA URL** + **Location** | "Pay Now" tappable button opens checkout URL + map | -- | Tap button |
| Pagination (events) | **Buttons** | Separate "More Events" / "Cancel" message | 2 | Tap button |
| Fallback | **CTA URL** | "Book Now" button opens event page | -- | Tap button |

---

### 🔧 Changes Made (Part 2)

#### 1. Ticket Selection → Interactive Messages
- **Before:** Plain text "Reply with the ticket number (e.g. 1)"
- **Now:** **Buttons** (1-3 tickets) or **Interactive List** (4+ tickets) with price + availability
- Sold-out tickets (`AvailableQuantity == 0`) are **automatically filtered out**
- If ALL tickets sold out, user sees "All tickets are sold out" message

#### 2. Quantity Selection → Buttons for Small Ranges
- **Before:** Always plain text "How many tickets? (1-N)"
- **Now:** **Buttons** for 1-3 max (quick tap) / Text for 4+ max
- Validates against `AvailableQuantity` — "Sorry, only *3* tickets left"

#### 3. Booking Flow Timeout (15-minute TTL)
- `started_at` timestamp stored when booking begins
- Auto-expires stale sessions: "Your previous booking session expired"
- `_fallback_checkout_url` now sets `active = False` (was leaving `step = "done"` which caused errors)

#### 4. API Token Auto-Refresh (`tickets99_api.py`)
- New token manager: `get_server_token()` / `get_server_login_id()`
- Bootstraps from `.env` token on startup
- Auto-refreshes every 50 minutes using POS credentials
- **401 retry**: If API returns 401, refreshes token and retries once
- All `settings.events_api_token` usages replaced with token manager

#### 5. "Go Back" Navigation at Every Step
- `BACK_WORDS`: "back", "go back", "previous", "prev", `btn_back`
- **Ticket selection** → back to event list (or date list if recurring)
- **Quantity** → back to ticket selection (re-fetches tickets)
- **Collect details** → back to previous field, or back to quantity if on first field
- **Confirm** → back to quantity selection

#### 6. CTA URL Payment Button
- **Before:** Payment link as plain text URL in message body
- **Now:** **Interactive CTA URL button** ("Pay Now") — tappable, opens checkout in browser
- Applied to: paid ticket confirmation, order-failed fallback, OTP-failed fallback

#### 7. Recurring Dates: Grouped + Paginated + Separate Slot Step
- API returns flat array (e.g. 222 entries = 13 days × 17 slots). Now **grouped by EventDate** via `_group_dates_by_day()`
- Shows **unique dates** with slot count: "27 Feb 2026 (17 time slots)"
- 10 dates per page, **"More Dates" / "Back to Events"** buttons
- After date selection → **time slot list** (paginated, 10/page + "More Slots" / "Back to Dates")
- If date has only 1 slot → slot step skipped automatically
- `_extract_sub_event_id()` now returns **numeric** `SubEventId` (not encrypted) — fixes API 400 error
- WhatsApp API limits lists to **10 total rows**, so pagination is required

#### 8. Separate Pagination Buttons (Events)
- **Before:** "More events" was a row inside the list (wasting a slot)
- **Now:** Separate **buttons message** after the list: "More Events" / "Cancel"
- Full 10 event rows in the list, no slot wasted

---

### 🆕 New Feature: Live Event Data Cache (`event_cache.py`)

When users ask "what events are happening?" the bot now responds with **real event data** instead of "visit our website."

**How it works:**
```
User: "what events are happening?"
  │
  ├─ is_event_inquiry(text) → True  (regex: 50+ patterns)
  │
  ├─ get_cached_events()
  │   ├─ Cache hit (< 10 min old) → return cached
  │   └─ Cache miss → tickets99_api.fetch_events() → cache → return
  │
  ├─ format_events_for_llm(events, max=15)
  │   → "1. Concert X — Mar 5, 7PM — Hyderabad — ₹500"
  │   → "2. Workshop Y — Mar 8, 10AM — Mumbai — Free"
  │   → ...
  │
  └─ generate_response(..., event_context="...")
      → LLM sees real data → responds with actual events
      → Hallucination check SKIPPED (real data provided)
```

**Inquiry detection covers:**
- English: "what events", "any shows", "concerts near me", "what's happening", "I'm bored", "things to do"
- Hindi/Hinglish: "kya events hai", "events dikhao", "koi show hai", "kuch ho raha hai"
- Telugu: "events enti", "events cheppandi"
- Typos: "evnts", "evets", "evenst"
- Casual: "entertain me", "surprise me", "weekend plans", "where should I go"

**Cache:**
- TTL: 10 minutes
- On API failure: keeps stale data (never wipes cache)
- Logs: `[EVENT-CACHE] Serving from cache (29 events, age 342s)`

---

### 🔧 Changes Made

#### 1. `backend/event_cache.py` (NEW)
- `get_cached_events()` — 10-min TTL cache around `tickets99_api.fetch_events()`
- `is_event_inquiry(text)` — 50+ regex patterns (English, Hindi, Telugu, typos)
- `format_events_for_llm(events, max=15)` — Numbered list with name, date, venue, price

#### 2. `backend/rag_chain.py` — Event context injection
- `generate_response()` accepts `event_context` parameter
- `_build_prompt()` injects `--- Live Event Data ---` block into system prompt
- `_clean_response()` skips hallucination check when real event data is present
- `_clean_response()` strips unsolicited booking summaries from LLM responses (gratitude/farewell intents)

#### 3. `backend/whatsapp_handler.py` — Interactive lists + confirmation redesign

**Date selection (recurring events):**
- Was: Plain text list with "Reply with the number" (not tappable)
- Now: **Interactive List** — flat API data grouped by day, unique dates only
- Paginated: 10 dates per page + "More Dates" / "Back to Events" buttons
- Separate time slot step after date selection

**Slot selection:**
- Was: Plain text list
- Now: **Interactive List** (4+ slots) or **Buttons** (1-3 slots), paginated if >10

**`send_location()` restored:**
- Sends interactive map pin via WhatsApp API
- Reply dispatch loop handles `type: "location"` messages

**Booking confirmation (FREE ticket) redesigned:**
```
🎉 *Booking Confirmed — You're All Set!*

*Vishnu*, your spot is secured! Here are your booking details:

🎪 *BELIEVE THIS IS IT CONVENTION 2025*
🎟 Testing1 × 2
🆔 Order ID: 20260227103535805387
👤 Vishnu Mandagadla
📅 2025 December 31 6:00 PM - 2026 June 30 11:00 PM IST
📍 Gorakhpur chidiyaghar, Gorakhpur

✉️ Confirmation & e-ticket sent to *vishnuvardhanmandagadla@gmail.com*

✨ _We can't wait to see you there — it's going to be an amazing experience!_

📍 [Interactive Map Pin — tappable, opens navigation]
```

**Booking confirmation (PAID ticket) redesigned:**
```
🎫 *Almost There — Complete Your Payment!*

*Vishnu*, your tickets are reserved and waiting for you:

🎪 *BELIEVE THIS IS IT CONVENTION 2025*
🎟 VIP Pass × 1
🆔 Order ID: 20260227104012345678
💰 Amount: *₹5,000*
📅 2025 December 31 6:00 PM IST
📍 Gorakhpur chidiyaghar, Gorakhpur

👉 *Pay now to confirm your spot:*
https://www.tickets99.com/buy/believeit-event/ticket?session=...

⏱ _This link expires in 10 minutes — don't miss out!_

✉️ Once paid, your e-ticket will be sent to *vishnu@email.com*

📍 [Interactive Map Pin]
```

**Event data in confirmation:**
- Date, location, venue from `event_overview` API (`eventstartdate`, `eventlocation`, `city`)
- Location pin from `latitude` + `longitude` fields
- Renders as tappable map in WhatsApp (opens Google Maps / Apple Maps)

#### 4. `backend/main.py` — Event cache for web widget
- Same event inquiry detection + cache injection for web chat endpoint

#### 5. `backend/prompts/ticket99_system.txt` + `eventitans_system.txt`
- "If live event data is provided, use ONLY that data" (replaces "never invent events")
- "NEVER volunteer booking summaries unprompted"
- "When user says thanks after booking, respond briefly — don't repeat details"

---

### 📋 Files Modified

| File | Action | Changes |
|------|--------|---------|
| `backend/event_cache.py` | **NEW** | TTL cache + inquiry detection + LLM formatter |
| `backend/rag_chain.py` | Modified | `event_context` param, anti-hallucination skip, booking summary stripping |
| `backend/whatsapp_handler.py` | Modified | Interactive lists for dates/slots, `send_location()`, confirmation redesign |
| `backend/main.py` | Modified | Event cache injection for web widget |
| `backend/prompts/ticket99_system.txt` | Modified | Live data rule, no unsolicited summaries |
| `backend/prompts/eventitans_system.txt` | Modified | Same prompt updates |

---

### 🧪 Test Results (17/17 Passed)

| # | Test | Input | Expected | Result |
|---|------|-------|----------|--------|
| 1 | Ticket selection as buttons | Select event | Buttons with ticket names + prices | ✅ PASS |
| 2 | Sold-out tickets filtered | 3 tickets (1 sold out) | Only 2 shown | ✅ PASS |
| 3 | Quantity prompt | Select VIP (max 5) | Text "1-5" range | ✅ PASS |
| 4 | Back from quantity | "back" | Returns to ticket buttons | ✅ PASS |
| 5 | Back from tickets | "back" | Returns to event list | ✅ PASS |
| 6 | More Events button | `btn_more_events` | Page 2 (11-15) shown | ✅ PASS |
| 7 | Cancel via button | `btn_cancel` | "Booking cancelled" | ✅ PASS |
| 8 | Booking timeout | Expire + send msg | "Session expired" | ✅ PASS |
| 9 | Recurring date list | Select recurring event | Paginated list + slot hint | ✅ PASS |
| 10 | More Dates button | `btn_more_dates` | Page 2 dates shown | ✅ PASS |
| 11 | Quantity > max | Type "6" (max 5) | "between 1 and 5" | ✅ PASS |
| 12 | Back from details | "back" at first field | Returns to quantity | ✅ PASS |
| 13 | Fallback active=False | Trigger fallback | active=False, CTA URL | ✅ PASS |
| 14 | Paginated dates | 35 dates | Page 1 (10), "More Dates" btn | ✅ PASS |
| 15 | Slot hint | Recurring with slots | "You'll pick a time slot next" | ✅ PASS |
| 16 | Date-only labels | Date list | No time in labels | ✅ PASS |
| 17 | Slot selection | Pick date with 2 slots | Buttons: "10:00 AM - 12:00 PM" etc. | ✅ PASS |

---

### 🚀 Outcome

| Feature | Before | After |
|---------|--------|-------|
| "What events are happening?" | "Visit our website" (LLM has no data) | Lists 15 real events with names, dates, prices |
| Event cache | No cache | 10-min TTL, `[EVENT-CACHE]` logs |
| Ticket selection | Plain text "Reply with number" | **Buttons** (1-3) or **Interactive List** (4+) with prices |
| Sold-out tickets | Shown in list, fails at cart | **Filtered out** automatically |
| Quantity validation | Only checks max per order | Also checks `AvailableQuantity` — "only *3* left" |
| Quantity input | Always plain text | **Buttons** for 1-3 max, text for 4+ |
| Date selection (recurring) | 222 flat slots shown as "dates" | **Grouped by day** → ~13 unique dates + "More Dates" / "Back" buttons |
| Date vs time slot | Date + time mixed, no separation | Date only → slot selection → tickets (3 clear steps) |
| Slot selection | Plain text | **Paginated list** (10/page) + "More Slots" / "Back to Dates" buttons |
| SubEventId format | Encrypted string → API 400 error | **Numeric** SubEventId → API accepts correctly |
| Back navigation | Cancel-only (restart entire flow) | **"back"** at every step returns to previous |
| Payment link | Plain text URL in message | **CTA URL button** — "Pay Now" tappable button |
| Event pagination | "More" row wasting a list slot | **Separate buttons message** after list |
| Booking timeout | Stale state lives forever | **15-min TTL** auto-expires with message |
| API token | Static from `.env`, breaks when expired | **Auto-refresh** every 50 min + 401 retry |
| Fallback URL | Sets step="done" → error on next msg | Sets `active=False` → clean exit |
| Booking confirmation (free) | "Congratulgreetingations" (typo) | Clean confirmation with event details + map pin |
| Booking confirmation (paid) | Plain text with URL | **CTA URL** "Pay Now" button + event details + map |
| LLM post-booking | Unsolicited "Booking Summary" | Stripped by `_clean_response` + prompt rules |
| Location pin | Removed | **Restored** — tappable map after confirmation |

---

## 🛠 Session Updates — Feb 26, 2026

### Topic: MongoDB Integration, LLM Personalization, Smart Booking Detection, UX Cleanup

---

### 🔧 Changes Made

#### 1. MongoDB User Persistence (`database.py` + `user_store.py`)
- **Already written** in previous session, now **wired into the app**
- `main.py` calls `init_db()` / `close_db()` in FastAPI lifespan
- Graceful degradation: if MongoDB is down, server starts with a warning and all features work in degraded mode

#### 2. User Profile Injection into LLM (`rag_chain.py`)
- `generate_response()` now accepts `user_context` parameter
- `_build_prompt()` injects a `--- User Profile ---` block into the system prompt (name, email, company, past bookings)
- LLM greets returning users by name, can reference past bookings when asked
- Backward-compatible: `user_context=""` default means existing web widget callers unchanged

#### 3. WhatsApp Handler → user_store Integration (`whatsapp_handler.py`)
- `_lookup_user_by_phone()` rewired: checks MongoDB first → calls skip_registration API only if not cached → stores result
- `_process_message()` builds `user_context` from MongoDB and passes to `generate_response()`
- `_save_booking()` is now `async` — writes to MongoDB (primary) + JSON file (backup)
- `_step_confirm_details()` is now `async` — persists confirmed details to MongoDB
- Event selection upserts recognized user data to MongoDB via `user_store.upsert_from_api()`

#### 4. 3-Layer Booking Intent Detection
- **Layer 1 — Keywords** (instant): expanded from 16 → ~45 phrases including Hindi ("book karo", "ticket chahiye"), registration phrasing, purchase variants, polite forms
- **Layer 2 — Attendee intent** (instant): `attendee` intent (find event, show me events, want to attend) now also triggers booking state machine, not just LLM
- **Layer 3 — LLM detection** (smart): system prompt instructs LLM to append `[START_BOOKING]` tag when it detects indirect booking intent (e.g. "any concerts this weekend?"). Handler strips the tag and starts booking flow. Works on both WhatsApp and web widget.

#### 5. Webhook Fixes
- **Status updates** (delivered/read receipts) now filtered out — were triggering message processing
- **Unsupported message types** (images, stickers, reactions) now silently ignored — were sending "Sorry, I can only handle text" replies unprompted

#### 6. Confirmation Message Cleanup
- Removed: Google Maps URL (location pin already sent separately), long HTML description dump, Google Calendar link
- All 3 templates (free ticket, payment link, checkout URL) redesigned with clean formatting
- Quantity step simplified: removed button options, just asks user to type a number

#### 7. Config Changes (`config.py`)
- Added `mongodb_uri` and `mongodb_db_name` settings
- Expanded booking intent keywords (~30 new phrases)

#### 8. System Prompt Updates (both brands)
- Added user profile instruction: "Greet returning users by first name, reference past bookings when asked"
- Added `[START_BOOKING]` detection instruction with examples of indirect booking intent

---

### 📋 Files Modified

| File | Changes |
|------|---------|
| `backend/config.py` | MongoDB settings + expanded booking keywords |
| `backend/main.py` | MongoDB lifecycle + `[START_BOOKING]` handling + attendee intent trigger |
| `backend/rag_chain.py` | `user_context` parameter in `generate_response()` + `_build_prompt()` |
| `backend/whatsapp_handler.py` | user_store wiring, async _save_booking, webhook fixes, message templates, quantity simplification |
| `backend/prompts/ticket99_system.txt` | User profile + `[START_BOOKING]` instructions |
| `backend/prompts/eventitans_system.txt` | Same prompt additions |

### Files NOT Modified (already complete)
| File | Status |
|------|--------|
| `backend/database.py` | Already written, just imported |
| `backend/user_store.py` | Already written, just imported |
| `backend/tickets99_api.py` | No changes needed |
| `backend/booking_handler.py` | Web widget handler, untouched |

---

### 🚀 Outcome

| Feature | Before | After |
|---------|--------|-------|
| User recognition | API call every message | MongoDB cache, API only on first contact |
| LLM knows user | No context | Name, email, company, past bookings in prompt |
| "any concerts?" | Goes to LLM chat (dead end) | LLM detects intent → starts booking flow |
| "find events" | LLM chat (dead end) | Triggers booking flow immediately |
| Booking saved to | JSON file only | MongoDB (primary) + JSON (backup) |
| WhatsApp status updates | Processed as messages | Filtered out silently |
| Sticker/image received | "Sorry, I can only handle text" reply | Silently ignored |
| Confirmation message | Long, messy (calendar URL, maps link, description) | Clean, minimal (date + location only) |
| Quantity selection | Buttons (1, 2, Other) | Simple "type a number" prompt |

---

## 🛠 Session Updates — Feb 25, 2026

### Topic: Returning User Recognition via `skipregistrationwithbizcard`

---

### 🔍 What Was Investigated

The API endpoint:
```
POST https://tsecure.tickets99.com/api/account/skipregistrationwithbizcard?lang=en
```

was analysed by comparing the **live Android app logs** against our bot implementation to understand why returning users were not being greeted by name on their first WhatsApp message.

**Android log captured:**
```
Phonenumber=6303449205 & EventUniqueCode=kikk
→ Response: Name='Shankar', Email='shankar@eventtitans.com', StatusId=2, IsNewUser=false
```

---

### ❌ Problem 1 — Empty `EventUniqueCode` returns no profile data

Initial attempt was to call the API with only the phone number (`EventUniqueCode=""`), similar to how `EmailId`, `IPAddress`, etc. are sent empty.

**Result:**
```
Phonenumber=6303522272 & EventUniqueCode=
→ IsNewUser=false, StatusId=2, LoginId=Umvx29cRjadUv5yt/YUkQw==
→ Name='', EmailId='', CompanyName=''   ← NO PROFILE DATA
```

The server acknowledges the user exists but **withholds all profile details** (Name, Email, Company) when no `EventUniqueCode` is provided.

---

### ❌ Problem 2 — Scanning random event codes is unreliable

Second attempt: fetch the first 5–10 events from the listing API and try each `UniqueCode` until one returns a Name.

**Problem:** The API only returns a Name when the `EventUniqueCode` belongs to an event **the user actually registered for**. Random event codes from the listing return empty Name even for existing users.

```
EventUniqueCode=birds-ofparadise-foundation  → Name=''  (user never registered)
EventUniqueCode=swarnagiri                   → Name='Siva Krishna'  ✅ (user registered here)
```

This approach was slow (multiple API calls) and unreliable (had to try many codes).

---

### ✅ Fix — Hardcode `EventUniqueCode = "believeit-event"`

After testing, **`believeit-event`** was found to be a platform-wide event that virtually all registered users are linked to. It consistently returns full profile data for any registered phone number.

**Test results:**

| Phone | Name | Email | Company |
|---|---|---|---|
| 6303522272 | Vamsi V | — | Ai |
| 9110360929 | Vishnu Mandagadla | vishnuvardhanmandagadla@gmail.com | T9 |
| 6303449205 | Shankar | shankar@eventtitans.com | COREVANCE SYSTEMS PRIVATE LIMITED EVENTTITANS |

**Change made in `backend/tickets99_api.py`:**

```python
# BEFORE
async def skip_registration(phone: str, event_unique_code: str = "", ...):

# AFTER
async def skip_registration(phone: str, event_unique_code: str = "believeit-event", ...):
```

One API call. No scanning. No cache. Full profile returned instantly.

---

### 📋 Changes Made This Session

#### 1. `backend/tickets99_api.py` — `skip_registration()`
- Changed `event_unique_code` default from `""` to `"believeit-event"`
- Added `EventUniqueCode` to the print log for easier debugging

#### 2. `backend/whatsapp_handler.py` — `_lookup_user_by_phone()`
- **Removed:** event scanning loop (tried 5–10 event codes)
- **Removed:** phone → event code cache system (`phone_event_cache.json`)
- **Simplified** to a single clean API call using the hardcoded default event code
- Function now: one call → instant result → full profile or None

```python
async def _lookup_user_by_phone(phone: str) -> dict | None:
    stripped = _strip_country_code(phone)
    reg = await tickets99_api.skip_registration(stripped)  # uses "believeit-event"
    # returns Name, Email, Company, LoginId, CompanyContactId
```

#### 3. `backend/whatsapp_handler.py` — First-message greeting
- Updated greeting for recognized returning users to include name + prompt next action:

```
Hi Vamsi! 👋 Welcome back to Tickets99.

What would you like to do today?
• Type book tickets to browse & book an event
• Or ask me anything about our events!
```

#### 4. `backend/whatsapp_handler.py` — `_step_select_event()`
- Fixed: passes `stripped_phone` (without country code) to `skip_registration` at event selection time — consistent with the lookup function

#### 5. `docs/ISSUES.md` *(new file)*
- Documents the root cause, the failed approaches, the fix, and where/when/why the hardcoded event code is used

---

### 🚀 Outcome

| Message | Before | After |
|---|---|---|
| User sends "Hi" | `Hello! How can I assist you today?` | `Hi Vamsi! 👋 Welcome back to Tickets99...` |
| User selects event | `Hey Vamsi! Good to see you again...` | Same ✅ (unchanged, was already working) |
| API calls on first message | 1–10 calls (scanning) | **1 call** (instant) |

---

### ⚠️ Maintenance Note

If `"believeit-event"` ever stops returning user profiles (event deleted or users unlinked), update the default in `backend/tickets99_api.py`:

```python
async def skip_registration(phone: str, event_unique_code: str = "NEW-EVENT-CODE", ...):
```

Pick any active platform-wide event and test with a few known phone numbers first.

---

## Overview

This document maps the **entire Tickets99 Android app ticket booking flow** into a format that can be replicated via a **WhatsApp AI chatbot** or **Python automation project**. The goal: a user chats with an AI on WhatsApp, selects an event, picks tickets, pays via a link/QR, and receives their booking confirmation + check-in QR code — all without opening the app or website.

---

## Architecture Diagram

```
USER (WhatsApp)
     |
     v
+------------------+
| WhatsApp Business|
| API / Twilio     |
+--------+---------+
         |
         v
+------------------+       +---------------------+
| AI Chatbot       |<----->| Tickets99 Backend   |
| (Python/n8n)     |       | APIs                |
+--------+---------+       +----------+----------+
         |                             |
         v                             v
+------------------+       +---------------------+
| Razorpay Payment |       | secure.tickets99.com|
| Link Generator   |       | tsecure.tickets99.com|
+--------+---------+       +---------------------+
         |
         v
+------------------+
| QR Code Generator|
| + WhatsApp Send  |
+------------------+
```

---

## Complete Flow (13 Steps)

```
[1] LOGIN/AUTH
     |
     v
[2] DISCOVER EVENTS ──> Browse by location, category, search, upcoming
     |    |── [2A] Get Locations (Countries → Cities → Categories)
     |    |── [2B] Get Event Types & Categories (for filters)
     |    |── [2C] Get Featured/Upcoming Events
     |    └── [2D] Search & Browse All Events (with filters)
     |
     v
[3] EVENT DETAILS ──> Full event info (organizer, speakers, sponsors, pricing)
     |    |── [3A] Event Overview (full details, description, availability)
     |    |── [3B] Featured Speakers
     |    └── [3C] Premium Sponsors
     |
     v
[4] DATE/TIMESLOT (if recurring) ──> User picks date + timeslot
     |
     v
[5] SELECT TICKETS ──> Show ticket types + prices
     |
     v
[6] SELECT DONATIONS (optional) ──> Show donation options
     |
     v
[7] SELECT PRODUCTS (optional) ──> Show merchandise
     |
     v
[8] SAVE CART ──> Create server-side cart session
     |
     v
[9] CREATE ORDER ──> Generate Razorpay order_id
     |
     v
[10] PAYMENT ──> Send Razorpay payment link via WhatsApp
     |
     v
[11] CONFIRM ──> Verify payment + Send QR code via WhatsApp
```

---

## API Reference - Step by Step

### Base URLs

| Name | URL | Used For |
|------|-----|----------|
| **Main API** | `https://tsecure.tickets99.com` | Login, Events, Tickets, Cart |
| **Checkout API** | `https://secure.tickets99.com` | Payment Summary, Order Creation, Payment Confirmation |
| **Web Checkout** | `https://{uniquecode}.tickets99.com` | Web-specific checkout APIs (JSON) |

### Authentication Headers (all authenticated calls)

```
Authorization: Bearer {access_token}
Content-Type: application/x-www-form-urlencoded
```

---

### STEP 1: LOGIN (Get Bearer Token)

**Endpoint:** `POST https://tsecure.tickets99.com/token`
**Content-Type:** `application/x-www-form-urlencoded`

```
Request:
  username=user@email.com
  password=userpassword
  grant_type=password
  usertype=applicationuser
  DeviceType=Android
  ProductId=3

Response:
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",   // USE THIS FOR ALL API CALLS
  "token_type": "Bearer",
  "expires_in": 86400,
  "FullName": "Shankar Guttula",
  "FirstName": "Shankar",
  "LastName": "Guttula",
  "CompanyId": "abc123==",
  "LoginId": "/QJ9j35jT1FYjhNPvP/n5w==",
  "EmailId": "events@eventtitans.com",
  "ContactNumber": "6303449205",
  "Currency": "INR",
  "CurrencyCode": "INR"
}
```

**For WhatsApp Bot:** Store `access_token`, `LoginId`, `CompanyId` in session. Token expires in `expires_in` seconds.

---

### STEP 2: DISCOVER & BROWSE EVENTS

This is the most important step for the WhatsApp bot — the user needs to find events. There are **5 APIs** that power event discovery:

---

#### STEP 2A: Get Location Hierarchy (Countries → Cities → Categories)

**Use this first** to let users filter by location. Returns a tree: Countries → Cities → Categories with event counts.

**Endpoint:** `POST https://tsecure.tickets99.com/v1/geteventdatabycountries`
**Content-Type:** `application/x-www-form-urlencoded`

```
Request:
  UserLoginId={LoginId}
  IsFromMobile=true

Response:
[
  {
    "country": "India",
    "events_count": 156,
    "cities": [
      {
        "city": "Hyderabad",
        "events_count": 42,
        "categories": [
          {
            "category": "Conference",
            "category_id": 5,
            "events_count": 12,
            "icon": "https://..."
          },
          {
            "category": "Music & Entertainment",
            "category_id": 8,
            "events_count": 18,
            "icon": "https://..."
          }
        ]
      },
      {
        "city": "Mumbai",
        "events_count": 67,
        "categories": [...]
      }
    ]
  },
  {
    "country": "United States",
    "events_count": 89,
    "cities": [...]
  }
]
```

**WhatsApp Bot Flow:**
```
Bot: Where are you looking for events?

1. India (156 events)
2. United States (89 events)
3. UAE (23 events)

User: 1

Bot: Which city in India?

1. Hyderabad (42 events)
2. Mumbai (67 events)
3. Gorakhpur (15 events)
4. All cities

User: 1

Bot: What type of event?

1. Conference (12 events)
2. Music & Entertainment (18 events)
3. All categories

User: 3
```

---

#### STEP 2B: Get Event Filter Categories & Types

**Endpoint 1:** `POST https://tsecure.tickets99.com/api/company/getcategoryandtypesforeventfilterapi`
**Content-Type:** `application/x-www-form-urlencoded`

```
Request:
  CompanyId={CompanyId}
  UserLoginId={LoginId}

Response:
{
  "Categories": [
    { "CategoryName": "Conference", "EventCategoryId": 5 },
    { "CategoryName": "Music & Entertainment", "EventCategoryId": 8 },
    { "CategoryName": "Trade Show", "EventCategoryId": 12 },
    { "CategoryName": "Religious", "EventCategoryId": 15 }
  ],
  "EventTypes": [
    { "EventTypeId": 1, "TypeName": "Online" },
    { "EventTypeId": 2, "TypeName": "Offline" },
    { "EventTypeId": 3, "TypeName": "Hybrid" }
  ]
}
```

**Endpoint 2:** `POST https://tsecure.tickets99.com/api/master/geteventtypesforwebsiteeventlistAPI`
**Content-Type:** `application/x-www-form-urlencoded`

```
Request:
  Currency=INR

Response:
[
  { "Id": 1, "Name": "Online", "IconImage": "https://..." },
  { "Id": 2, "Name": "Offline", "IconImage": "https://..." },
  { "Id": 3, "Name": "Hybrid", "IconImage": "https://..." }
]
```

---

#### STEP 2C: Get Featured/Upcoming Events

**Use this for the initial greeting** — show featured events without requiring any filters.

**Endpoint:** `GET https://tsecure.tickets99.com/api/event/getupcompingeventdetailsbyeventId`

```
Query Params:
  country=India           // optional filter
  city=Hyderabad          // optional filter
  category=               // optional filter

Response:
{
  "GetEventDetailsForUpcomingEvents": [
    {
      "EventName": "BELIEVE THIS IS IT CONVENTION 2025",
      "EventDescription": "The biggest convention...",
      "EventImagePath": "https://cdn.tickets99.com/events/believe-banner.jpg",
      "EventVenue": "Gorakhpur Convention Center",
      "EventLocation": "Gorakhpur, Uttar Pradesh",
      "EventStartDate": "Dec 31, 2025",
      "EventEndDate": "Jun 30, 2026",
      "StartTime": "9:00 AM",
      "EndTime": "6:00 PM",
      "City": "Gorakhpur",
      "Timezone": "IST",
      "UniqueCode": "believeit-event",
      "EventStatus": 1,
      "IsOneDayEvent": false,
      "WelcomeVideoURL": "https://...",
      "EventId": "2D33fnE8slPbHs-CF8ElSQ=="
    },
    ...
  ]
}
```

**WhatsApp Bot Greeting Message:**
```
Welcome to Tickets99! Here are featured events near you:

1. BELIEVE THIS IS IT CONVENTION 2025
   Gorakhpur Convention Center
   Dec 31, 2025 - Jun 30, 2026 | 9:00 AM - 6:00 PM

2. Tech Summit 2026
   HICC, Hyderabad
   Mar 15, 2026 | 10:00 AM - 5:00 PM

Reply with event number for details, or type "search <keyword>" to find events.
```

---

#### STEP 2D: Search & Browse All Events (Main Listing with Filters)

**This is the main event listing API** with full search, filtering, pagination, and sorting.

**Endpoint:** `POST https://tsecure.tickets99.com/api/event/getalleventlistforweb`
**Content-Type:** `application/x-www-form-urlencoded`

```
Request:
  Eventtype=upcoming           // "upcoming", "past", or event type ID
  SearchBox=concert            // user's search keyword (empty for all)
  location=Hyderabad           // city filter (from step 2A)
  Filtertype=                  // additional filter
  PageNumber=1                 // pagination (starts at 1)
  PageSize=15                  // results per page (default 15)
  SortBy=                      // sort criteria
  Currency=INR                 // user's currency
  Userloginid={LoginId}        // current user (for favorites)
  IsFromMobile=true
  Org_company_Id=              // optional: filter by organizer

Response: Array of events
[
  {
    "EventId": "2D33fnE8slPbHs-CF8ElSQ==",
    "EventName": "BELIEVE THIS IS IT CONVENTION 2025",
    "UniqueCode": "believeit-event",
    "EventLocation": "Gorakhpur, UP",
    "EventImagePath": "https://cdn.tickets99.com/events/believe.jpg",
    "FromDate": "Dec 31, 2025",
    "Todate": "Jun 30, 2026",
    "StartTime": "9:00 AM",
    "EndTime": "6:00 PM",
    "EventDescription": "The biggest convention...",
    "EventStatus": 1,
    "EventType": "Offline",
    "IsOnlineEvent": false,
    "IsOfflineEvent": true,
    "IsFavourite": false,
    "CompanyName": "EventTitans",
    "CompanyLogo": "https://...",
    "Price": "1.00",
    "MinAmount": 0.0,
    "MaxAmount": 60000.0,
    "CurrencySign": "₹",
    "OptionViewType": "default",
    "CNAMEURL": "https://believeit-event.tickets99.com",
    "IsPlatinumCustomer": false
  },
  ...
]
```

**Search Examples for WhatsApp Bot:**
```
User: "search music events in Mumbai"
→ SearchBox=music, location=Mumbai

User: "show me conferences"
→ Eventtype=Conference (or category filter)

User: "next page"
→ PageNumber=2

User: "show more events"
→ PageNumber++ (increment page)
```

**WhatsApp Bot Message:**
```
Found 42 events matching "music" in Hyderabad:

1. Sunburn Arena ft. DJ Snake
   HITEX, Hyderabad
   Mar 20, 2026 | 4:00 PM
   ₹1,500 - ₹15,000

2. Classical Music Night
   Ravindra Bharathi
   Mar 25, 2026 | 7:00 PM
   ₹500 - ₹2,000

3. Rock Festival 2026
   Gachibowli Stadium
   Apr 5, 2026 | 3:00 PM
   ₹2,000 - ₹8,000

Page 1 of 3 — Reply "next" for more, or event number for details.
```

---

#### STEP 2E: Get User's Registered Events (My Events)

**Use this when the user asks** "show my events" or "my bookings".

**Endpoint:** `POST https://tsecure.tickets99.com/api/company/geteventsofattendeefordashboard`
**Content-Type:** `application/x-www-form-urlencoded`

```
Request:
  CompanyId={CompanyId}
  UserLoginId={LoginId}
  Org_company_Id=

Response: Same format as event list (array of EventListBo)
```

**WhatsApp Bot Message:**
```
Your registered events:

1. BELIEVE THIS IS IT CONVENTION 2025
   Dec 31, 2025 - Jun 30, 2026

2. Tech Summit 2026
   Mar 15, 2026

Reply with event number to view your ticket/QR.
```

---

### STEP 3: EVENT DETAILS (Full Information)

When the user selects an event, call **3 APIs** to get complete details:

---

#### STEP 3A: Event Overview (Main Details)

**Endpoint:** `GET https://tsecure.tickets99.com/api/event/geteventoverviewbyeventid`

```
Query Params:
  eventid={EventId}           // encrypted event ID from listing
  userloginid={LoginId}

Response:
{
  // --- Core Event Info ---
  "eventname": "BELIEVE THIS IS IT CONVENTION 2025",
  "eventdescription": "<p>The biggest convention of the year...</p>",
  "eventstartdate": "Dec 31, 2025",
  "eventenddate": "Jun 30, 2026",
  "eventlocation": "Gorakhpur Convention Center, Gorakhpur, Uttar Pradesh",
  "street": "MG Road",
  "city": "Gorakhpur",
  "state": "Uttar Pradesh",
  "country": "India",
  "zipcode": "273001",
  "latitude": "26.7606",
  "longitude": "83.3732",
  "timezone": "IST",
  "timezonecode": "Asia/Kolkata",
  "eventimage": "https://cdn.tickets99.com/events/believe-banner.jpg",
  "eventlogopath": "https://cdn.tickets99.com/events/believe-logo.jpg",
  "eventuniquecode": "believeit-event",
  "eventtype": "Offline",
  "eventcategories": "Conference, Spiritual",

  // --- Availability Flags (IMPORTANT for bot flow) ---
  "isRecurringEvent": false,              // if true → go to Step 4
  "isticketpurchaseavailable": true,      // if true → show tickets
  "isdonationsavailable": true,           // if true → show donations
  "issponsorhipavailable": false,
  "isboothpurchaseavailable": false,
  "isvolunteersavailable": false,

  // --- Pricing ---
  "minprice": 0.0,
  "maxprice": 60000.0,
  "currencysign": "₹",
  "currencyid": 2,

  // --- Organizer Info ---
  "organizercompanyname": "EventTitans Pvt Ltd",
  "organizername": "Shankar Guttula",
  "organizerdescription": "Leading event management platform",
  "organizeremailid": "events@eventtitans.com",
  "organizercontactnumber": "+916303449205",
  "organizerwebsite": "https://eventtitans.com",
  "organizerloginid": "/QJ9j35jT1FYjhNPvP/n5w==",

  // --- Engagement & Ratings ---
  "isfavourite": false,
  "isfollowed": true,
  "followerscount": 2500,
  "averagerating": 4.5,
  "totalratingscount": 1684,
  "totalrecommend": 95,

  // --- Speakers, Artists, Sponsors (arrays) ---
  "EventArtists": [
    { "ArtistName": "DJ Snake", "ArtistImage": "https://..." }
  ],
  "eventspeakers": [
    { "SpeakerName": "John Doe", "SpeakerDesignation": "CEO, TechCorp", "SpeakerImage": "https://..." }
  ],
  "eventsponsors": [
    { "SponsorName": "MegaCorp", "SponsorLogo": "https://...", "SponsorLevel": "Platinum" }
  ],
  "eventoffers": [
    { "OfferTitle": "Early Bird 20% OFF", "CouponCode": "EARLY20" }
  ],

  // --- Social Links ---
  "facebookurl": "https://facebook.com/believeit",
  "twitterurl": "https://twitter.com/believeit",
  "linkedinurl": "",
  "instagramurl": "https://instagram.com/believeit",
  "youtubeurl": "",

  // --- Calendar & Registration ---
  "googlecalendarlink": "https://calendar.google.com/calendar/event?...",
  "registrationurl": "https://believeit-event.tickets99.com"
}
```

**Decision Points after Event Overview:**
- If `isRecurringEvent == true` → Go to Step 4 (Date/Time selection)
- If `isRecurringEvent == false` → Skip to Step 5 (Tickets)
- If `isticketpurchaseavailable == false` → Tell user "Tickets not available yet"
- If `isdonationsavailable == true` → Include donation option in Step 6

---

#### STEP 3B: Featured Speakers (Optional — for rich event info)

**Endpoint:** `GET https://tsecure.tickets99.com/api/event/geteventfeaturedspeakersforapi`

```
Query Params:
  EventId={EventId}

Response:
[
  {
    "SpeakerName": "John Doe",
    "SpeakerDesignation": "CEO, TechCorp",
    "SpeakerImage": "https://...",
    "SpeakerDescription": "20+ years in tech..."
  },
  ...
]
```

---

#### STEP 3C: Premium Sponsors (Optional — for rich event info)

**Endpoint:** `GET https://tsecure.tickets99.com/api/event/geteventpremiumsponsorsforwebsite`

```
Query Params:
  EventID={EventId}

Response:
[
  {
    "SponsorName": "MegaCorp Inc",
    "SponsorLogo": "https://...",
    "SponsorLevel": "Platinum",
    "SponsorWebsite": "https://megacorp.com"
  },
  ...
]
```

---

#### STEP 3D: Get Event Details by Unique Code (Alternative lookup)

Use this when you have the event's unique code (e.g., from a URL like `believeit-event.tickets99.com`).

**Endpoint:** `POST https://tsecure.tickets99.com/api/master/getexhibitordetailsbyeventcodeapi`
**Content-Type:** `application/x-www-form-urlencoded`

```
Request:
  EventUniqueCode=believeit-event
  UserLoginId={LoginId}
  CompanyId={CompanyId}

Response: Event details object (similar structure to overview)
```

**WhatsApp Bot Use Case:** User shares a link like `https://believeit-event.tickets99.com` → extract `believeit-event` → use this API to look up the event.

---

**WhatsApp Bot - Event Details Message:**
```
BELIEVE THIS IS IT CONVENTION 2025

Gorakhpur Convention Center
Gorakhpur, Uttar Pradesh, India
Dec 31, 2025 - Jun 30, 2026

The biggest convention of the year featuring...

Organized by: EventTitans Pvt Ltd
Rating: 4.5/5 (1684 ratings)
Followers: 2,500
Price Range: FREE - ₹60,000

Speakers: John Doe (CEO, TechCorp), Jane Smith (CTO, DataInc)
Sponsors: MegaCorp (Platinum), TechHub (Gold)

What would you like to do?
1. View & Buy Tickets
2. View Donation Options
3. Add to Calendar
4. Share Event
5. Contact Organizer
```

---

### STEP 4: DATE & TIMESLOT SELECTION (Recurring Events Only)

**Endpoint:** `POST https://tsecure.tickets99.com/api/event/getreccuringeventdates`
**Content-Type:** `application/x-www-form-urlencoded`

```
Request:
  eventid={EventId}

Response:
{
  "RecurrenceSchedules": [
    {
      "ScheduleId": 5001,
      "SubEventId": 5001,
      "EncryptedSubEventId": "xY7kPqR2sT==",    // USE THIS for ticket lookup
      "EventDate": "2026-02-25T00:00:00",
      "StartTime": "6:00 AM",
      "EndTime": "6:45 AM",
      "IsAvailable": true
    },
    ...
  ]
}
```

**WhatsApp Bot Message:**
```
Select a date:
1. Feb 25 (Tue)
2. Feb 26 (Wed)
3. Feb 27 (Thu)

Then select a timeslot:
A. 6:00 AM - 6:45 AM
B. 9:00 AM - 9:45 AM
C. 2:00 PM - 2:45 PM

Reply like: "1A" for Feb 25, 6:00 AM slot
```

**Important:** Save the `EncryptedSubEventId` — needed for ticket lookup and cart creation.

---

### STEP 5: GET TICKETS

**Endpoint:** `POST https://tsecure.tickets99.com/api/master/Getticketdetailsbyeventid`
**Content-Type:** `application/x-www-form-urlencoded`

```
Request:
  EventID={EventId}
  Currency=INR
  SubEventId={EncryptedSubEventId}    // "0" if not recurring
  LoginId={LoginId}

Response: Array of ticket categories
[
  {
    "TicketTypeName": "Conference",
    "Tickets": [
      {
        "TicketId": 73603,
        "TicketName": "Delegate Pass",
        "TicketPrice": 1.00,
        "AvailableQuantity": 6845,
        "MaximumTicketsPerOrder": 10,
        "TaxPercentage": 0,
        "Categoryname": "Conference"
      },
      {
        "TicketId": 74822,
        "TicketName": "VIP Delegate Group of 5",
        "TicketPrice": 1100.00,
        "AvailableQuantity": 403,
        "MaximumTicketsPerOrder": 5,
        "TotalGroupTickets": 5
      }
    ]
  }
]
```

**WhatsApp Bot Message:**
```
🎟 Available Tickets:

1. Delegate Pass - ₹1.00 (6845 available, max 10)
2. VIP Delegate Group of 5 - ₹1,100 (403 available, max 5)
3. DELEGATE REGISTRATION - ₹200 + 18% GST (1000 available)
4. Raffle Ticket - ₹2,000 (500 available)
5. DONOR TICKET - FREE (100 available)

Reply with: "1 x 2" for 2 Delegate Passes
Or: "1 x 2, 3 x 1" for multiple items
```

---

### STEP 6: GET DONATIONS (Optional)

**Endpoint:** `POST https://tsecure.tickets99.com/api/master/getdonationdetailsbyeventid`
**Content-Type:** `application/x-www-form-urlencoded`

```
Request:
  EventID={EventId}
  Currency=INR

Response:
[
  {
    "TicketId": 73864,
    "TicketName": "Donations",
    "DonationType": "Money",
    "TicketPrice": "100,200,5000,10000",    // preset amounts
    "TargetAmount": 500000,
    "TotalRaisedAmount": 107
  }
]
```

**WhatsApp Bot:** "Would you like to add a donation? Options: ₹100, ₹200, ₹5000, ₹10000, or custom amount."

---

### STEP 7: GET PRODUCTS (Optional)

**Endpoint:** `POST https://tsecure.tickets99.com/api/marketplace/getproductsbyeventid`
**Content-Type:** `application/x-www-form-urlencoded`

```
Request:
  EventId={EventId}
  Currency=INR
  LoginId={LoginId}

Response:
[
  {
    "SubscriptionId": 20995,
    "SubscriptionName": "iPhone 20 Pro",
    "Options": [
      {
        "Price": 2000,
        "PromotionalPrice": 1000,
        "AvailableQuantity": 6,
        "SubscriptionOptionId": 12345
      }
    ],
    "MaximumQuantity": 1
  }
]
```

---

### STEP 8: SAVE CART (Create Session)

**Endpoint:** `POST https://tsecure.tickets99.com/api/marketplace/saveusercartitemsfromapp`
**Content-Type:** `application/x-www-form-urlencoded`
**Headers:** `Authorization: Bearer {token}`, `userloginid: {LoginId}`, `companyid: {CompanyId}`

```
Request (form-urlencoded key-value pairs):
  event_id={EventId}
  sub_event_id={EncryptedSubEventId}      // "0" if not recurring
  session_id=0                             // "0" for new cart
  cart_items[0][item_id]=73603             // TicketId
  cart_items[0][item_type]=2               // 2=ticket, 1=product
  cart_items[0][quantity]=1
  cart_items[0][price]=1.0
  cart_items[0][total]=1.0
  cart_items[0][subscription_items]=       // empty for tickets

Response:
{
  "status_id": 1,                          // 1 = success
  "status_message": "Success",
  "session_id": "uzspvvnf-rCSjaBxxqbaoQ==",   // SAVE THIS - needed for all next steps
  "checkout_url": "https://www.tickets99.com/buy/believeit-event/ticket?session=uzspvvnf-rCSjaBxxqbaoQ==&app=fd3b&sei=0"
}
```

**IMPORTANT:** The `session_id` is the key that connects cart → payment → order. Save it!

**Note:** `checkout_url` can be sent directly to user as a web checkout link alternative.

---

### STEP 9: PAYMENT SUMMARY + CREATE ORDER

#### 9A: Get Payment Summary

**Endpoint:** `POST https://secure.tickets99.com/v1/purchase/getpaymentsummarybysession`
**Content-Type:** `application/x-www-form-urlencoded`

```
Request:
  sessionid={session_id}
  eventid={EventId}
  userloginid={LoginId}
  couponcode=
  isfromorgpflink=false
  subeventid=0
  action=
  emailid={user_email}
  isselectedccfee=true
  isselectedwallet=false
  isselectedpoints=false
  isselectedoffline=false
  isselectedupi=false
  isselectedrazorpay=true         // select payment method
  isselectedstripe=false

Response:
{
  "totalcartamount": "1.00",
  "totaltaxamount": 0.0,
  "totaltransactioncharges": 0.0,
  "razorpaypayamount": 1.00,          // amount for Razorpay
  "stripepayamount": 1.02,            // amount if Stripe selected
  "upipayamount": 1.00,               // amount if UPI selected
  "offlinepayamount": 1.00,
  "couponstatusid": 0,
  "currencycode": "INR"
}
```

#### 9B: Create Order (Save Checkout Data)

**Endpoint:** `POST https://secure.tickets99.com/v1/purchase/savecheckoutdata`
**Content-Type:** `application/x-www-form-urlencoded`

```
Request:
  sessionid={session_id}
  eventid={EventId}
  userloginid={LoginId}
  companyid={CompanyId}
  firstname=Shankar
  lastname=Guttula
  emailid=events@eventtitans.com
  phonenumber=6303449205
  phonecode=IN
  companyname=
  designation=
  paymentfrom=razorpay
  devicetype=WebBrowser
  deviceid=
  isfrommobile=false
  isupdatesviawhatsapp=false
  isforsomeone=false
  fields=[]
  subeventid={EncryptedSubEventId}
  isselectedrazorpay=true
  isselectedccfee=true
  couponcode=
  currencyid=2

Response (SaveAndCheckoutResponse):
{
  "statusid": 1,
  "statusmessage": "Order Generated Successfully",
  "isordergenerated": true,
  "orderid": "ORD-1234567890",
  "checkoutid": 880445,
  "encrycheckoutid": "abc123encrypted==",
  "checkoutattendeeid": "%20jheQIxUwvoqhCjc7e%20ttQ==",   // FOR QR CODE
  "totalamounttopay": 1.00,
  "currencycode": "INR",
  "eventname": "BELIEVE THIS IS IT CONVENTION 2025",
  "fullname": "Shankar Guttula",
  "emailid": "events@eventtitans.com",
  "phonenumber": "6303449205",

  // RAZORPAY PAYMENT FIELDS
  "razorpay_orderid": "order_SJwhuaUjUYe0JQ",    // USE FOR RAZORPAY
  "razorpaykey": "rzp_live_Rp7JvLLvgPWBDR",       // RAZORPAY PUBLIC KEY

  // STRIPE PAYMENT FIELDS (if stripe selected)
  "stripe_paymentintent_id": "pi_xxx",
  "stripe_paymentintent_clientsecret": "pi_xxx_secret_xxx",

  // QR CODE
  "qrcode": "base64_encoded_qr_image_or_url"
}
```

---

### STEP 10: PAYMENT PROCESSING

#### Option A: Razorpay Payment Link (Best for WhatsApp)

Use Razorpay Payment Links API to create a shareable payment link:

```python
import razorpay

client = razorpay.Client(auth=("rzp_live_Rp7JvLLvgPWBDR", "YOUR_SECRET"))

# Create payment link from the order
payment_link = client.payment_link.create({
    "amount": 100,                               # in paise (₹1.00 = 100 paise)
    "currency": "INR",
    "description": "Delegate Pass - BELIEVE IT Convention",
    "customer": {
        "name": "Shankar Guttula",
        "email": "events@eventtitans.com",
        "contact": "+916303449205"
    },
    "notify": {
        "sms": True,
        "email": True,
        "whatsapp": True                         # Razorpay can send via WhatsApp!
    },
    "callback_url": "https://your-webhook.com/payment-success",
    "callback_method": "get"
})

# payment_link["short_url"] = "https://rzp.io/i/abc123"
# Send this link via WhatsApp to the user
```

#### Option B: Razorpay Standard Checkout (Web Page)

Use the `checkout_url` from cart response directly:
```
https://www.tickets99.com/buy/believeit-event/ticket?session={session_id}&app=fd3b&sei=0
```

Send this URL via WhatsApp — user opens it in browser and completes payment on tickets99.com.

#### Option C: Razorpay Order-based Payment

Use `razorpay_orderid` from savecheckoutdata response:

```python
# After creating order via savecheckoutdata API
# Generate a hosted checkout page or payment link using the order_id

payment_link = client.payment_link.create({
    "amount": int(total_amount * 100),
    "currency": "INR",
    "description": f"Order #{order_id}",
    "order_id": razorpay_order_id,              # Links to existing order
    "customer": {
        "name": full_name,
        "email": email,
        "contact": f"+91{phone}"
    },
    "notify": { "whatsapp": True },
    "callback_url": "https://your-webhook.com/confirm"
})
```

---

### STEP 11: PAYMENT CONFIRMATION

**After payment is successful (webhook or callback):**

**Endpoint:** `POST https://secure.tickets99.com/v1/purchase/updateorderstatusbypayment`
**Content-Type:** `application/x-www-form-urlencoded`

```
Request:
  Amount=1.00
  IsTransferred=true
  OrderId={orderid}
  PaymentFrom=2                    // 2=Razorpay, 4=Stripe
  Status=success
  TransactionId={razorpay_payment_id}

Response:
{
  "StatusId": 1,
  "StatusMessage": "Payment confirmed"
}
```

---

### STEP 12: SEND QR CODE + CONFIRMATION

After payment confirmation, send the user:

1. **QR Code** containing `checkoutattendeeid` value
2. **Booking confirmation** with order details

```python
import qrcode
from io import BytesIO

# Generate QR code from checkoutattendeeid
qr_data = checkout_attendee_id   # e.g. "%20jheQIxUwvoqhCjc7e%20ttQ=="
qr = qrcode.make(qr_data)
buffer = BytesIO()
qr.save(buffer, format='PNG')

# Send via WhatsApp Business API
send_whatsapp_image(
    to=user_phone,
    image=buffer.getvalue(),
    caption=f"""
✅ Booking Confirmed!

🎫 Event: {event_name}
👤 Name: {full_name}
📧 Email: {email}
🎟 Ticket: {ticket_name} x {quantity}
💰 Total: ₹{total_amount}
🆔 Order: {order_id}
📱 Payment: {transaction_id}

Show this QR code at the venue for check-in.
"""
)
```

---

## Payment Methods Comparison

| Method | PaymentFrom Code | How It Works for WhatsApp |
|--------|-----------------|--------------------------|
| **Razorpay** | 2 | Create Payment Link → Send link via WhatsApp → User pays in browser → Webhook confirms |
| **Stripe** | 4 | Create Payment Intent → Generate Checkout Session URL → Send link → Webhook confirms |
| **UPI** | - | Generate UPI deep link (`upi://pay?pa=...`) → Send via WhatsApp → User opens in UPI app |
| **Offline** | - | Show bank details → User transfers → Manual confirmation |
| **Web Checkout** | - | Send `checkout_url` directly → User completes on tickets99.com website |

---

## Razorpay Keys Reference

| Key | Value | Usage |
|-----|-------|-------|
| **Live Key (Web)** | `rzp_live_Rp7JvLLvgPWBDR` | From API response per event organizer |
| **Live Key (App)** | `rzp_live_LWJipdohLzAJXF` | Android app (commented out) |
| **Test Key** | `rzp_test_O2wZsbLiDlQ3q2` | For testing |
| **Wallet Key** | `rzp_live_Z1sO2XXP8HR1wb` | Wallet funding only |

**Important:** The `razorpaykey` returned by `/v1/purchase/savecheckoutdata` is the **correct key for that specific event organizer**. Always use the key from the API response.

---

## Stripe Keys Reference

| Key | Value |
|-----|-------|
| **Live Publishable** | `pk_live_51NbLuDLuWCRVeqa0Kmhfdv761aYuqM497SrZJXKiddHe2tm4qRSeSnEP9GOrieiH1DaWpxCf2hMP7HYPl1BljHkd00SbBc0I6m` |
| **Test Publishable** | `pk_test_51NbLuDLuWCRVeqa0XWPvW8TsdsgDOMJdaUNBXRgsgQZHDjr3k1NBrqFZ4Udj2QxFtcudyrhizBuZQoYaDSn7S42K00YSu7xEwy` |
| **Client ID** | `ca_FPwMRUnBStIdtZWP5V0heJImRu0oOscd` |

---

## Session & Cart Expiry

- Cart session expires after **10 minutes** (600,000ms)
- Token expires based on `expires_in` from login response (typically 24 hours)
- Token has a 5-minute refresh buffer — refresh before it expires

---

## Error Handling

| Error | Cause | Action |
|-------|-------|--------|
| `status_id != 1` on cart save | Invalid items, sold out | Show error, ask user to re-select |
| `statusid != 1` on checkout | Session expired, invalid data | Re-create cart from step 8 |
| Razorpay payment failed | Card declined, timeout | Show retry option |
| Token expired | Session timeout | Re-login silently |
| CORS error (web only) | Browser blocking | Use server-side calls (Python) |

---

## Important Notes

1. **All EventId values are encrypted** — use them as-is from API responses
2. **SubEventId** is only needed for recurring events (use `EncryptedSubEventId`)
3. **Cart items use indexed array notation**: `cart_items[0][item_id]`, `cart_items[1][item_id]`, etc.
4. **Payment method selection** happens at Step 9 (payment summary) — set the `isselected*` flags
5. **QR code value** = `checkoutattendeeid` — this is what the scanner reads at the venue
6. **checkout_url** from Step 8 response is a **direct web checkout link** — simplest option for WhatsApp
