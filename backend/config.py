import os
from pathlib import Path
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "phi3:mini"
    app_port: int = 8000
    chroma_db_path: str = str(BASE_DIR / "chroma_db")

    # MongoDB
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "tickets99_chatbot"

    # Events API (Tickets99)
    events_api_url: str = "https://tsecure.tickets99.com/api/event/getalleventlistforweb?lang=en"
    events_api_token: str = ""
    events_api_user_id: str = ""

    # Tickets99 API base URLs
    tickets99_api_base: str = "https://tsecure.tickets99.com"
    tickets99_checkout_base: str = "https://secure.tickets99.com"

    # WhatsApp Business API
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_verify_token: str = "tickets99_whatsapp_verify"
    whatsapp_api_version: str = "v21.0"

    # Razorpay
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""

    # Tickets99 POS/Bot operator credentials (for payment link API)
    t99_company_id: str = "+TM3392YnwayWlQCl0oqDw=="
    t99_my_login_id: str = "OkYS7rtzo69afarWAopIKg=="
    t99_user_login_id: str = "/QJ9j35jT1FYjhNPvP/n5w=="

    # Server public URL (for Razorpay callback / WhatsApp webhook)
    public_base_url: str = ""

    model_config = {"env_file": str(BASE_DIR / ".env"), "extra": "ignore"}


settings = Settings()

BRAND_CONFIGS = {
    "ticket99": {
        "name": "Tickets99",
        "tagline": "India's Premier Event Ticketing Platform",
        "collection": "ticket99_knowledge",
        "prompt_file": str(BASE_DIR / "prompts" / "ticket99_system.txt"),
        "faq_file": str(BASE_DIR / "knowledge" / "ticket99_faqs.json"),
        "docs_dir": str(BASE_DIR / "knowledge" / "ticket99_docs"),
        "support_email": "info@tickets99.com",
        "support_phone": "+91 9652095793",
        "website": "https://www.tickets99.com",
        "primary_color": "#f97316",
        "secondary_color": "#ef4444",
    },
    "eventitans": {
        "name": "Eventitans",
        "tagline": "Full-Service Event Management Platform",
        "collection": "eventitans_knowledge",
        "prompt_file": str(BASE_DIR / "prompts" / "eventitans_system.txt"),
        "faq_file": str(BASE_DIR / "knowledge" / "eventitans_faqs.json"),
        "docs_dir": str(BASE_DIR / "knowledge" / "eventitans_docs"),
        "support_email": "support@eventitans.com",
        "support_phone": "",
        "website": "https://www.eventitans.com",
        "primary_color": "#6366f1",
        "secondary_color": "#8b5cf6",
    },
}

# Intent definitions - migrated from knowledge_base.py keyword lists
# Priority order matters: earlier intents are checked first
INTENT_DEFINITIONS = {
    "greeting": {
        "keywords": [
            "hi", "hello", "hey", "hii", "hiii", "howdy", "namaste",
            "good morning", "good afternoon", "good evening",
            "greetings", "sup", "yo", "heya", "hola", "hy",
        ],
        "priority": 1,
    },
    "chitchat": {
        "keywords": [
            "my name is", "my name's", "i am called", "call me",
            "whats my name", "what's my name", "do you know my name",
            "who am i", "remember my name", "my nave is",
            "how are you", "how r u", "how are u",
            "what is your name", "what's your name", "whats your name",
            "who are you", "are you a bot", "are you human",
            "are you real", "are you ai",
        ],
        "priority": 2,
    },
    "farewell": {
        "keywords": [
            "bye", "goodbye", "see you", "see ya", "cya", "later",
            "gtg", "gotta go", "take care", "good night", "goodnight",
            "bye bye", "byebye",
        ],
        "priority": 3,
    },
    "gratitude": {
        "keywords": [
            "thanks", "thank you", "thank u", "thankyou", "thx", "ty",
            "tysm", "appreciate", "thanks a lot", "thanks so much",
        ],
        "priority": 4,
    },
    "refund": {
        "keywords": ["refund", "money back", "refund policy"],
        "priority": 5,
    },
    "cancel": {
        "keywords": ["cancel", "cancellation"],
        "priority": 6,
    },
    "pricing": {
        "keywords": [
            "price", "pricing", "cost", "fee", "fees", "commission",
            "charge", "charges", "how much", "expensive", "cheap",
            "free", "money", "subscription", "plans", "rate", "rates",
        ],
        "priority": 7,
    },
    "organizer": {
        "keywords": [
            "organize", "organizer", "organiser", "host", "hosting",
            "create event", "sell tickets", "start selling", "my event",
            "list event", "manage event", "event management",
            "event platform", "how to create",
        ],
        "priority": 8,
    },
    "booking": {
        "keywords": [
            "book ticket", "book tickets", "book a ticket", "booking",
            "i want to book", "want to book", "book now", "reserve ticket",
            "reserve tickets", "buy ticket", "buy tickets", "purchase ticket",
            "get ticket", "get tickets", "i need tickets", "i want tickets",
            # Registration phrasing
            "register for event", "register me", "sign me up", "enroll",
            "register for", "registration",
            # Purchase variants
            "purchase tickets", "buy a ticket", "grab tickets", "grab a ticket",
            # Question forms
            "can i book", "how to book", "how do i book", "want to attend",
            # Order phrasing
            "order tickets", "place order", "place an order",
            # Polite forms
            "ticket please", "tickets please", "one ticket",
            # Hindi common
            "book karo", "ticket chahiye", "ticket book", "ticket do",
            "booking karo", "ticket lena",
            # Seat/spot
            "reserve a seat", "reserve seats", "reserve a spot",
            "book a seat", "book a spot",
        ],
        "priority": 9,
    },
    "attendee": {
        "keywords": [
            "find event", "attend", "attending", "upcoming event",
            "events near", "browse event", "looking for event",
            "want to attend", "find tickets", "show me events",
        ],
        "priority": 10,
    },
    "partnership": {
        "keywords": [
            "partner", "partnership", "sponsor", "sponsorship",
            "collaborate", "collaboration", "b2b", "bulk",
            "reseller", "venue partnership", "corporate solutions",
        ],
        "priority": 11,
    },
    "support": {
        "keywords": [
            "support", "help me", "problem", "issue", "complaint",
            "not working", "bug", "error", "something went wrong",
            "broken", "doesnt work", "cant access",
        ],
        "priority": 12,
    },
    "contact": {
        "keywords": [
            "contact", "reach", "call", "phone", "email",
            "whatsapp", "address", "office",
        ],
        "priority": 13,
    },
    "features": {
        "keywords": [
            "feature", "features", "what do you offer",
            "services", "functionality", "capabilities",
        ],
        "priority": 14,
    },
    "about": {
        "keywords": [
            "what is tickets99", "about tickets99", "tell me about tickets99",
            "what does tickets99 do", "about your company", "about your platform",
            "what is eventitans", "about eventitans", "tell me about eventitans",
        ],
        "priority": 15,
    },
    "payment": {
        "keywords": [
            "payment", "pay", "upi", "card", "net banking",
            "stripe", "gpay", "paytm", "payment method",
            "how to pay", "payment options",
        ],
        "priority": 16,
    },
    "checkin": {
        "keywords": [
            "check-in", "checkin", "qr code", "qr",
            "scan", "entry", "barcode",
        ],
        "priority": 17,
    },
    "analytics": {
        "keywords": [
            "analytics", "dashboard", "reports",
            "insights", "statistics",
        ],
        "priority": 18,
    },
    "security": {
        "keywords": [
            "secure", "security", "safe", "trust",
            "reliable", "encryption", "privacy", "data protection",
        ],
        "priority": 19,
    },
    "getting_started": {
        "keywords": [
            "get started", "how to start", "sign up", "register",
            "create account", "onboard", "how do i begin",
            "how do i start", "getting started",
        ],
        "priority": 20,
    },
    "cities": {
        "keywords": [
            "which cities", "what cities", "where do you operate",
            "locations", "which city", "available cities",
            "where are you available", "which places",
            "hyderabad", "delhi", "mumbai", "bangalore", "bengaluru",
            "jaipur", "chennai", "noida",
        ],
        "priority": 21,
    },
    "discount": {
        "keywords": [
            "discount", "promo", "coupon", "offer",
            "early bird", "group discount", "promo code",
        ],
        "priority": 22,
    },
}


if __name__ == "__main__":
    print(f"Settings loaded: {settings}")
    print(f"Brands: {list(BRAND_CONFIGS.keys())}")
    print(f"Intents: {list(INTENT_DEFINITIONS.keys())}")
