"""Conversational ticket booking flow — backend state machine.

The bot collects details step-by-step, queries the real Tickets99 events API,
shows available events, and provides the booking/payment URL on tickets99.com.

Steps: show_events → select_event → ask_tickets → collect_details (dynamic) → confirm → done
"""

import random
import html
from datetime import datetime

from config import settings
import tickets99_api

# ---------------------------------------------------------------------------
# Dynamic fields per event category (from API OptionViewType)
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

# Fallback to "regular" for any unknown OptionViewType
DEFAULT_CATEGORY = "regular"

# Words that cancel the booking flow at any step
CANCEL_WORDS = {"cancel", "stop", "nevermind", "never mind", "quit", "exit", "abort"}

PAGE_SIZE = 5  # events shown per page
MAX_TICKETS = 10

# ---------------------------------------------------------------------------
# Events API — delegated to shared tickets99_api module
# ---------------------------------------------------------------------------

async def fetch_events(
    search: str = "",
    location: str = "^India",
    filter_type: str = "all",
    page: int = 1,
    page_size: int = 100,
) -> list[dict]:
    """Thin wrapper around the shared API client."""
    return await tickets99_api.fetch_events(search, location, filter_type, page, page_size)


# ---------------------------------------------------------------------------
# URL / formatting helpers
# ---------------------------------------------------------------------------

def _build_booking_url(event: dict) -> str:
    """Build the booking URL from UniqueCode or CNAMEURL."""
    cname = (event.get("CNAMEURL") or "").strip()
    if cname:
        return cname
    unique_code = event.get("UniqueCode", "")
    return f"https://www.tickets99.com/{unique_code}"


def _currency(event: dict) -> str:
    """Decode the HTML currency sign (e.g. &#x20B9; → ₹)."""
    raw = event.get("CurrencySign", "")
    try:
        return html.unescape(raw)
    except Exception:
        return event.get("CurrencyCode", "INR")


def _price_display(event: dict) -> str:
    cur = _currency(event)
    mn = event.get("MinAmount", 0)
    mx = event.get("MaxAmount", 0)
    if mn == 0 and mx == 0:
        return "Free"
    if mn == mx:
        return f"{cur}{mn:,.0f}"
    return f"{cur}{mn:,.0f} – {cur}{mx:,.0f}"


def _event_line(idx: int, ev: dict) -> str:
    """One-line summary for the numbered event list."""
    name = ev.get("EventName", "Unnamed Event")
    date = ev.get("FromDate", "")
    time_range = f"{ev.get('StartTime', '')} - {ev.get('EndTime', '')}".strip(" -")
    price = _price_display(ev)
    location = (ev.get("EventLocation") or "Online")[:50]
    category = (ev.get("OptionViewType") or "regular").capitalize()
    line = f"{idx}. {name}\n   {date}"
    if time_range:
        line += f" | {time_range}"
    line += f" | {price}\n   {location} | {category}"
    return line


def _get_fields(category: str) -> list[dict]:
    return CATEGORY_FIELDS.get(category, CATEGORY_FIELDS[DEFAULT_CATEGORY])


def _validate_field(field_type: str, value: str) -> bool:
    value = value.strip()
    if not value:
        return False
    if field_type == "email":
        return "@" in value and "." in value.split("@")[-1]
    if field_type == "phone":
        digits = "".join(c for c in value if c.isdigit())
        return 10 <= len(digits) <= 15
    return True  # text fields just need to be non-empty


def _format_summary(data: dict, event: dict, num_tickets: int) -> str:
    """Pretty-print booking summary."""
    cur = _currency(event)
    price = event.get("MinAmount", 0)
    total = price * num_tickets

    lines = [
        "Here's your booking summary:",
        "─" * 35,
        f"Event: {event.get('EventName', '')}",
        f"Date: {event.get('FromDate', '')} | {event.get('StartTime', '')} - {event.get('EndTime', '')}",
    ]
    if total > 0:
        lines.append(f"Tickets: {num_tickets} × {cur}{price:,.0f} = {cur}{total:,.0f}")
    else:
        lines.append(f"Tickets: {num_tickets} (Free)")

    for field in _get_fields(data.get("_category", DEFAULT_CATEGORY)):
        val = data.get(field["key"], "")
        if val:
            label = field["key"].replace("_", " ").title()
            lines.append(f"{label}: {val}")

    lines.append("─" * 35)
    lines.append("Shall I proceed? (Yes / No)")
    return "\n".join(lines)


def _generate_ref() -> str:
    return f"TKT-{random.randint(1000, 9999)}"


# ---------------------------------------------------------------------------
# Public API — called from main.py
# ---------------------------------------------------------------------------

async def start_booking(session: dict, brand: str) -> dict:
    """Initialize booking state and fetch events. Returns first page."""
    events = await fetch_events()

    if not events:
        return {
            "message": "I'd love to help you book tickets, but I couldn't fetch the event list right now. Please try again later or browse events at https://www.tickets99.com",
            "completed": False,
        }

    session["booking_state"] = {
        "active": True,
        "step": "select_event",
        "events": events,
        "page": 0,
        "selected_event": None,
        "category": DEFAULT_CATEGORY,
        "field_index": 0,
        "data": {},
        "num_tickets": 1,
    }

    return {
        "message": _events_page_message(events, page=0),
        "completed": False,
    }


def _events_page_message(events: list[dict], page: int) -> str:
    start = page * PAGE_SIZE
    end = min(start + PAGE_SIZE, len(events))
    page_events = events[start:end]

    lines = ["I'd love to help you book tickets! Here are some available events:\n"]
    for i, ev in enumerate(page_events, start=start + 1):
        lines.append(_event_line(i, ev))
        lines.append("")

    total = len(events)
    lines.append(f"(Showing {start + 1}-{end} of {total} events.)")
    if end < total:
        lines.append('Type "more" to see more, or enter a number to select an event.')
    else:
        lines.append("Enter a number to select an event.")

    return "\n".join(lines)


async def handle_booking_step(session: dict, user_input: str, brand: str) -> dict:
    """Process the current booking step. Returns message + completion status."""
    state = session["booking_state"]
    text = user_input.strip()
    lower = text.lower()

    # Cancel check
    if lower in CANCEL_WORDS:
        return {"message": cancel_booking(session), "completed": True, "booking_url": None, "data": None}

    step = state["step"]

    # --- select_event ---
    if step == "select_event":
        if lower == "more":
            state["page"] += 1
            max_page = (len(state["events"]) - 1) // PAGE_SIZE
            if state["page"] > max_page:
                state["page"] = max_page
            return {
                "message": _events_page_message(state["events"], state["page"]),
                "completed": False,
                "booking_url": None,
                "data": None,
            }

        # Try to parse event number
        try:
            idx = int(text)
        except ValueError:
            return {
                "message": "Please enter a valid event number from the list, or type \"more\" to see more events.",
                "completed": False,
                "booking_url": None,
                "data": None,
            }

        if idx < 1 or idx > len(state["events"]):
            return {
                "message": f"Please pick a number between 1 and {len(state['events'])}.",
                "completed": False,
                "booking_url": None,
                "data": None,
            }

        event = state["events"][idx - 1]
        state["selected_event"] = event
        category = (event.get("OptionViewType") or DEFAULT_CATEGORY).lower()
        if category not in CATEGORY_FIELDS:
            category = DEFAULT_CATEGORY
        state["category"] = category
        state["data"]["_category"] = category
        state["step"] = "ask_tickets"

        return {
            "message": f"Great choice — {event.get('EventName', 'this event')}! How many tickets would you like? (1-{MAX_TICKETS})",
            "completed": False,
            "booking_url": None,
            "data": None,
        }

    # --- ask_tickets ---
    if step == "ask_tickets":
        try:
            num = int(text)
        except ValueError:
            return {
                "message": f"Please enter a number between 1 and {MAX_TICKETS}.",
                "completed": False,
                "booking_url": None,
                "data": None,
            }

        if num < 1 or num > MAX_TICKETS:
            return {
                "message": f"Please choose between 1 and {MAX_TICKETS} tickets.",
                "completed": False,
                "booking_url": None,
                "data": None,
            }

        state["num_tickets"] = num
        state["step"] = "collect_details"
        state["field_index"] = 0

        fields = _get_fields(state["category"])
        category_label = state["category"].capitalize()
        intro = f"Since this is a {category_label} event, I'll need a few details.\n" if state["category"] != "regular" else ""
        first_prompt = fields[0]["prompt"]

        return {
            "message": f"{intro}{first_prompt}",
            "completed": False,
            "booking_url": None,
            "data": None,
        }

    # --- collect_details ---
    if step == "collect_details":
        fields = _get_fields(state["category"])
        fi = state["field_index"]
        current_field = fields[fi]

        # Validate
        if not _validate_field(current_field["type"], text):
            hints = {
                "email": "Please enter a valid email address (e.g. name@example.com).",
                "phone": "Please enter a valid phone number (10-15 digits).",
            }
            return {
                "message": hints.get(current_field["type"], "That doesn't look right. Please try again."),
                "completed": False,
                "booking_url": None,
                "data": None,
            }

        state["data"][current_field["key"]] = text.strip()
        fi += 1
        state["field_index"] = fi

        if fi < len(fields):
            # Ask next field
            return {
                "message": fields[fi]["prompt"],
                "completed": False,
                "booking_url": None,
                "data": None,
            }

        # All fields collected → show summary
        state["step"] = "confirm"
        summary = _format_summary(state["data"], state["selected_event"], state["num_tickets"])
        return {
            "message": summary,
            "completed": False,
            "booking_url": None,
            "data": None,
        }

    # --- confirm ---
    if step == "confirm":
        if lower in ("yes", "y", "yeah", "yep", "sure", "ok", "okay", "confirm", "proceed"):
            event = state["selected_event"]
            booking_url = _build_booking_url(event)
            ref = _generate_ref()

            booking_data = {
                "reference": ref,
                "event_id": event.get("EventId"),
                "event_name": event.get("EventName"),
                "num_tickets": state["num_tickets"],
                "details": {k: v for k, v in state["data"].items() if not k.startswith("_")},
                "booking_url": booking_url,
                "brand": brand,
                "timestamp": datetime.now().isoformat(),
            }

            email = state["data"].get("email", "")
            msg = (
                f"Awesome! Complete your payment here:\n{booking_url}\n\n"
                + (f"Once payment is done, you'll receive a confirmation on {email}.\n" if email else "")
                + f"Booking Reference: {ref}"
            )

            # Clear booking state
            session.pop("booking_state", None)

            return {
                "message": msg,
                "completed": True,
                "booking_url": booking_url,
                "data": booking_data,
            }

        if lower in ("no", "n", "nah", "nope"):
            return {"message": cancel_booking(session), "completed": True, "booking_url": None, "data": None}

        return {
            "message": "Please reply Yes to confirm or No to cancel.",
            "completed": False,
            "booking_url": None,
            "data": None,
        }

    # Unknown step — shouldn't happen
    session.pop("booking_state", None)
    return {
        "message": "Something went wrong with the booking. Let's start over — just say \"book tickets\" again!",
        "completed": True,
        "booking_url": None,
        "data": None,
    }


def cancel_booking(session: dict) -> str:
    """Clear booking state and return cancellation message."""
    session.pop("booking_state", None)
    return "Booking cancelled. No worries — feel free to ask me anything else!"
