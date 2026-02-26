# Memory Architecture — Tickets99 WhatsApp Chatbot

## Overview

This document defines how the chatbot stores, retrieves, and uses user data and conversation history to deliver personalized, context-aware responses — without any LLM training or fine-tuning.

**Core Principle**: The LLM doesn't learn. It reads. We give it the right context every time.

---

## Architecture Diagram

```
                         INCOMING MESSAGE
                         (WhatsApp / Web Widget)
                                │
                                v
                    ┌───────────────────────┐
                    │   Message Router       │
                    │   (whatsapp_handler /  │
                    │    main.py)            │
                    └───────────┬───────────┘
                                │
                    ┌───────────v───────────┐
                    │   User Identification  │
                    │                        │
                    │  Phone number          │
                    │       │                │
                    │       v                │
                    │  MongoDB: users        │◄──── skip_registration API
                    │  collection lookup     │      (first time only,
                    │       │                │       populates MongoDB)
                    │       v                │
                    │  Found? ──Yes──► Profile loaded
                    │    │                   │
                    │    No                  │
                    │    │                   │
                    │    v                   │
                    │  Call skip_reg API     │
                    │  Save to MongoDB      │
                    └───────────┬───────────┘
                                │
              ┌─────────────────┼─────────────────┐
              │                 │                   │
              v                 v                   v
    ┌─────────────────┐ ┌──────────────┐  ┌──────────────────┐
    │  MongoDB         │ │  MongoDB      │  │  ChromaDB         │
    │  users           │ │  conversations│  │  (Vector DB)      │
    │                  │ │               │  │                   │
    │  - phone         │ │  - phone      │  │  - ticket99_faqs  │
    │  - name          │ │  - session_id │  │  - eventitans_faqs│
    │  - email         │ │  - messages[] │  │                   │
    │  - company       │ │  - created_at │  │  FAQ knowledge    │
    │  - designation   │ │  - updated_at │  │  base (existing)  │
    │  - bookings[]    │ │               │  │                   │
    │  - first_seen    │ │  Each message:│  │  Searched by      │
    │  - last_seen     │ │  - role       │  │  semantic          │
    │  - preferences   │ │  - content    │  │  similarity       │
    │  - login_id      │ │  - timestamp  │  │                   │
    │  - company_id    │ │  - intent     │  │                   │
    └────────┬────────┘ └──────┬───────┘  └────────┬──────────┘
             │                 │                    │
             └─────────────────┼────────────────────┘
                               │
                    ┌──────────v──────────┐
                    │                      │
                    │   LLM PROMPT         │
                    │   ASSEMBLY           │
                    │                      │
                    │  ┌────────────────┐  │
                    │  │ System Prompt   │  │
                    │  │ (brand persona) │  │
                    │  ├────────────────┤  │
                    │  │ User Profile    │  │  ◄── from MongoDB users
                    │  │ (name, company, │  │
                    │  │  past bookings) │  │
                    │  ├────────────────┤  │
                    │  │ Chat History    │  │  ◄── from MongoDB conversations
                    │  │ (last N msgs)  │  │      (last 10-20 messages)
                    │  ├────────────────┤  │
                    │  │ FAQ Context     │  │  ◄── from ChromaDB search
                    │  │ (relevant docs) │  │
                    │  ├────────────────┤  │
                    │  │ Current Message │  │
                    │  └────────────────┘  │
                    │                      │
                    └──────────┬──────────┘
                               │
                    ┌──────────v──────────┐
                    │   LLM (Ollama /     │
                    │   Cloud API)        │
                    │                      │
                    │   Generates response │
                    │   with full context  │
                    └──────────┬──────────┘
                               │
                    ┌──────────v──────────┐
                    │  Save to MongoDB     │
                    │                      │
                    │  - User message      │
                    │  - Bot response      │
                    │  - Update last_seen  │
                    │  - Update bookings   │
                    │    (if booking made)  │
                    └──────────┬──────────┘
                               │
                               v
                        SEND RESPONSE
                        (WhatsApp / Web)
```

---

## Data Models

### 1. Users Collection (`users`)

Stores one document per user, identified by phone number.

```
┌──────────────────────────────────────────────────────────┐
│  users                                                    │
├──────────────────────────────────────────────────────────┤
│                                                           │
│  _id              : ObjectId                              │
│  phone            : "919110360929"         (unique index) │
│  name             : "Vishnu Vardhan"                      │
│  first_name       : "Vishnu"                              │
│  last_name        : "Vardhan"                             │
│  email            : "vishnu@example.com"                  │
│  company          : "COREVANCE SYSTEMS"                   │
│  designation      : "CEO"                                 │
│  phone_code       : "IN"                                  │
│                                                           │
│  # Tickets99 CRM IDs (from skip_registration)             │
│  login_id         : "/QJ9j35jT1FYjhNPvP/n5w=="           │
│  company_contact_id: "abc123=="                           │
│                                                           │
│  # Booking history                                        │
│  bookings: [                                              │
│    {                                                      │
│      order_id     : "20260226063506805387"                 │
│      event_name   : "BELIEVE THIS IS IT CONVENTION 2025"  │
│      ticket_name  : "Delegate Pass"                       │
│      num_tickets  : 1                                     │
│      amount       : 1.00                                  │
│      status       : "completed"                           │
│      booked_at    : ISODate("2026-02-26T12:11:44Z")       │
│    }                                                      │
│  ]                                                        │
│                                                           │
│  # Metadata                                               │
│  channel          : "whatsapp"                            │
│  first_seen       : ISODate("2026-02-25T10:00:00Z")       │
│  last_seen        : ISODate("2026-02-26T14:30:00Z")       │
│  total_messages   : 47                                    │
│  is_returning     : true                                  │
│                                                           │
└──────────────────────────────────────────────────────────┘
```

**Source of truth**: `skip_registration` API populates this on first contact. Updated after each booking and interaction.

### 2. Conversations Collection (`conversations`)

Stores one document per session (one session = one continuous chat).

```
┌──────────────────────────────────────────────────────────┐
│  conversations                                            │
├──────────────────────────────────────────────────────────┤
│                                                           │
│  _id              : ObjectId                              │
│  session_id       : "wa_919110360929"     (indexed)       │
│  phone            : "919110360929"        (indexed)       │
│  brand            : "ticket99"                            │
│  channel          : "whatsapp"                            │
│                                                           │
│  messages: [                                              │
│    {                                                      │
│      role         : "user"                                │
│      content      : "Hi"                                  │
│      timestamp    : ISODate("2026-02-26T14:30:00Z")       │
│      intent       : "greeting"                            │
│    },                                                     │
│    {                                                      │
│      role         : "assistant"                            │
│      content      : "Hi Vishnu! Welcome back..."          │
│      timestamp    : ISODate("2026-02-26T14:30:01Z")       │
│      intent       : null                                  │
│    },                                                     │
│    {                                                      │
│      role         : "user"                                │
│      content      : "Book tickets"                        │
│      timestamp    : ISODate("2026-02-26T14:30:15Z")       │
│      intent       : "booking"                             │
│    }                                                      │
│  ]                                                        │
│                                                           │
│  created_at       : ISODate("2026-02-26T14:30:00Z")       │
│  updated_at       : ISODate("2026-02-26T14:35:00Z")       │
│  is_active        : true                                  │
│                                                           │
└──────────────────────────────────────────────────────────┘
```

**Session boundaries**: A new session starts if the user hasn't messaged in 30+ minutes (configurable). This keeps conversations logically grouped.

### 3. ChromaDB — FAQ Knowledge Base (existing, no change)

```
┌──────────────────────────────────────────────────────────┐
│  ChromaDB Collections (unchanged)                         │
├──────────────────────────────────────────────────────────┤
│                                                           │
│  ticket99_knowledge                                       │
│    - 48 Q&A pairs from ticket99_faqs.json                 │
│    - Embedded with all-MiniLM-L6-v2                       │
│                                                           │
│  eventitans_knowledge                                     │
│    - 35 Q&A pairs from eventitans_faqs.json               │
│    - Embedded with all-MiniLM-L6-v2                       │
│                                                           │
│  Purpose: Semantic search for FAQ answers                 │
│  NOT used for: conversation storage or user data          │
│                                                           │
└──────────────────────────────────────────────────────────┘
```

---

## How Context Flows Into the LLM

Every time a user sends a message, the LLM receives a prompt assembled from 4 sources:

```
┌─────────────────────────────────────────────────────────────────┐
│                        LLM PROMPT                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  [1] SYSTEM PROMPT (brand persona — already exists)              │
│  ─────────────────────────────────────────────────               │
│  "You are Tickets99's AI assistant. You help users               │
│   book event tickets, answer questions about events..."          │
│                                                                  │
│                                                                  │
│  [2] USER PROFILE (from MongoDB → users collection)              │
│  ─────────────────────────────────────────────────               │
│  "Current user context:                                          │
│   Name: Vishnu Vardhan                                           │
│   Company: COREVANCE SYSTEMS                                     │
│   Role: CEO                                                      │
│   Returning user: Yes (first seen Feb 25, 2026)                  │
│   Past bookings:                                                 │
│     - BELIEVE IT Convention 2025 (Delegate Pass x1, ₹1, paid)   │
│   Total interactions: 47 messages"                               │
│                                                                  │
│                                                                  │
│  [3] CONVERSATION HISTORY (from MongoDB → conversations)         │
│  ─────────────────────────────────────────────────               │
│  User: Hi                                                        │
│  Assistant: Hi Vishnu! Welcome back to Tickets99...              │
│  User: Any new events in Hyderabad?                              │
│  Assistant: Here are upcoming events in Hyderabad...             │
│  User: Book tickets for Tech Summit                              │
│  (last 10-20 messages from current session)                      │
│                                                                  │
│                                                                  │
│  [4] FAQ CONTEXT (from ChromaDB — existing RAG)                  │
│  ─────────────────────────────────────────────────               │
│  "Relevant FAQ: Tickets99 supports events in Hyderabad,          │
│   Delhi, Mumbai, Bangalore, Jaipur, Chennai, Noida..."           │
│                                                                  │
│                                                                  │
│  [5] CURRENT MESSAGE                                             │
│  ─────────────────────────────────────────────────               │
│  User: "What's the refund policy?"                               │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘

         │
         v

┌─────────────────────────────────────────────────────────────────┐
│  LLM OUTPUT (personalized, context-aware)                        │
│                                                                  │
│  "Vishnu, for your Delegate Pass booking at BELIEVE IT           │
│   Convention — our refund policy allows cancellation up to       │
│   48 hours before the event for a full refund..."                │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

**The LLM knows who Vishnu is, what he's booked before, and what he just asked — without any training.**

---

## Data Flow: Complete Request Lifecycle

```
STEP 1: MESSAGE ARRIVES
━━━━━━━━━━━━━━━━━━━━━━
WhatsApp webhook → phone: 919110360929, text: "Any events in Hyd?"

         │
         v

STEP 2: IDENTIFY USER
━━━━━━━━━━━━━━━━━━━━━━
MongoDB.users.findOne({ phone: "919110360929" })

    ┌─── Found ──────────────────────────────┐
    │  name: "Vishnu Vardhan"                 │
    │  email: "vishnu@example.com"            │
    │  bookings: [{ BELIEVE IT, paid }]       │
    │  last_seen: 2026-02-26                  │
    └─────────────────────────────────────────┘

    If NOT found → call skip_registration API
                 → save result to MongoDB
                 → continue

         │
         v

STEP 3: LOAD CONVERSATION HISTORY
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
MongoDB.conversations.findOne(
    { session_id: "wa_919110360929", is_active: true }
)
    → Returns last 10-20 messages

         │
         v

STEP 4: SEARCH FAQ KNOWLEDGE (existing RAG)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ChromaDB.query("events in Hyderabad", collection="ticket99_knowledge")
    → Returns top 3 matching FAQ chunks

         │
         v

STEP 5: ASSEMBLE PROMPT & CALL LLM
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
prompt = system_prompt
       + user_profile_block       ◄── NEW (from MongoDB)
       + conversation_history     ◄── NEW (from MongoDB)
       + faq_context              ◄── existing (from ChromaDB)
       + current_message

response = ollama.chat(prompt)

         │
         v

STEP 6: SAVE & RESPOND
━━━━━━━━━━━━━━━━━━━━━━
MongoDB.conversations → append user msg + bot response
MongoDB.users → update last_seen, total_messages
Send response → WhatsApp

```

---

## What Replaces What

```
CURRENT (in-memory + JSON files)          FUTURE (MongoDB)
════════════════════════════════          ═══════════════════

conversation_manager.py                   MongoDB: conversations collection
  _sessions dict (in-memory)        →       Persistent, survives restarts
  cleanup_expired()                 →       TTL index auto-expiry
  30-min session timeout            →       Same, but survives server restart

bookings.json                             MongoDB: users.bookings[] array
  Flat JSON file                    →       Per-user, queryable, indexed
  _save_booking()                   →       db.users.update (push to array)

bookings.json (admin)                     MongoDB: bookings collection
  GET /api/bookings                 →       Aggregation queries, filters

wa_user_profile (in session dict)         MongoDB: users collection
  Lost on restart                   →       Permanent user profiles
  _lookup_user_by_phone()           →       Check MongoDB first, then API

No change:
  ChromaDB                          →       ChromaDB (stays as FAQ store)
  FAQs JSON files                   →       FAQs JSON files (ChromaDB source)
  Intent classifier                 →       Intent classifier (unchanged)
```

---

## Why NOT Put Conversations in Vector DB

| Approach | How it works | Problem |
|---|---|---|
| **Conversations in Vector DB** | Embed all past messages, search by similarity | Slow, noisy results. "Hi" matches every greeting ever. Past booking chats pollute FAQ searches. |
| **Conversations in MongoDB + FAQs in Vector DB** | MongoDB = structured recall, ChromaDB = knowledge search | Clean separation. Fast lookups. Each DB does what it's good at. |

**Vector DB is for semantic search across knowledge.**
**MongoDB is for structured storage and fast lookups by user/session.**

Mixing them creates noise. A user asking "what's the refund policy?" would match their own past conversation about refunds instead of the actual refund policy FAQ.

---

## MongoDB Indexes

```javascript
// Users — fast lookup by phone
db.users.createIndex({ "phone": 1 }, { unique: true })

// Conversations — find active session for a phone
db.conversations.createIndex({ "phone": 1, "is_active": 1 })
db.conversations.createIndex({ "session_id": 1 })

// Auto-expire inactive conversations after 24 hours
db.conversations.createIndex(
    { "updated_at": 1 },
    { expireAfterSeconds: 86400 }
)
```

---

## Session Lifecycle

```
User sends first message
         │
         v
    ┌─────────────────┐
    │ MongoDB: users   │──── Exists? ────► Load profile
    │ findOne(phone)   │       │
    └─────────────────┘       No
                              │
                              v
                    Call skip_registration API
                              │
                              v
                    Save to MongoDB users
                              │
         ┌────────────────────┘
         v
    ┌─────────────────────┐
    │ MongoDB: conversations│
    │ Find active session   │──── Exists + recent? ────► Resume session
    │ for this phone        │           │
    └───────────────────────┘           No
                                        │
                                        v
                              Create new conversation doc
                                        │
         ┌──────────────────────────────┘
         v
    Process message (booking flow or RAG chat)
         │
         v
    Save user msg + bot response to conversation doc
    Update user.last_seen
         │
         v
    ┌──────────────────────────────┐
    │ 30 minutes of inactivity?    │
    │                              │
    │  YES → Mark session inactive │
    │        Next message starts   │
    │        a new session         │
    │                              │
    │  NO  → Session stays active  │
    │        Next message appends  │
    └──────────────────────────────┘
```

---

## Implementation Plan

### Phase 1: MongoDB Setup
- Add `motor` (async MongoDB driver) to requirements.txt
- Add `MONGODB_URI` to .env and config.py
- Create `backend/database.py` — connection manager, collections, indexes

### Phase 2: User Store
- Create `backend/user_store.py` — CRUD for users collection
- Modify `_lookup_user_by_phone()` → check MongoDB first, then skip_registration API
- Save user profiles to MongoDB after skip_registration

### Phase 3: Conversation Store
- Modify `conversation_manager.py` → use MongoDB instead of in-memory dict
- Store messages with timestamps, intents, and session grouping
- Session timeout: 30 minutes inactivity → new session

### Phase 4: LLM Context Assembly
- Modify `rag_chain.py` → inject user profile + conversation history into prompt
- User profile block in system prompt
- Last N messages as conversation context

### Phase 5: Booking Integration
- Replace `bookings.json` with MongoDB users.bookings[] array
- Update `_save_booking()` to write to MongoDB
- Update `/api/bookings` endpoint to query MongoDB

---

## File Changes Summary

```
NEW FILES:
  backend/database.py          — MongoDB connection + collections
  backend/user_store.py        — User CRUD (find, create, update)

MODIFIED FILES:
  backend/requirements.txt     — Add motor (async MongoDB driver)
  backend/.env                 — Add MONGODB_URI
  backend/config.py            — Add mongodb_uri setting
  backend/conversation_manager.py — Replace in-memory with MongoDB
  backend/rag_chain.py         — Inject user profile + history into prompt
  backend/whatsapp_handler.py  — Use user_store for lookup, save bookings to DB
  backend/main.py              — Remove bookings.json logic, use MongoDB

NO CHANGE:
  backend/vector_store.py      — ChromaDB stays for FAQ search
  backend/intent_classifier.py — Keyword matching unchanged
  backend/tickets99_api.py     — API client unchanged
  frontend/widgets/*           — Widget code unchanged
```
