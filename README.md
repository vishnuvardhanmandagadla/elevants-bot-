# Dual-Brand AI Chatbot (Tickets99 + Eventitans)

A RAG-powered (Retrieval-Augmented Generation) dual-brand chatbot with **full end-to-end WhatsApp ticket booking**. Built with **FastAPI**, **Ollama**, **ChromaDB**, **MongoDB**, and **sentence-transformers**. Supports two brands, each with its own knowledge base, AI personality, and embeddable frontend widget.

### Key Capabilities
- **WhatsApp Booking** — Complete ticket booking via WhatsApp (browse → select → pay) using Tickets99 APIs
- **Smart User Recognition** — MongoDB-cached user profiles, returning users greeted by name
- **LLM-Powered Intent Detection** — 3-layer booking detection: keywords → intent classifier → LLM `[START_BOOKING]` tag
- **RAG Chat** — Semantic search over FAQ knowledge base + LLM generation with hallucination detection
- **Personalized Responses** — User profile (name, email, past bookings) injected into LLM context
- **Graceful Degradation** — Works without MongoDB (falls back to API), without Ollama (falls back to FAQ matching)

---

## How It Works - Complete Flowchart

```
+---------------------------+
|   USER TYPES A MESSAGE    |
|   "how much does it cost?"|
+-------------+-------------+
              |
              v
+-----------------------------------------------+
|  FRONTEND WIDGET (ticket99-widget.js)         |
|                                               |
|  1. User types in chat input box              |
|  2. Shows typing indicator (bouncing dots)    |
|  3. Sends POST /api/ticket99/chat             |
|     Body: { message, sessionId }              |
+-------------------+---------------------------+
                    |
                    v
+-----------------------------------------------+
|  FASTAPI SERVER (main.py)                     |
|                                               |
|  1. Receives HTTP request                     |
|  2. Extracts message + sessionId              |
|  3. Saves user message to session history     |
|  4. Calls generate_response()                 |
+-------------------+---------------------------+
                    |
                    v
+-----------------------------------------------+
|  RAG PIPELINE (rag_chain.py)                  |
|  6-step process:                              |
|                                               |
|  STEP 1: LANGUAGE DETECTION (langdetect)      |
|  "how much does it cost?" --> "en" (English)  |
|  "telugu lo cheppu" --> "te" (Telugu)         |
|                                               |
|  STEP 2: INTENT CLASSIFICATION                |
|  (intent_classifier.py)                       |
|  Scans 21 keyword categories in priority      |
|  order. Uses word-boundary regex for single   |
|  words, substring match for phrases.          |
|  "how much" --> intent: "pricing"             |
|                                               |
|  STEP 3: VECTOR SEARCH (vector_store.py)      |
|  Converts message to 384-dim vector using     |
|  sentence-transformers (all-MiniLM-L6-v2).    |
|  Searches ChromaDB for top 3 similar FAQs.    |
|  Filters out results with distance > 1.5.     |
|  Result: [                                    |
|    { "What is the pricing?", dist: 0.42 },    |
|    { "Any cost to create account?", 0.68 },   |
|    { "Payment processing fees?", 0.91 }       |
|  ]                                            |
|                                               |
|  STEP 4: LLM GENERATION (Ollama)              |
|  Builds prompt with 5 parts:                  |
|    - System prompt (personality + rules)       |
|    - RAG context (top 3 FAQ matches)          |
|    - Intent hint ("pricing")                  |
|    - Language instruction (if not English)     |
|    - Conversation history (last 6 messages)   |
|  Sends to Ollama qwen2.5:1.5b                |
|  Temperature: 0.3 | Max tokens: 256          |
|  Timeout: 90 seconds                          |
|                                               |
|         +--- SUCCESS ---+--- TIMEOUT ---+     |
|         v               v               |     |
|  STEP 5: POST-       STEP 6: FALLBACK   |     |
|  PROCESSING           (no LLM needed)   |     |
|  Checks for           1. Intent match?  |     |
|  hallucinated           -> pre-written   |     |
|  event names,           response         |     |
|  fake venues,         2. No intent?      |     |
|  trims to 3             -> best ChromaDB |     |
|  sentences               FAQ match       |     |
|         |             3. Nothing?         |     |
|         |               -> generic msg   |     |
|         +-------+-------+               |     |
|                 |                         |     |
+-----------------+-------------------------+     |
                  |                               |
                  v                               |
+-----------------------------------------------+
|  RESPONSE HANDLING (main.py)                  |
|                                               |
|  1. Checks for [SHOW_LEAD_FORM:type] tag      |
|  2. Saves assistant message to session        |
|  3. Saves lead to leads.json (if form submit) |
|  4. Returns JSON response to frontend         |
+-------------------+---------------------------+
                    |
                    v
+-----------------------------------------------+
|  FRONTEND DISPLAY (widget JS)                 |
|                                               |
|  1. Hides typing indicator                    |
|  2. Shows bot message in chat bubble          |
|  3. Shows lead form if triggered              |
|  4. Stores sessionId for next message         |
+-----------------------------------------------+
```

### Startup Flow

```
python main.py
      |
      v
+-----------------------------------------------+
|  1. PATCH TELEMETRY                           |
|     Patches posthog to silence ChromaDB       |
|     telemetry warnings                        |
|                                               |
|  2. INITIALIZE VECTOR STORE                   |
|     - Loads sentence-transformers model       |
|       (all-MiniLM-L6-v2, ~80MB first run)    |
|     - Reads ticket99_faqs.json (76 FAQs)      |
|     - Reads website_content.txt (~13 chunks)  |
|     - Reads eventitans_faqs.json (35 FAQs)    |
|     - Converts all text to vector embeddings  |
|     - Stores in ChromaDB collections          |
|     Result: 89 + 35 = 124 total chunks        |
|                                               |
|  3. CHECK OLLAMA CONNECTION                   |
|     GET http://localhost:11434/api/tags        |
|     OK -> "Ollama connected (qwen2.5:1.5b)"  |
|     Fail -> "Fallback mode"                   |
|                                               |
|  4. START UVICORN                             |
|     http://localhost:8000                      |
|     Single worker (ChromaDB file locking)     |
+-----------------------------------------------+
```

---

## Every File Explained

### Root Files

| File | Purpose |
|------|---------|
| `README.md` | This file. Project documentation with flowcharts and file explanations. |
| `HOW_IT_WORKS.md` | Deep-dive technical flowchart showing exactly how each message is processed, with code-level detail and example traces. |
| `.gitignore` | Tells git to ignore: `venv/`, `chroma_db/`, `.env`, `leads.json`, `models/`, `__pycache__/`, IDE files. |

---

### backend/ - Server & AI Logic

#### `backend/main.py` - The Server (Entry Point)
**What it does:** Runs the entire application. This is the file you execute with `python main.py`.

**Contains:**
- Posthog telemetry patch (silences ChromaDB warnings)
- `lifespan()` - Startup logic: initializes vector store, checks Ollama connection
- `_handle_chat()` - Shared handler for both brand chat endpoints
- `POST /api/ticket99/chat` - Tickets99 chat endpoint
- `POST /api/eventitans/chat` - Eventitans chat endpoint
- `POST /api/leads` - Lead form submission (saves to `leads.json`)
- `POST /api/clear` - Clear a conversation session
- `GET /health` - Health check (server status + Ollama status)
- `GET /demo` - Serves the demo HTML page
- `GET/POST /api/whatsapp/webhook` - WhatsApp webhook (placeholder)
- Static file mounting for `/widgets/` directory

**Flow:** Request comes in -> extracts message -> saves to session -> calls `generate_response()` -> checks for lead form triggers -> saves response to session -> returns JSON.

---

#### `backend/config.py` - Configuration Hub
**What it does:** Central configuration for the entire application.

**Contains:**
- `Settings` class (Pydantic) - Loads from `.env` file: Ollama URL, model name, port, ChromaDB path
- `BRAND_CONFIGS` dict - Two brands (ticket99, eventitans) each with: name, tagline, ChromaDB collection name, prompt file path, FAQ file path, docs directory, support email, phone, website, colors
- `INTENT_DEFINITIONS` dict - 21 intent categories (greeting, chitchat, farewell, gratitude, refund, cancel, pricing, organizer, attendee, partnership, support, contact, features, about, payment, checkin, analytics, security, getting_started, cities, discount) each with keyword lists and priority numbers

**Why it matters:** Everything reads from this file. Change the model, add a brand, or modify intents here.

---

#### `backend/rag_chain.py` - The Brain (Core RAG Pipeline)
**What it does:** The main AI pipeline that processes every user message and generates a response.

**Contains:**
- `detect_language()` - Uses langdetect to identify message language (en, hi, te, etc.)
- `_load_system_prompt()` - Reads the brand's system prompt text file
- `_build_prompt()` - Assembles the full LLM prompt with 5 parts: system prompt + RAG context + intent hint + language instruction + conversation history
- `_clean_response()` - **Post-processing**: detects hallucinated event names/venues using regex patterns, checks against known RAG context, replaces fabricated content with factual redirect. Trims to max 3 sentences.
- `_fallback_response()` - Returns pre-written responses for each of the 21 intents when Ollama is unavailable
- `_get_http_client()` - Persistent HTTP client for Ollama API (reused across requests)
- `generate_response()` - The main function: detect language -> classify intent -> vector search -> build prompt -> call Ollama -> post-process -> fallback if needed
- `check_ollama_health()` - Checks if Ollama is reachable

**Flow:** `generate_response()` runs steps 1-6 in sequence. If Ollama succeeds, response goes through `_clean_response()`. If Ollama fails, `_fallback_response()` provides a guaranteed answer.

---

#### `backend/intent_classifier.py` - Keyword Intent Matching
**What it does:** Determines what the user wants (pricing? refund? greeting?) using keyword matching.

**Contains:**
- `_has_keyword()` - Core matching logic:
  - Single words: word-boundary regex (`\brate\b`) so "rate" won't match inside "integrate"
  - Multi-word phrases: substring match ("how much" matches "how much does it cost")
- `classify_intent()` - Loops through all 21 intent categories sorted by priority. Returns first match as `(intent_name, confidence)` or `(None, 0.0)`.

**Why word-boundary matters:** Without it, searching for "rate" would falsely match "integrate", "celebrate", "moderate". The `\b` regex anchor ensures it only matches the standalone word.

---

#### `backend/vector_store.py` - ChromaDB Vector Database
**What it does:** Converts FAQ text into mathematical vectors and finds similar content using semantic search.

**Contains:**
- `_get_client()` - Creates/returns persistent ChromaDB client
- `_get_embedder()` - Loads sentence-transformers model (all-MiniLM-L6-v2, 384 dimensions)
- `initialize()` - Reads all FAQ JSON files + .txt documents, converts to vectors, stores in ChromaDB collections. Splits .txt files into 500-char overlapping chunks.
- `search()` - Takes a query string, converts to vector, finds top-k most similar chunks. Filters out results with cosine distance > 1.5.
- `rebuild_collection()` - Deletes and rebuilds a single brand's collection
- `_chunk_text()` - Splits long text into overlapping chunks (500 chars, 50 char overlap)

**How ChromaDB works:** Text like "What is the pricing?" becomes an array of 384 numbers (a vector). When you search "how much does it cost?", it finds vectors that are mathematically close, even though the words are different. This is called semantic similarity.

---

#### `backend/conversation_manager.py` - Chat Memory
**What it does:** Stores conversation history in memory so the bot remembers what you said earlier.

**Contains:**
- `_sessions` dict - In-memory storage keyed by sessionId
- `get_or_create_session()` - Creates new session or updates last-active timestamp
- `add_message()` - Adds a message (role + content + timestamp) to session
- `get_recent_history()` - Returns last 6 messages for prompt assembly
- `get_message_count()` - Counts messages by role (user/assistant)
- `clear_session()` - Deletes a specific session
- `cleanup_expired()` - Removes sessions older than 30 minutes

**Why 6 messages:** Including too much history uses up the LLM's context window and slows responses. 6 messages (3 user + 3 assistant turns) gives enough context without overhead.

---

#### `backend/api_integrations.py` - Future API Placeholders
**What it does:** Placeholder async functions for future integrations.

**Contains:**
- `get_live_events()` - Will connect to Tickets99 API for real-time event listings
- `get_booking_status()` - Will check ticket/booking status
- `submit_lead()` - Will forward leads to CRM
- `get_organizer_dashboard()` - Will fetch organizer analytics

**Status:** All return placeholder responses. Ready to be connected when APIs are available.

---

#### `backend/whatsapp_handler.py` - WhatsApp Booking State Machine
**What it does:** Full end-to-end WhatsApp ticket booking via Meta Cloud API.

**Contains:**
- `verify_webhook()` / `handle_message()` — Webhook verification and incoming message processing
- `_process_message()` — Routes to booking state machine or RAG chat, with 3-layer intent detection
- `_lookup_user_by_phone()` — MongoDB-first user lookup with API fallback
- `_start_booking()` / `_handle_booking_step()` — Full booking state machine (browse → select → date → slot → tickets → quantity → details → OTP → cart → confirm → payment)
- Send helpers: `send_text()`, `send_buttons()`, `send_list()`, `send_image()`, `send_location()`, `send_cta_url()`
- Status update filtering, message deduplication, typing indicators
- Booking timeout (15-min TTL), back navigation at every step, cancel via buttons
- Interactive ticket selection (buttons for 1-3, list for 4+), sold-out filtering, stock validation
- CTA URL buttons for payment links ("Pay Now" tappable button)

**Booking flow:** 10-step state machine matching the Tickets99 Android app. Returning users skip detail collection. Free tickets complete instantly; paid tickets get CTA URL payment buttons.

#### `backend/database.py` - MongoDB Connection Manager
**What it does:** Async MongoDB connection using Motor driver with auto-indexing.

**Contains:**
- `init_db()` — Connect to MongoDB, create indexes (users.phone unique, bookings.phone, etc.)
- `close_db()` — Graceful shutdown
- `get_db()` — Returns database instance

#### `backend/user_store.py` - User Profile CRUD
**What it does:** MongoDB-backed user profiles with skip_registration API caching.

**Contains:**
- `identify_user()` — Main entry: check MongoDB first, call skip_registration API if not found, cache result
- `upsert_from_api()` — Create/update user from API response
- `add_booking()` — Save booking to both user's embedded array and standalone collection
- `update_user_details()` — Update profile fields from booking flow
- `build_profile_context()` — Build text block for LLM prompt injection (name, email, past bookings)

#### `backend/tickets99_api.py` - Centralized Tickets99 API Client
**What it does:** All 14+ Tickets99 API endpoints in one place.

**Contains:** `fetch_events()`, `get_event_overview()`, `get_ticket_details()`, `get_recurring_dates()`, `skip_registration()`, `send_otp()`, `verify_otp()`, `get_auth_token()`, `save_cart()`, `get_cart_items_by_session()`, `get_payment_summary()`, `create_order()`, `create_order_with_payment_link()`, token manager (`get_server_token()`, `_refresh_server_token()`), and helpers.

**Token management:** Auto-refreshes API token every 50 minutes with 401 retry. Bootstraps from `.env` on first call.

---

#### `backend/requirements.txt` - Python Dependencies
**What it does:** Lists all Python packages needed.

| Package | Version | Purpose |
|---------|---------|---------|
| fastapi | 0.115.6 | Web framework (async HTTP server) |
| uvicorn | 0.34.0 | ASGI server to run FastAPI |
| chromadb | 0.5.23 | Vector database for semantic search |
| sentence-transformers | 3.3.1 | Text to vector embeddings (all-MiniLM-L6-v2) |
| langdetect | 1.0.9 | Language detection (Hindi, Telugu, etc.) |
| httpx | 0.28.1 | Async HTTP client for Ollama API calls |
| pydantic-settings | 2.7.1 | Settings management with .env file support |
| python-dotenv | 1.0.1 | Load environment variables from .env |
| langchain | 0.3.14 | LLM framework (used for utilities) |
| langchain-community | 0.3.14 | Community integrations for LangChain |
| pypdf | 5.1.0 | PDF parsing (for future document ingestion) |

---

#### `backend/.env` - Environment Variables
**What it does:** Configures the server without changing code.

```
OLLAMA_BASE_URL=http://localhost:11434   # Where Ollama is running
OLLAMA_MODEL=qwen2.5:1.5b               # Which LLM model to use
APP_PORT=8000                            # Server port
CHROMA_DB_PATH=./chroma_db              # Where ChromaDB stores data
```

---

### backend/prompts/ - System Prompts

#### `backend/prompts/ticket99_system.txt`
**What it does:** Defines the Tickets99 bot's personality, knowledge, and behavior rules.

**Contains:** Company facts (legal entity, founder, stats, contact info, cities, pricing, features, event types), personality instructions (friendly, warm, 1-2 emojis), and rules (2-3 sentence max, handle chitchat, interpret typos, NEVER invent events, redirect to website for live listings).

#### `backend/prompts/eventitans_system.txt`
**What it does:** Same as above but for Eventitans brand.

**Contains:** Eventitans company facts (services, pricing tiers: Starter free / Pro Rs 2999 / Enterprise custom, features), professional personality, and same anti-hallucination rules.

**Why separate files:** Each brand has completely different knowledge, tone, and pricing. Keeping them in separate files makes it easy to update one without touching the other.

---

### backend/knowledge/ - Knowledge Base

#### `backend/knowledge/ticket99_faqs.json` (76 Q&A pairs)
**What it does:** The primary knowledge source for Tickets99 bot.

**Structure:** Array of objects, each with `question`, `answer`, and `category`.

**Categories and counts:**
| Category | Count | Topics |
|----------|-------|--------|
| about | 12 | Company info, founder, vision, legal entity, GST, team members, Temples99 |
| attendee | 15 | Buy tickets, refunds, cancellation, transfers, group booking, delivery, city events |
| features | 14 | QR check-in, analytics, mobile app, API, Zoom, marketing tools, discount codes |
| organizer | 11 | Create events, get started, payments, benefits, multi-city, listing requirements |
| partnership | 5 | Sponsor, venue, corporate, reseller programs |
| pricing | 5 | Commission rates, payment processing fees, basic/premium plans |
| support | 4 | Contact, complaints, WhatsApp, Hindi/Telugu support |
| contact | 3 | Office addresses, phone numbers, social media |
| security | 4 | Encryption, Stripe, privacy policy, GDPR |
| payment | 2 | Payment methods, settlement process |
| cities | 1 | Active cities list |

#### `backend/knowledge/eventitans_faqs.json` (35 Q&A pairs)
**What it does:** Knowledge source for Eventitans bot. Covers event planning, venue management, vendor marketplace, 3-tier pricing, and all Eventitans features.

#### `backend/knowledge/ticket99_docs/website_content.txt`
**What it does:** Scraped content from tickets99.com (homepage, about, contact, privacy policy, blogs). Gets split into ~13 overlapping chunks of 500 characters each and indexed alongside the FAQs.

**Why scrape:** FAQs are curated Q&A pairs, but the website has additional details not easily formatted as Q&A (founder bio, team member names, office addresses, blog topics). Chunking makes this searchable too.

#### `backend/knowledge/ticket99_docs/.gitkeep` and `eventitans_docs/.gitkeep`
**What it does:** Empty placeholder files that ensure git tracks these directories. Drop any `.txt` file here and it will be automatically indexed on next server start.

---

### backend/tests/ - Test Suite

#### `backend/tests/test_setup.py`
**What it does:** Validates that the project is correctly set up.

**Tests:** All core modules import successfully, Settings loads without error, both brand configs exist with required fields, all intent definitions have keywords and priorities, FAQ JSON files are valid and have >10 entries each.

#### `backend/tests/test_rag.py`
**What it does:** Tests the AI pipeline components.

**Tests:** Intent classification accuracy (greeting, pricing, refund, organizer, partnership), random text doesn't falsely match, word-boundary regex prevents false positives ("rate" vs "integrate"), phrase matching works, vector store initializes and returns relevant results with distance <= 1.5, conversation manager stores and retrieves messages correctly.

#### `backend/tests/test_api.py`
**What it does:** Tests all API endpoints end-to-end.

**Tests:** Health endpoint returns OK with brand list, Tickets99 and Eventitans chat return success with messages, empty messages return 400 error, leads endpoint saves data, clear endpoint removes sessions, demo page loads with "Dual-Brand" in HTML.

#### `backend/tests/__init__.py`
**What it does:** Empty file that marks the tests/ directory as a Python package so pytest can discover the test files.

---

### frontend/widgets/ - Chat Widgets

#### `frontend/widgets/ticket99-widget.js`
**What it does:** Self-contained embeddable chat widget for Tickets99.

**How it works:** IIFE (Immediately Invoked Function Expression) that injects all CSS and HTML into the page. Creates a floating orange toggle button (bottom-right) and a chat window with glassmorphism design (frosted glass effect using backdrop-filter blur).

**Contains:** Chat bubble toggle, message display (bot/user), typing indicator (bouncing dots), quick reply buttons (Organize an event, Find events, Partnership, Pricing), lead capture form (organizer + partner variants), API communication (POST to /api/ticket99/chat), session management.

**DOM prefix:** All IDs use `t99-` prefix to avoid conflicts with the host page.

#### `frontend/widgets/eventitans-widget.js`
**What it does:** Same as above but for Eventitans brand.

**Differences:** Purple gradient (#6366f1 to #8b5cf6), positioned bottom-left, DOM prefix `et-`, different quick replies (Plan an event, Find venues, Pricing plans, Get started), calls `/api/eventitans/chat`.

#### `frontend/widgets/widget-demo.html`
**What it does:** Split-screen demo page showing both chatbots simultaneously.

**Contains:** Header with title, two brand sections (Tickets99 orange, Eventitans purple) with feature lists, footer with usage hint, inline SVG favicon (ticket emoji), loads both widget scripts.

**Why both can coexist:** Different DOM prefixes (`t99-` vs `et-`), different z-index values, different positions (right vs left), separate API endpoints, separate session IDs.

---

### scripts/ - Windows Batch Scripts

#### `scripts/setup.bat`
**What it does:** One-click full project setup.

**Steps:**
1. Creates Python virtual environment (`python -m venv venv`)
2. Installs all dependencies (`pip install -r requirements.txt`)
3. Pulls qwen2.5:1.5b model via Ollama (~1GB download)
4. Builds ChromaDB knowledge base (converts all FAQs to vectors)

#### `scripts/start.bat`
**What it does:** Starts the server.

**Steps:**
1. Checks if Ollama is running (warns if not)
2. Activates virtual environment
3. Runs `python main.py`

#### `scripts/rebuild_knowledge.bat`
**What it does:** Rebuilds the ChromaDB vector database. Run this after adding new FAQs or documents.

**Steps:**
1. Activates virtual environment
2. Calls `vector_store.initialize()` which re-reads all JSON + text files and recreates embeddings

---

## Tech Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Server | FastAPI + Uvicorn | Async HTTP API |
| LLM | Ollama (phi3:mini) | Natural language generation |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2) | Text to 384-dim vectors |
| Vector DB | ChromaDB | Semantic similarity search |
| Database | MongoDB + Motor | User profiles, bookings, persistence |
| Language Detection | langdetect | Multi-language support |
| HTTP Client | httpx | Async API calls (Ollama, Tickets99, WhatsApp) |
| WhatsApp | Meta Cloud API | WhatsApp Business messaging |
| Tickets99 API | 14+ endpoints | Event listing, cart, checkout, payments |
| Config | Pydantic Settings + .env | Environment-based config |
| Frontend | Vanilla JS (IIFE widgets) | Embeddable chat widgets |

## RAM Budget (~8GB system)

| Component | RAM Usage |
|-----------|-----------|
| Windows + background | ~3.0 GB |
| Python + FastAPI + sentence-transformers | ~300 MB |
| ChromaDB | ~200 MB |
| Ollama + qwen2.5:1.5b | ~1.0-1.5 GB |
| **Total** | **~4.5-5.0 GB** |

---

## Quick Start

```bash
# 1. Install Ollama from https://ollama.ai
# 2. Pull the model
ollama pull qwen2.5:1.5b

# 3. Setup the project
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

# 4. Start the server
python main.py

# 5. Open http://localhost:8000/demo
```

Or simply run:
```
scripts\setup.bat
scripts\start.bat
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/ticket99/chat` | Chat with Tickets99 bot |
| POST | `/api/eventitans/chat` | Chat with Eventitans bot |
| POST | `/api/leads` | Submit lead form (saved to leads.json) |
| POST | `/api/clear` | Clear conversation session |
| GET | `/api/bookings` | List all bookings (admin) |
| GET | `/health` | Server + Ollama health check |
| GET | `/demo` | Demo page with both widgets |
| GET | `/api/whatsapp/webhook` | WhatsApp webhook verification |
| POST | `/api/whatsapp/webhook` | WhatsApp incoming messages |

---

## WhatsApp Booking Flow

```
User: "book tickets"
  ↓
[Event List] → select → [Date if recurring] → [Time Slot] → [Ticket Types] → [Quantity]
  ↓                      (paginated, 10/page)   (if multiple)  (sold-out filtered)
[Returning user?] → Yes: Confirm prefilled details → OTP → Cart → Pay
                  → No:  Collect name/email/phone → OTP → Cart → Pay
  ↓
[Free ticket] → Order complete + confirmation + map pin
[Paid ticket] → CTA URL "Pay Now" button → checkout in browser
```

**Interactive message types used:**
- **Buttons** (max 3): ticket selection, quantity quick-tap, confirmations
- **Lists** (max 10 rows): events, dates, time slots, ticket types
- **CTA URL**: payment links ("Pay Now" opens checkout)
- **Location**: map pin after successful booking

**Navigation:** "back" returns to previous step, "cancel" exits flow, 15-min timeout auto-expires.

### 3-Layer Booking Intent Detection
1. **Keywords** (instant): "book tickets", "ticket chahiye", "reserve a seat" → ~45 phrases
2. **Attendee intent** (instant): "find event", "show me events", "want to attend"
3. **LLM detection** (smart): "any concerts this weekend?", "looking for something fun" → LLM appends `[START_BOOKING]` tag

### Live Event Data Cache
When users ask "what events are happening?" the bot returns **real event data** from a 10-minute in-memory cache (`event_cache.py`), instead of saying "visit our website."

## Known Limitations

| Limitation | Reason | Potential Fix |
|-----------|--------|--------------|
| Small model hallucination | phi3:mini sometimes invents fake events | Use larger model (7B+) or cloud API |
| In-memory sessions | Ephemeral booking state lost on restart | MongoDB stores user profiles, not session state |
| Single server worker | ChromaDB file locking on Windows | Use client-server ChromaDB |
| OTP via real SMS | Currently uses Tickets99's internal OTP | Integrate SMS gateway |
| WhatsApp list limit | Max 10 total rows per list message | Paginated with "More" buttons |
| Razorpay callback | Paid tickets send checkout URL, no webhook confirmation | Implement Razorpay payment webhook |
