# WhatsApp Ticket Booking System

A **production-ready** end-to-end ticket booking system via WhatsApp, powered by RAG (Retrieval-Augmented Generation) AI. Users can browse events, pick dates/time slots, select tickets, and complete payments — all through WhatsApp interactive messages.

Built with **FastAPI**, **Ollama LLM**, **ChromaDB**, **MongoDB**, and **Meta WhatsApp Cloud API**, integrating with the **Tickets99** ticketing platform (14+ API endpoints).

---

## What It Does

```
User sends "book tickets" on WhatsApp
  → Bot shows event list (interactive list)
  → User taps event
  → Bot shows dates (grouped by day, paginated)
  → User taps date
  → Bot shows time slots (paginated)
  → User taps time slot
  → Bot shows available tickets with prices (sold-out filtered)
  → User taps ticket
  → Bot asks quantity (quick-tap buttons)
  → Returning user? Confirm prefilled details or edit
  → OTP verification
  → Cart created → Order placed
  → Free ticket? Instant confirmation + map pin
  → Paid ticket? "Pay Now" CTA button → checkout in browser
```

**Also supports:** Natural language chat (FAQ answers), event inquiries with live data, multi-language (English, Hindi, Telugu), and dual-brand web chat widgets.

---

## Features

| Feature | Description |
|---------|-------------|
| **Full WhatsApp Booking** | 10-step state machine: browse → select → date → slot → tickets → quantity → details → OTP → cart → payment |
| **Interactive Messages** | Buttons (≤3 items), Lists (4-10 items), CTA URL buttons, Location pins |
| **Smart User Recognition** | MongoDB-cached profiles, returning users greeted by name with prefilled details |
| **Recurring Events** | Dates grouped by day, time slot selection, paginated (10/page) |
| **Live Event Data** | 10-min cached event data injected into LLM — no more "visit our website" |
| **RAG AI Chat** | Semantic search over FAQ knowledge base + LLM generation |
| **3-Layer Booking Detection** | Keywords → Intent classifier → LLM `[START_BOOKING]` tag |
| **Token Auto-Refresh** | API token refreshes every 50 min with 401 retry |
| **Back Navigation** | "back" at every step returns to previous |
| **Booking Timeout** | 15-min TTL auto-expires stale sessions |
| **Sold-Out Filter** | Unavailable tickets hidden, stock validated on quantity |
| **Dual Web Widgets** | Embeddable chat widgets for Tickets99 + Eventitans brands |

---

## Architecture

```
┌──────────────┐     ┌──────────────────┐     ┌────────────────────┐
│   WhatsApp   │────►│  FastAPI Server   │────►│  Tickets99 APIs    │
│   User       │◄────│  (Python)         │◄────│  (14+ endpoints)   │
└──────────────┘     │                    │     └────────────────────┘
                     │  ┌──────────────┐  │     ┌────────────────────┐
┌──────────────┐     │  │ RAG Pipeline │  │────►│  Ollama LLM        │
│  Web Widget  │────►│  │ (rag_chain)  │  │◄────│  (qwen2.5:1.5b)   │
│  (Browser)   │◄────│  └──────────────┘  │     └────────────────────┘
└──────────────┘     │  ┌──────────────┐  │     ┌────────────────────┐
                     │  │ Vector Store │  │────►│  ChromaDB           │
                     │  │ (embeddings) │  │     │  (semantic search)  │
                     │  └──────────────┘  │     └────────────────────┘
                     │  ┌──────────────┐  │     ┌────────────────────┐
                     │  │ User Store   │  │────►│  MongoDB            │
                     │  │ (profiles)   │  │     │  (user persistence) │
                     │  └──────────────┘  │     └────────────────────┘
                     └──────────────────────┘
```

### Data Flow — WhatsApp Booking

```
User Message → Meta Cloud API → POST /api/whatsapp/webhook
  → whatsapp_handler.py
    → _process_message()
      ├─ First message? → _lookup_user_by_phone() → MongoDB/API
      ├─ Booking active? → _handle_booking_step() (state machine)
      ├─ Booking intent? → _start_booking() → fetch events
      ├─ Event inquiry? → event_cache → inject into LLM
      └─ General chat? → RAG pipeline → Ollama LLM
    → Send reply (text/buttons/list/CTA URL/location)
```

### Data Flow — RAG Chat

```
User Message → detect_language() → classify_intent()
  → vector_store.search() (ChromaDB, top 3 matches)
  → _build_prompt() (system + RAG context + intent + user profile + history)
  → Ollama LLM (qwen2.5:1.5b, temp 0.3)
  → _clean_response() (hallucination check, trim)
  → fallback if LLM fails (intent match or best FAQ)
```

---

## Complete Booking Flow (State Machine)

```
_start_booking()
       │
       ▼
┌──────────────┐     ┌──────────────┐
│ select_event │────►│ Event Overview│
│ [LIST msg]   │     │ isRecurring? │
│ + More/Cancel│     └──────┬───────┘
└──────────────┘   ┌────────┼────────────┐
                   │ Yes                  │ No
                   ▼                      ▼
          ┌────────────────┐    ┌─────────────────┐
          │  select_date   │    │  select_tickets  │
          │  UNIQUE DATES  │    │  [BUTTONS/LIST]  │
          │  (grouped by   │    │  Sold-out filter  │
          │   EventDate)   │    └────────┬─────────┘
          │  10/page       │             │
          └───────┬────────┘             │
                  │                      │
          ┌───────▼────────┐             │
          │  select_slot   │             │
          │  Time slots    │             │
          │  10/page       │             │
          └───────┬────────┘             │
                  │                      │
          ┌───────▼──────────────────────▼──┐
          │        select_tickets            │
          │    [BUTTONS ≤3 / LIST 4+]       │
          └───────┬─────────────────────────┘
                  │
          ┌───────▼──────┐
          │ ask_quantity  │  [BUTTONS 1-3 / TEXT 4+]
          └───────┬──────┘
                  │
          ┌───────▼──────────┐     ┌──────────────────┐
          │ Returning user?  │─Yes─► confirm_details   │
          └───────┬──────────┘     │ "Use saved info?" │
                  │ No             └────────┬──────────┘
          ┌───────▼──────┐                  │
          │ collect_     │◄─────────────────┘
          │ details      │  name → email → phone
          └───────┬──────┘
                  │
          ┌───────▼──────┐
          │  send_otp    │ → verify_otp → get_auth_token
          └───────┬──────┘
                  │
          ┌───────▼──────┐
          │ create_cart  │ → session_id + checkout_url
          └───────┬──────┘
                  │
          ┌───────▼──────┐
          │   confirm    │  [Pay ₹X / Cancel]
          └───────┬──────┘
                  │
          ┌───────▼──────────────────────────────┐
          │ _step_create_order                    │
          │  1. getcartitemsbysession             │
          │  2. getpaymentsummarybysession        │
          │  3. savecheckoutdata                  │
          └───────┬──────────────────────┬────────┘
                  │                      │
          ┌───────▼──────┐       ┌───────▼────────┐
          │ FREE ticket  │       │ PAID ticket    │
          │ Confirmation │       │ CTA "Pay Now"  │
          │ + Map pin    │       │ + Map pin      │
          └──────────────┘       └────────────────┘

Navigation: "back" at any step → previous step
            "cancel"/"stop" at any step → exit booking
            15-min timeout → auto-expire
```

---

## WhatsApp Message Types Used

| Step | Type | Description |
|------|------|-------------|
| Event list | **Interactive List** | 10 events/page + "More Events" button |
| Date selection | **Interactive List** | Unique dates (grouped), 10/page + "More Dates" |
| Slot selection | **Buttons/List** | Time slots, 10/page + "More Slots" |
| Ticket selection | **Buttons/List** | Sold-out filtered, with prices |
| Quantity | **Buttons** (1-3) | Quick-tap for small ranges |
| Confirm details | **Buttons** | "Yes, continue" / "Edit details" |
| Payment | **CTA URL** | "Pay Now" — opens checkout in browser |
| Confirmation | **Text + Location** | Booking details + tappable map pin |

---

## Prerequisites

| Requirement | Version | Purpose |
|-------------|---------|---------|
| **Python** | 3.10+ | Backend server |
| **Ollama** | Latest | Local LLM (qwen2.5:1.5b) |
| **MongoDB** | 4.4+ | User profiles, bookings |
| **ngrok** | Latest | WhatsApp webhook tunnel (dev) |
| **Meta Developer Account** | — | WhatsApp Business API |
| **Tickets99 API Access** | — | Bearer token for event/booking APIs |

---

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/vishnuvardhanmandagadla/WHATSAPP-TICKET-BOOKING-SYSTEM-.git
cd WHATSAPP-TICKET-BOOKING-SYSTEM-
```

### 2. Set Up Python Environment

```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Install & Pull Ollama Model

```bash
# Install Ollama from https://ollama.ai
ollama pull qwen2.5:1.5b
```

### 4. Start MongoDB

```bash
# Windows (if installed as service, it's already running)
# Or start manually:
mongod --dbpath C:\data\db

# Linux/Mac
sudo systemctl start mongod
```

### 5. Configure Environment

```bash
# Copy example env to backend/
cp .env.example backend/.env

# Edit backend/.env with your values:
# - EVENTS_API_TOKEN (from Tickets99 login)
# - WHATSAPP_ACCESS_TOKEN (from Meta Developer Portal)
# - WHATSAPP_PHONE_NUMBER_ID
# - EVENTS_API_USER_ID
```

### 6. Start the Server

```bash
cd backend
python main.py
```

You should see:
```
=======================================================
  Dual-Brand AI Chatbot Starting...
=======================================================
  Initializing vector store...
  Loaded 76 Tickets99 FAQs + 13 doc chunks
  Loaded 35 Eventitans FAQs
  Ollama connected (qwen2.5:1.5b)
  MongoDB connected: tickets99_chatbot
  Server ready: http://0.0.0.0:8000
```

### 7. Set Up WhatsApp Webhook (Development)

```bash
# In a new terminal, start ngrok:
ngrok http 8000

# Copy the HTTPS URL (e.g. https://abc123.ngrok-free.app)
# Update backend/.env:
PUBLIC_BASE_URL=https://abc123.ngrok-free.app
```

**Configure in Meta Developer Portal:**
1. Go to [Meta for Developers](https://developers.facebook.com)
2. Your App → WhatsApp → Configuration
3. Callback URL: `https://abc123.ngrok-free.app/api/whatsapp/webhook`
4. Verify Token: same as `WHATSAPP_VERIFY_TOKEN` in your `.env`
5. Subscribe to: `messages`

### 8. Test

Send "Hi" to your WhatsApp Business number — you should get a greeting with the user's name (if registered) and booking buttons.

---

## Quick Start (Windows)

```bash
scripts\setup.bat    # Creates venv, installs deps, pulls model
scripts\start.bat    # Starts the server
```

---

## Project Structure

```
WHATSAPP-TICKET-BOOKING-SYSTEM/
├── backend/
│   ├── main.py                    # FastAPI server, endpoints, lifespan
│   ├── config.py                  # Settings, brand configs, intent definitions
│   ├── whatsapp_handler.py        # WhatsApp booking state machine (71KB)
│   ├── tickets99_api.py           # 14+ Tickets99 API endpoints + token manager
│   ├── rag_chain.py               # RAG pipeline: detect → classify → search → LLM
│   ├── intent_classifier.py       # Keyword-based intent matching (21 categories)
│   ├── vector_store.py            # ChromaDB manager, FAQ indexing, semantic search
│   ├── conversation_manager.py    # In-memory session storage
│   ├── booking_handler.py         # Web widget booking state machine
│   ├── event_cache.py             # Live event data cache (10-min TTL)
│   ├── database.py                # MongoDB connection manager
│   ├── user_store.py              # User profile CRUD, skip_reg caching
│   ├── api_integrations.py        # Future API placeholders
│   ├── requirements.txt           # Python dependencies
│   ├── .env                       # Environment variables (gitignored)
│   ├── knowledge/
│   │   ├── ticket99_faqs.json     # 76 Tickets99 Q&A pairs
│   │   ├── eventitans_faqs.json   # 35 Eventitans Q&A pairs
│   │   └── ticket99_docs/
│   │       └── website_content.txt # Scraped website content (chunked)
│   ├── prompts/
│   │   ├── ticket99_system.txt    # Tickets99 bot personality + rules
│   │   └── eventitans_system.txt  # Eventitans bot personality + rules
│   └── tests/
│       ├── test_setup.py          # Import & config validation
│       ├── test_rag.py            # Intent, vector search, conversation tests
│       └── test_api.py            # API endpoint tests
├── frontend/
│   └── widgets/
│       ├── ticket99-widget.js     # Tickets99 embeddable chat widget
│       ├── eventitans-widget.js   # Eventitans embeddable chat widget
│       └── widget-demo.html       # Split-screen demo page
├── scripts/
│   ├── setup.bat                  # Windows setup script
│   ├── start.bat                  # Windows start script
│   └── rebuild_knowledge.bat      # Rebuild ChromaDB vectors
├── docs/                          # API documentation & guides
├── .env.example                   # Environment template
├── .gitignore                     # Git ignore rules
└── WHATSAPP_TICKET_BOOKING_AUTOMATION.md  # Full API flow + changelog
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/ticket99/chat` | Chat with Tickets99 bot (web widget) |
| POST | `/api/eventitans/chat` | Chat with Eventitans bot (web widget) |
| GET | `/api/whatsapp/webhook` | WhatsApp webhook verification |
| POST | `/api/whatsapp/webhook` | WhatsApp incoming messages |
| POST | `/api/leads` | Lead form submission |
| POST | `/api/clear` | Clear conversation session |
| GET | `/api/bookings` | List all bookings (admin) |
| GET | `/health` | Server + Ollama health check |
| GET | `/demo` | Demo page with both chat widgets |

---

## Tickets99 APIs Used

| # | API | Endpoint | Purpose |
|---|-----|----------|---------|
| 1 | Login | `POST /token` | Get bearer token |
| 2 | Event List | `POST /api/event/getalleventlistforweb` | Browse events |
| 3 | Event Overview | `GET /api/event/geteventoverviewbyeventid` | Event details + isRecurring |
| 4 | Recurring Dates | `POST /api/event/getreccuringeventdates` | Date + time slot list |
| 5 | Ticket Details | `POST /api/master/Getticketdetailsbyeventid` | Tickets, prices, stock |
| 6 | Skip Registration | `POST /api/account/skipregistrationwithbizcard` | User lookup |
| 7 | Send OTP | `POST /api/account/companyregistration` | Phone verification |
| 8 | Verify OTP | `POST /api/account/verifycompanyverificationcode` | OTP validation |
| 9 | Auth Token | `POST /token` | User bearer token |
| 10 | Save Cart | `POST /api/marketplace/saveusercartitemsfromapp` | Create cart |
| 11 | Donations | `POST /api/master/getdonationdetailsbyeventid` | Donation options |
| 12 | Products | `POST /api/marketplace/getproductsbyeventid` | Merchandise |
| 13 | Cart Items | `POST /v1/purchase/getcartitemsbysession` | Verify cart |
| 14 | Payment Summary | `POST /v1/purchase/getpaymentsummarybysession` | Fee breakdown |
| 15 | Create Order | `POST /v1/purchase/savecheckoutdata` | Place order |

---

## Tech Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Server | FastAPI + Uvicorn | Async HTTP API |
| LLM | Ollama (qwen2.5:1.5b) | Natural language generation |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2) | Text → 384-dim vectors |
| Vector DB | ChromaDB | Semantic similarity search |
| Database | MongoDB + Motor | User profiles, bookings |
| Language | langdetect | Multi-language support |
| HTTP | httpx | Async API calls |
| WhatsApp | Meta Cloud API | Business messaging |
| Ticketing | Tickets99 (14+ APIs) | Events, cart, checkout |
| Config | Pydantic Settings | Environment config |
| Frontend | Vanilla JS IIFE | Embeddable widgets |

---

## Configuration

| Variable | Required | Description |
|----------|----------|-------------|
| `OLLAMA_BASE_URL` | Yes | Ollama server (default: `localhost:11434`) |
| `OLLAMA_MODEL` | Yes | LLM model (default: `qwen2.5:1.5b`) |
| `MONGODB_URI` | Yes | MongoDB connection string |
| `EVENTS_API_TOKEN` | Yes | Tickets99 bearer token |
| `EVENTS_API_USER_ID` | Yes | Encrypted login ID |
| `WHATSAPP_ACCESS_TOKEN` | Yes | Meta Cloud API token |
| `WHATSAPP_PHONE_NUMBER_ID` | Yes | WhatsApp phone number ID |
| `WHATSAPP_VERIFY_TOKEN` | Yes | Webhook verify token |
| `PUBLIC_BASE_URL` | Yes | Server public URL |
| `RAZORPAY_KEY_ID` | No | Payment links (optional) |

---

## Deployment

### Development (ngrok)

```bash
# Terminal 1: Server
cd backend && python main.py

# Terminal 2: Tunnel
ngrok http 8000
# → Set webhook: https://xxx.ngrok-free.app/api/whatsapp/webhook
```

### Production

```bash
# Use gunicorn with 1 worker (ChromaDB file locking)
pip install gunicorn
gunicorn main:app --bind 0.0.0.0:8000 --workers 1 --worker-class uvicorn.workers.UvicornWorker
```

- **MongoDB**: Use MongoDB Atlas or self-hosted
- **SSL**: Let's Encrypt + nginx reverse proxy
- **Process**: supervisor or systemd

---

## Testing

```bash
cd backend
python -m pytest tests/ -v
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Port 8000 in use | `netstat -ano \| grep 8000` then `taskkill /F /PID <pid>` |
| WhatsApp messages not arriving | Check ngrok running + webhook URL in Meta portal |
| API 400 "Input string not in correct format" | SubEventId must be numeric, not encrypted |
| Ollama not responding | `ollama serve` then `ollama pull qwen2.5:1.5b` |
| MongoDB connection refused | Start mongod: `mongod --dbpath C:\data\db` |
| Slow first start | sentence-transformers downloads ~80MB model once |

---

## License

Proprietary — developed for Tickets99 and Eventitans platforms.
