# Razorpay Checkout Flow - Complete API & Android Implementation Analysis

## Overview

This document traces the **complete payment flow** from the `savecheckoutdata` API call through Razorpay payment and confirmation, as implemented in the Tickets99 Android app.

---

## Flow Diagram

```
USER CLICKS "PROCEED TO PAYMENT"
         |
         v
+----------------------------------+
| 1. BUILD REQUEST                 |
|    CheckoutDetailsFragment.kt    |
|    callSaveAndCheckout()         |
|    (Lines 1132-1192)             |
+----------------------------------+
         |
         v
+----------------------------------+
| 2. API CALL                      |
|    POST /v1/purchase/            |
|         savecheckoutdata         |
|    secure.tickets99.com          |
+----------------------------------+
         |
         v
+----------------------------------+
| 3. RESPONSE                      |
|    SaveAndCheckoutResponse       |
|    - razorpay_orderid            |
|    - razorpaykey                 |
|    - totalamounttopay            |
|    - checkoutattendeeid          |
|    - orderid                     |
+----------------------------------+
         |
         v
+----------------------------------+
| 4. OPEN RAZORPAY SDK             |
|    startRazorPayment()           |
|    co.setKeyID(razorpaykey)      |
|    co.open(activity, options)    |
|    (Lines 1257-1295)             |
+----------------------------------+
         |
         v
+----------------------------------+
| 5. USER PAYS                     |
|    (Razorpay UI - UPI/Card/      |
|     Netbanking/Wallet)           |
+----------------------------------+
         |
    +---------+---------+
    |                   |
    v                   v
+----------+    +----------+
| SUCCESS  |    | FAILURE  |
| callback |    | callback |
+----------+    +----------+
    |                   |
    v                   v
+----------------------------------+
| 6. CONFIRM PAYMENT               |
|    POST /v1/purchase/            |
|    updateorderstatusbypayment    |
|    PaymentFrom=2, Status=success |
+----------------------------------+
         |
         v
+----------------------------------+
| 7. NAVIGATE TO MY TICKETS        |
|    Show QR code for check-in     |
+----------------------------------+
```

---

## Step 1: API Request - `savecheckoutdata`

### Endpoint

```
POST https://secure.tickets99.com/v1/purchase/savecheckoutdata
Content-Type: application/x-www-form-urlencoded
Authorization: bearer {access_token}
```

### Request Parameters (from actual network log)

```
sessionid=xnwaBBtIA4yWOa%20Qdv1YjA==     # Cart session ID (from saveusercartitemsfromapp)
eventid=2D33fnE8slPbHs-CF8ElSQ==           # Encrypted Event ID
userloginid=/QJ9j35jT1FYjhNPvP/n5w==       # Encrypted User Login ID
companyid=+TM3392YnwayWlQCl0oqDw==         # Encrypted Company ID

# User Details
firstname=Shankar
lastname=Guttula
emailid=shankar@eventtitans.com
phonenumber=6303449205
phonecode=IN
companyname=COREVANCE SYSTEMS PRIVATE LIMITED EVENTTITANS
designation=CEO

# Payment Method
paymentfrom=razorpay                        # "razorpay" | "upi" | "stripe" | "offline"

# Device Info
devicetype=Android
deviceid=c1oxXWOnS_qTXk0ezEQrrg:APA91b...  # Firebase FCM Token
isfrommobile=true

# Verification Flags
isemailverified=true
ismobileverified=true
isupdatesviawhatsapp=true
isforsomeone=false

# Event Sub-ID (0 if not recurring)
subeventid=0

# Custom Fields (JSON array)
fields=[{"fieldid":567,"fieldtype":"tb","fieldcontactid":"0","fieldvalue":""},
        {"fieldid":619,"fieldtype":"tb","fieldcontactid":"0","fieldvalue":""},
        {"fieldid":762,"fieldtype":"cb","fieldcontactid":"0","fieldvalue":""}]

# Address Fields (all optional)
street=
city=
state=
country=
zipcode=
building=
latitude=
longitude=
community=null
instructions=
ponumber=
supportingdocument=

# Shipping Address (optional)
shippingstreet=
shippingcity=
shippingstate=
shippingcountry=
shippingzipcode=
shippingbuilding=

# Submit Address (optional)
submitcity=
submitcountry=
submitstate=
submitzipcode=
```

### Full Parameter Reference

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `sessionid` | String | YES | Cart session from `saveusercartitemsfromapp` |
| `eventid` | String | YES | Encrypted event ID |
| `userloginid` | String | YES | Encrypted user login ID |
| `companyid` | String | YES | Encrypted company ID |
| `firstname` | String | YES | Buyer's first name |
| `lastname` | String | YES | Buyer's last name |
| `emailid` | String | YES | Buyer's email |
| `phonenumber` | String | YES | Buyer's phone (without country code) |
| `phonecode` | String | YES | Country code (e.g., "IN") |
| `paymentfrom` | String | YES | Payment method: `razorpay`, `upi`, `stripe`, `offline` |
| `devicetype` | String | YES | `"Android"` or `"WebBrowser"` |
| `deviceid` | String | NO | Firebase FCM token (for push notifications) |
| `isfrommobile` | Boolean | YES | `true` for mobile, `false` for web |
| `isemailverified` | Boolean | YES | Email verification status |
| `ismobileverified` | Boolean | YES | Phone verification status |
| `isforsomeone` | Boolean | YES | `true` if booking for someone else |
| `isupdatesviawhatsapp` | Boolean | NO | WhatsApp notification preference |
| `subeventid` | String | YES | `"0"` if not recurring, encrypted sub-event ID if recurring |
| `companyname` | String | NO | Buyer's company name |
| `designation` | String | NO | Buyer's designation |
| `fields` | JSON String | NO | Custom form fields array |

---

## Step 2: API Response - `SaveAndCheckoutResponse`

### Actual Response (from network log)

```json
{
  "statusid": 1,
  "statusmessage": "Selected items has ordered successfully.",

  // ORDER IDENTIFIERS
  "checkoutid": 846492,
  "encrycheckoutid": "ydFSitFvVMgZH0z8SZmuVQ==",
  "orderid": "20260226054550137729",
  "eventuniquecode": "believeit-event",

  // RAZORPAY PAYMENT DETAILS (KEY FIELDS!)
  "razorpay_orderid": "order_SKfD0Y6xHAYBr8",       // <-- Razorpay Order ID
  "razorpaykey": "rzp_live_Rp7JvLLvgPWBDR",          // <-- Razorpay Public Key
  "razorpaysecret": "",                                // Empty (never sent to client)

  // AMOUNT DETAILS
  "totalamounttopay": 1.00,
  "totalcartamount": 1.00,
  "subtotalamount": 1.00,
  "transactioncharges": 0.02,
  "paymentgatewayfee": 0.02,
  "platformcharges": 0.12,
  "taxamount": 0.00,
  "discount": 0.00,
  "totalamount": 1.00,
  "merchantamount": 0.86,
  "vendoramount": 0.00,
  "currencysign": "&#x20B9;",
  "currencycode": "INR",

  // BUYER INFO
  "fullname": "Shankar Guttula",
  "companyname": "COREVANCE SYSTEMS PRIVATE LIMITED EVENTTITANS",
  "emailid": "shankar@eventtitans.com",
  "phonenumber": "+916303449205",

  // CHECK-IN QR CODE
  "checkoutattendeeid": "OECW2Gqgf8tQD90kl1H2sQ==",  // <-- QR code value for check-in

  // ORDER FLAGS
  "isordergenerated": true,
  "ispaymentcollected": false,           // false = payment pending (need Razorpay)
  "isdirectpay": false,
  "isappliedcouponcode": false,
  "paymentfrom": 2,                      // 2 = Razorpay
  "itemtype": 2,                         // 2 = Ticket
  "ispaybycheck": 0,

  // EVENT INFO
  "eventid": 83199,
  "eventname": "BELIEVE THIS IS IT CONVENTION 2025",
  "eventorganizername": "Events Tickets99",
  "eventorganizercompanyname": "COREVANCE SYSTEMS PRIVATE LIMITED EVENTTITANS",
  "eventorganizercompanylogo": "https://etpub.s3.amazonaws.com/Company/04_12_2025_02_53_00",
  "eventorganizercompanyaddress": "Ayyappa society, Harsha Chambers 3rd Floor, Hyderabad...",
  "organizeremailid": "events@eventtitans.com",
  "organizerphonenumber": "+918121315652",

  // STRIPE FIELDS (null when using Razorpay)
  "stripe_paymentintent_id": null,
  "stripe_paymentintent_status": null,
  "stripe_paymentintent_clientsecret": null,
  "stripe_redirect_url": null,

  // OTHER
  "cnameurl": "",
  "optionviewtype": "regular",
  "transactionid": null,
  "couponcode": null,
  "couponcodeid": 0,
  "qrcode": null,
  "numberoftickets": 0,
  "merchantid": 0,
  "vendorid": 0,
  "merchantstripeaccountid": null,
  "vendorstripeaccountid": "",
  "razorpaymerchantname": null,
  "ishavingrazorpaykeys": false,
  "ishidepoweredby": false,
  "ishavinglandingpage": false,
  "landingpageurl": ""
}
```

### Critical Fields for Payment

| Field | Value (Example) | Purpose |
|-------|----------------|---------|
| `statusid` | `1` | 1 = order created successfully |
| `razorpay_orderid` | `"order_SKfD0Y6xHAYBr8"` | Pass to Razorpay SDK as `order_id` |
| `razorpaykey` | `"rzp_live_Rp7JvLLvgPWBDR"` | Razorpay public key (per event organizer) |
| `totalamounttopay` | `1.00` | Amount in INR (SDK needs `amount * 100` = paise) |
| `currencycode` | `"INR"` | Currency for Razorpay |
| `orderid` | `"20260226054550137729"` | Internal order ID (for confirmation API) |
| `checkoutattendeeid` | `"OECW2Gqgf8tQD90kl1H2sQ=="` | QR code value for venue check-in |
| `isordergenerated` | `true` | Order was created on backend |
| `ispaymentcollected` | `false` | Payment still pending |

---

## Step 3: Decision Logic After Response

```kotlin
// CheckoutDetailsFragment.kt - Lines 1197-1231
if (response.statusid == 1) {
    // Store the response for later use
    checkoutViewmodel.setSaveCheckoutResponse(response)

    if (response.isordergenerated == true && response.ispaymentcollected == true) {
        // FREE TICKET or ALREADY PAID → Go straight to My Tickets
        navigateToMyTickets()
    }
    else if (paymentMethod == "razorpay") {
        if (response.razorpay_orderid != null && response.razorpay_orderid!!.isNotEmpty()) {
            startRazorPayment(response)    // → Open Razorpay SDK
        } else {
            showAlert("RazorPay Order details not found.")
        }
    }
    else if (paymentMethod == "stripe") {
        // Handle Stripe payment...
    }
    else if (paymentMethod == "upi") {
        // Handle UPI payment...
    }
}
```

**Decision Tree:**
```
statusid == 1?
├── YES
│   ├── isordergenerated && ispaymentcollected? (FREE ticket)
│   │   └── Navigate to My Tickets (done!)
│   │
│   ├── paymentfrom == "razorpay"?
│   │   ├── razorpay_orderid exists?
│   │   │   └── → startRazorPayment()  ★
│   │   └── No order ID → Show error
│   │
│   ├── paymentfrom == "stripe"?
│   │   └── → Open Stripe payment
│   │
│   └── paymentfrom == "upi"?
│       └── → Open UPI intent
│
└── NO → Show error: statusmessage
```

---

## Step 4: Opening Razorpay SDK

### Android Code (`startRazorPayment`)

```kotlin
// CheckoutDetailsFragment.kt - Lines 1257-1295
private fun startRazorPayment(checkoutResponse: SaveAndCheckoutResponse) {
    val co = Checkout()

    // 1. Set the Razorpay API Key (from API response, NOT hardcoded)
    co.setKeyID(checkoutResponse.razorpaykey)
    //            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    //            "rzp_live_Rp7JvLLvgPWBDR" (per event organizer)

    try {
        val options = JSONObject()

        // 2. Display Info (shown on Razorpay payment screen)
        options.put("name", checkoutResponse.eventname)
        //          "BELIEVE THIS IS IT CONVENTION 2025"
        options.put("description", checkoutResponse.eventorganizercompanyname)
        //          "COREVANCE SYSTEMS PRIVATE LIMITED EVENTTITANS"
        options.put("image", checkoutResponse.eventorganizercompanylogo)
        //          "https://etpub.s3.amazonaws.com/Company/04_12_2025_02_53_00"

        // 3. Payment Details
        options.put("currency", checkoutResponse.currencycode)
        //          "INR"
        options.put("order_id", checkoutResponse.razorpay_orderid)
        //          "order_SKfD0Y6xHAYBr8"
        options.put("amount", checkoutResponse.razorPayAmount())
        //          1.00 * 100 = 100 (paise)

        // 4. Retry Config
        val retryObj = JSONObject()
        retryObj.put("enabled", true)
        retryObj.put("max_count", 4)
        options.put("retry", retryObj)

        // 5. Pre-fill User Details
        val prefill = JSONObject()
        prefill.put("email", "shankar@eventtitans.com")
        prefill.put("contact", "6303449205")
        options.put("prefill", prefill)

        // 6. OPEN RAZORPAY!
        co.open(requireActivity(), options)

    } catch (e: Exception) {
        e.printStackTrace()
    }
}
```

### Razorpay Options JSON (what gets passed to the SDK)

```json
{
  "name": "BELIEVE THIS IS IT CONVENTION 2025",
  "description": "COREVANCE SYSTEMS PRIVATE LIMITED EVENTTITANS",
  "image": "https://etpub.s3.amazonaws.com/Company/04_12_2025_02_53_00",
  "currency": "INR",
  "order_id": "order_SKfD0Y6xHAYBr8",
  "amount": 100,
  "retry": {
    "enabled": true,
    "max_count": 4
  },
  "prefill": {
    "email": "shankar@eventtitans.com",
    "contact": "6303449205"
  }
}
```

### Important: Amount Conversion

```kotlin
// SaveAndCheckoutResponse.kt - Line 81
fun razorPayAmount(): Double? = totalamounttopay?.times(100)

// API returns:  totalamounttopay = 1.00 (INR)
// SDK expects:  amount = 100 (paise)
// Formula:      amount_for_sdk = totalamounttopay * 100
```

### Important: Razorpay Key Source

The key comes from the API response, **NOT hardcoded**. Each event organizer has their own Razorpay account:

```
API Response:  "razorpaykey": "rzp_live_Rp7JvLLvgPWBDR"
                                ^^^^^^^^^^^^^^^^^^^^^^^^
                                This is the organizer's Razorpay key
                                Different for each event organizer!
```

---

## Step 5: Razorpay SDK Initialization

```kotlin
// CheckoutDetailsActivity.kt - Lines 132-133 (in onCreate)
Checkout.preload(applicationContext)       // Pre-load Razorpay SDK resources
Checkout.sdkCheckIntegration(this)        // Verify SDK integration is correct
```

The Activity implements `PaymentResultListener`:
```kotlin
class CheckoutDetailsActivity : BaseActivity(), PaymentResultListener {
    override fun onPaymentSuccess(razorpayPaymentId: String?) { ... }
    override fun onPaymentError(errorCode: Int, response: String?) { ... }
}
```

---

## Step 6: Payment Callbacks

### On Success

```kotlin
// CheckoutDetailsActivity.kt - Lines 229-231
override fun onPaymentSuccess(razorpayPaymentId: String?) {
    // razorpayPaymentId = "pay_SKfDxxxxxx" (Razorpay Payment ID)
    callUpdateRazorPayPaymentDetails(razorpayPaymentId)
}
```

### On Failure

```kotlin
// CheckoutDetailsActivity.kt - Lines 238-253
override fun onPaymentError(errorCode: Int, response: String?) {
    when (errorCode) {
        0 -> showToast("Payment Cancelled")          // User cancelled
        else -> {
            // Parse Razorpay error response
            val errorReason = JSONObject(response)
                .optJSONObject("error")
                ?.optString("reason")
            showToast(errorReason)
        }
    }
    notifyFragmentPaymentCancelled()                  // Reset UI state
}
```

### Razorpay Error Codes

| Code | Meaning |
|------|---------|
| 0 | Payment cancelled by user |
| 1 | Network error |
| 2 | Invalid payment options |
| Other | Payment failed (card declined, etc.) |

---

## Step 7: Confirm Payment with Backend

### Endpoint

```
POST https://secure.tickets99.com/v1/purchase/updateorderstatusbypayment
Content-Type: application/x-www-form-urlencoded
Authorization: bearer {access_token}
```

### Request Parameters

```
Amount=1.00                              # totalamounttopay from savecheckoutdata response
IsTransferred=true                       # Always true on success
OrderId=20260226054550137729             # orderid from savecheckoutdata response
PaymentFrom=2                            # 2 = Razorpay (see table below)
Status=success                           # "success"
TransactionId=pay_SKfDxxxxxx             # razorpayPaymentId from Razorpay callback
```

### PaymentFrom Codes

| Code | Payment Method |
|------|---------------|
| 2 | Razorpay |
| 4 | Stripe |
| 5 | UPI |
| 6 | Offline |

### Response - `UpdateUpiPaymentResponse`

```json
{
  "StatusId": 1,
  "StatusMessage": "Payment confirmed successfully",
  "EncryEventId": "2D33fnE8slPbHs-CF8ElSQ==",
  "EventUniqueCode": "believeit-event",
  "EventName": "BELIEVE THIS IS IT CONVENTION 2025",
  "OrderId": "20260226054550137729",
  "TransactionId": "pay_SKfDxxxxxx",
  "QrCode": "OECW2Gqgf8tQD90kl1H2sQ=="
}
```

### After Confirmation

```kotlin
// CheckoutDetailsActivity.kt - Lines 255-287
if (response.StatusId == 1) {
    // Payment confirmed! Navigate to My Tickets screen
    MyTicketsPagerActivity.launchTicketsActivity(
        this,
        response.EncryEventId,         // Event ID
        response.EventUniqueCode,      // "believeit-event"
        response.EventName             // "BELIEVE THIS IS IT CONVENTION 2025"
    )
    finish()  // Close checkout
}
```

---

## Complete Data Flow Map

```
+------------------+     +------------------------+     +------------------+
| saveusercart     |     | savecheckoutdata       |     | Razorpay SDK     |
| itemsfromapp     |---->| (creates order)        |---->| (collects        |
|                  |     |                        |     |  payment)        |
| Returns:         |     | Returns:               |     |                  |
| - session_id ----+---->| - razorpay_orderid ----+---->| order_id         |
|                  |     | - razorpaykey ----------+---->| key              |
|                  |     | - totalamounttopay -----+---->| amount * 100     |
|                  |     | - currencycode ---------+---->| currency         |
|                  |     | - orderid              |     |                  |
|                  |     | - checkoutattendeeid   |     | Returns:         |
+------------------+     +------------------------+     | - paymentId -----+
                                                        +------------------+
                                                                |
                                                                v
                         +------------------------+     +------------------+
                         | updateorderstatus      |     | My Tickets       |
                         | bypayment              |     | Screen           |
                         |                        |     |                  |
                         | Receives:              |     | Shows:           |
                         | - TransactionId <------+-----| - Ticket details |
                         | - OrderId              |     | - QR Code        |
                         | - Amount               |     |   (checkoutatte  |
                         | - PaymentFrom=2        |     |    ndeeid)       |
                         | - Status=success       |     +------------------+
                         +------------------------+
```

---

## For WhatsApp Bot / Python Implementation

### Python Equivalent of the Android Flow

```python
import razorpay
import requests

# ============================================
# STEP 1: Call savecheckoutdata API
# ============================================
def create_order(token, session_id, event_id, login_id, company_id, user_info):
    url = "https://secure.tickets99.com/v1/purchase/savecheckoutdata"
    headers = {
        "Authorization": f"bearer {token}",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    data = {
        "sessionid": session_id,
        "eventid": event_id,
        "userloginid": login_id,
        "companyid": company_id,
        "firstname": user_info["first_name"],
        "lastname": user_info["last_name"],
        "emailid": user_info["email"],
        "phonenumber": user_info["phone"],
        "phonecode": "IN",
        "paymentfrom": "razorpay",
        "devicetype": "WebBrowser",
        "isfrommobile": "false",
        "isemailverified": "true",
        "ismobileverified": "true",
        "isforsomeone": "false",
        "isupdatesviawhatsapp": "true",
        "subeventid": "0",
        "fields": "[]",
        "deviceid": "",
    }
    response = requests.post(url, headers=headers, data=data)
    return response.json()


# ============================================
# STEP 2: Create Razorpay Payment Link (for WhatsApp)
# ============================================
def create_payment_link(order_response):
    """
    Instead of opening Razorpay SDK (Android only),
    create a Payment Link that can be sent via WhatsApp.
    """
    # Use the key from the API response (per event organizer)
    razorpay_key = order_response["razorpaykey"]       # "rzp_live_Rp7JvLLvgPWBDR"
    razorpay_secret = "YOUR_RAZORPAY_SECRET"           # You need the secret for server-side

    client = razorpay.Client(auth=(razorpay_key, razorpay_secret))

    amount_paise = int(order_response["totalamounttopay"] * 100)  # 1.00 → 100

    payment_link = client.payment_link.create({
        "amount": amount_paise,
        "currency": order_response["currencycode"],         # "INR"
        "description": f"{order_response['eventname']}",
        "order_id": order_response["razorpay_orderid"],     # "order_SKfD0Y6xHAYBr8"
        "customer": {
            "name": order_response["fullname"],
            "email": order_response["emailid"],
            "contact": order_response["phonenumber"]
        },
        "notify": {
            "sms": False,
            "email": False,
            "whatsapp": True     # Razorpay sends link via WhatsApp!
        },
        "callback_url": "https://your-server.com/webhook/payment-success",
        "callback_method": "get"
    })

    return payment_link["short_url"]  # "https://rzp.io/i/abc123" → Send this via WhatsApp


# ============================================
# STEP 3: Confirm Payment (after webhook/callback)
# ============================================
def confirm_payment(token, razorpay_payment_id, order_response):
    url = "https://secure.tickets99.com/v1/purchase/updateorderstatusbypayment"
    headers = {
        "Authorization": f"bearer {token}",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    data = {
        "Amount": str(order_response["totalamounttopay"]),   # "1.00"
        "IsTransferred": "true",
        "OrderId": order_response["orderid"],                 # "20260226054550137729"
        "PaymentFrom": 2,                                     # 2 = Razorpay
        "Status": "success",
        "TransactionId": razorpay_payment_id                  # "pay_SKfDxxxxxx"
    }
    response = requests.post(url, headers=headers, data=data)
    return response.json()


# ============================================
# STEP 4: Generate QR Code for Check-in
# ============================================
def generate_checkin_qr(order_response):
    import qrcode
    from io import BytesIO

    # The QR code contains the checkoutattendeeid
    qr_value = order_response["checkoutattendeeid"]  # "OECW2Gqgf8tQD90kl1H2sQ=="

    qr = qrcode.make(qr_value)
    buffer = BytesIO()
    qr.save(buffer, format='PNG')
    return buffer.getvalue()  # PNG image bytes → send via WhatsApp
```

### Key Difference: Android vs WhatsApp Bot

| Step | Android App | WhatsApp Bot |
|------|-------------|-------------|
| Create Order | Same API call | Same API call |
| Open Payment | `Checkout.open()` (SDK popup) | Create Payment Link → send URL via WhatsApp |
| Payment Callback | `onPaymentSuccess()` (in-app) | Razorpay webhook to your server |
| Confirm Payment | Same API call | Same API call |
| Show QR | Navigate to MyTickets screen | Send QR image via WhatsApp |

---

## File Reference

| Component | File Path | Key Lines |
|-----------|-----------|-----------|
| API Endpoint | `app/.../utils/Constants.kt` | Line 771: `SAVE_AND_CHECKOUT` |
| API Interface | `app/.../network/ApiServiceInterface.kt` | Lines 3841-3845: `saveAndCheckout()` |
| Response Model | `app/.../checkout/SaveAndCheckoutResponse.kt` | Lines 5-87 |
| Repository | `app/.../checkout/CheckoutRepo.kt` | Lines 50-56: `callSaveAndCheckout()` |
| ViewModel | `app/.../checkout/CheckoutViewmodel.kt` | Lines 48-57, 99-102 |
| Build Request | `app/.../checkout/CheckoutDetailsFragment.kt` | Lines 1132-1192 |
| Handle Response | `app/.../checkout/CheckoutDetailsFragment.kt` | Lines 1197-1231 |
| Open Razorpay | `app/.../checkout/CheckoutDetailsFragment.kt` | Lines 1257-1295: `startRazorPayment()` |
| SDK Init | `app/.../checkout/CheckoutDetailsActivity.kt` | Lines 132-133 |
| Payment Success | `app/.../checkout/CheckoutDetailsActivity.kt` | Lines 229-231 |
| Payment Error | `app/.../checkout/CheckoutDetailsActivity.kt` | Lines 238-253 |
| Confirm Payment | `app/.../checkout/CheckoutDetailsActivity.kt` | Lines 255-287 |
| Confirm Response | `app/.../checkout/UpdateUpiPaymentResponse.kt` | Lines 5-102 |

---

## Razorpay Keys

| Key | Value | Source |
|-----|-------|--------|
| **Per-Organizer Key** | `rzp_live_Rp7JvLLvgPWBDR` | From `savecheckoutdata` response (`razorpaykey` field) |
| **App Live Key** | `rzp_live_LWJipdohLzAJXF` | Constants.kt (commented out) |
| **Test Key** | `rzp_test_O2wZsbLiDlQ3q2` | Constants.kt |
| **Wallet Key** | `rzp_live_Z1sO2XXP8HR1wb` | Constants.kt |

**Always use the key from the API response** — it's the event organizer's Razorpay account key.
