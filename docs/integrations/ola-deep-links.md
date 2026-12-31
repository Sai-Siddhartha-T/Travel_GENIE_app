# Ola Deep Linking Integration Reference

Affiliate deep-linking parameters for redirecting Travel-Genie users to Ola's booking platforms (converted cleanly from the original `ola_deep_link.txt` reference note).

> **Safety Rule in Travel-Genie:** `prepare_ola_ride` always fills the Ola Cab card first and pauses for explicit user confirmation (`HITL`) before opening the deep link. Never launch an Ola booking automatically from inferred LLM intent.

---

## Deep Link Endpoints

| Platform | Endpoint | Availability / Notes |
| :--- | :--- | :--- |
| **Web Deep Link** | `https://book.olacabs.com/?` | India only. Opens Ola web booking (`book.olacabs.com`) or an in-app webview. Used by Travel-Genie's `MobilityAndBookingDock` and `prepare_ola_ride`. |
| **App Deep Link** | `olacabs://app/launch?` | Opens Ola native app if installed, otherwise redirects to Play Store / App Store. |
| **Universal Link** | `https://olawebcdn.com/assets/ola-universal-link.html?` | Opens Ola app if installed on mobile browser, otherwise falls back to `book.olacabs.com`. Do not use inside a webview. |

---

## URL Parameters

| Parameter | Required | Description |
| :--- | :---: | :--- |
| `utm_source` | Yes | Affiliate source identifier assigned by Ola (Travel-Genie uses `travel_genie` in local/sandbox links). |
| `lat`, `lng` | Optional | Pickup latitude & longitude (defaults to user's current location if omitted). |
| `drop_lat`, `drop_lng` | Optional | Drop / destination latitude & longitude. |
| `pickup_name`, `drop_name` | Optional | Human-readable pickup & drop strings (**Web Deep Link**). |
| `address`, `drop_address` | Optional | Human-readable pickup & drop strings (**App / Universal Link**). |
| `category` | Optional | Vehicle category code (see table below). |
| `when` | Optional | Web ride type: `now` or `later`. |
| `dsw` | Optional | Web deep-link display flag (`yes`). |
| `bk_act` | Optional | App/Universal ride type: `rn` (Ride Now), `rl` (Ride Later), or `none` / default. |
| `landing_page` | Optional | Set to `bk` for App / Universal links. |

---

## Vehicle Category Codes

| Display Name | `category` Value |
| :--- | :--- |
| Micro | `micro` |
| Mini | `compact` |
| Sedan | `economy_sedan` |
| Prime | `luxury_sedan` |
| Share | `share` |
| Auto | `auto` |
| Lux | `lux` |
| Prime Play | `prime_play` |
| Prime SUV | `economy_suv` |
| Outstation | `outstation` |
| Rentals | `local` |
| Bike | `bike` |

---

## Sample URLs

**Web Deep Link:**

```text
https://book.olacabs.com/?lat=12.935&lng=77.614&category=compact&utm_source=12343&drop_lat=12.979&drop_lng=77.590&dsw=yes
```

**Universal Link:**

```text
https://olawebcdn.com/assets/ola-universal-link.html?lat=12.935&lng=77.614&category=share&utm_source=xapp_token&landing_page=bk&drop_lat=12.979&drop_lng=77.590&affiliate_uid=12345
```
