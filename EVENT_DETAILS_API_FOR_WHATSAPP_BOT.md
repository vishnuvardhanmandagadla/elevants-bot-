# Event Details APIs - Complete Reference for WhatsApp Bot

## Overview

When a user selects an event, call **2 APIs** to get all the information needed to display rich event details in WhatsApp:

1. **`geteventdashboardview`** — Quick summary: what tabs/features are available, counts, sponsors
2. **`geteventoverviewbyeventid`** — Full details: description, location, speakers, products, offers, pricing, social links

---

## API 1: Event Dashboard View (Quick Summary)

### Endpoint

```
POST https://tsecure.tickets99.com/api/company/geteventdashboardview
Content-Type: application/x-www-form-urlencoded
Authorization: bearer {access_token}
Headers:
  companyid: {CompanyId}
  userloginid: {LoginId}
```

### Request

```
eventid=2D33fnE8slPbHs-CF8ElSQ==
urlcode=believeit-event
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `eventid` | String | YES | Encrypted event ID |
| `urlcode` | String | YES | Event unique code |

### Response (2884 bytes)

```json
{
  "statusid": 1,
  "statusmessage": "Valid",

  "eventdetails": {
    "EventId": "2D33fnE8slPbHs-CF8ElSQ==",
    "EventName": "BELIEVE THIS IS IT CONVENTION 2025",
    "EventLogoPath": "https://etpub.s3.amazonaws.com/Events/Images/126149_08_28_2024_03_42_13.png",
    "UniqueCode": "believeit-event",
    "InstagramURL": "https://www.instagram.com/tickets99_official/",
    "LinkedURL": "https://www.linkedin.com/company/tickets99",
    "FacebookURL": "https://www.facebook.com/tickets99",
    "TwitterURL": "https://x.com/tickets99_",

    // FEATURE AVAILABILITY FLAGS (what this event has)
    "ishavingtickets": true,
    "ishavingspeakers": true,
    "ishavingsponsors": true,
    "ishavingexhibitors": true,
    "ishavingoffers": true,
    "ishavingrewards": true,
    "ishavingchallenges": true,
    "ishavingmessages": true,
    "ishavingnetwork": true,
    "ishavingkeynote": true,
    "ishavingagenda": false,
    "ishavingfaq": false,
    "ishavingeventraffle": true,

    // COUNTS (for showing in bot message)
    "ticketscount": 26,
    "speakerscount": 108,
    "sponsorscount": 51,
    "exhibitorscount": 21,
    "offerscount": 2,
    "rewardscount": 41,
    "challengescount": 3,
    "messagescount": 14,
    "networkattendeescount": 1731,
    "agendatopicscount": 0,
    "faquestionscount": 0,
    "totalattendeesjoinedincommunity": 168,

    // TAB NAMES (customizable per event)
    "ticketstabname": "Tickets",
    "speakerstabname": "Artists",
    "sponsorstabname": "Sponsors",
    "exhibitorstabname": "Exhibitor",
    "offerstabname": "Event Offers",
    "rewardstabname": "Rewards",
    "challengestabname": "Challenge",
    "messagestabname": "Messages",
    "networktabname": "Network",
    "detailstabname": "About",

    // USER CONTEXT
    "usertype": 1,
    "usertypename": "organizer",
    "isorganizer": true,
    "ispresenter": false,
    "isjoinedinthecommunity": true
  },

  // TOP SPONSORS (quick list)
  "sponsors": [
    {
      "sponsorid": "Yp4Yq9rB225aKXC2cGk4Ww==",
      "sponsorname": "TICKETS99",
      "sponsorlogo": "https://etpub.s3.amazonaws.com/Company/ContactImages/126149_06_19_2025_10_53_42",
      "uniquecode": "GHJKL"
    },
    {
      "sponsorid": "GYKRici85qhL5 TvPKhLUw==",
      "sponsorname": "ESTHETIC",
      "sponsorlogo": "https://etpub.s3.amazonaws.com/Company/ContactImages/126149_08_29_2024_06_01_46",
      "uniquecode": "esthetic"
    },
    {
      "sponsorid": "aFlVqMylawP7fnid 7s9xA==",
      "sponsorname": "Coffee Bloom",
      "sponsorlogo": "https://...",
      "uniquecode": "Coffee-bloom1"
    },
    {
      "sponsorid": "1eRqgD8qJ441LR4QtkzR1A==",
      "sponsorname": "RENDEZ-VOUS",
      "sponsorlogo": "https://...",
      "uniquecode": "Rendezvous"
    },
    {
      "sponsorid": "nts7fITEm8KOcCRWnTOCdw==",
      "sponsorname": "Kitchen Palace",
      "sponsorlogo": "https://...",
      "uniquecode": "Kitchen-palace"
    }
  ],

  // ATTENDEE PROFILE PICTURES (for social proof)
  "attendeepictures": [
    { "attendeepicture": "https://etpub.s3.amazonaws.com/Company/ContactImages/126149_10_25_2024_01_16_02" },
    { "attendeepicture": "https://etpub.s3.amazonaws.com/Company/ContactImages/126149_02_21_2024_07_43_51" },
    { "attendeepicture": "https://etmainwebsite.s3.amazonaws.com/user.jpg" }
  ]
}
```

### Key Fields for WhatsApp Bot

| Field | Use Case |
|-------|----------|
| `ticketscount: 26` | "26 ticket types available" |
| `speakerscount: 108` | "108 speakers/artists" |
| `sponsorscount: 51` | "51 sponsors" |
| `networkattendeescount: 1731` | "1,731 attendees registered" |
| `ishavingtickets: true` | Show "Buy Tickets" option |
| `ishavingoffers: true` | Show "Event Offers" option |
| `ishavingeventraffle: true` | Show "Raffle" option |
| `speakerstabname: "Artists"` | Use custom tab name in messages |

---

## API 2: Event Overview (Full Details)

### Endpoint

```
GET https://tsecure.tickets99.com/api/event/geteventoverviewbyeventid
Authorization: bearer {access_token}
Content-Type: application/x-www-form-urlencoded
```

### Request

```
Query Params:
  eventid=2D33fnE8slPbHs-CF8ElSQ==
  userloginid=/QJ9j35jT1FYjhNPvP/n5w==
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `eventid` | String | YES | Encrypted event ID |
| `userloginid` | String | YES | Encrypted user login ID |

### Response (63,913 bytes — very large!)

```json
{
  // ============ CORE EVENT INFO ============
  "eventname": "BELIEVE THIS IS IT CONVENTION 2025",
  "eventuniquecode": "believeit-event",
  "eventtype": "Offline",
  "eventtypes": " Conference",
  "eventcategories": "",

  // ============ DATE & TIME ============
  "eventstartdate": "2025 December 31 6:00 PM - 2026 June 30 11:00 PM IST, (5 day Event)",
  "eventstartdatetime": "12/31/2025 6:00:00 PM",
  "eventenddatetime": "6/30/2026 11:00:00 PM",
  "eventenddate": "Jun 30 2026 12:00AM",
  "timezone": "IST",
  "timezonecode": "IST",

  // ============ LOCATION (FULL ADDRESS) ============
  "eventlocation": "Gorakhpur chidiyaghar, Bashratpur, Gorakhpur, Uttar Pradesh, India",
  "street": "",
  "city": "Gorakhpur",
  "state": "Uttar Pradesh",
  "country": "India",
  "zipcode": "273001",
  "latitude": "26.76055449999999",
  "longitude": "83.3731675",
  "placeid": "ChIJO5C3gFJFkTkRRbMoliCS-ts",

  // ============ EVENT IMAGE & LOGO ============
  "eventimage": "https://etpub.s3.amazonaws.com/Events/Images/126149_08_28_2024_03_42_13.png",
  "eventlogopath": "https://etpub.s3.amazonaws.com/Company/04_12_2025_02_53_00",

  // ============ DESCRIPTION (HTML) ============
  "eventdescription": "<div id=\"about-event\"><div id=\"pEventDesc\" class=\"comment\"><p>2 DAYS OF LIFE-CHANGING AND BUSINESS-BUILDING TEACHING FROM THIS IS IT TEAM LEADERS!</p><p>Can't make it to Orlando for our Believe This Is It Convention 2025? No worries! We've got you covered.</p><p>Get ready to experience all the excitement, inspiration, and transformation!</p><p>With access to all the speakers and action through live streams, and so much more, you won't miss a moment of the action.</p><p>Don't let distance hold you back from joining us for this unforgettable event. Purchase your Virtual Ticket today and get ready to believe!</p><p>Secure your spot now!</p></div></div>",

  // ============ PRICING ============
  "minprice": 0.00,
  "maxprice": 60000.00,
  "currencysign": "&#x20B9;",
  "currencyid": 2,

  // ============ AVAILABILITY FLAGS ============
  "IsRecurringEvent": false,
  "isticketpurchaseavailable": true,
  "isdonationsavailable": true,
  "isboothpurchaseavailable": true,
  "issponsorhipavailable": true,
  "isvolunteersavailable": true,
  "eventoffersavailable": true,
  "eventproductsavailable": true,

  // ============ ENGAGEMENT METRICS ============
  "isfavourite": true,
  "isfollowed": true,
  "followerscount": 3,
  "averagerating": 4.50,
  "totalratingscount": 8,
  "totalrecommend": 2,

  // ============ ORGANIZER INFO ============
  "organizername": "Events Tickets99",
  "organizercompanyname": "COREVANCE SYSTEMS PRIVATE LIMITED EVENTTITANS",
  "organizerdescription": "<p>cfghjvjh</p>",
  "organizeremailid": "",
  "organizercontactnumber": "8121315652",
  "organizerwebsite": "https://tickets99.com/",
  "organizerloginid": "/QJ9j35jT1FYjhNPvP/n5w==",
  "organizercurrentdatetime": "2/26/2026 3:29:55 PM",
  "IsEventOrganizer": true,

  // ============ SOCIAL LINKS ============
  "eventfacebookurl": "https://www.facebook.com/tickets99",
  "eventtwitterurl": "https://x.com/tickets99_",
  "eventlinkedurl": "https://www.linkedin.com/company/tickets99",
  "eventinstagramurl": "https://www.instagram.com/tickets99_official/",
  "eventyoutubeurl": "",
  "companyfaceboolurl": "https://www.facebook.com/tickets99",
  "companytwitterurl": "https://x.com/tickets99_",
  "companylinkedinurl": "https://www.linkedin.com/company/tickets99",
  "companywebsite": "https://tickets99.com/",

  // ============ CALENDAR LINK ============
  "googlecalendarlink": "https://calendar.google.com/calendar/render?action=TEMPLATE&text=BELIEVE+THIS+IS+IT+CONVENTION+2025&ctz=Asia/Kolkata&location=Gorakhpur+chidiyaghar...&dates=20251231T180000Z/20260630T230000Z&details=...",

  // ============ BUTTON LABELS ============
  "buyticket": "Register Now",
  "buysponsor": "Become a Sponsor",
  "pickbooth": "Pick a Booth",
  "ischeckbuyticket": true,
  "ischeckbuysponsor": true,
  "ischeckpickbooth": true,
  "autoapproval": true,

  // ============ SPEAKERS/ARTISTS (108 total, sample below) ============
  "eventspeakers": [
    {
      "companyuserid": "MR1r00WYa9QcYzK1H-pGsQ==",
      "speakerfirstname": "Santosh",
      "speakerlastname": "Reddy",
      "speakertitle": "Attorney",
      "speakercompanyname": "Somireddy Law",
      "speakerimagepath": "https://etpub.s3.amazonaws.com/Company/ContactImages/126149_10_17_2024_06_40_31",
      "profilecode": "59499027",
      "facebookurl": "",
      "instagramurl": "",
      "linkedinurl": "",
      "twitterurl": "",
      "isspeakerfavourite": false
    },
    {
      "companyuserid": "OC8rVSoUxWgK ZzmZiXSuw==",
      "speakerfirstname": "Ankit",
      "speakerlastname": "Kumar",
      "speakertitle": "Technical Support",
      "speakercompanyname": "Coffee Bloom",
      "speakerimagepath": "https://etpub.s3.amazonaws.com/Company/ContactImages/126149_09_30_2024_10_57_26",
      "profilecode": "33205065"
    },
    {
      "companyuserid": "DZ3syXgnXmex6dGlopzB5g==",
      "speakerfirstname": "Kenny",
      "speakerlastname": "Drake",
      "speakertitle": "Founder",
      "speakercompanyname": "STANZONE INC.",
      "speakerimagepath": "https://etpub.s3.amazonaws.com/Company/ContactImages/126149_09_03_2024_04_24_53",
      "profilecode": "71959365"
    },
    {
      "speakerfirstname": "Mariono",
      "speakerlastname": "Rose",
      "speakertitle": "Digital Marketer",
      "speakercompanyname": "Xperiences"
    },
    {
      "speakerfirstname": "Michael",
      "speakerlastname": "Holding",
      "speakertitle": "Creative Director",
      "speakercompanyname": "Xperiences"
    }
    // ... 103 more speakers
  ],

  // ============ SPONSORS (5 shown) ============
  "eventsponsors": [
    {
      "sponsorid": "Yp4Yq9rB225aKXC2cGk4Ww==",
      "sponsorcompanyname": "TICKETS99",
      "sponsorcompanylogo": "https://etpub.s3.amazonaws.com/Company/ContactImages/126149_06_19_2025_10_53_42",
      "uniquecode": "GHJKL"
    },
    {
      "sponsorcompanyname": "ESTHETIC",
      "sponsorcompanylogo": "https://..."
    },
    {
      "sponsorcompanyname": "Coffee Bloom",
      "sponsorcompanylogo": "https://..."
    },
    {
      "sponsorcompanyname": "RENDEZ-VOUS",
      "sponsorcompanylogo": "https://..."
    },
    {
      "sponsorcompanyname": "Kitchen Palace",
      "sponsorcompanylogo": "https://..."
    }
  ],

  // ============ EXHIBITORS & SPONSORS COMBINED (51 entries) ============
  "eventsponsorsandexhibitors": [
    {
      "CompanyName": "COFFEE-BLOOM",
      "AccountName": "Coffee Bloom",
      "uniquecode": "Coffee-bloom1"
    },
    {
      "CompanyName": "ESTHETIC",
      "AccountName": "ESTHETIC",
      "uniquecode": "Esthetic"
    }
    // ... 49 more
  ],

  // ============ EVENT OFFERS (2 offers) ============
  "eventoffers": [
    {
      "offerid": "jV9Kx qJkm1EbFCOEBCs2g==",
      "offertitle": "10% OFF",
      "offerdescription": "<p>Purchase our property in September and you can avail 10% OFF</p>",
      "imagepath": "https://etpub.s3.amazonaws.com/Events/Images/126149_09_09_2024_11_20_37.png",
      "isproduct": false
    },
    {
      "offerid": "s4KIPsqGSOitxQmE0vcRiA==",
      "offertitle": "10% OFF",
      "offerdescription": "Purchase our property in September and you can avail 10% OFF",
      "imagepath": "https://...",
      "isproduct": false
    }
  ],

  // ============ PRODUCTS/MARKETPLACE (70+ products!) ============
  "evenproducts": [
    {
      "subscriptionid": "IljqBGaR9rz0B3g81b1JHQ==",
      "subscriptionname": "Maryland Books",
      "subscriptionimagepath": "https://etpub.s3.amazonaws.com/Subscriptions/126149_03_14_2024_06_21_45",
      "subscriptiondescription": "<p>blue crabs and the city of Baltimore...</p>"
    },
    {
      "subscriptionid": "W9tsAgI-8Tc1JDfdvyymig==",
      "subscriptionname": "Prasadam",
      "subscriptionimagepath": "https://...",
      "subscriptiondescription": "<p>Pack of 2 (Qty each 200gms)</p>"
    },
    {
      "subscriptionname": "Exotic Animal Interaction",
      "subscriptiondescription": "<p>Interaction with 1 Bird</p>"
    },
    {
      "subscriptionname": "Train Ride",
      "subscriptiondescription": "<p>For 2 to 18 years</p>"
    },
    {
      "subscriptionname": "ATV RIDE"
    },
    {
      "subscriptionname": "ZIPLINE"
    },
    {
      "subscriptionname": "PAINT BALL"
    },
    {
      "subscriptionname": "ARCHERY"
    },
    {
      "subscriptionname": "Go Karting"
    },
    {
      "subscriptionname": "I phone 20 Pro",
      "subscriptiondescription": "<p>well performance</p>"
    }
    // ... 60+ more products
  ],

  // ============ ARTISTS ============
  "EventArtists": [
    {
      "ArtistId": 244,
      "FullName": "SHAMS",
      "BrandName": "",
      "Image": "https://etpub.s3.amazonaws.com/Company/ContactImages/126149_09_23_2024_03_21_00",
      "Title": "",
      "EventCount": 1,
      "EventDate": "28 Dec 2025,29 Dec 2025,30 Dec 2025"
    }
  ],

  // ============ ICS CALENDAR FILE ============
  "icsFileContent": "BEGIN:VCALENDAR\r\nVERSION:2.0\r\n..."
}
```

---

## Python Implementation for WhatsApp Bot

```python
import requests
import re


class EventDetailsBot:
    BASE_URL = "https://tsecure.tickets99.com"

    def __init__(self, token, login_id, company_id):
        self.token = token
        self.login_id = login_id
        self.company_id = company_id
        self.headers = {
            "Authorization": f"bearer {self.token}",
            "Content-Type": "application/x-www-form-urlencoded"
        }

    def get_event_dashboard(self, event_id: str, unique_code: str) -> dict:
        """Quick summary: feature counts, sponsors, availability flags."""
        url = f"{self.BASE_URL}/api/company/geteventdashboardview"
        headers = {
            **self.headers,
            "companyid": self.company_id,
            "userloginid": self.login_id
        }
        data = {
            "eventid": event_id,
            "urlcode": unique_code
        }
        response = requests.post(url, headers=headers, data=data)
        return response.json()

    def get_event_overview(self, event_id: str) -> dict:
        """Full event details: description, location, speakers, products, offers."""
        url = f"{self.BASE_URL}/api/event/geteventoverviewbyeventid"
        params = {
            "eventid": event_id,
            "userloginid": self.login_id
        }
        response = requests.get(url, headers=self.headers, params=params)
        return response.json()

    def strip_html(self, html: str) -> str:
        """Remove HTML tags for WhatsApp plain text."""
        if not html:
            return ""
        clean = re.sub(r'<[^>]+>', '', html)
        clean = clean.replace('&nbsp;', ' ').replace('&amp;', '&')
        return clean.strip()

    def format_event_for_whatsapp(self, event_id: str, unique_code: str) -> str:
        """
        Get event details and format as a WhatsApp message.
        Calls both APIs and combines the data.
        """
        # Call both APIs
        dashboard = self.get_event_dashboard(event_id, unique_code)
        overview = self.get_event_overview(event_id)

        details = dashboard.get("eventdetails", {})

        # Strip HTML from description
        description = self.strip_html(overview.get("eventdescription", ""))
        if len(description) > 300:
            description = description[:300] + "..."

        # Format speakers (top 5)
        speakers = overview.get("eventspeakers", [])
        speaker_names = []
        seen = set()
        for s in speakers:
            name = f"{s.get('speakerfirstname', '')} {s.get('speakerlastname', '')}".strip()
            if name and name not in seen:
                seen.add(name)
                title = s.get("speakertitle", "")
                company = s.get("speakercompanyname", "")
                speaker_names.append(f"  - {name} ({title}, {company})")
            if len(speaker_names) >= 5:
                break

        # Format sponsors (top 5)
        sponsors = dashboard.get("sponsors", [])
        sponsor_names = [f"  - {s['sponsorname']}" for s in sponsors[:5]]

        # Format offers
        offers = overview.get("eventoffers", [])
        offer_texts = [f"  - {o['offertitle']}: {self.strip_html(o.get('offerdescription', ''))}" for o in offers[:3]]

        # Format products (top 5)
        products = overview.get("evenproducts", [])
        product_names = [f"  - {p['subscriptionname']}" for p in products[:5]]

        # Build the message
        msg = f"""*{overview.get('eventname', '')}*

{overview.get('eventtype', '')} Event | {overview.get('eventtypes', '').strip()}

*Date & Time:*
{overview.get('eventstartdate', '')}

*Location:*
{overview.get('eventlocation', '')}
{overview.get('city', '')}, {overview.get('state', '')}, {overview.get('country', '')} - {overview.get('zipcode', '')}

*Google Maps:*
https://www.google.com/maps?q={overview.get('latitude', '')},{overview.get('longitude', '')}

*About:*
{description}

*Price Range:* {overview.get('currencysign', '')} {overview.get('minprice', 0):,.0f} - {overview.get('currencysign', '')} {overview.get('maxprice', 0):,.0f}

*Rating:* {overview.get('averagerating', 0)}/5 ({overview.get('totalratingscount', 0)} ratings)
*Attendees:* {details.get('networkattendeescount', 0):,} registered
*Followers:* {overview.get('followerscount', 0)}"""

        if speaker_names:
            remaining = details.get('speakerscount', len(speaker_names)) - len(speaker_names)
            msg += f"\n\n*{details.get('speakerstabname', 'Speakers')}* ({details.get('speakerscount', 0)}):\n"
            msg += "\n".join(speaker_names)
            if remaining > 0:
                msg += f"\n  ... and {remaining} more"

        if sponsor_names:
            msg += f"\n\n*{details.get('sponsorstabname', 'Sponsors')}* ({details.get('sponsorscount', 0)}):\n"
            msg += "\n".join(sponsor_names)

        if offer_texts:
            msg += f"\n\n*{details.get('offerstabname', 'Offers')}* ({details.get('offerscount', 0)}):\n"
            msg += "\n".join(offer_texts)

        if product_names:
            remaining_products = len(products) - len(product_names)
            msg += f"\n\n*Products/Activities* ({len(products)}):\n"
            msg += "\n".join(product_names)
            if remaining_products > 0:
                msg += f"\n  ... and {remaining_products} more"

        # Organizer info
        msg += f"""

*Organized by:* {overview.get('organizercompanyname', '')}
*Contact:* {overview.get('organizercontactnumber', '')}
*Website:* {overview.get('organizerwebsite', '')}"""

        # Social links
        socials = []
        if overview.get("eventfacebookurl"):
            socials.append(f"Facebook: {overview['eventfacebookurl']}")
        if overview.get("eventinstagramurl"):
            socials.append(f"Instagram: {overview['eventinstagramurl']}")
        if overview.get("eventtwitterurl"):
            socials.append(f"X/Twitter: {overview['eventtwitterurl']}")
        if socials:
            msg += "\n\n*Social:*\n" + "\n".join(socials)

        # Calendar link
        if overview.get("googlecalendarlink"):
            msg += f"\n\n*Add to Calendar:*\n{overview['googlecalendarlink']}"

        # Action menu
        msg += "\n\n*What would you like to do?*"
        if overview.get("isticketpurchaseavailable"):
            msg += f"\n1. {overview.get('buyticket', 'Buy Tickets')} ({details.get('ticketscount', 0)} types available)"
        if overview.get("isdonationsavailable"):
            msg += "\n2. Make a Donation"
        if overview.get("eventproductsavailable"):
            msg += f"\n3. Browse Products ({len(products)} items)"
        msg += "\n4. Share Event"
        msg += "\n5. Add to Calendar"
        if overview.get("organizercontactnumber"):
            msg += "\n6. Contact Organizer"

        return msg


# =============================================
# USAGE
# =============================================

bot = EventDetailsBot(
    token="your_token",
    login_id="/QJ9j35jT1FYjhNPvP/n5w==",
    company_id="+TM3392YnwayWlQCl0oqDw=="
)

# Get formatted event details for WhatsApp
message = bot.format_event_for_whatsapp(
    event_id="2D33fnE8slPbHs-CF8ElSQ==",
    unique_code="believeit-event"
)

# Send via WhatsApp API
send_whatsapp_message(user_phone, message)
```

---

## Example WhatsApp Message Output

```
*BELIEVE THIS IS IT CONVENTION 2025*

Offline Event | Conference

*Date & Time:*
2025 December 31 6:00 PM - 2026 June 30 11:00 PM IST, (5 day Event)

*Location:*
Gorakhpur chidiyaghar, Bashratpur, Gorakhpur, Uttar Pradesh, India
Gorakhpur, Uttar Pradesh, India - 273001

*Google Maps:*
https://www.google.com/maps?q=26.76055449999999,83.3731675

*About:*
2 DAYS OF LIFE-CHANGING AND BUSINESS-BUILDING TEACHING FROM THIS IS IT
TEAM LEADERS! Can't make it to Orlando for our Believe This Is It Convention
2025? No worries! We've got you covered. Get ready to experience all the
excitement, inspiration, and transformation!...

*Price Range:* ₹0 - ₹60,000

*Rating:* 4.5/5 (8 ratings)
*Attendees:* 1,731 registered
*Followers:* 3

*Artists* (108):
  - Santosh Reddy (Attorney, Somireddy Law)
  - Ankit Kumar (Technical Support, Coffee Bloom)
  - Kenny Drake (Founder, STANZONE INC.)
  - Mariono Rose (Digital Marketer, Xperiences)
  - Michael Holding (Creative Director, Xperiences)
  ... and 103 more

*Sponsors* (51):
  - TICKETS99
  - ESTHETIC
  - Coffee Bloom
  - RENDEZ-VOUS
  - Kitchen Palace

*Event Offers* (2):
  - 10% OFF: Purchase our property in September and you can avail 10% OFF

*Products/Activities* (70):
  - Maryland Books
  - Prasadam
  - Exotic Animal Interaction
  - Train Ride
  - ATV RIDE
  ... and 65 more

*Organized by:* COREVANCE SYSTEMS PRIVATE LIMITED EVENTTITANS
*Contact:* 8121315652
*Website:* https://tickets99.com/

*Social:*
Facebook: https://www.facebook.com/tickets99
Instagram: https://www.instagram.com/tickets99_official/
X/Twitter: https://x.com/tickets99_

*Add to Calendar:*
https://calendar.google.com/calendar/render?action=TEMPLATE&text=BELIEVE+THIS+IS+IT+CONVENTION+2025...

*What would you like to do?*
1. Register Now (26 types available)
2. Make a Donation
3. Browse Products (70 items)
4. Share Event
5. Add to Calendar
6. Contact Organizer
```

---

## Tips for WhatsApp Bot

1. **HTML Stripping** — The `eventdescription` contains HTML. Strip tags before sending to WhatsApp
2. **Large Response** — `geteventoverviewbyeventid` returns 64KB. Parse only what you need
3. **Google Maps Link** — Build from `latitude` + `longitude` fields
4. **Calendar** — Send `googlecalendarlink` directly — it opens Google Calendar
5. **Currency** — `currencysign` is HTML entity (`&#x20B9;` = ₹). Decode before display
6. **Product Images** — Multiple images separated by comma in `subscriptionimagepath`
7. **Speaker Dedup** — Response may have duplicate speakers. Deduplicate by `profilecode`
8. **Custom Tab Names** — Event organizers can rename tabs (e.g., "Speakers" → "Artists"). Use `speakerstabname` from dashboard API

---

## Both APIs Combined — Quick Reference

| What You Need | Which API | Field |
|---------------|-----------|-------|
| Event name | Overview | `eventname` |
| Full address | Overview | `eventlocation` + `city` + `state` + `country` + `zipcode` |
| GPS coordinates | Overview | `latitude`, `longitude` |
| Date & time | Overview | `eventstartdate` |
| Description | Overview | `eventdescription` (HTML — strip tags!) |
| Price range | Overview | `minprice`, `maxprice`, `currencysign` |
| Is recurring? | Overview | `IsRecurringEvent` |
| Has tickets? | Overview | `isticketpurchaseavailable` |
| Has donations? | Overview | `isdonationsavailable` |
| Has products? | Overview | `eventproductsavailable` |
| Speakers list | Overview | `eventspeakers[]` |
| Sponsors list | Overview / Dashboard | `eventsponsors[]` / `sponsors[]` |
| Products list | Overview | `evenproducts[]` |
| Offers list | Overview | `eventoffers[]` |
| Artists | Overview | `EventArtists[]` |
| Feature counts | Dashboard | `ticketscount`, `speakerscount`, etc. |
| Attendee count | Dashboard | `networkattendeescount` |
| Custom tab names | Dashboard | `ticketstabname`, `speakerstabname`, etc. |
| Social links | Overview | `eventfacebookurl`, `eventinstagramurl`, etc. |
| Google Calendar | Overview | `googlecalendarlink` |
| Organizer info | Overview | `organizername`, `organizercontactnumber`, etc. |
| Rating | Overview | `averagerating`, `totalratingscount` |
| Button labels | Overview | `buyticket`, `buysponsor`, `pickbooth` |
