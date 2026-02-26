"""User store — MongoDB CRUD for user profiles.

Each user is identified by phone number (WhatsApp ID).
On first contact, we call skip_registration API and cache the result here.
Subsequent messages hit MongoDB directly — no API call needed.
"""

from datetime import datetime, timezone

from database import get_db
import tickets99_api


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def find_by_phone(phone: str) -> dict | None:
    """Find a user by phone number. Returns None if not found."""
    db = get_db()
    user = await db.users.find_one({"phone": phone})
    if user:
        user["_id"] = str(user["_id"])  # ObjectId → str for JSON compat
    return user


async def upsert_from_api(phone: str, api_data: dict) -> dict:
    """Create or update a user from skip_registration API response.

    Called when a user is first seen or when we get fresh data from the API.
    """
    api_name = f"{(api_data.get('Name') or '')} {(api_data.get('lastname') or '')}".strip()
    name_parts = api_name.split(None, 1)
    first_name = name_parts[0] if name_parts else ""
    last_name = name_parts[1] if len(name_parts) > 1 else ""

    update_fields = {
        "phone": phone,
        "name": api_name,
        "first_name": first_name,
        "last_name": last_name,
        "email": (api_data.get("EmailId") or "").strip(),
        "company": (api_data.get("CompanyName") or "").strip(),
        "designation": (api_data.get("JobTitle") or "").strip(),
        "login_id": str(api_data.get("LoginId", "")),
        "company_contact_id": str(api_data.get("CompanyContactId", "")),
        "is_returning": True,
        "last_seen": _now(),
    }

    db = get_db()
    result = await db.users.update_one(
        {"phone": phone},
        {
            "$set": update_fields,
            "$setOnInsert": {
                "first_seen": _now(),
                "total_messages": 0,
                "channel": "whatsapp",
                "bookings": [],
            },
        },
        upsert=True,
    )

    if result.upserted_id:
        print(f"  [UserStore] Created user: {api_name} ({phone})")
    else:
        print(f"  [UserStore] Updated user: {api_name} ({phone})")

    return await find_by_phone(phone)


async def create_new_user(phone: str) -> dict:
    """Create a minimal user record for a phone number not found in the API."""
    db = get_db()
    await db.users.update_one(
        {"phone": phone},
        {
            "$setOnInsert": {
                "phone": phone,
                "name": "",
                "first_name": "",
                "last_name": "",
                "email": "",
                "company": "",
                "designation": "",
                "login_id": "",
                "company_contact_id": "",
                "is_returning": False,
                "first_seen": _now(),
                "last_seen": _now(),
                "total_messages": 0,
                "channel": "whatsapp",
                "bookings": [],
            },
        },
        upsert=True,
    )
    return await find_by_phone(phone)


async def identify_user(phone: str) -> dict | None:
    """Main entry point: find user in MongoDB, or call skip_registration API.

    Returns user dict if found/created, None if API also fails.
    """
    # Check MongoDB first
    user = await find_by_phone(phone)
    if user and user.get("name"):
        # Update last_seen
        db = get_db()
        await db.users.update_one(
            {"phone": phone},
            {"$set": {"last_seen": _now()}},
        )
        return user

    # Not in MongoDB — call skip_registration API
    stripped = phone[2:] if phone.startswith("91") and len(phone) > 10 else phone
    try:
        reg = await tickets99_api.skip_registration(stripped)
        if reg and not reg.get("IsNewUser", True) and reg.get("StatusId") == 2:
            api_name = f"{(reg.get('Name') or '')} {(reg.get('lastname') or '')}".strip()
            if api_name:
                return await upsert_from_api(phone, reg)
    except Exception as e:
        print(f"  [UserStore] skip_registration error: {e}")

    # API returned nothing — create minimal record
    if not user:
        return await create_new_user(phone)
    return user


async def update_last_seen(phone: str) -> None:
    """Bump last_seen timestamp and increment message count."""
    db = get_db()
    await db.users.update_one(
        {"phone": phone},
        {"$set": {"last_seen": _now()}, "$inc": {"total_messages": 1}},
    )


async def add_booking(phone: str, booking: dict) -> None:
    """Append a booking to the user's bookings array and bookings collection."""
    db = get_db()
    booking["booked_at"] = _now().isoformat()

    # Add to user's embedded bookings array
    await db.users.update_one(
        {"phone": phone},
        {"$push": {"bookings": booking}},
    )

    # Also store in standalone bookings collection (for admin queries)
    booking["phone"] = phone
    await db.bookings.insert_one(booking)
    print(f"  [UserStore] Booking saved for {phone}: {booking.get('order_id', '?')}")


async def update_user_details(phone: str, details: dict) -> None:
    """Update user profile fields (e.g. after collecting details in booking flow)."""
    db = get_db()
    update = {}
    if details.get("name"):
        update["name"] = details["name"]
        parts = details["name"].split(None, 1)
        update["first_name"] = parts[0]
        update["last_name"] = parts[1] if len(parts) > 1 else ""
    if details.get("email"):
        update["email"] = details["email"]
    if details.get("company"):
        update["company"] = details["company"]
    if details.get("designation"):
        update["designation"] = details["designation"]

    if update:
        update["last_seen"] = _now()
        await db.users.update_one({"phone": phone}, {"$set": update})


def build_profile_context(user: dict) -> str:
    """Build a text block summarizing the user for injection into LLM prompt."""
    if not user or not user.get("name"):
        return ""

    lines = [f"Name: {user['name']}"]
    if user.get("email"):
        lines.append(f"Email: {user['email']}")
    if user.get("company"):
        lines.append(f"Company: {user['company']}")
    if user.get("designation"):
        lines.append(f"Role: {user['designation']}")

    returning = "Yes" if user.get("is_returning") else "No"
    lines.append(f"Returning user: {returning}")

    bookings = user.get("bookings", [])
    if bookings:
        lines.append(f"Past bookings ({len(bookings)}):")
        for b in bookings[-3:]:  # Show last 3
            event = b.get("event_name", "Unknown")
            ticket = b.get("ticket_name", "Ticket")
            status = b.get("payment_status", b.get("status", ""))
            lines.append(f"  - {event} ({ticket}, {status})")

    total = user.get("total_messages", 0)
    if total:
        lines.append(f"Total interactions: {total} messages")

    return "\n".join(lines)
