# Fix: Hardcoded `EventUniqueCode = "believeit-event"` in `skip_registration`

## The Problem

The `skipregistrationwithbizcard` API at:
```
POST https://tsecure.tickets99.com/api/account/skipregistrationwithbizcard?lang=en
```

**does NOT do a global phone-number lookup.**

Even though the form body accepts `Phonenumber`, the server only returns the user's full profile (Name, Email, Company, JobTitle) when a valid `EventUniqueCode` is provided — specifically one from an event the user has previously registered for.

### What happens with an empty EventUniqueCode

```
Request:  Phonenumber=6303522272 & EventUniqueCode=
Response: IsNewUser=false, StatusId=2, Name='', EmailId='', CompanyName=''
```

The server acknowledges the user exists (`IsNewUser=false`, `StatusId=2`) and returns the `LoginId` and `CompanyContactId`, but **returns no profile details** (Name, Email, Company are all empty strings).

### What the Android app does

The Android app always sends a real event code — the last event the user interacted with:
```
Phonenumber=6303449205 & EventUniqueCode=kikk
→ Name='Shankar', EmailId='shankar@eventtitans.com', CompanyName='COREVANCE SYSTEMS...'
```

---

## The Fix

### File: `backend/tickets99_api.py`
### Function: `skip_registration()`

The `event_unique_code` parameter default was changed from `""` to `"believeit-event"`:

```python
# BEFORE
async def skip_registration(
    phone: str,
    event_unique_code: str = "",   # ← returned empty Name every time
    ...

# AFTER
async def skip_registration(
    phone: str,
    event_unique_code: str = "believeit-event",  # ← returns full profile
    ...
```

### Why `"believeit-event"`

This is a **platform-wide event** on Tickets99 that virtually all registered users are linked to. Tested against multiple phone numbers — it consistently returns full profile data:

| Phone | Name | Company |
|---|---|---|
| 6303522272 | Vamsi V | Ai |
| 9110360929 | Vishnu Mandagadla | T9 |
| 6303449205 | Shankar | COREVANCE SYSTEMS PRIVATE LIMITED EVENTTITANS |

---

## Where It Is Used

### 1. First WhatsApp message — user greeting
**File:** `backend/whatsapp_handler.py`  
**Function:** `_lookup_user_by_phone(phone)`  
**When:** Triggered on the very first message a user sends to the bot (once per session).  
**Why:** To greet returning users by name without asking them to re-enter their details.

```python
async def _lookup_user_by_phone(phone: str) -> dict | None:
    stripped = _strip_country_code(phone)
    reg = await tickets99_api.skip_registration(stripped)  # uses "believeit-event"
    ...
```

**Result:**
```
User sends: "Hi"
Bot replies: "Hi Vamsi! 👋 Welcome back to Tickets99.
              What would you like to do today?..."
```

---

### 2. Event selection during booking
**File:** `backend/whatsapp_handler.py`  
**Function:** `_step_select_event(state, text, lower)`  
**When:** After the user picks an event from the list during the booking flow.  
**Why:** To pre-fill the user's name, email, phone, company, and designation — skipping manual data entry entirely.

```python
reg = await tickets99_api.skip_registration(stripped_phone, unique_code)
# here unique_code = the selected event's own UniqueCode
# (overrides the default "believeit-event" for this specific call)
```

**Result:**
```
User selects event →
Bot replies: "Hey Vishnu! Good to see you again. Let's get you booked for BELIEVE THIS IS IT CONVENTION 2025.
              Vishnu, I already have your details:
                Name:  Vishnu Mandagadla
                Email: vishnuvardhanmandagadla@gmail.com
                ..."
```

---

## Summary

| Where | Event Code Used | Why |
|---|---|---|
| First message lookup (`_lookup_user_by_phone`) | `"believeit-event"` (hardcoded default) | Global user lookup by phone — this event works for all registered users |
| Event selection lookup (`_step_select_event`) | The selected event's own `UniqueCode` | Gets user's profile in the context of that specific event |

---

## If `"believeit-event"` Ever Stops Working

Update the default in `tickets99_api.py`:

```python
async def skip_registration(
    phone: str,
    event_unique_code: str = "NEW-EVENT-CODE-HERE",  # ← change this
    ...
```

Pick any active platform-wide event that all users are linked to. Test it with a few known phone numbers before deploying.
