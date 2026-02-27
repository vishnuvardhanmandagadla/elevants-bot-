"""Centralized Tickets99 API client.

Wraps all Tickets99 API endpoints for use by both the web widget
booking handler and the WhatsApp booking handler.

Two base URLs:
  - tsecure.tickets99.com  — Main API (events, tickets, auth, cart)
  - secure.tickets99.com   — Checkout server (payment, orders)
"""

import html as html_mod
import time
import uuid

import httpx

from config import settings

# ---------------------------------------------------------------------------
# Shared HTTP client
# ---------------------------------------------------------------------------

_client: httpx.AsyncClient | None = None


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            timeout=httpx.Timeout(connect=10, read=30, write=10, pool=10),
        )
    return _client


def _api_base() -> str:
    return settings.tickets99_api_base.rstrip("/")


def _checkout_base() -> str:
    return settings.tickets99_checkout_base.rstrip("/")


def _auth_headers(token: str, login_id: str = "", company_id: str = "") -> dict:
    """Build common auth headers."""
    h: dict[str, str] = {"Authorization": f"bearer {token}"}
    if login_id:
        h["userloginid"] = login_id
    if company_id:
        h["companyid"] = company_id
    return h


# ---------------------------------------------------------------------------
# Server-level token manager (auto-refresh on 401)
# ---------------------------------------------------------------------------

_server_token: dict = {
    "access_token": "",
    "login_id": "",
    "expires_at": 0.0,
}


async def _refresh_server_token() -> str:
    """Refresh the server-level API token using POS credentials."""
    login_id = settings.t99_my_login_id
    login_key = settings.t99_user_login_id
    if not login_id or not login_key:
        print("  [T99-TOKEN] No POS credentials configured — cannot refresh")
        return ""
    try:
        result = await get_auth_token(login_id, login_key)
        token = result.get("access_token", "")
        if token:
            _server_token["access_token"] = token
            _server_token["login_id"] = result.get("LoginId", login_id)
            # Refresh every 50 minutes (tokens typically last ~60 min)
            _server_token["expires_at"] = time.time() + 50 * 60
            print("  [T99-TOKEN] Server token refreshed successfully")
            return token
        print(f"  [T99-TOKEN] Refresh failed — no access_token in response")
    except Exception as e:
        print(f"  [T99-TOKEN] Refresh error: {e}")
    return ""


async def get_server_token() -> str:
    """Get a valid server-level token, refreshing if expired."""
    # Use .env token if still valid (first-run bootstrap)
    if not _server_token["access_token"]:
        if settings.events_api_token:
            _server_token["access_token"] = settings.events_api_token
            _server_token["login_id"] = settings.events_api_user_id
            # Assume .env token is valid for 10 min from startup
            _server_token["expires_at"] = time.time() + 10 * 60
            return settings.events_api_token
        # No .env token — try to get one from POS credentials
        return await _refresh_server_token()

    # Check if token is near expiry
    if time.time() >= _server_token["expires_at"]:
        refreshed = await _refresh_server_token()
        if refreshed:
            return refreshed
        # Refresh failed — return stale token (may still work)
        return _server_token["access_token"]

    return _server_token["access_token"]


def get_server_login_id() -> str:
    """Get the login ID associated with the current server token."""
    return _server_token.get("login_id", "") or settings.events_api_user_id


# ---------------------------------------------------------------------------
# 1. Event Listing  (existing — moved from booking_handler.py)
# ---------------------------------------------------------------------------

async def fetch_events(
    search: str = "",
    location: str = "^India",
    filter_type: str = "all",
    page: int = 1,
    page_size: int = 100,
) -> list[dict]:
    """Call the Tickets99 events listing API.  Returns list of event dicts.
    Uses the auto-refreshing server token.
    """
    token = await get_server_token()
    user_id = get_server_login_id()

    if not token:
        print("  [T99-API] No token available — returning empty list")
        return []

    try:
        client = _get_client()
        resp = await client.post(
            f"{_api_base()}/api/event/getalleventlistforweb?lang=en",
            headers={
                "Authorization": f"bearer {token}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={
                "Eventtype": "0",
                "SearchBox": search,
                "location": location,
                "Filtertype": filter_type,
                "PageNumber": str(page),
                "PageSize": str(page_size),
                "SortBy": "0",
                "Userloginid": user_id,
                "IsFromMobile": "true",
            },
        )

        # Token expired — try refresh and retry once
        if resp.status_code == 401:
            print("  [T99-API] 401 — refreshing server token and retrying")
            token = await _refresh_server_token()
            if token:
                resp = await client.post(
                    f"{_api_base()}/api/event/getalleventlistforweb?lang=en",
                    headers={
                        "Authorization": f"bearer {token}",
                        "Content-Type": "application/x-www-form-urlencoded",
                    },
                    data={
                        "Eventtype": "0",
                        "SearchBox": search,
                        "location": location,
                        "Filtertype": filter_type,
                        "PageNumber": str(page),
                        "PageSize": str(page_size),
                        "SortBy": "0",
                        "Userloginid": get_server_login_id(),
                        "IsFromMobile": "true",
                    },
                )

        resp.raise_for_status()
        data = resp.json()
        events = data.get("GetAllEventsList", [])
        print(f"  [T99-API] Fetched {len(events)} events")
        return events
    except Exception as e:
        print(f"  [T99-API] fetch_events error: {e}")
        return []


# ---------------------------------------------------------------------------
# 2. Event Overview
# ---------------------------------------------------------------------------

async def get_event_overview(
    encrypted_event_id: str,
    token: str,
    login_id: str = "",
    company_id: str = "",
) -> dict | None:
    """Get full event details including IsRecurringEvent flag."""
    try:
        client = _get_client()
        headers = _auth_headers(token, login_id, company_id)
        resp = await client.get(
            f"{_api_base()}/api/event/geteventoverviewbyeventid",
            params={"eventid": encrypted_event_id, "userloginid": login_id},
            headers=headers,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"  [T99-API] get_event_overview error: {e}")
        return None


# ---------------------------------------------------------------------------
# 3. Recurring Event Dates / Timeslots
# ---------------------------------------------------------------------------

async def get_recurring_dates(
    encrypted_event_id: str,
    token: str,
    login_id: str = "",
    company_id: str = "",
) -> list[dict]:
    """Get recurring dates + timeslots.  Each entry has EncryptedSubEventId."""
    try:
        client = _get_client()
        headers = _auth_headers(token, login_id, company_id)
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        resp = await client.post(
            f"{_api_base()}/api/event/getreccuringeventdates",
            headers=headers,
            data={"EventId": encrypted_event_id, "from": "purchase"},
        )
        resp.raise_for_status()
        data = resp.json()
        print(f"  [T99-API] get_recurring_dates raw response type={type(data).__name__}")
        if isinstance(data, list) and data:
            print(f"  [T99-API] get_recurring_dates first entry keys: {list(data[0].keys())}")
            print(f"  [T99-API] get_recurring_dates first entry: {data[0]}")
        elif isinstance(data, dict):
            print(f"  [T99-API] get_recurring_dates dict keys: {list(data.keys())}")
        # API returns a flat array of slot dicts directly
        if isinstance(data, list):
            return data
        # Fallback: maybe nested under a key
        return data.get("RecurrenceSchedules", data.get("RecurringEventList", []))
    except Exception as e:
        print(f"  [T99-API] get_recurring_dates error: {e}")
        return []


# ---------------------------------------------------------------------------
# 4. Ticket Details
# ---------------------------------------------------------------------------

async def get_ticket_details(
    encrypted_event_id: str,
    token: str,
    login_id: str = "",
    company_id: str = "",
    sub_event_id: str = "0",
    currency: str = "INR",
) -> list[dict]:
    """Get ticket types, prices, availability."""
    try:
        client = _get_client()
        headers = _auth_headers(token, login_id, company_id)
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        form_data = {
            "EventID": encrypted_event_id,
            "encrypteventid": encrypted_event_id,
            "SubEventId": sub_event_id,
            "Currency": currency,
            "LoginId": login_id,
        }
        print(f"  [T99-API] get_ticket_details request: {form_data}")
        resp = await client.post(
            f"{_api_base()}/api/master/Getticketdetailsbyeventid",
            headers=headers,
            data=form_data,
        )
        resp.raise_for_status()
        data = resp.json()
        # API may nest tickets under categories or return flat list
        if isinstance(data, list):
            return data
        return data.get("GetTicketByEventId", data.get("Tickets", []))
    except httpx.HTTPStatusError as e:
        print(f"  [T99-API] get_ticket_details HTTP {e.response.status_code}: {e.response.text[:500]}")
        return []
    except Exception as e:
        print(f"  [T99-API] get_ticket_details error: {e}")
        return []


# ---------------------------------------------------------------------------
# 5. OTP — Send
# ---------------------------------------------------------------------------

async def send_otp(phone: str, country_code_name: str = "in") -> dict:
    """Send OTP to a phone number.  No auth required."""
    try:
        client = _get_client()
        resp = await client.post(
            f"{_api_base()}/api/account/companyregistration?lang=en",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "UserName": "",
                "LastName": "",
                "CompanyName": "",
                "EmailId": "",
                "ContactNumber": phone,
                "CountryCodeName": country_code_name,
                "Password": "",
                "FEIN": "",
                "Website": "",
                "IPAddress": "",
                "Location": "",
                "Browser": "",
                "Latitude": "",
                "Longitude": "",
                "CountryName": "",
                "PackageId": "100",
                "ReferralCode": "",
                "WebProjectId": "3",
                "InSurvey": "0",
                "Org_company_Id": "",
            },
        )
        data = resp.json()
        print(f"  [T99-API] send_otp response: {data}")
        return data
    except Exception as e:
        print(f"  [T99-API] send_otp error: {e}")
        return {"StatusId": 0, "StatusMessage": str(e)}


# ---------------------------------------------------------------------------
# 6. OTP — Verify  (returns LoginKey = bearer token)
# ---------------------------------------------------------------------------

async def verify_otp(
    registration_id: str, random_key: str, otp: str, is_new_user: bool = False,
) -> dict:
    """Verify OTP.  On success returns LoginKey, LoginId, CompanyId."""
    try:
        client = _get_client()
        resp = await client.post(
            f"{_api_base()}/api/account/verifycompanyverificationcode?lang=en",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "RegistrationId": registration_id,
                "RandomKey": random_key,
                "VerificationCode": otp,
                "IsNewUser": str(is_new_user).lower(),
                "WebProjectId": "3",
            },
        )
        data = resp.json()
        print(f"  [T99-API] verify_otp response: StatusId={data.get('StatusId')}")
        return data
    except Exception as e:
        print(f"  [T99-API] verify_otp error: {e}")
        return {}


# ---------------------------------------------------------------------------
# 6b. Auth Token  (LoginId + LoginKey → bearer access_token)
# ---------------------------------------------------------------------------

async def get_auth_token(login_id: str, login_key: str) -> dict:
    """Exchange LoginId + LoginKey for a bearer access_token."""
    try:
        client = _get_client()
        resp = await client.post(
            f"{_api_base()}/token?lang=en",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "username": login_id,
                "password": login_key,
                "grant_type": "password",
                "ipaddress": "",
                "latitude": "",
                "longitude": "",
                "city": "",
                "state": "",
                "country": "",
                "browser": "",
                "zipcode": "",
                "usertype": "appuser",
                "isfbuser": "false",
                "DeviceUUID": "",
                "DeviceType": "web",
                "ProductId": "3",
                "Org_company_Id": "",
            },
        )
        data = resp.json()
        print(f"  [T99-API] get_auth_token: got token={bool(data.get('access_token'))}")
        return data
    except Exception as e:
        print(f"  [T99-API] get_auth_token error: {e}")
        return {}


# ---------------------------------------------------------------------------
# 7. Save Cart
# ---------------------------------------------------------------------------

async def save_cart(
    token: str,
    login_id: str,
    company_id: str,
    event_id: str,
    sub_event_id: str = "0",
    cart_items: list[dict] | None = None,
) -> dict:
    """Create a server-side cart.  Returns session_id + checkout_url.

    cart_items: list of dicts with keys item_id, item_type (2=ticket),
                quantity, price, total.
    """
    try:
        client = _get_client()
        headers = _auth_headers(token, login_id, company_id)
        headers["Content-Type"] = "application/x-www-form-urlencoded"

        # Build indexed form data for cart items
        form: dict[str, str] = {
            "event_id": event_id,
            "sub_event_id": sub_event_id,
            "session_id": "0",
        }
        for i, item in enumerate(cart_items or []):
            prefix = f"cart_items[{i}]"
            form[f"{prefix}[item_id]"] = str(item.get("item_id", ""))
            form[f"{prefix}[item_type]"] = str(item.get("item_type", 2))
            form[f"{prefix}[quantity]"] = str(item.get("quantity", 1))
            form[f"{prefix}[price]"] = str(item.get("price", 0))
            form[f"{prefix}[total]"] = str(item.get("total", 0))
            form[f"{prefix}[subscription_items]"] = ""

        resp = await client.post(
            f"{_api_base()}/api/marketplace/saveusercartitemsfromapp",
            headers=headers,
            data=form,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"  [T99-API] save_cart error: {e}")
        return {}


# ---------------------------------------------------------------------------
# 8. Payment Summary
# ---------------------------------------------------------------------------

async def get_payment_summary(
    session_id: str,
    event_id: str,
    login_id: str,
    token: str = "",
    email: str = "",
    payment_method: str = "razorpay",
    sub_event_id: str = "0",
) -> dict:
    """Get fee breakdown for the chosen payment method."""
    try:
        client = _get_client()
        headers: dict[str, str] = {"Content-Type": "application/x-www-form-urlencoded"}
        if token:
            headers["Authorization"] = f"bearer {token}"
        resp = await client.post(
            f"{_checkout_base()}/v1/purchase/getpaymentsummarybysession?lang=en",
            headers=headers,
            data={
                "sessionid": session_id,
                "eventid": event_id,
                "userloginid": login_id,
                "couponcode": "",
                "isfromorgpflink": "false",
                "subeventid": sub_event_id,
                "action": "",
                "emailid": email,
                "isselectedccfee": "true",
                "isselectedwallet": "false",
                "isselectedpoints": "false",
                "isselectedoffline": "false",
                "isselectedupi": "false",
                "isselectedrazorpay": "true" if payment_method == "razorpay" else "false",
                "isselectedstripe": "true" if payment_method == "stripe" else "false",
            },
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"  [T99-API] get_payment_summary error: {e}")
        return {}


# ---------------------------------------------------------------------------
# 9. Create Order (Save Checkout Data)
# ---------------------------------------------------------------------------

async def create_order(
    session_id: str,
    event_id: str,
    login_id: str,
    company_id: str,
    first_name: str,
    last_name: str,
    email: str,
    phone: str,
    token: str = "",
    phone_code: str = "IN",
    sub_event_id: str = "0",
    payment_from: str = "razorpay",
    company_name: str = "",
    designation: str = "",
    checkout_fields: str = "[]",
) -> dict:
    """Create order.  Returns orderid, razorpay_orderid, checkoutattendeeid,
    isordergenerated, ispaymentcollected, totalamounttopay."""
    try:
        client = _get_client()
        headers: dict[str, str] = {"Content-Type": "application/x-www-form-urlencoded"}
        if token:
            headers["Authorization"] = f"bearer {token}"
        resp = await client.post(
            f"{_checkout_base()}/v1/purchase/savecheckoutdata?lang=en",
            headers=headers,
            data={
                "sessionid": session_id,
                "eventid": event_id,
                "userloginid": login_id,
                "companyid": company_id,
                "firstname": first_name,
                "lastname": last_name,
                "emailid": email,
                "phonenumber": phone,
                "phonecode": phone_code,
                "companyname": company_name,
                "designation": designation,
                "paymentfrom": payment_from,
                "devicetype": "WhatsApp",
                "deviceid": "",
                "isfrommobile": "true",
                "isupdatesviawhatsapp": "true",
                "isforsomeone": "false",
                "isemailverified": "true",
                "ismobileverified": "true",
                "fields": checkout_fields,
                "subeventid": sub_event_id,
                "street": "",
                "city": "",
                "state": "",
                "country": "",
                "zipcode": "",
                "building": "",
                "latitude": "",
                "longitude": "",
                "shippingstreet": "",
                "shippingcity": "",
                "shippingstate": "",
                "shippingcountry": "",
                "shippingzipcode": "",
                "shippingbuilding": "",
                "submitcity": "",
                "submitstate": "",
                "submitcountry": "",
                "submitzipcode": "",
                "supportingdocument": "",
                "ponumber": "",
                "instructions": "",
                "community": "",
                "isselectedrazorpay": "true" if payment_from == "razorpay" else "false",
                "isselectedstripe": "true" if payment_from == "stripe" else "false",
                "isselectedccfee": "true",
                "isselectedwallet": "false",
                "isselectedpoints": "false",
                "isselectedoffline": "false",
                "isselectedupi": "false",
                "couponcode": "",
            },
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"  [T99-API] create_order error: {e}")
        return {}


# ---------------------------------------------------------------------------
# 10. Confirm Payment
# ---------------------------------------------------------------------------

async def confirm_payment(
    order_id: str,
    amount: float,
    transaction_id: str,
    payment_from: int = 2,  # 2 = Razorpay, 4 = Stripe
) -> dict:
    """Confirm payment after Razorpay/Stripe success."""
    try:
        client = _get_client()
        resp = await client.post(
            f"{_checkout_base()}/v1/purchase/updateorderstatusbypayment",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "Amount": str(amount),
                "IsTransferred": "true",
                "OrderId": order_id,
                "PaymentFrom": str(payment_from),
                "Status": "success",
                "TransactionId": transaction_id,
            },
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"  [T99-API] confirm_payment error: {e}")
        return {}


# ---------------------------------------------------------------------------
# 10b. Create Order with Payment Link (single API — replaces cart flow for paid tickets)
# ---------------------------------------------------------------------------

async def create_order_with_payment_link(
    token: str,
    event_id: str,
    first_name: str,
    last_name: str,
    email: str,
    phone: str,
    cart_items: list[dict],
    total_amount: float,
    phone_code: str = "IN",
    currency_id: int = 2,
    sub_event_id: str = "0",
    company_name: str = "",
    job_title: str = "",
    custom_fields: list[dict] | None = None,
) -> dict:
    """Create order + Razorpay payment link in ONE API call.

    Uses addcontactaseventattendeetickectcheckin with purchasetype=17.
    Backend creates the order, generates a Razorpay payment link, and
    sends it to the customer's email + SMS automatically.

    cart_items: list of dicts with keys:
        item_id, item_type (2=ticket), item_name, price, quantity

    Returns full response dict on success (StatusId=1), empty dict on error.
    """
    try:
        client = _get_client()
        url = f"{_api_base()}/api/company/addcontactaseventattendeetickectcheckin"

        headers = {
            "Authorization": f"bearer {token}",
            "Content-Type": "application/x-www-form-urlencoded",
        }

        # Unique transaction IDs for idempotency
        ts = int(time.time() * 1000)
        txn_id = f"TXN_{ts}_{uuid.uuid4().hex[:8]}"
        idemp_key = f"IDEMP_{ts}_{uuid.uuid4()}"

        company_id = settings.t99_company_id
        my_login_id = settings.t99_my_login_id
        user_login_id = settings.t99_user_login_id

        data: dict[str, str] = {
            # Payment config
            "purchasetype": "17",           # 17 = Razorpay Payment Link
            "purchasefrom": "12",           # 12 = POS/Bot
            "paymentfrom": "1",             # 1 = Razorpay
            "isfrompayment": "true",
            "collectedamount": str(total_amount),
            "currencyid": str(currency_id),
            # Event
            "eventid": event_id,
            "SubEventId": sub_event_id,
            # Auth/Org (hardcoded POS credentials)
            "userloginid": user_login_id,
            "companyid": company_id,
            "myloginid": my_login_id,
            # Customer info
            "firstname": first_name,
            "lastname": last_name,
            "email": email,
            "phonenumber": phone,
            "phonecode": phone_code,
            "CompanyName": company_name,
            "JobTitle": job_title,
            # Transaction tracking
            "clientTransactionId": txn_id,
            "idempotencyKey": idemp_key,
            "transactionid": "0",
            "orderid": "",
            # Flags
            "isdirectcheckin": "false",
            "isdirectclaim": "false",
            "isdirectbadgeprint": "false",
            "isfromslotbooking": "false",
            "Checkincomments": "",
            "AttendeeCaptureImage": "",
            "bizcardcode": "",
            "bizcardversion": "",
            "latitude": "",
            "longitude": "",
            "ipaddress": "",
            "browser": "",
            "submitcity": "",
            "submitstate": "",
            "submitcountry": "",
            "submitzipcode": "",
        }

        # Cart items
        for i, item in enumerate(cart_items):
            pfx = f"CartItems[{i}]"
            data[f"{pfx}[EventId]"] = event_id
            data[f"{pfx}[CompanyId]"] = company_id
            data[f"{pfx}[ItemType]"] = str(item.get("item_type", 2))
            data[f"{pfx}[ItemId]"] = str(item["item_id"])
            data[f"{pfx}[ItemName]"] = item.get("item_name", "")
            data[f"{pfx}[ItemPrice]"] = str(item["price"])
            data[f"{pfx}[SelectedQuantity]"] = str(item["quantity"])
            data[f"{pfx}[TotalAmount]"] = str(item["price"] * item["quantity"])
            data[f"{pfx}[SerialNumber]"] = str(i + 1)
            data[f"{pfx}[UniqueItemId]"] = f"Ticket{item['item_id']}"
            data[f"{pfx}[SubEventIds]"] = sub_event_id if sub_event_id != "0" else ""
            data[f"{pfx}[IsAffiliatedItem]"] = "false"
            data[f"{pfx}[IsItSlot]"] = "false"
            data[f"{pfx}[SubscriptionItems]"] = ""

        # Custom fields (event-specific checkout fields)
        if custom_fields:
            for i, field in enumerate(custom_fields):
                pfx = f"fields[{i}]"
                data[f"{pfx}[fieldid]"] = str(field.get("fieldid", 0))
                data[f"{pfx}[fieldtype]"] = field.get("fieldtype", "tb")
                data[f"{pfx}[fieldtext]"] = field.get("fieldtext", "")
                data[f"{pfx}[fieldvalue]"] = field.get("fieldvalue", "")
                data[f"{pfx}[fieldcontactid]"] = "0"

        print(f"  [T99-API] create_order_with_payment_link: event={event_id}, "
              f"amount={total_amount}, email={email}, phone={phone}")

        resp = await client.post(url, headers=headers, data=data)
        resp.raise_for_status()
        result = resp.json()

        print(f"  [T99-API] payment_link response: StatusId={result.get('StatusId')}, "
              f"OrderId={result.get('OrderId')}, "
              f"razorpay_orderid={result.get('razorpay_orderid')}, "
              f"StatusMessage={result.get('StatusMessage')!r}")

        return result
    except httpx.HTTPStatusError as e:
        print(f"  [T99-API] create_order_with_payment_link HTTP error: "
              f"status={e.response.status_code}, body={e.response.text[:500]}")
        return {}
    except Exception as e:
        print(f"  [T99-API] create_order_with_payment_link error: {e}")
        return {}


# ---------------------------------------------------------------------------
# Helpers (moved from booking_handler.py)
# ---------------------------------------------------------------------------

def currency_symbol(event: dict) -> str:
    """Decode HTML currency sign (e.g. &#x20B9; → ₹)."""
    raw = event.get("CurrencySign", "")
    try:
        return html_mod.unescape(raw)
    except Exception:
        return event.get("CurrencyCode", "INR")


def build_booking_url(event: dict) -> str:
    """Build the event's booking URL from UniqueCode or CNAMEURL."""
    cname = (event.get("CNAMEURL") or "").strip()
    if cname:
        return cname
    unique_code = event.get("UniqueCode", "")
    return f"https://www.tickets99.com/{unique_code}"


# ---------------------------------------------------------------------------
# 11. Get Donation Details
# ---------------------------------------------------------------------------

async def get_donation_details(
    encrypted_event_id: str,
    token: str,
    login_id: str = "",
    company_id: str = "",
    currency: str = "",
) -> list[dict]:
    """Get donation options for an event."""
    try:
        client = _get_client()
        headers = _auth_headers(token, login_id, company_id)
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        resp = await client.post(
            f"{_api_base()}/api/master/getdonationdetailsbyeventid?lang=en",
            headers=headers,
            data={
                "EventID": encrypted_event_id,
                "Currency": currency,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return data if isinstance(data, list) else []
    except Exception as e:
        print(f"  [T99-API] get_donation_details error: {e}")
        return []


# ---------------------------------------------------------------------------
# 12. Get Products / Merchandise by Event
# ---------------------------------------------------------------------------

async def get_products_by_event(
    encrypted_event_id: str,
    token: str,
    login_id: str = "",
    company_id: str = "",
    currency: str = "",
) -> list[dict]:
    """Get marketplace products/merchandise for an event."""
    try:
        client = _get_client()
        headers = _auth_headers(token, login_id, company_id)
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        resp = await client.post(
            f"{_api_base()}/api/marketplace/getproductsbyeventid?lang=en",
            headers=headers,
            data={
                "EventId": encrypted_event_id,
                "Currency": currency,
                "LoginId": login_id,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return data if isinstance(data, list) else []
    except Exception as e:
        print(f"  [T99-API] get_products_by_event error: {e}")
        return []


# ---------------------------------------------------------------------------
# 14. Skip Registration (returning user detection)
# ---------------------------------------------------------------------------

async def skip_registration(
    phone: str,
    event_unique_code: str = "believeit-event",
    phone_code: str = "IN",
    phone_dial_code: str = "+91",
) -> dict:
    """Check if a phone number belongs to a returning user.

    Calls skipregistrationwithbizcard — no auth token required.
    Matches the exact form body the Android app sends.
    EventUniqueCode defaults to "believeit-event" — the fixed event used
    for all user lookups across the platform.
    Returns full response dict with IsNewUser, Name, EmailId, etc.
    Returns empty dict on any error.
    """
    try:
        client = _get_client()
        resp = await client.post(
            f"{_api_base()}/api/account/skipregistrationwithbizcard?lang=en",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "EmailId": "",
                "IPAddress": "",
                "Location": "",
                "Browser": "",
                "Latitude": "",
                "Longitude": "",
                "CountryName": "",
                "PhoneCode": phone_code,
                "PhoneDialCode": phone_dial_code,
                "Phonenumber": phone,
                "EventUniqueCode": event_unique_code,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        print(f"  [T99-API] skip_registration: IsNewUser={data.get('IsNewUser')}, "
              f"StatusId={data.get('StatusId')}, Name={data.get('Name')!r}, "
              f"EventUniqueCode={event_unique_code!r}")
        return data
    except Exception as e:
        print(f"  [T99-API] skip_registration error: {e}")
        return {}


# ---------------------------------------------------------------------------
# 13. Get Cart Items by Session
# ---------------------------------------------------------------------------

async def get_cart_items_by_session(
    session_id: str,
    event_id: str,
    login_id: str,
    token: str,
    coupon_code: str = "",
    sub_event_id: str = "0",
) -> dict:
    """Fetch full cart details after save_cart.

    Returns event info, cart items, checkout config fields, user details,
    totalcartamount, and expiry time.
    """
    try:
        client = _get_client()
        headers = _auth_headers(token)
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        resp = await client.post(
            f"{_checkout_base()}/v1/purchase/getcartitemsbysession?lang=en",
            headers=headers,
            data={
                "sessionid": session_id,
                "eventid": event_id,
                "userloginid": login_id,
                "couponcode": coupon_code,
                "isfromdirectcheckout": "false",
                "subeventid": sub_event_id,
                "referralcode": "",
            },
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"  [T99-API] get_cart_items_by_session error: {e}")
        return {}
