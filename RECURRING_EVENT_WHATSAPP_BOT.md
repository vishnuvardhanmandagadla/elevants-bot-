# Recurring Event Handling - WhatsApp Chatbot

## Overview

This document describes the complete API flow for handling **recurring events** (events with multiple dates and time slots) in the WhatsApp chatbot ticket booking system. The example used is the "Swarnagiri Sree Venkateswara Swamy Devasthanam" temple darshan booking.

---

## API Flow Summary

```
Step 1: Get Event Dashboard View
         |
Step 2: Get Event Overview (check IsRecurringEvent flag)
         |
Step 3: Get Recurring Event Dates & Time Slots
         |
Step 4: User selects Date → Show Time Slots
         |
Step 5: User selects Time Slot → Get Ticket Details (pass SubEventId)
         |
Step 6: User selects Ticket → Proceed to Checkout
```

---

## Step 1: Get Event Dashboard View

**Purpose:** Validate event and get basic dashboard info (tab counts, event name, logo).

**Endpoint:** `POST https://tsecure.tickets99.com/api/company/geteventdashboardview`

**Headers:**
| Header | Value |
|--------|-------|
| Content-Type | application/x-www-form-urlencoded |
| Authorization | bearer {token} |
| companyid | {encrypted_company_id} |
| userloginid | {encrypted_user_login_id} |

**Body (form-urlencoded):**
```
eventid={encrypted_event_id}&urlcode={event_unique_code}
```

**Example:**
```
eventid=LHxgdG2Y5Kq7lkxGCaPypw%3D%3D&urlcode=swarnagiri
```

**Key Response Fields:**
```json
{
  "eventdetails": {
    "EventId": "LHxgdG2Y5Kq7lkxGCaPypw==",
    "EventName": "Swarnagiri Sree Venkateswara Swamy Devasthanam (MCT)",
    "EventLogoPath": "https://etpub.s3.amazonaws.com/Events/Images/...",
    "UniqueCode": "swarnagiri",
    "ishavingtickets": true,
    "ticketscount": 96,
    "ticketstabname": "Tickets",
    "usertype": 2,
    "usertypename": "attendee"
  },
  "statusid": 1,
  "statusmessage": "Valid"
}
```

**Bot Logic:**
- Check `statusid == 1` for valid event
- Check `ishavingtickets == true` before showing ticket options
- Use `EventName` and `EventLogoPath` in WhatsApp messages

---

## Step 2: Get Event Overview

**Purpose:** Get full event details including the **IsRecurringEvent** flag that determines the booking flow.

**Endpoint:** `GET https://tsecure.tickets99.com/api/event/geteventoverviewbyeventid`

**Query Parameters:**
| Parameter | Value |
|-----------|-------|
| eventid | {encrypted_event_id} |
| userloginid | {encrypted_user_login_id} |

**Headers:**
| Header | Value |
|--------|-------|
| Authorization | bearer {token} |
| Content-Type | application/x-www-form-urlencoded |

**Critical Response Fields for Recurring Events:**
```json
{
  "IsRecurringEvent": true,
  "eventname": "Swarnagiri Sree Venkateswara Swamy Devasthanam (MCT)",
  "eventstartdate": "2024 July 22 03:00 PM - 2026 March 31 01:00 PM IST, (3947 day Event)",
  "eventstartdatetime": "7/22/2024 3:00:00 PM",
  "eventenddatetime": "3/31/2026 1:00:00 PM",
  "eventlocation": "Anantharam Rural, Bhuvanagiri, Telangana, India",
  "eventtype": "Offline",
  "eventtypes": " Temples",
  "currencyid": 2,
  "currencysign": "&#x20B9;",
  "minprice": 50.00,
  "maxprice": 200000.00,
  "isticketpurchaseavailable": true,
  "isdonationsavailable": true,
  "autoapproval": true,
  "timezone": "IST",
  "timezonecode": "IST",
  "eventuniquecode": "swarnagiri",
  "organizercontactnumber": "7997974015",
  "organizercurrentdatetime": "2/26/2026 3:57:28 PM",
  "evenproducts": [ ... ],
  "eventproductsavailable": true
}
```

**Bot Logic - CRITICAL DECISION POINT:**
```
IF IsRecurringEvent == true:
    → Go to Step 3 (fetch recurring dates)
    → Show date picker to user
ELSE:
    → Skip Step 3
    → Go directly to Step 5 (fetch tickets without SubEventId)
```

**Products (Prasadam/Offerings) Available:**
The `evenproducts` array contains purchasable items like:
- Dhoti, Saree, Big Laddu, Vasthramu, Kunkuma
- Abhisheka Theerthamu, Bahumanam
- Tulabaram items (Sugar, Jaggery, Rice, etc.)
- Calendars, Diaries, Silver/Gold Coins
- And more...

Each product has:
```json
{
  "subscriptionid": "VECkudJT%20G1bvhAr01gsxA==",
  "subscriptionname": "Dhoti",
  "subscriptionimagepath": "",
  "subscriptiondescription": "Dhoti"
}
```

---

## Step 3: Get Recurring Event Dates & Time Slots

**Purpose:** Fetch all available dates and their time slots for the recurring event.

**Endpoint:** `POST https://tsecure.tickets99.com/api/event/getreccuringeventdates`

**Headers:**
| Header | Value |
|--------|-------|
| Content-Type | application/x-www-form-urlencoded |
| Authorization | bearer {token} |

**Body (form-urlencoded):**
```
EventId={encrypted_event_id}&from=purchase
```

**Example:**
```
EventId=LHxgdG2Y5Kq7lkxGCaPypw%3D%3D&from=purchase
```

**Response Structure:**
Returns a flat JSON array of all date-slot combinations:
```json
[
  {
    "ScheduleId": 183878,
    "SubEventId": 84610,
    "EventDate": "26 Feb 2026",
    "StartTime": "3:00 AM",
    "EndTime": "5:00 AM",
    "EncryptedSubEventId": "DT44VDDqFW9IaHRiUNYjUw=="
  },
  {
    "ScheduleId": 183879,
    "SubEventId": 84611,
    "EventDate": "26 Feb 2026",
    "StartTime": "5:00 AM",
    "EndTime": "6:00 AM",
    "EncryptedSubEventId": "4Rsps9bx71DdIRt0M35Jug=="
  }
]
```

### Daily Time Slots Pattern (17 slots per day)

| # | Start Time | End Time | Slot Type |
|---|-----------|----------|-----------|
| 1 | 3:00 AM | 5:00 AM | Early Morning (Suprabhatam) |
| 2 | 5:00 AM | 6:00 AM | Morning |
| 3 | 6:00 AM | 7:00 AM | Morning |
| 4 | 7:00 AM | 8:00 AM | Morning |
| 5 | 8:00 AM | 9:00 AM | Morning |
| 6 | 9:00 AM | 10:00 AM | Morning |
| 7 | 10:00 AM | 11:00 AM | Late Morning |
| 8 | 11:00 AM | 12:00 PM | Late Morning |
| 9 | 12:30 PM | 1:30 PM | Afternoon |
| 10 | 1:30 PM | 2:30 PM | Afternoon |
| 11 | 2:30 PM | 3:30 PM | Afternoon |
| 12 | 3:30 PM | 4:30 PM | Afternoon |
| 13 | 4:30 PM | 6:00 PM | Evening |
| 14 | 5:30 PM | 6:30 PM | Evening |
| 15 | 6:30 PM | 7:30 PM | Evening |
| 16 | 7:30 PM | 8:30 PM | Night |
| 17 | 8:30 PM | 9:45 PM | Night |

> **Note:** There is a 30-minute break between 12:00 PM and 12:30 PM (lunch break). Also slots 13 and 14 have overlapping times (4:30-6:00 PM and 5:30-6:30 PM).

### Bot Logic - Processing the Response:

```
1. Parse the flat array
2. Group by EventDate to get unique dates
3. For each date, collect all time slots
4. Filter out past dates/slots based on organizercurrentdatetime
5. Present dates to user first, then time slots for selected date
```

**Grouping Example (pseudocode):**
```kotlin
// Group slots by date
val dateSlotMap = response.groupBy { it.EventDate }

// Result:
// "26 Feb 2026" → [slot1, slot2, ..., slot17]
// "27 Feb 2026" → [slot1, slot2, ..., slot17]
// "28 Feb 2026" → [slot1, slot2, ..., slot17]
// ... and so on
```

---

## Step 4: WhatsApp Bot - Date & Time Slot Selection Flow

### 4a. Show Available Dates

**WhatsApp Message to User:**
```
🛕 Swarnagiri Sree Venkateswara Swamy Devasthanam

📅 Please select a date for your darshan:

1️⃣ 26 Feb 2026 (Today)
2️⃣ 27 Feb 2026
3️⃣ 28 Feb 2026
4️⃣ 01 Mar 2026
5️⃣ 02 Mar 2026
...

Reply with the number or date to continue.
```

**Using WhatsApp Interactive List (recommended for many dates):**
```json
{
  "type": "list",
  "header": { "text": "Select Darshan Date" },
  "body": { "text": "Choose your preferred date for darshan at Swarnagiri Temple" },
  "action": {
    "button": "View Dates",
    "sections": [
      {
        "title": "This Week",
        "rows": [
          { "id": "date_26Feb2026", "title": "26 Feb 2026", "description": "Today - 17 slots available" },
          { "id": "date_27Feb2026", "title": "27 Feb 2026", "description": "17 slots available" },
          { "id": "date_28Feb2026", "title": "28 Feb 2026", "description": "17 slots available" }
        ]
      },
      {
        "title": "Next Week",
        "rows": [
          { "id": "date_01Mar2026", "title": "01 Mar 2026", "description": "17 slots available" },
          { "id": "date_02Mar2026", "title": "02 Mar 2026", "description": "17 slots available" }
        ]
      }
    ]
  }
}
```

> **WhatsApp List Limit:** Max 10 rows per section, max 10 sections. If dates exceed this, paginate: "Reply NEXT for more dates".

### 4b. Show Time Slots for Selected Date

After user selects a date (e.g., "27 Feb 2026"), filter the slots for that date and display:

**WhatsApp Message:**
```
📅 27 Feb 2026 - Available Time Slots:

🌅 Morning Slots:
1️⃣ 3:00 AM - 5:00 AM
2️⃣ 5:00 AM - 6:00 AM
3️⃣ 6:00 AM - 7:00 AM
4️⃣ 7:00 AM - 8:00 AM
5️⃣ 8:00 AM - 9:00 AM
6️⃣ 9:00 AM - 10:00 AM
7️⃣ 10:00 AM - 11:00 AM
8️⃣ 11:00 AM - 12:00 PM

🌞 Afternoon Slots:
9️⃣ 12:30 PM - 1:30 PM
🔟 1:30 PM - 2:30 PM
1️⃣1️⃣ 2:30 PM - 3:30 PM
1️⃣2️⃣ 3:30 PM - 4:30 PM

🌆 Evening Slots:
1️⃣3️⃣ 4:30 PM - 6:00 PM
1️⃣4️⃣ 5:30 PM - 6:30 PM
1️⃣5️⃣ 6:30 PM - 7:30 PM
1️⃣6️⃣ 7:30 PM - 8:30 PM
1️⃣7️⃣ 8:30 PM - 9:45 PM

Reply with the slot number to continue.
```

**Important Data to Store in Session:**
```json
{
  "selectedDate": "27 Feb 2026",
  "selectedSlot": {
    "ScheduleId": 183899,
    "SubEventId": 84631,
    "StartTime": "3:00 AM",
    "EndTime": "5:00 AM",
    "EncryptedSubEventId": "xgXcXpIOMAEH-77pZDwXxA=="
  }
}
```

> **CRITICAL:** The `SubEventId` (numeric) is needed for the ticket details API call in Step 5. The `EncryptedSubEventId` may be needed for checkout.

---

## Step 5: Get Ticket Details by SubEventId

**Purpose:** Fetch available tickets/sevas for the selected date+time slot.

**Endpoint:** `POST https://tsecure.tickets99.com/api/master/Getticketdetailsbyeventid`

**Headers:**
| Header | Value |
|--------|-------|
| Content-Type | application/x-www-form-urlencoded |
| Authorization | bearer {token} |

**Body (form-urlencoded):**
```
EventID={encrypted_event_id}&Currency={currency_code}&SubEventId={sub_event_id}&LoginId={encrypted_login_id}
```

**Example:**
```
EventID=LHxgdG2Y5Kq7lkxGCaPypw%3D%3D&Currency=INR&SubEventId=84643&LoginId=%2FQJ9j35jT1FYjhNPvP%2Fn5w%3D%3D
```

> **Note:** `SubEventId` here is the **numeric** SubEventId from the recurring dates response, NOT the encrypted one.

**Response Structure:**
```json
[
  {
    "TicketTypeId": 1,
    "TicketTypeName": "General",
    "CheckUpsellDonation": true,
    "IsCheckUpsell": true,
    "IsHavingCheckoutConfig": true,
    "CancellationPolicy": "...",
    "Tickets": [ ... ],
    "CategoryList": [
      { "CategoryName": "1. Darshans", "CategoryId": 0 },
      { "CategoryName": "Other", "CategoryId": 0 },
      { "CategoryName": "Vehicles Poojas", "CategoryId": 0 }
    ]
  }
]
```

### Available Tickets/Sevas:

#### Category: Darshans

| Ticket Name | Price (INR) | Max Per Order | Group Size | Description |
|------------|-------------|---------------|------------|-------------|
| 50 RS DARSHAN | 50 | 10 | 1 person | Special entry for seegra darshanam. Report 15 min before slot. |
| 500 Rs Seva Entry Darshan | 500 | 10 | 1 person | Includes 1 small laddu, 1 Vastram, 1 Theertha Bottle |

#### Category: Other (Sevas)

| Ticket Name | Price (INR) | Max Per Order | Group Size | Description |
|------------|-------------|---------------|------------|-------------|
| Archana | 100 | 10 | 2 persons | Valid anytime during Darshan. Entry NOT included. |
| Kumkuma Archana | 300 | 10 | 2 persons | Includes Kumkuma + 1 Laddu |
| Aksharabyasam | 500 | 5 | - | - |
| Suvarna Pushparchana | 900 | 10 | 2 persons | Includes 1 Small Vasthram + 1 Laddu |
| Veda Ashirvachanam | 2,501 | 10 | 4 persons | Includes Big Vasthram, Big Laddu, Vada, Photo Frame, Thirdham |
| Satyanarayana Swami Vratham | 5,001 | 10 | 6 persons | Pooja items, prasadam, seva darshan, food, 1 Kit |

#### Category: Vehicles Poojas

| Ticket Name | Price (INR) | Max Per Order | Description |
|------------|-------------|---------------|-------------|
| Scooter Vehicle Pooja | 251 | 10 | - |
| Auto Vehicle Pooja | 251 | 10 | - |
| 4 Wheeler Vehicle Pooja | 501 | 10 | - |
| 6 Wheeler Vehicle Pooja | 751 | 10 | - |
| 8 Wheeler Vehicle Pooja | 1,001 | 10 | - |

### Key Ticket Fields:

```json
{
  "TicketId": 73033,
  "TicketName": "50 RS DARSHAN",
  "Categoryname": "1. Darshans",
  "TicketDescription": "...",
  "Quantity": 1200,
  "AvailableQuantity": 1200,
  "TicketPrice": 50.00,
  "FullPrice": 50.00,
  "AdditionalFee": 5.00,
  "MaximumTicketsPerOrder": 10,
  "IsPlatformFeePayByOrganizer": true,
  "TotalGroupTickets": 0,
  "CurrencySign": "&#x20B9;",
  "IsContactGroupAvailable": true,
  "SoldOut": false,
  "Almostsold": false,
  "sellingfast": false,
  "TaxPercentage": 0.00,
  "IsItSlot": false
}
```

**Bot Logic:**
- Filter out tickets where `SoldOut == true`
- Show `sellingfast` or `Almostsold` badges if true
- Respect `MaximumTicketsPerOrder` when user selects quantity
- When `IsPlatformFeePayByOrganizer == true`, the `AdditionalFee` is absorbed by organizer (don't add to user price)
- When `TotalGroupTickets > 0`, inform user about group size (e.g., "2 persons allowed per ticket")
- Use `CategoryList` to group tickets by category in the WhatsApp message

---

## Step 6: WhatsApp Bot - Ticket Selection & Checkout

### 6a. Show Available Tickets

**WhatsApp Message:**
```
🛕 Swarnagiri Temple
📅 27 Feb 2026 | ⏰ 4:30 PM - 6:00 PM

🎫 Available Tickets:

━━ Darshans ━━
1️⃣ 50 RS DARSHAN - ₹50
   Special entry for 1 person

2️⃣ 500 Rs Seva Entry Darshan - ₹500
   Includes laddu, vastram, theertha bottle

━━ Sevas ━━
3️⃣ Archana - ₹100 (2 persons)
4️⃣ Kumkuma Archana - ₹300 (2 persons)
5️⃣ Aksharabyasam - ₹500
6️⃣ Suvarna Pushparchana - ₹900 (2 persons)
7️⃣ Veda Ashirvachanam - ₹2,501 (4 persons)
8️⃣ Satyanarayana Vratham - ₹5,001 (6 persons)

━━ Vehicle Poojas ━━
9️⃣ Scooter Pooja - ₹251
🔟 Auto Pooja - ₹251
1️⃣1️⃣ 4 Wheeler Pooja - ₹501
1️⃣2️⃣ 6 Wheeler Pooja - ₹751
1️⃣3️⃣ 8 Wheeler Pooja - ₹1,001

Reply with the ticket number to book.
```

### 6b. Quantity Selection

```
You selected: 50 RS DARSHAN - ₹50

How many tickets do you need? (Max: 10)
Reply with a number (1-10)
```

### 6c. Order Summary & Confirmation

```
📋 Order Summary:

🛕 Swarnagiri Temple
📅 27 Feb 2026
⏰ 4:30 PM - 6:00 PM
🎫 50 RS DARSHAN × 2

💰 Ticket Price: ₹50 × 2 = ₹100
💰 Total: ₹100

⚠️ Please report 15 minutes before the slot time.

Reply CONFIRM to proceed to payment
Reply CANCEL to start over
```

---

## Session Data Model

Store this data in the bot session for each user:

```json
{
  "userId": "whatsapp_phone_number",
  "eventId": "LHxgdG2Y5Kq7lkxGCaPypw==",
  "eventUniqueCode": "swarnagiri",
  "eventName": "Swarnagiri Sree Venkateswara Swamy Devasthanam (MCT)",
  "isRecurringEvent": true,
  "currency": "INR",
  "currencySign": "₹",
  "timezone": "IST",
  "step": "DATE_SELECTION | SLOT_SELECTION | TICKET_SELECTION | QUANTITY | CONFIRMATION | PAYMENT",
  "selectedDate": "27 Feb 2026",
  "selectedSlot": {
    "ScheduleId": 183911,
    "SubEventId": 84643,
    "StartTime": "4:30 PM",
    "EndTime": "6:00 PM",
    "EncryptedSubEventId": "bxalJ0h%20DKW7HfC2UW435Q=="
  },
  "selectedTicket": {
    "TicketId": 73033,
    "TicketName": "50 RS DARSHAN",
    "TicketPrice": 50.00,
    "MaximumTicketsPerOrder": 10
  },
  "quantity": 2,
  "totalAmount": 100.00,
  "cachedDates": [ ... ],
  "cachedSlots": { ... },
  "cachedTickets": [ ... ]
}
```

---

## Bot Conversation State Machine

```
START
  │
  ▼
EVENT_LOOKUP (by uniquecode or eventid)
  │
  ▼
CHECK_RECURRING ─── IsRecurringEvent == false ──► TICKET_SELECTION
  │                                                    │
  │ IsRecurringEvent == true                           │
  ▼                                                    │
DATE_SELECTION                                         │
  │                                                    │
  │ User selects date                                  │
  ▼                                                    │
SLOT_SELECTION                                         │
  │                                                    │
  │ User selects time slot                             │
  ▼                                                    │
TICKET_SELECTION ◄─────────────────────────────────────┘
  │
  │ User selects ticket
  ▼
QUANTITY_SELECTION
  │
  │ User enters quantity
  ▼
ORDER_SUMMARY
  │
  │ User confirms
  ▼
ATTENDEE_DETAILS (collect name, email, phone for each ticket)
  │
  ▼
PAYMENT (generate payment link)
  │
  ▼
CONFIRMATION (send ticket/QR code)
```

---

## Caching Strategy

Given the large response size (~83KB for recurring dates), implement caching:

| Data | Cache Duration | Reason |
|------|---------------|--------|
| Event Overview | 1 hour | Event details rarely change |
| Recurring Dates/Slots | 15 minutes | Slots availability can change |
| Ticket Details | 5 minutes | Ticket availability changes frequently |

---

## Error Handling

| Scenario | Bot Response |
|----------|-------------|
| Event not found | "Sorry, we couldn't find this event. Please check the event code and try again." |
| No tickets available | "Sorry, tickets are not available for this event at the moment." |
| Selected slot sold out | "Sorry, this time slot is no longer available. Please select another slot." |
| Past date selected | "This date has already passed. Please select a future date." |
| Past time slot (today) | Filter out past slots for today's date based on `organizercurrentdatetime` |
| Quantity exceeds max | "Maximum {max} tickets allowed per order. Please enter a smaller number." |
| API timeout | "We're experiencing a delay. Please try again in a moment." |
| Payment failure | "Payment could not be processed. Your tickets are not booked. Please try again." |

---

## Important Notes

1. **SubEventId Usage:** The numeric `SubEventId` from the recurring dates API is passed to `Getticketdetailsbyeventid`. The `EncryptedSubEventId` is used during checkout.

2. **Platform Fee:** When `IsPlatformFeePayByOrganizer == true`, the `AdditionalFee` (₹5) is NOT charged to the customer.

3. **Auto Approval:** When `autoapproval == true`, tickets are confirmed immediately after payment (no manual approval needed).

4. **Group Tickets:** Some tickets have `TotalGroupTickets > 0` meaning multiple people are allowed per ticket (e.g., Veda Ashirvachanam allows 4 persons per ticket).

5. **Time Zone:** All times are in IST (Indian Standard Time). Ensure the bot handles timezone correctly when filtering past slots.

6. **12:00 PM - 12:30 PM Gap:** There is a 30-minute break between the 11:00 AM-12:00 PM slot and the 12:30 PM-1:30 PM slot (temple lunch break).

7. **Products vs Tickets:** Products (`evenproducts`) are add-on items (prasadam, offerings) that can be purchased in addition to darshan tickets. These should be offered as upsells after ticket selection.

8. **WhatsApp Limitations:**
   - Interactive list: max 10 rows per section, max 10 sections
   - Interactive buttons: max 3 buttons
   - For dates exceeding list limits, use pagination ("Reply NEXT for more dates")
   - For time slots, consider grouping (Morning/Afternoon/Evening) across sections
