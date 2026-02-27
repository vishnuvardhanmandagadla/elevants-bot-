"""In-memory TTL cache for live event data + event-inquiry detection + LLM formatter.

Caches the result of tickets99_api.fetch_events() for 10 minutes so that
multiple event inquiries don't hammer the API.  On API failure the stale
cache is kept (never wiped).
"""

import re
import time

import tickets99_api

# ---------------------------------------------------------------------------
# TTL Cache
# ---------------------------------------------------------------------------

_TTL = 600  # 10 minutes
_cache: dict = {"events": [], "fetched_at": 0.0}


async def get_cached_events() -> list[dict]:
    """Return cached events, refreshing from API when stale."""
    now = time.time()
    if _cache["events"] and (now - _cache["fetched_at"]) < _TTL:
        print("  [EVENT-CACHE] Serving from cache "
              f"({len(_cache['events'])} events, "
              f"age {int(now - _cache['fetched_at'])}s)")
        return _cache["events"]

    # Cache miss or stale — fetch fresh data
    print("  [EVENT-CACHE] Cache miss/stale — fetching from API...")
    try:
        events = await tickets99_api.fetch_events()
        if events:
            _cache["events"] = events
            _cache["fetched_at"] = time.time()
            print(f"  [EVENT-CACHE] Cached {len(events)} events")
        else:
            print("  [EVENT-CACHE] API returned empty — keeping stale cache")
    except Exception as e:
        print(f"  [EVENT-CACHE] API error — keeping stale cache: {e}")

    return _cache["events"]


# ---------------------------------------------------------------------------
# Event Inquiry Detection
# ---------------------------------------------------------------------------

_INQUIRY_PATTERNS = [
    # ── Direct "events" questions ──
    r"\b(?:what|which|any|show|list|tell|get|give|see|view|check|find|suggest|recommend)\b.{0,25}\bevents?\b",
    r"\bevents?\b.{0,25}\b(?:happening|going on|available|running|nearby|near me|around me|in my area|close to me|this week|this month|this weekend|today|tomorrow|tonight|right now|currently|soon|coming up|scheduled|planned|listed|open)\b",
    r"\b(?:current|upcoming|live|running|latest|new|recent|trending|popular|top|best|hot|featured|recommended|ongoing|active|scheduled|next)\b.{0,15}\bevents?\b",

    # ── Event-type inquiries (concerts, shows, etc.) ──
    r"\b(?:concerts?|shows?|festivals?|workshops?|conferences?|expos?|exhibitions?|meetups?|gigs?|performances?|matches?|tournaments?|marathons?|stand[- ]?up|comedy|music|dance|theater|theatre|sports?|games?|seminars?|webinars?|hackathons?|fairs?|carnivals?|parties|party|jam sessions?|open mic)\b.{0,20}\b(?:happening|available|near|in|at|this|today|tomorrow|tonight|coming|going|around|upcoming|scheduled|any|where|when|which)\b",
    r"\b(?:any|are there|is there|find|show|looking for|search|want)\b.{0,20}\b(?:concerts?|shows?|festivals?|workshops?|conferences?|expos?|exhibitions?|meetups?|gigs?|performances?|stand[- ]?up|comedy|music|dance|theater|theatre|sports?|seminars?|hackathons?|fairs?|carnivals?|parties|party|open mic)\b",

    # ── "What's happening" / casual phrasing ──
    r"\bwhat'?s?\s+(?:on|happening|going on|popping|cooking|up|the plan|the scene|the vibe)\b",
    r"\banything\s+(?:happening|going on|fun|interesting|cool|exciting|good|special)\b",
    r"\b(?:something|anything)\s+(?:fun|interesting|exciting|cool|entertaining|good)\s+(?:to do|to see|to watch|to attend|to go to|today|tonight|this week|this weekend|this month|near|around|in)\b",
    r"\b(?:what|where)\s+(?:can i|should i|to)\s+(?:do|go|attend|visit|watch|see|check out|explore)\b",
    r"\b(?:plans?|things?|stuff|activities|options?|ideas?)\b.{0,15}\b(?:to do|to see|to watch|for today|for tonight|for weekend|this week|this month|near|around|in)\b",
    r"\b(?:bored|free time|nothing to do|what to do|looking for fun|need plans|weekend plans)\b",

    # ── Browse / explore / discover ──
    r"\bshow\s+me\s+(?:events?|concerts?|shows?|what's happening|what's on|what's available)\b",
    r"\b(?:browse|explore|discover|search|look up|check out|look at|see)\s+(?:events?|concerts?|shows?|listings?|what's on|what's available)\b",
    r"\b(?:display|pull up|bring up|open|load)\s+(?:events?|listings?|shows?)\b",

    # ── Location-based ──
    r"\bevents?\s+(?:near|in|at|around|across|from)\b",
    r"\b(?:near me|around me|close by|in my city|in my area|nearby)\b.{0,15}\bevents?\b",
    r"\b(?:hyderabad|delhi|mumbai|bangalore|bengaluru|jaipur|chennai|noida|pune|kolkata|goa|ahmedabad)\b.{0,15}\bevents?\b",
    r"\bevents?\b.{0,15}\b(?:hyderabad|delhi|mumbai|bangalore|bengaluru|jaipur|chennai|noida|pune|kolkata|goa|ahmedabad)\b",

    # ── Time-based ──
    r"\b(?:today|tonight|tomorrow|this week|next week|this weekend|next weekend|this month|next month|this friday|this saturday|this sunday)\b.{0,15}\b(?:events?|shows?|concerts?|happening|going on|anything)\b",
    r"\b(?:events?|shows?|concerts?|anything|something)\b.{0,15}\b(?:today|tonight|tomorrow|this week|next week|this weekend|next weekend|this month|next month)\b",

    # ── Price-related event browsing ──
    r"\b(?:free|cheap|affordable|budget|low cost|under \d+|below \d+)\b.{0,15}\bevents?\b",
    r"\bevents?\b.{0,15}\b(?:free|cheap|affordable|under \d+|below \d+)\b",

    # ── Conversational / indirect ──
    r"\b(?:i want to|i wanna|i'd like to|want to|wanna|looking to|hoping to|wish to|plan to|planning to|like to|love to)\b.{0,15}\b(?:go out|go somewhere|do something|attend something|watch something|see something|have fun|enjoy|chill|hangout|hang out)\b",
    r"\b(?:take me|guide me|help me find|help me choose|suggest me|recommend me)\b.{0,15}\b(?:events?|shows?|concerts?|something|anything)\b",
    r"\b(?:where can i go|where should i go|where to go|what should i do|what can i do)\b",
    r"\b(?:entertain me|surprise me|what do you have|what do you suggest|what do you recommend|any suggestions|any recommendations)\b",

    # ── "Details" / "info" about events in general ──
    r"\b(?:details?|info|information|more about|tell me about|know about|learn about)\b.{0,15}\b(?:events?|shows?|concerts?|upcoming|available|current|live)\b",
    r"\bevents?\b.{0,15}\b(?:details?|info|information|description|lineup|schedule|timings?|venue)\b",

    # ── Hindi / Hinglish ──
    r"\bkya\s+events?\s+hai",
    r"\bevents?\s+dikhao\b",
    r"\bkaunse\s+events?\b",
    r"\bevents?\s+(?:batao|bolo|btao|dikhado|dikha do)\b",
    r"\b(?:batao|bolo|btao|dikhao|dikha do)\b.{0,15}\bevents?\b",
    r"\bkoi\s+(?:events?|show|concert|program)\b",
    r"\b(?:aaj|kal|is hafte|is weekend|is mahine)\b.{0,15}\b(?:events?|kya hai|kya ho raha|kuch ho raha)\b",
    r"\bkuch\s+(?:ho raha|chal raha|events?|dekhna|karna)\b",
    r"\b(?:mujhe|humko|hume|humein)\b.{0,15}\b(?:events?\s+(?:dikhao|batao|chahiye)|dekhna hai)\b",
    r"\bevents?\s+(?:ka list|ki list|chahiye|dekhna|dekhne)\b",
    r"\b(?:kahin|kahi)\s+(?:chalte|chale|jaate|jaye|ghoomne)\b",
    r"\b(?:plans?\s+batao|kya kare|kya karein|kahan jaye|kahan chale)\b",

    # ── Telugu (Hyderabad user base) ──
    r"\b(?:events?\s+(?:enti|cheppandi|chupinchandi|undaya)|emi\s+events?)\b",

    # ── Common typos / misspellings ──
    r"\b(?:evnts?|evnets?|evets?|evenst|evetns?|evants?)\b",
]
_INQUIRY_RE = re.compile("|".join(_INQUIRY_PATTERNS), re.IGNORECASE)


def is_event_inquiry(text: str) -> bool:
    """Return True if the message is asking about available events."""
    return bool(_INQUIRY_RE.search(text))


# ---------------------------------------------------------------------------
# LLM Formatter
# ---------------------------------------------------------------------------

def format_events_for_llm(events: list[dict], max_events: int = 15) -> str:
    """Format events into a numbered text block for LLM context injection."""
    if not events:
        return ""

    lines = []
    for i, ev in enumerate(events[:max_events], 1):
        name = ev.get("EventTitle", ev.get("EventName", "Untitled"))
        date = ev.get("EventDate", ev.get("StartDate", ""))
        time_str = ev.get("EventTime", ev.get("StartTime", ""))
        location = ev.get("EventVenue", ev.get("Location", ""))
        city = ev.get("City", "")

        price = ev.get("TicketPrice", ev.get("MinPrice", ""))
        symbol = tickets99_api.currency_symbol(ev)

        venue = f"{location}, {city}" if location and city else (location or city or "Online")
        date_time = f"{date}, {time_str}" if date and time_str else (date or time_str or "TBA")

        price_str = f"{symbol}{price}" if price else "Free / See details"

        lines.append(f"{i}. {name} — {date_time} — {venue} — {price_str}")

    result = "\n".join(lines)
    if len(events) > max_events:
        result += f"\n\n... and {len(events) - max_events} more events. Visit https://www.tickets99.com for the full list."

    return result
