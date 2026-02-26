# WhatsApp Cloud API — All Message Types Reference

Complete reference of every message type available in the WhatsApp Business Cloud API.

---

## 1. Standard Message Types

| #   | Type          | API `type` Value | Limits                                        | Key Parameters                                     | Use Case                                    |
|:---:|:------------- |:---------------- |:--------------------------------------------- |:-------------------------------------------------- |:------------------------------------------- |
| 1   | **Text**      | `text`           | Max 4,096 chars                               | `body`, `preview_url`                              | General messages, responses, notifications  |
| 2   | **Image**     | `image`          | 5 MB, JPEG / PNG                              | `link` or `id`, `caption`                          | QR codes, event posters, product photos     |
| 3   | **Video**     | `video`          | 16 MB, MP4 / 3GP (H.264 + AAC)               | `link` or `id`, `caption`                          | Event trailers, how-to guides               |
| 4   | **Audio**     | `audio`          | 16 MB, AAC / MP4 / MPEG / AMR / OGG          | `link` or `id`                                     | Voice messages, announcements               |
| 5   | **Document**  | `document`       | 100 MB, PDF / DOC / XLS / PPT                 | `link` or `id`, `filename`, `caption`              | Invoices, tickets, receipts                 |
| 6   | **Sticker**   | `sticker`        | 100 KB static / 500 KB animated, WebP 512x512 | `link` or `id`                                     | Branding, fun responses                     |
| 7   | **Location**  | `location`       | —                                             | `latitude`, `longitude`, `name`, `address`         | Venue pins, store locations, event maps     |
| 8   | **Contacts**  | `contacts`       | Max 10 contacts per message                   | `name`, `phones[]`, `emails[]`, `addresses[]`      | Share support contacts, organizer info      |
| 9   | **Reaction**  | `reaction`       | 1 emoji, message must be < 30 days old        | `message_id`, `emoji`                              | Acknowledge user messages                   |

---

## 2. Interactive Message Types

All interactive messages use `type: "interactive"` with a sub-type in the `interactive` object.

### 2.1 Reply Buttons

| Property           | Detail                                                  |
|:------------------ |:------------------------------------------------------- |
| **API type**       | `interactive.type = "button"`                           |
| **Max buttons**    | **3**                                                   |
| **Button title**   | Max 20 chars each                                       |
| **Button ID**      | Max 256 chars each                                      |
| **Header**         | Optional — text (60 chars), image, video, or document   |
| **Body**           | Required — max 1,024 chars                              |
| **Footer**         | Optional — max 60 chars                                 |

**Best for:** Yes/No confirmations, quick choices (2–3 options), OTP send/cancel.

```json
{
  "type": "interactive",
  "interactive": {
    "type": "button",
    "body": { "text": "Confirm your booking?" },
    "action": {
      "buttons": [
        { "type": "reply", "reply": { "id": "confirm_yes", "title": "Yes" } },
        { "type": "reply", "reply": { "id": "confirm_no", "title": "No" } }
      ]
    }
  }
}
```

**Our bot uses this for:**

| Where                     | Buttons Shown                        |
|:------------------------- |:------------------------------------ |
| Booking confirm / cancel  | `Yes` / `No`                         |
| Send OTP prompt           | `Send OTP` / `Cancel`                |
| Prefilled details confirm | `Yes, continue` / `Edit details`     |
| OTP retry                 | `Resend OTP` / `Cancel`              |

---

### 2.2 List Message

| Property             | Detail                                                |
|:-------------------- |:----------------------------------------------------- |
| **API type**         | `interactive.type = "list"`                           |
| **Max sections**     | **10**                                                |
| **Max rows TOTAL**   | **10** (across ALL sections combined)                 |
| **Row title**        | Max 24 chars                                          |
| **Row description**  | Max 72 chars                                          |
| **Row ID**           | Max 200 chars                                         |
| **Section title**    | Max 24 chars                                          |
| **Button text**      | Max 20 chars (the dropdown trigger label)             |
| **Header**           | Optional — text only (max 60 chars)                   |
| **Body**             | Required — max 1,024 chars                            |
| **Footer**           | Optional — max 60 chars                               |

**Best for:** Selection menus with 4–10 options, paginated lists, categorized items.

```json
{
  "type": "interactive",
  "interactive": {
    "type": "list",
    "body": { "text": "Select an event:" },
    "action": {
      "button": "View Events",
      "sections": [
        {
          "title": "Available Events",
          "rows": [
            { "id": "evt_0", "title": "Concert Night", "description": "₹500 - 28 Feb" },
            { "id": "evt_1", "title": "Temple Darshan", "description": "₹50 - Multiple dates" }
          ]
        }
      ]
    }
  }
}
```

**Our bot uses this for:**

| Where                             | Rows / Sections                                  |
|:--------------------------------- |:------------------------------------------------ |
| Event selection                   | 10 events per page, single section, pagination   |
| Date selection (recurring)        | 10 dates per page, single section, pagination    |
| Time slot selection (recurring)   | 10 slots per page, grouped by Morning / Afternoon / Evening sections |

---

### 2.3 CTA URL Button (Call-to-Action)

| Property           | Detail                                                |
|:------------------ |:----------------------------------------------------- |
| **API type**       | `interactive.type = "cta_url"`                        |
| **Max buttons**    | **2** (1 URL + 1 phone, or 2 URLs)                   |
| **Button text**    | Max 20 chars                                          |
| **URL**            | Must start with `https://`                            |
| **Header**         | Optional — text or image                              |
| **Body**           | Required — max 1,024 chars                            |
| **Footer**         | Optional — max 60 chars                               |

**Best for:** Payment links, website redirects, download links.

```json
{
  "type": "interactive",
  "interactive": {
    "type": "cta_url",
    "body": { "text": "Complete your payment:" },
    "action": {
      "name": "cta_url",
      "parameters": {
        "display_text": "Pay Now",
        "url": "https://rzp.io/i/abc123"
      }
    }
  }
}
```

**Potential use:** Payment checkout links, event page links, ticket download links.

---

### 2.4 Flow Message

| Property           | Detail                                                |
|:------------------ |:----------------------------------------------------- |
| **API type**       | `interactive.type = "flow"`                           |
| **CTA button**     | Max 20 chars (no emoji)                               |
| **Body**           | Required — max 1,024 chars                            |
| **Footer**         | Optional — max 60 chars                               |
| **Requires**       | Pre-built WhatsApp Flow (created in Business Manager) |

**Best for:** Multi-step forms, surveys, registration — all rendered natively inside WhatsApp.

**Supported UI elements inside Flows:**

| Element          | Description                             |
|:---------------- |:--------------------------------------- |
| Text Input       | Single-line or multi-line text fields   |
| Dropdown         | Select from a list of options           |
| Radio Buttons    | Single selection from visible options   |
| Checkboxes       | Multi-select from visible options       |
| Date Picker      | Native calendar date selector           |
| Opt-in           | Toggle / checkbox for consent           |
| Image            | Display images within the flow          |
| Embedded Link    | Clickable links inside flow screens     |

**Potential use:** Attendee registration form, feedback survey, seat selection UI.

---

### 2.5 Location Request

| Property           | Detail                                                |
|:------------------ |:----------------------------------------------------- |
| **API type**       | `interactive.type = "location_request_message"`       |
| **Body**           | Required — max 1,024 chars                            |

**Best for:** Collecting user's GPS location — for delivery, nearest store, local events.

```json
{
  "type": "interactive",
  "interactive": {
    "type": "location_request_message",
    "body": { "text": "Share your location to find events near you." },
    "action": { "name": "send_location" }
  }
}
```

**Potential use:** "Find events near me", delivery address, check-in verification.

---

### 2.6 Single Product Message

| Property           | Detail                                                |
|:------------------ |:----------------------------------------------------- |
| **API type**       | `interactive.type = "product"`                        |
| **Requires**       | Facebook Commerce catalog linked to WhatsApp          |
| **Body**           | Optional — max 1,024 chars                            |
| **Footer**         | Optional — max 60 chars                               |

**Best for:** Showcasing a single product with image, price, description from catalog.

---

### 2.7 Multi-Product Message

| Property           | Detail                                                |
|:------------------ |:----------------------------------------------------- |
| **API type**       | `interactive.type = "product_list"`                   |
| **Max products**   | **30** total                                          |
| **Max sections**   | **10**                                                |
| **Header**         | Required — text only                                  |
| **Body**           | Required — max 1,024 chars                            |
| **Requires**       | Facebook Commerce catalog                             |

**Best for:** Product browsing, merchandise catalogs, multiple ticket types.

---

### 2.8 Order Details Message

| Property           | Detail                                                |
|:------------------ |:----------------------------------------------------- |
| **API type**       | `interactive.type = "order_details"`                  |
| **Body**           | Required                                              |
| **Requires**       | Catalog items or custom order data                    |

**Best for:** Order confirmation with itemized breakdown, payment receipts, order status updates.

---

### 2.9 Address Message

| Property           | Detail                                                |
|:------------------ |:----------------------------------------------------- |
| **API type**       | `interactive.type = "address_message"`                |
| **Availability**   | **India and Singapore only**                          |
| **Body**           | Required                                              |

**Best for:** Collecting shipping/billing addresses via native in-app form.

---

## 3. Other Special Types

| #   | Type                   | API Value                                                      | Use Case                                                              |
|:---:|:---------------------- |:-------------------------------------------------------------- |:--------------------------------------------------------------------- |
| 1   | **Template**           | `type = "template"`                                            | Pre-approved messages for 24hr+ conversations. Notifications, OTPs.   |
| 2   | **Typing Indicator**   | `status: "read"` + `message_id` + `typing_indicator`           | Shows "typing..." for up to 25 seconds                                |
| 3   | **Read Receipt**       | `status: "read"` + `message_id`                                | Blue double-tick on user's message                                    |

---

## 4. Quick Comparison — Which to Use When?

| #   | Scenario                       | Best Message Type                | Why                                      |
|:---:|:------------------------------ |:-------------------------------- |:---------------------------------------- |
| 1   | Yes / No question              | **Reply Buttons**                | Fast tap, no typing needed               |
| 2   | Pick from 2–3 options          | **Reply Buttons**                | Visible without opening anything         |
| 3   | Pick from 4–10 options         | **List Message**                 | Clean dropdown menu                      |
| 4   | Pick from 10+ options          | **List Message + pagination**    | Type "more" for next page                |
| 5   | Categorized options            | **List Message (multi-section)** | Group by category in sections            |
| 6   | Send a clickable link          | **CTA URL Button**               | Tappable button, not raw URL             |
| 7   | Collect multiple form fields   | **Flow**                         | Native multi-step form in-app            |
| 8   | Show venue on map              | **Location**                     | Native map pin, tappable for directions  |
| 9   | Ask user's GPS location        | **Location Request**             | Opens native GPS share screen            |
| 10  | Send ticket / invoice PDF      | **Document**                     | Native file attachment                   |
| 11  | Send event poster              | **Image**                        | Inline preview with caption              |
| 12  | Send QR code                   | **Image**                        | Inline image with caption                |
| 13  | Order confirmation             | **Order Details** or **Text**    | Structured or simple text                |
| 14  | Collect shipping address       | **Address Message**              | Native form (India / Singapore only)     |
| 15  | Product showcase               | **Single / Multi Product**       | Facebook catalog integration             |
| 16  | Start conversation after 24hr  | **Template**                     | Required by WhatsApp policy              |
| 17  | Show "typing..." while loading | **Typing Indicator**             | Natural feel while processing            |

---

## 5. Character Limits

| #   | Element                         | Max Length    |
|:---:|:------------------------------- |:------------ |
| 1   | Text message body               | 4,096 chars  |
| 2   | Interactive body                | 1,024 chars  |
| 3   | Interactive header (text)       | 60 chars     |
| 4   | Interactive footer              | 60 chars     |
| 5   | Reply button title              | 20 chars     |
| 6   | Reply button ID                 | 256 chars    |
| 7   | List dropdown button text       | 20 chars     |
| 8   | List row title                  | 24 chars     |
| 9   | List row description            | 72 chars     |
| 10  | List row ID                     | 200 chars    |
| 11  | List section title              | 24 chars     |
| 12  | CTA button display text         | 20 chars     |
| 13  | Template body (standalone)      | 1,024 chars  |
| 14  | Template body (with header)     | 160 chars    |
| 15  | Template header                 | 60 chars     |
| 16  | Template footer                 | 60 chars     |

---

## 6. Size and Count Limits

| #   | Limit                                    | Value               |
|:---:|:---------------------------------------- |:------------------- |
| 1   | Reply buttons per message                | **3**               |
| 2   | List rows total (all sections combined)  | **10**              |
| 3   | List sections per message                | **10**              |
| 4   | Multi-product items per message          | **30**              |
| 5   | CTA URL buttons per message              | **2**               |
| 6   | Template buttons                         | **3**               |
| 7   | Contacts per message                     | **10**              |
| 8   | Image file size                          | **5 MB**            |
| 9   | Video file size                          | **16 MB**           |
| 10  | Audio file size                          | **16 MB**           |
| 11  | Document file size                       | **100 MB**          |
| 12  | Sticker (static)                         | **100 KB**          |
| 13  | Sticker (animated)                       | **500 KB**          |
| 14  | Typing indicator duration                | **~25 seconds**     |

---

## Sources

- [WhatsApp Cloud API Node.js SDK — Interactive Messages](https://whatsapp.github.io/WhatsApp-Nodejs-SDK/api-reference/messages/interactive/)
- [WhatsApp Message Types — WOZTELL](https://doc.woztell.com/docs/integrations/whatsapp/wa-message-types/)
- [WhatsApp Interactive Messages — CM.com](https://developers.cm.com/messaging/docs/whatsapp-interactive-messages)
- [All WhatsApp API Message Types — ChakraHQ](https://chakrahq.com/article/message-types-whatsapp-api-business/)
- [WhatsApp Interactive Messages — Gupshup](https://docs.gupshup.io/docs/interactive-messages)
- [WhatsApp Cloud API Guide — Plivo](https://www.plivo.com/blog/whatsapp-cloud-api/)
