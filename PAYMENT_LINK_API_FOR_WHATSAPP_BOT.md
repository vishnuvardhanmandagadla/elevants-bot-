# Razorpay Payment Link API - The Best API for WhatsApp Bot

## Why This API is Perfect for WhatsApp Bot

The `addcontactaseventattendeetickectcheckin` API is a **single API call** that does EVERYTHING:

1. Creates the order on the backend
2. Generates a Razorpay Payment Link (`plink_xxx`)
3. Sends the payment link to the customer via email/SMS automatically
4. Returns QR code, order ID, attendee details, badge info — all in one response

**No Razorpay SDK needed. No separate payment link creation. No cart session management.**

```
COMPARE: Old Flow (savecheckoutdata) vs New Flow (addcontactaseventattendeetickectcheckin)

OLD FLOW (5 API calls):
  saveusercartitemsfromapp → getpaymentsummarybysession → savecheckoutdata
  → Razorpay SDK / Create Payment Link separately → updateorderstatusbypayment

NEW FLOW (1 API call):
  addcontactaseventattendeetickectcheckin (purchasetype=17)
  → Backend creates order + generates payment link + sends to customer
  → DONE!
```

---

## Flow Diagram

```
WhatsApp User says: "Book 1 Delegate Pass for BELIEVE IT Convention"
         |
         v
+------------------------------------------+
| BOT: Collect user info                   |
| - Name, Email, Phone                     |
| - Ticket selection (ItemId, Quantity)     |
+------------------------------------------+
         |
         v
+------------------------------------------+
| BOT: Call ONE API                        |
|                                          |
| POST addcontactaseventattendee           |
|      tickectcheckin                      |
|                                          |
| purchasetype = 17  (Payment Link)        |
| purchasefrom = 12  (POS/Bot)            |
| paymentfrom  = 1   (Razorpay)           |
| isfrompayment = true                     |
+------------------------------------------+
         |
         v
+------------------------------------------+
| BACKEND AUTOMATICALLY:                   |
| 1. Creates order                         |
| 2. Creates Razorpay Payment Link         |
| 3. Sends link to customer email/SMS      |
| 4. Returns order + QR + payment link ID  |
+------------------------------------------+
         |
         v
+------------------------------------------+
| RESPONSE:                                |
| razorpay_orderid = "plink_SKgA4aoy4EpQ3T"|
| OrderId = "20260226064144SNV81GX"        |
| QRImage = "https://...QRCodeImages/..."  |
| StatusMessage = "Payment link is         |
|   generated and sent to email/phone."    |
+------------------------------------------+
         |
         v
+------------------------------------------+
| BOT: Send confirmation to WhatsApp       |
| "Payment link sent to your email/phone!  |
|  Order: 20260226064144SNV81GX            |
|  Amount: ₹1.00                           |
|  Complete payment to get your ticket."   |
+------------------------------------------+
         |
         v
+------------------------------------------+
| USER: Opens payment link from email/SMS  |
| Pays via UPI/Card/Netbanking             |
+------------------------------------------+
         |
         v
+------------------------------------------+
| RAZORPAY WEBHOOK → Backend confirms      |
| Backend sends email with ticket + QR     |
| BOT can also send QR via WhatsApp        |
+------------------------------------------+
```

---

## API Reference

### Endpoint

```
POST https://tsecure.tickets99.com/api/company/addcontactaseventattendeetickectcheckin
Content-Type: application/x-www-form-urlencoded
Authorization: bearer {access_token}
```

### Constant (in Android code)

```
Constants.kt Line 288:
const val API_ADD_CONTACT_AS_EVENT_ATTENDEE_TICKET_CHECKIN =
    "api/company/addcontactaseventattendeetickectcheckin"
```

---

## Request Parameters

### From Actual Network Log (decoded)

```
# ======= PAYMENT CONFIG =======
purchasetype=17                          # 17 = Razorpay Payment Link (KEY!)
purchasefrom=12                          # 12 = POS/Bot source
paymentfrom=1                            # 1 = Razorpay
isfrompayment=true                       # true = payment is required
collectedamount=1.0                      # Total amount to collect
currencyid=2                             # 2 = INR

# ======= EVENT =======
eventid=2D33fnE8slPbHs-CF8ElSQ==        # Encrypted Event ID
SubEventId=0                             # 0 if not recurring event

# ======= AUTH/ORG =======
userloginid=/QJ9j35jT1FYjhNPvP/n5w==    # Staff/Bot login ID
companyid=+TM3392YnwayWlQCl0oqDw==      # Company ID
myloginid=OkYS7rtzo69afarWAopIKg==       # Logged-in user ID

# ======= CUSTOMER INFO =======
firstname=Shankar
lastname=Guttula
email=shankar@eventtitans.com
phonenumber=6303449205
phonecode=IN
CompanyName=COREVANCE SYSTEMS PRIVATE LIMITED EVENTTITANS
JobTitle=CEO

# ======= CART ITEMS (Ticket) =======
CartItems[0][EventId]=2D33fnE8slPbHs-CF8ElSQ==
CartItems[0][CompanyId]=+TM3392YnwayWlQCl0oqDw==
CartItems[0][ItemType]=2                 # 2=Ticket, 1=Product, 7=Donation
CartItems[0][ItemId]=73603               # Ticket ID
CartItems[0][ItemName]=Delegate Pass
CartItems[0][ItemPrice]=1.0
CartItems[0][SelectedQuantity]=1
CartItems[0][TotalAmount]=1.0
CartItems[0][SerialNumber]=1
CartItems[0][UniqueItemId]=Ticket73603   # "Ticket" + ItemId
CartItems[0][SubEventIds]=               # Empty if not recurring
CartItems[0][IsAffiliatedItem]=false
CartItems[0][IsItSlot]=false
CartItems[0][SubscriptionItems]=         # Empty for tickets

# ======= CUSTOM FIELDS (Event-specific) =======
fields[0][fieldid]=567
fields[0][fieldtype]=tb                  # tb=textbox, cb=checkbox
fields[0][fieldtext]=Which city you are coming from?
fields[0][fieldvalue]=
fields[0][fieldcontactid]=0

fields[1][fieldid]=619
fields[1][fieldtype]=tb
fields[1][fieldtext]=Occupatuion Field
fields[1][fieldvalue]=
fields[1][fieldcontactid]=0

fields[2][fieldid]=762
fields[2][fieldtype]=cb
fields[2][fieldtext]=Are you older tham 18 Years
fields[2][fieldvalue]=
fields[2][fieldcontactid]=0

# ======= TRANSACTION TRACKING =======
clientTransactionId=TXN_1772088104709_b83df175
idempotencyKey=IDEMP_1772088104711_df87a36a-80d7-4b1f-a142-603c57e0aa5b
transactionid=0
orderid=                                 # Empty for new order

# ======= OTHER FLAGS =======
isdirectcheckin=false
isdirectclaim=false
isdirectbadgeprint=false
isfromslotbooking=false
Checkincomments=
AttendeeCaptureImage=
bizcardcode=
bizcardversion=
latitude=
longitude=
ipaddress=
browser=
submitcity=
submitstate=
submitcountry=
submitzipcode=
```

### Parameter Reference Table

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| **purchasetype** | Int | YES | **17 = Razorpay Payment Link**, 9 = Razorpay SDK, 10 = Stripe |
| **purchasefrom** | Int | YES | **12 = POS/Bot**, identifies the source |
| **paymentfrom** | Int | YES | **1 = Razorpay**, 3 = Stripe, 2 = Cash |
| **isfrompayment** | Boolean | YES | **true** for paid tickets, false for free |
| **collectedamount** | Double | YES | Total amount to charge |
| **currencyid** | Int | YES | 2 = INR, 1 = USD |
| **eventid** | String | YES | Encrypted event ID |
| **SubEventId** | String | YES | "0" for non-recurring, encrypted sub-event ID for recurring |
| **userloginid** | String | YES | Staff/bot user login ID |
| **companyid** | String | YES | Company ID |
| **firstname** | String | YES | Customer first name |
| **lastname** | String | YES | Customer last name |
| **email** | String | YES | Customer email (payment link sent here) |
| **phonenumber** | String | YES | Customer phone (payment link sent here) |
| **phonecode** | String | YES | Country code (e.g., "IN") |
| **CartItems[n][ItemType]** | Int | YES | 2=Ticket, 1=Product, 7=Donation |
| **CartItems[n][ItemId]** | Int | YES | Ticket ID from getticketdetailsbyeventid |
| **CartItems[n][ItemName]** | String | YES | Ticket name |
| **CartItems[n][ItemPrice]** | Double | YES | Price per unit |
| **CartItems[n][SelectedQuantity]** | Int | YES | Number of items |
| **CartItems[n][TotalAmount]** | Double | YES | price * quantity |
| **CartItems[n][EventId]** | String | YES | Same event ID |
| **CartItems[n][CompanyId]** | String | YES | Same company ID |
| **fields[n][fieldid]** | Int | NO | Custom checkout field ID |
| **fields[n][fieldtype]** | String | NO | "tb" (textbox) or "cb" (checkbox) |
| **fields[n][fieldvalue]** | String | NO | User's answer |
| **clientTransactionId** | String | YES | Unique client-side transaction ID |
| **idempotencyKey** | String | YES | Prevents duplicate orders |

### Purchase Type Values

| purchasetype | Payment Method | What Happens |
|-------------|---------------|-------------|
| **17** | **Razorpay Payment Link** | Backend creates + sends payment link to email/phone |
| 9 | Razorpay SDK | Returns order_id, app opens Razorpay SDK popup |
| 10 | Stripe | Returns payment intent, app opens Stripe sheet |
| Other | Cash/Card/Offline | No online payment, direct check-in |

---

## Response

### Actual Response (from network log)

```json
{
  "CheckoutId": 846537,
  "EncryCheckoutId": "nS6JVhclRpISzwQvzU93pA==",
  "StatusId": 1,
  "StatusMessage": "Payment link is generated and sent to email/phone.",

  "OrderId": "20260226064144SNV81GX",

  // RAZORPAY PAYMENT LINK
  "razorpay_orderid": "plink_SKgA4aoy4EpQ3T",   // ← Payment Link ID (NOT order_id!)
  "razorpaykey": "rzp_live_Z1sO2XXP8HR1wb",
  "razorpaysecret": "",
  "razorpaymerchantname": "Tickets99",

  // PAYMENT INFO
  "isfrompayment": true,
  "paymentfrom": 2,
  "totalcartamount": 1.00,
  "totalorgplatformfee": 0.10,
  "totalorgplatformfeetax": 0.02,
  "totalamountwithtransactioncharges": 1.00,
  "razorpayfee": 0.0,
  "totaltransactioncharges": 0.0,
  "razorpaypayamount": 0.0,
  "currencycode": "INR",

  // QR CODE
  "QRImage": "https://tsecure.tickets99.com/UploadFiles/QRCodeImages/02_26_2026_12_11_46.png",

  // CUSTOMER INFO
  "CustomerName": "Shankar Guttula",
  "CustomerEmail": "shankar@eventtitans.com",
  "CustomerPhone": "6303449205",
  "FirstName": "Shankar",
  "LastName": "Guttula",
  "CompanyName": "COREVANCE SYSTEMS PRIVATE LIMITED EVENTTITANS",
  "JobTitle": "CEO",
  "EmailId": "shankar@eventtitans.com",
  "PhoneNumber": "6303449205",

  // ATTENDEE & BADGE
  "UniqueAttendeeId": "BE04756",
  "BusinessCardCode": "69002970",
  "VersionCode": "3512",
  "BadgeId": 0,
  "BadgeLBXURL": "",
  "BadgeBLFURL": "",
  "BadgeQRCode": "",
  "BadgeHtml": null,
  "BadgeImage": "",
  "TicketName": "",
  "TicketColor": "",
  "IsPrintingBadge": false,
  "IsWristBand": false,
  "CheckAttendeeTicketId": "lEjFBHsxSOkNCPP9dQwZ9w==",

  // EVENT INFO
  "EventName": "BELIEVE THIS IS IT CONVENTION 2025",
  "EventUniqueCode": "believeit-event",
  "EventCNAME": "",
  "EventType": "regular",
  "EventLogo": "https://etpub.s3.amazonaws.com/Company/04_12_2025_02_53_00",
  "EventOrganizerCompanyName": "COREVANCE SYSTEMS PRIVATE LIMITED EVENTTITANS",
  "EventOrganizerCompanyLogo": "https://etpub.s3.amazonaws.com/Company/04_12_2025_02_53_00",

  // STRIPE (null when using Razorpay)
  "stripe_paymentintent_id": null,
  "stripe_paymentintent_status": null,
  "stripe_paymentintent_clientsecret": null,
  "stripe_redirect_url": null,

  // REGISTRATION/TICKET DETAILS
  "RegistrationItems": [
    {
      "CheckoutId": 846537,
      "OrderId": "20260226064144SNV81GX",
      "EventOrganizerCompanyName": "COREVANCE SYSTEMS PRIVATE LIMITED EVENTTITANS",
      "EventOrganizerCompanyAddress": "Gorakhpur chidiyaghar, Bashratpur, Gorakhpur...",
      "OrganizerGSTIN": "36DHNPA9772A12",
      "SalesPersonName": "Shankar Guttula",
      "CustomerName": "Shankar Guttula",
      "CustomerEmail": "shankar@eventtitans.com",
      "CustomerPhone": "6303449205",
      "PurchaseDateTime": "2026-02-26 12:11:44",
      "EventDateTime": "2026-06-30 6:00 PM - 11:00 PM",
      "PurchaseType": "RazorPay Payment Link",
      "CurrencySign": "&#x20B9;",
      "ItemType": 2,
      "ItemName": "Delegate Pass",
      "Quantity": 1,
      "Price": 1.00,
      "Tax": 0.00,
      "TotalPrice": 1.00,
      "QrCode": "{\"ScanType\":\"TY7R\",\"OrderId\":\"20260226064144SNV81GX\",\"UniqueId\":\"\"}",
      "CheckoutData": [
        {"FieldId": 0, "FieldText": "Are you older tham 18 Years", "FieldValue": "No"},
        {"FieldId": 0, "FieldText": "Occupatuion Field", "FieldValue": ""},
        {"FieldId": 0, "FieldText": "Which city you are coming from?", "FieldValue": ""}
      ]
    }
  ],

  // TRANSACTION CHARGES INFO
  "transactioncharges": [
    {
      "gatewayid": 2,
      "gatewayname": "Razor Pay",
      "currencyid": 2,
      "transactionchargepercentage": 2.00,
      "taxpercentage": 18.00,
      "internationalfeepercentage": 3.50
    },
    {
      "gatewayid": 4,
      "gatewayname": "Stripe",
      "currencyid": 2,
      "transactionchargepercentage": 3.40,
      "taxpercentage": 18.00,
      "internationalfeepercentage": 4.00
    }
  ]
}
```

### Key Response Fields

| Field | Example Value | Why It Matters |
|-------|-------------|---------------|
| `StatusId` | `1` | 1 = Success, order created + payment link sent |
| `StatusMessage` | `"Payment link is generated and sent to email/phone."` | Confirms link was sent |
| `OrderId` | `"20260226064144SNV81GX"` | Internal order ID for tracking |
| `razorpay_orderid` | `"plink_SKgA4aoy4EpQ3T"` | **Payment Link ID** (starts with `plink_`, NOT `order_`) |
| `QRImage` | `"https://tsecure.tickets99.com/UploadFiles/QRCodeImages/..."` | Pre-generated QR code image URL |
| `CheckAttendeeTicketId` | `"lEjFBHsxSOkNCPP9dQwZ9w=="` | Attendee ticket ID for check-in |
| `RegistrationItems[0].QrCode` | `{"ScanType":"TY7R","OrderId":"..."}` | JSON QR data for check-in scanner |
| `UniqueAttendeeId` | `"BE04756"` | Unique attendee reference number |
| `totalcartamount` | `1.00` | Total amount charged |

---

## Important: `plink_` vs `order_`

```
savecheckoutdata response:      razorpay_orderid = "order_SKfD0Y6xHAYBr8"
                                                     ^^^^^^
                                                     Regular Razorpay Order → needs SDK to collect payment

addcontactaseventattendee...:   razorpay_orderid = "plink_SKgA4aoy4EpQ3T"
                                                     ^^^^^^
                                                     Payment Link → backend already sent to customer!
                                                     No SDK needed. Customer pays via link.
```

---

## How Payment Completion Works

```
1. API call with purchasetype=17
   → Backend creates order + payment link
   → Backend sends link to customer's email & SMS
   → Response: StatusMessage = "Payment link is generated and sent to email/phone."

2. Customer opens payment link (from email/SMS)
   → Razorpay hosted page opens
   → Customer pays via UPI / Card / Netbanking / Wallet

3. Razorpay webhook → Backend
   → Backend receives payment.captured event
   → Backend updates order status to PAID
   → Backend sends confirmation email with ticket + QR

4. No action needed from the bot!
   → Payment confirmation is fully handled by backend + Razorpay webhook
   → Customer gets email confirmation automatically
```

---

## Python Implementation for WhatsApp Bot

```python
import requests
import uuid
import time

class Tickets99PaymentLinkBot:
    BASE_URL = "https://tsecure.tickets99.com"

    def __init__(self, token, login_id, company_id, my_login_id):
        self.token = token
        self.login_id = login_id
        self.company_id = company_id
        self.my_login_id = my_login_id

    def create_order_with_payment_link(
        self,
        event_id: str,
        customer_first_name: str,
        customer_last_name: str,
        customer_email: str,
        customer_phone: str,
        customer_phone_code: str,
        cart_items: list,           # [{"item_id": 73603, "item_name": "Delegate Pass", "item_type": 2, "price": 1.0, "quantity": 1}]
        total_amount: float,
        currency_id: int = 2,       # 2 = INR
        sub_event_id: str = "0",
        company_name: str = "",
        job_title: str = "",
        custom_fields: list = None  # [{"fieldid": 567, "fieldtype": "tb", "fieldtext": "...", "fieldvalue": ""}]
    ) -> dict:
        """
        Creates order + generates Razorpay Payment Link in ONE API call.
        Backend sends payment link to customer's email & phone automatically.
        """

        url = f"{self.BASE_URL}/api/company/addcontactaseventattendeetickectcheckin"
        headers = {
            "Authorization": f"bearer {self.token}",
            "Content-Type": "application/x-www-form-urlencoded"
        }

        # Generate unique transaction IDs
        timestamp = int(time.time() * 1000)
        txn_id = f"TXN_{timestamp}_{uuid.uuid4().hex[:8]}"
        idemp_key = f"IDEMP_{timestamp}_{uuid.uuid4()}"

        # Build request data
        data = {
            # Payment config
            "purchasetype": "17",                # 17 = Razorpay Payment Link
            "purchasefrom": "12",                # 12 = POS/Bot
            "paymentfrom": "1",                  # 1 = Razorpay
            "isfrompayment": "true",
            "collectedamount": str(total_amount),
            "currencyid": str(currency_id),

            # Event
            "eventid": event_id,
            "SubEventId": sub_event_id,

            # Auth
            "userloginid": self.login_id,
            "companyid": self.company_id,
            "myloginid": self.my_login_id,

            # Customer info
            "firstname": customer_first_name,
            "lastname": customer_last_name,
            "email": customer_email,
            "phonenumber": customer_phone,
            "phonecode": customer_phone_code,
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

        # Add cart items
        for i, item in enumerate(cart_items):
            prefix = f"CartItems[{i}]"
            data[f"{prefix}[EventId]"] = event_id
            data[f"{prefix}[CompanyId]"] = self.company_id
            data[f"{prefix}[ItemType]"] = str(item["item_type"])      # 2=ticket
            data[f"{prefix}[ItemId]"] = str(item["item_id"])
            data[f"{prefix}[ItemName]"] = item["item_name"]
            data[f"{prefix}[ItemPrice]"] = str(item["price"])
            data[f"{prefix}[SelectedQuantity]"] = str(item["quantity"])
            data[f"{prefix}[TotalAmount]"] = str(item["price"] * item["quantity"])
            data[f"{prefix}[SerialNumber]"] = str(i + 1)
            data[f"{prefix}[UniqueItemId]"] = f"Ticket{item['item_id']}"
            data[f"{prefix}[SubEventIds]"] = sub_event_id if sub_event_id != "0" else ""
            data[f"{prefix}[IsAffiliatedItem]"] = "false"
            data[f"{prefix}[IsItSlot]"] = "false"
            data[f"{prefix}[SubscriptionItems]"] = ""

        # Add custom fields (if any)
        if custom_fields:
            for i, field in enumerate(custom_fields):
                prefix = f"fields[{i}]"
                data[f"{prefix}[fieldid]"] = str(field["fieldid"])
                data[f"{prefix}[fieldtype]"] = field["fieldtype"]
                data[f"{prefix}[fieldtext]"] = field.get("fieldtext", "")
                data[f"{prefix}[fieldvalue]"] = field.get("fieldvalue", "")
                data[f"{prefix}[fieldcontactid]"] = "0"

        # Make the API call
        response = requests.post(url, headers=headers, data=data)
        result = response.json()

        return result


# =============================================
# USAGE EXAMPLE
# =============================================

bot = Tickets99PaymentLinkBot(
    token="your_access_token",
    login_id="/QJ9j35jT1FYjhNPvP/n5w==",
    company_id="+TM3392YnwayWlQCl0oqDw==",
    my_login_id="OkYS7rtzo69afarWAopIKg=="
)

result = bot.create_order_with_payment_link(
    event_id="2D33fnE8slPbHs-CF8ElSQ==",
    customer_first_name="Shankar",
    customer_last_name="Guttula",
    customer_email="shankar@eventtitans.com",
    customer_phone="6303449205",
    customer_phone_code="IN",
    cart_items=[
        {
            "item_id": 73603,
            "item_name": "Delegate Pass",
            "item_type": 2,           # 2 = Ticket
            "price": 1.0,
            "quantity": 1
        }
    ],
    total_amount=1.0,
    company_name="COREVANCE SYSTEMS PRIVATE LIMITED EVENTTITANS",
    job_title="CEO"
)

if result["StatusId"] == 1:
    print(f"Order created: {result['OrderId']}")
    print(f"Payment link: {result['razorpay_orderid']}")  # plink_xxx
    print(f"QR Code: {result['QRImage']}")
    print(f"Message: {result['StatusMessage']}")
    # "Payment link is generated and sent to email/phone."

    # Send confirmation to WhatsApp
    whatsapp_message = f"""
    Booking Created!

    Event: {result['EventName']}
    Ticket: {result['RegistrationItems'][0]['ItemName']} x {result['RegistrationItems'][0]['Quantity']}
    Amount: INR {result['totalcartamount']}
    Order: {result['OrderId']}
    Attendee ID: {result['UniqueAttendeeId']}

    A payment link has been sent to:
    Email: {result['CustomerEmail']}
    Phone: {result['CustomerPhone']}

    Please complete the payment using the link.
    After payment, your ticket QR code will be sent to your email.
    """
```

---

## WhatsApp Bot Conversation Flow Using This API

```
User: Hi, I want to book a ticket

Bot:  Welcome! Here are upcoming events:
      1. BELIEVE THIS IS IT CONVENTION 2025 - Gorakhpur
      2. Tech Summit 2026 - Hyderabad

      Which event?

User: 1

Bot:  Available tickets for BELIEVE IT Convention:
      1. Delegate Pass - ₹1.00
      2. VIP Pass - ₹1,100

      How many of which ticket?

User: 1 Delegate Pass

Bot:  Great! I need your details:
      - Full Name
      - Email
      - Phone Number

User: Shankar Guttula, shankar@eventtitans.com, 6303449205

Bot:  Booking Summary:
      Event: BELIEVE THIS IS IT CONVENTION 2025
      Ticket: Delegate Pass x 1
      Total: ₹1.00

      Name: Shankar Guttula
      Email: shankar@eventtitans.com
      Phone: 6303449205

      Confirm? (Yes/No)

User: Yes

Bot:  [Calls addcontactaseventattendeetickectcheckin with purchasetype=17]

Bot:  Booking Created!

      Order ID: 20260226064144SNV81GX
      Attendee ID: BE04756

      A payment link has been sent to:
      - Email: shankar@eventtitans.com
      - Phone: 6303449205

      Please check your email/SMS and complete the payment.
      After payment, your ticket with QR code will be emailed to you.

      [QR Code Image: https://tsecure.tickets99.com/UploadFiles/QRCodeImages/...]

[User receives email/SMS with Razorpay payment link]
[User pays via the link]
[Backend confirms payment via Razorpay webhook]
[User receives confirmation email with ticket]
```

---

## Advantages Over savecheckoutdata Flow

| Feature | savecheckoutdata (Old) | addcontactaseventattendee (New) |
|---------|----------------------|-------------------------------|
| API calls needed | 3-5 (cart → summary → checkout → payment → confirm) | **1 single call** |
| Cart session needed | Yes (expires in 10 min) | **No** |
| Payment link creation | You create it yourself via Razorpay API | **Backend creates it automatically** |
| Payment link delivery | You send via WhatsApp manually | **Backend sends via email + SMS** |
| Razorpay SDK needed | Yes (for mobile) or Payment Links API (for bot) | **No** |
| Payment confirmation | You must call updateorderstatusbypayment | **Backend handles via webhook** |
| QR code | You generate it from checkoutattendeeid | **Pre-generated QR image URL returned** |
| Idempotency | No built-in | **Built-in idempotencyKey** |

---

## Android Source Files Reference

| Component | File | Key Lines |
|-----------|------|-----------|
| Endpoint constant | `Constants.kt` | Line 288 |
| API interface | `ApiServiceInterface.kt` | Lines 975-980 |
| Response model | `AddContactAsSaveAttendeeResponse.kt` | Full file |
| ViewModel (request builder) | `POSTicketsViewModel.kt` | Lines 413-506 |
| Activity (UI + response handler) | `POSAddContactAsEventAttendeeActivity.kt` | Lines 1700-1850 |
| Purchase type detection | `POSAddContactAsEventAttendeeActivity.kt` | Lines 1758-1776 |
| Razorpay SDK (for type=9 only) | `POSAddContactAsEventAttendeeActivity.kt` | Lines 2836+ |

---

## Notes

1. **`purchasetype=17`** is the magic value — it tells the backend to create a Razorpay Payment Link instead of a regular order
2. **The `razorpaykey` in the response** (`rzp_live_Z1sO2XXP8HR1wb`) is the wallet key used for payment links — different from the per-organizer key used in `savecheckoutdata`
3. **Payment completion** is handled entirely by the backend via Razorpay webhooks — the bot does NOT need to call `updateorderstatusbypayment`
4. **The QR image URL** in the response is ready to use — no need to generate QR codes yourself
5. **`idempotencyKey`** prevents duplicate orders if the same request is sent twice
6. **Custom fields** (`fields[]`) are event-specific — get them from the event checkout configuration
7. **For free tickets** (amount=0), set `isfrompayment=false` and no payment link is generated
