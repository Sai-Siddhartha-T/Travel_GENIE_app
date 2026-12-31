> **Historical Document (Superseded):** Early raw brainstorming notes preserved for project history. See [README.md](../../README.md) and [docs/PRD.md](../PRD.md) for current implementation.

---

most imp thing we are building travel iternary planning, descision and execution agentic ai  
like user tells the where he wants to go  
ex:hyderabad  
app : how many travellers  
user : 4  
app should ask how many days  
user answers 6 days  
app : locations/places  
user picks 6-7 places  
app should organise them in order wise according to the user nearest hotel , so that distance gets less and travel time doesnt get wasted and app should see locations open n closing timing n plan the trip for 6days  
then it should ask travel method to hyderbad :bus/taxi/flight/train  
user chooses flight  
app should ask flight tickets budget  
user tells budget and app shows available flights according to user travelling departure date beforehand  
app should ask hotel staying budget  
user : tells 10k  
app : should give hotel recommendations within budget  
also app should have uber/ola booking method to reach airport from their house thru app, the app should autonomously ask when to book ride to airport n book it and ask confirmation from user  
and then app should give places to eat in hyderabad beforehand only as user wants to eat at different place in differnt locations lunch dinner breakfast after landing in hyderabad  
also app should book ride to airport to hotel beofrehand only after taking instructions and confirmation from the user  
all this should happen in user specified budget like if he says my budget is 30k then it should happen under it or tell how much should user increase his budget and execute all this autonomously  
should also have AI conversational history remembering chat assistant with rag, file, docs/folder upload options  
use techstack mircosoft agent framework, crewai, langgraph,langchain, rag (for chat history remembering), mcp , pydantic ai , fastapi, django, react css tailwind beautifulsoup  
also when user wanna travel from pune to hyd  
UI should have pune featuring famous places in background , after selecting it should transform to pune to hyd famous places like half pune n other half hyd  
similary for other cities like chennai, goa, kolkata, bangalore, mumbai, delhi, manali, ahemdabad, jaipur, mysore, pondicherry, agra, varanasi, udaipur, kochi, srinagar, shimla, amritsar  
the app should have mutiple language support hindi, english, telugu, tamil, odia, kannada, marathi, malayalam, bengali, urdu, bhojpuri, konkoni, when user selects that language it should app should show everything in that selected language  
and tell what all apis we will need necessarily 
this our project


# AI refined :

Worked for 47s

Now the actual product vision is clear. We are building **Travel-Genie: an Agentic AI Travel Planning, Decision-Making and Execution Platform.**

This is substantially more ambitious than an ordinary AI itinerary generator.

The application should behave like a personal travel agent: understand the traveller, plan the complete journey, compare real options, optimize costs and time, coordinate bookings, and execute approved actions.

The key architectural principle should be:

**One conversational AI interface, one persistent travel-planning workflow, multiple specialized intelligence services, and a controlled execution engine.**

I would make the entire application revolve around a single concept: the **Travel Lifecycle Agent**.

# **1. Complete Travel-Genie user journey**

Let's use your Pune → Hyderabad example with four travellers, six days and a ₹30,000 total budget.

**Travel-Genie**

Illustrative journey

# **Pune****Hyderabad**

4 travellers · 6 days · ₹30,000 group budget

![Shaniwar Wada: देशातील वक्त्यांच्या भाषणांनी दणाणून जाणारी ऐतिहासिक वास्तू; असा हा निवडणुकीतील शनिवारवाडा Pune Marathi News | A historic building resounding with the speeches of the country orators Such is the election shaniwar wada | Latest Pune News at Lokmat.com](https://images.openai.com/static-rsc-4/d8pBElR7p4rPzkOe4DdpX-g7xfecaaR08EQQSpQNbOpR8ZKq7oZCZlLb6xD7_Yha37oD99P_CsLpk264sbdbfkzVaDhq3srNvDxIQ2I4s5S1QnJV0msWXZ5OMFSPSMLczSU0j8AMtqzP72O-m7tfXvs4pmQTvNXXB0-sfSGeudg?purpose=inline)

![Roofandfloor - Buy, Sell or Rent Property in South India](https://images.openai.com/static-rsc-4/HBZ-_EFJNAEWJy1c3BZr-rDKHc_2O6qxWa7bN8be9uiftr7ZyPbNXhuniv0ngZxgk-OG7uUTdGB4r_li57RD6SJFwiD7MtWM4Tv3Dd4zDrUxPCMtcLaKrJGoe-AIvQkdqYc-f8cPBvlM5qRaeUqN_wHIhgpDQAkrmRG4que3H6I?purpose=inline)

![View of Hyderabad cityscape from Golkonda fort walls.](https://images.openai.com/static-rsc-4/a0iBjCwN8gIPWQ_0aZL4TUCfW3b3KJcfuETwWnS-ZcGWfvz0pbLVlkVckEYJ8AHhdJOZ16rOEgzeyesp1DHTddvRkvby5H9GBJKaEWgZ3tLxcACIyNvc_Tw11pTlXqMl0-dCYMW5s-fwyxfUNhHqXaees-R5Wf1ucUK8rEtq0oXYQIU7A3z4qu2mFoLknhZY?purpose=inline)

**Stage 1 — Understand the trip**

1. **Destination**
    
    User: Hyderabad
    
    AI identifies Hyderabad as the destination and asks for the remaining essential information.
    
2. **Travellers**
    
    User: 4 people
    
    AI records group size and asks for trip duration.
    
3. **Duration**
    
    User: 6 days
    
    AI asks for travel dates and whether the trip is flexible.
    
4. **Places to visit**
    
    User selects 6–7 attractions.
    
    AI retrieves geographical coordinates, opening hours, closing hours, estimated visit duration and admission costs.
    

**Stage 2 — Build the itinerary**

AI identifies geographical clusters and recommends a hotel area that minimizes the combined cost of accommodation and local transportation.

It then creates a six-day itinerary, accounting for opening hours, visiting durations, traffic and meal breaks.

**Stage 3 — Transportation**

AI asks how the group wants to travel from Pune to Hyderabad.

Flight

Train

Bus

Taxi

User chooses flight. AI requests departure and return dates, flight budget and passenger details, then retrieves available flight offers.

**Stage 4 — Accommodation**

User provides ₹10,000 as hotel budget.

AI searches properties, compares location, total stay cost, occupancy, room count, cancellation terms and proximity to planned attractions.

**Stage 5 — Restaurants and food**

AI recommends breakfast, lunch and dinner options for each day, taking into account the day's itinerary, location, food preferences and group budget.

**Stage 6 — Execution**

AI coordinates:

- Home → Pune airport ride.
    
- Flight booking.
    
- Hyderabad airport → hotel ride.
    
- Hotel reservation.
    
- Restaurant and activity reservations where supported.
    

Every consequential booking or payment requires explicit user approval.

**Stage 7 — Travel companion**

The assistant remembers the complete trip, provides daily schedules, tracks booking statuses and helps modify the itinerary when disruptions occur.

There is one important requirement to add: the system must ask for the departure date before searching flights. It must also collect return dates, flight timing preferences and passenger details before booking.

# **2. The intelligence behind itinerary planning**

This is the most important engineering component of our project.

We cannot simply give seven places to an LLM and ask it to arrange them.

We need a hybrid AI + optimization engine.

## **A. Location-based itinerary optimization**

Suppose the user selects these Hyderabad attractions:

![Char Minar, Hyderabad | India photography, Historical india, Historical architecture](https://images.openai.com/static-rsc-4/7_3kPtMdkaTtfisuwsMf4-8ZnkQ85Ds7_btllcQuqVBoIfOoEvxt1IuYtkUS-VTWn-RntgMojyFqMS_2VxU6vPKg7AML_EgParXK2eMOjUp2KLqBXNC74I15CXU_DMKkXo-c4yHU-G7dzJQUziuBuodP2lVWAFJyM18XV3B1MNo?purpose=inline)

**Charminar**

Old City · Historical landmark

![Golconda Heritage Half Day Guided Private Tour in Hyderabad | Pelago](https://images.openai.com/static-rsc-4/Cl_2ozxAOwM66n6kk38GvCnk9H9kWSQnjYY1dcdTylSMOy07qfxfpp0FQ98tMkgKqCkZvjVhvgCqbx6OWWiWRD3DFlB2NejiARQmwbIGk6nGGiWnk4LOt5v9W2veQ-5bsyBZw1UThP6VwiKcZoCJArf1KXNua7quTavaTqGDJKg?purpose=inline)

**Golconda Fort**

Western Hyderabad · Fort

![Best Spots In Hyderabad To Propose | LBB, Hyderabad](https://images.openai.com/static-rsc-4/DlFtkZt1Uz9yXhbevxFHQa-vCm5xaX1PKp3JD8sU6-kWHfs_jNGu4s9FqtE_dwYkqlJ6bXNscNQdcNWJSkRuLXkyyZcNiI2xSjs0l-A4H9A1aixzkD_vRKTGp5QYQOLZJHukYgfRkwtqpIoXPtvhF2JWpSRofcut9bxiTuocGrM?purpose=inline)

**Hussain Sagar**

Central Hyderabad · Lake

![サーラール ジャング博物館 (ハイデラバード) - ツアーとアクティビティ | エクスペディア](https://images.openai.com/static-rsc-4/Bn4EvoidBPEGXgCgTVQNCN4OSdAFcR4a3sFaLGskcu-3bWDWGak-RTuPHrgevnvEOlB_AXyipVtSYXa2zoppm1Cl_8JktKPlII_HrRPRQBgDl2gMtdPcr8FaAT5b2qO3yRet863lrgnPKMGnpqpngLoUlyXYYWqwkkyYzAzqQAk?purpose=inline)

**Salar Jung Museum**

Old City · Museum

The system should:

1. Retrieve latitude and longitude for every selected attraction.
    
2. Calculate pairwise distances and estimated travel durations.
    
3. Retrieve opening and closing schedules.
    
4. Group nearby attractions geographically.
    
5. Account for the hotel's location.
    
6. Allocate attractions across six days.
    
7. Optimize the order within each day.
    
8. Validate the entire schedule.
    

Use two fingers to move the map

Use ctrl + scroll to zoom the map

**Critical distinction:** The nearest hotel should not be selected using distance alone. The system should optimize the combined cost of hotel accommodation, daily transport, commute time and access to the selected attractions.

## **B. Scheduling engine**

Every attraction should have a structured representation:

|Attribute|Example|
|---|---|
|Location|Golconda Fort|
|Coordinates|Latitude, longitude|
|Opens|Provider-supplied hours|
|Closes|Provider-supplied hours|
|Visit duration|Estimated 2 hours|
|Entry price|Verified or unavailable|
|Priority|User preference|
|Travel duration|Route API result|

The optimization objective can be expressed as:

min⁡(αT+βD+γC+δP)min(αT+βD+γC+δP)

Where:

- TT: Total travel time.
    
- DD: Total travel distance.
    
- CC: Total trip cost.
    
- PP: Penalty for schedule conflicts and poor preference matches.
    

Hard constraints must never be traded away through scoring. For example, visiting a closed museum is invalid, even if the route is shorter.

Use Google Routes API for distance and traffic-aware travel-time calculations. Its Compute Route Matrix can calculate up to 625 origin-destination elements in one request.

![](https://www.google.com/s2/favicons?domain=https://developers.google.com&sz=32)

Google for Developers+2

Use Google Places API for place information and operating hours, including special opening hours where available.

![](https://www.google.com/s2/favicons?domain=https://developers.google.com&sz=32)

Google for Developers+1

Use Google OR-Tools or a custom constraint-based scheduler for itinerary optimization.

## **C. Hotel-location optimization**

I would introduce a dedicated Hotel Location Intelligence module.

It evaluates:

- Distance from the airport.
    
- Distance from attraction clusters.
    
- Distance from restaurants.
    
- Hotel price for all nights.
    
- Availability of rooms for four people.
    
- Transport expenses.
    
- Check-in and check-out restrictions.
    

The system should recommend three alternatives:

1. Cheapest suitable hotel.
    
2. Best geographically positioned hotel.
    
3. Best overall value.
    

This is better than simply finding the cheapest hotel.

# **3. Agent architecture — how the autonomous system works**

I recommend a central Travel Lifecycle Agent orchestrating specialized agents through a stateful workflow.

**Travel Lifecycle Orchestrator**

Maintains trip state, delegates tasks and controls execution

**1. Intent Agent**

Destination, travellers, dates, budget and preferences

**2. Discovery Agent**

Attractions, restaurants, hotels and local information

**3. Itinerary Agent**

Day allocation, opening hours and scheduling

**4. Optimization Agent**

Routes, travel time, accommodation and costs

**5. Booking Agent**

Flights, hotels, transport and reservations

**6. Execution Agent**

Confirmations, scheduling and post-booking actions

**7. Budget Agent**

Cost allocation and budget feasibility

**8. Travel Companion**

Memory, chat, alerts and itinerary changes

**Approval and Transaction Gateway**

User approval · Payment authorization · Idempotency · Booking status verification

### **Responsibilities and agent behaviour**

|Agent|What it must do|
|---|---|
|Intent|Extract structured trip requirements from conversation|
|Discovery|Find real attractions, restaurants and accommodation|
|Itinerary|Generate day-wise plans|
|Optimization|Minimize travel time and costs|
|Booking|Search and prepare booking requests|
|Execution|Execute authorized actions and monitor results|
|Budget|Check whether the entire trip fits the budget|
|Companion|Remember previous conversations and trip changes|

A particularly important detail: these agents must share a single canonical trip state. They should not independently invent or maintain conflicting versions of the user's dates, budget or bookings.

## **4. Complete API requirements**

This is where we need to be realistic. Some APIs provide search only, some support booking, and some require commercial partnerships or approval.

Here is the API stack I would investigate and integrate.

### **A. Core travel APIs**

![Google Maps icon (2020) image for Free Download](https://images.openai.com/static-rsc-4/UrQX5a0n-ezKE6MKw8sedmwpXKLqMOcln0qqJ7cRBCwhtpa_68LtbHzQQbMJYV-IC9tHAuWKymEN5GAZFyPYQ0F6wfesaaRl0VE6wL06-_hORkQsgwplVbMNPgAgmX7CRqggmxuY6JPow4GV_K-y54E1vYfG-mopxkdvuvuSmZY?purpose=inline)

**Google Maps Platform**

Essential

- Places API: Attractions, hotels, restaurants and operating hours.
    
- Routes API: Distance, duration and traffic.
    
- Route Matrix: Compare multiple attraction combinations.
    
- Geocoding API: Convert addresses into coordinates.
    
- Maps JavaScript API: Interactive itinerary maps.
    

[Official documentation](https://developers.google.com/maps/documentation?utm_source=chatgpt.com)

![amadeus 自助旅游API接口介绍及对接 - 超全API平台 - 幂简集成](https://images.openai.com/static-rsc-4/TAHnCQXVbVeQPE0i9WRPaAx8Hxqw5DprciWjROodAfgJxAuBrc3nHjmJ5aSwQ_md_TLCHOb_Bl2rhHlOSDgds5ZkpMoiakBJzFE4m5LFtDh03Pm4iU2SpjneudXP7CEPxoqqEY4x4bbF7HhDCDQxvz8jlmZWw91VHPEHSrFWcqI?purpose=inline)

**Amadeus for Developers**

Essential

- Flight Offers Search.
    
- Flight Offers Price.
    
- Flight Create Orders.
    
- Flight Order Management.
    
- Airport and city search.
    

Important: production ticket issuance requires an airline consolidator arrangement or appropriate accreditation. Self-Service API coverage also has limitations, including some airlines.

![](https://www.google.com/s2/favicons?domain=https://admin.developers.amadeus.com&sz=32)

Amadeus for Developers+1

[Official documentation](https://developers.amadeus.com/?utm_source=chatgpt.com)

![海外ホテル予約サイトのおすすめ【どこがいい？2026年1月】 | マイベスト](https://images.openai.com/static-rsc-4/WE4dNxopQpD2eQaasKZkSu4VkaLeURYGHg9ZfhBdmeFCSOjl3I578EcXKRWQXZvOM6mnLUiWAcMedrwa3smuRUdbWKKv73gOYmz9jvSw58GmvrjpwHLljuDVyx4LQNDqIWgdx5M8Ks8oA9LiTRpplujqsbCdPDPL_BW6-6SxQvM?purpose=inline)

**Booking.com Demand API**

Essential

- Hotel search.
    
- Room availability.
    
- Pricing and accommodation details.
    
- Supported booking and order management.
    
- Attractions and transfer search.
    

Requires Managed Affiliate Partner access and contractual onboarding for the relevant capabilities.

![](https://www.google.com/s2/favicons?domain=https://developers.booking.com&sz=32)

Booking.com Developers+1

[Official documentation](https://developers.booking.com/demand/docs?utm_source=chatgpt.com)

![Sea.Hear.Now Festival | Sept 19 & 20, 2026 | Asbury Park, NJ](https://images.openai.com/static-rsc-4/ixvURTjEbYC5kO7M1Oqjjbvop300d90_FOYrg0Iql-Gn6VnN2M60tn-3a8v4CvqeyIn3bpC9iFqT_AFJcWiKsRFxy2fhb1ttYSJ0OEFlR9JLhAtqlreNdmzA6AkPrFw09-dLB3-QsJrqUAD8eJ1deyOI1_ObfGQMq0gr9-QXWWA?purpose=inline)

**Uber Riders API**

Approval required

- Ride estimates.
    
- Ride requests.
    
- Ride status and webhooks where permitted.
    
- Deep links into Uber.
    

Full third-party ride-request access requires Uber approval. The fallback is an Uber deep link, where the user completes the booking in Uber.

![](https://www.google.com/s2/favicons?domain=https://developer.uber.com&sz=32)

developer.uber.com+1

[Official documentation](https://developer.uber.com/docs/riders/introduction?utm_source=chatgpt.com)

### **B. Additional essential APIs**

|Requirement|API/provider|Purpose|
|---|---|---|
|Weather|OpenWeather|Forecast and weather alerts|
|Bus booking|redBus partner integration|Bus availability and booking|
|Train booking|IRCTC authorized partner|Train availability and ticketing|
|Payments|Razorpay|Collect payments and verify payment status|
|Translation|Google Cloud Translation|Multilingual interface and content|
|Notifications|Firebase Cloud Messaging|Booking and travel alerts|
|Maps rendering|Mapbox|Alternative map visualization|

Useful official documentation:

- [OpenWeather API](https://openweathermap.org/api?utm_source=chatgpt.com)
    
- [redBus developer portal](https://developers.redbus.in/?utm_source=chatgpt.com) — check partner access and available products.
    
- [IRCTC official website](https://contents.irctc.co.in/?utm_source=chatgpt.com) — authorized booking arrangements are required.
    
- [Razorpay API](https://razorpay.com/docs/api/?utm_source=chatgpt.com)
    
- [Firebase Cloud Messaging](https://firebase.google.com/docs/cloud-messaging?utm_source=chatgpt.com)
    
- [Google Cloud Translation](https://cloud.google.com/translate/docs?utm_source=chatgpt.com)
    

**Ola:** I would initially provide an Ola booking handoff/deep-link option rather than promise direct booking. We need to secure a supported commercial API partnership before claiming autonomous Ola booking.

**Restaurants:** Google Places is suitable for restaurant discovery and operating hours. For actual restaurant table reservations or food ordering, integrate providers that grant the required transactional access. Discovery is not equivalent to a confirmed reservation or food order.

**Scraping:** BeautifulSoup can help with permitted public-page extraction, but it should not be our booking infrastructure. Never scrape a live flight or hotel checkout flow as a substitute for a contractual API.

### **C. API requirements for our specific execution flow**

**Departure from home**

1. Geolocation/address input
    
2. Google Routes API for home-to-airport travel time
    
3. Uber API or deep link / approved ride partner
    
4. Notification and reminder service
    

**Pune → Hyderabad flight**

1. Amadeus Flight Offers Search
    
2. Flight Offers Price
    
3. Passenger and payment validation
    
4. Flight Create Orders through an eligible ticketing arrangement
    

**Hyderabad airport → hotel**

1. Airport and hotel coordinates
    
2. Transfer fare/availability provider
    
3. Uber integration or booking handoff
    

**Daily travel**

1. Routes API for travel time
    
2. Places API for opening hours
    
3. Weather API for disruption assessment
    
4. Restaurant discovery and supported reservation services
    

# **5. Budget intelligence — the most important decision-making feature**

This is a major differentiator.

If a user says ₹30,000, the system must not generate a ₹42,000 itinerary and pretend it fits.

First, define the budget scope:

- Total group budget or per-person budget?
    
- Does it include flights?
    
- Does it include accommodation?
    
- Does it include food and local transport?
    
- Is there an emergency reserve?
    

For our example, assume ₹30,000 is the total budget for four travellers.

The Budget Agent should maintain an actual cost ledger.

**Illustrative ₹30,000 budget allocation**

# **₹30,000**

Total budget · Four travellers · Six days

Flights

₹12,000

Hotel

₹10,000

Local transport

₹3,000

Food

₹3,500

Attractions

₹1,000

Contingency

₹500

**Total allocated** **₹30,000**

These are hypothetical allocations, not actual flight, hotel or transport quotations. ₹10,000 for accommodation and ₹12,000 for four return flight tickets may be difficult to achieve depending on dates and availability.

The Budget Agent should calculate:

Bremaining=Btotal−∑Cconfirmed−∑CestimatedBremaining​=Btotal​−∑Cconfirmed​−∑Cestimated​

It should also distinguish three types of expenditure:

- **Confirmed:** A booking has been completed and its cost verified.
    
- **Quoted:** A provider has returned a current offer, but the user hasn't booked it.
    
- **Estimated:** The system has calculated an approximate cost.
    

When the requested budget is infeasible, the system should produce alternatives.

For example:

> Your ₹30,000 budget is insufficient for the selected flights, hotel and activities. Based on currently retrieved offers, the estimated minimum is ₹36,500. You need approximately ₹6,500 more. Alternatively, you could choose a lower-cost hotel or travel by train.

It should never silently change the user's selected preferences to make the numbers fit.

# **6. Autonomous execution — the actual agentic component**

This is where Travel-Genie becomes more than a recommendation engine.

I propose an execution state machine.

## **Booking and execution lifecycle**

1. **Discover**
    
    Search real flight, hotel and transfer options.
    
2. **Compare**
    
    Compare fares, schedules, cancellation terms and total cost.
    
3. **Prepare**
    
    Prepare the booking request and calculate the final budget.
    
4. **Request approval**
    
    Present provider, price, passenger details and cancellation conditions.
    
5. **Execute**
    
    Only after explicit confirmation, submit the booking or payment request.
    
6. **Verify**
    
    Check the provider's actual booking response and obtain a booking reference.
    
7. **Remember and monitor**
    
    Save the confirmed booking, schedule reminders and monitor relevant changes.
    

### **Example: Airport pickup**

The AI should ask:

> Your flight lands in Hyderabad at 10:30 AM. Your hotel check-in begins at 12 PM. Would you like me to arrange a ride from the airport to your hotel?

After approval:

1. Check the destination hotel address.
    
2. Obtain available ride options.
    
3. Present fare estimates.
    
4. Ask the user to select the ride and approve booking.
    
5. Execute the supported booking action.
    
6. Verify booking confirmation.
    
7. Save driver/vehicle details when provided.
    
8. Notify the user.
    

### **Important autonomous booking rules**

The system needs transaction safeguards:

- Never book simply because the AI inferred consent.
    
- Never charge a payment method without explicit authorization.
    
- Reconfirm a changed price before booking.
    
- Use idempotency keys to prevent duplicate bookings.
    
- Handle partial failures: flight booked, hotel failed, for example.
    
- Maintain cancellation and refund workflows.
    
- Never report a booking as confirmed based only on an API request being accepted.
    

For airport rides, distinguish scheduled reservations from a reminder to request a ride later. A ride API may not guarantee a future driver assignment.

# **7. Conversational memory, RAG and document uploads**

This should be a separate persistent subsystem, not something we force into the itinerary generator.

I recommend two memory layers.

**Short-term conversational memory**

- Current conversation.
    
- Current trip details.
    
- Unanswered questions.
    
- User's latest modifications.
    
- Current booking workflow state.
    

**Long-term personal travel memory**

- Preferred travel style.
    
- Typical accommodation preferences.
    
- Preferred transport.
    
- Food preferences.
    
- Language preference.
    
- Past trip information, where the user has chosen to retain it.
    

Use PostgreSQL for structured trip state and LangGraph persistence for conversation workflow checkpoints. LangGraph supports thread-level checkpointing and cross-thread stores.

![](https://www.google.com/s2/favicons?domain=https://langchain-ai.github.io&sz=32)

Docs by LangChain

### **RAG and uploaded documents**

**Travel Knowledge Centre**

Proposed feature

**Upload travel documents**

PDF · DOCX · TXT · CSV · Images

Tickets, hotel vouchers, itineraries, insurance and travel notes

**Processing pipeline**

1. File upload and malware validation
    
2. Text extraction and OCR where required
    
3. Document chunking and metadata extraction
    
4. Embedding generation
    
5. Vector storage and retrieval
    
6. Relevant context injected into conversations
    

Suggested storage: private object storage + PostgreSQL/pgvector.

Example:

User uploads a flight ticket PDF.

Later:

> What time is my Hyderabad flight?

The assistant retrieves the relevant ticket information rather than asking the user to upload it again.

A critical distinction: RAG should retrieve facts from documents; structured booking records should remain the authoritative source for booking status. A PDF ticket should not override a live cancellation or schedule-change notification.

# **8. Multilingual Travel-Genie**

Your requested languages:

|Language|Code|
|---|---|
|English|en|
|Hindi|hi|
|Telugu|te|
|Tamil|ta|
|Odia|or|
|Kannada|kn|
|Marathi|mr|
|Malayalam|ml|
|Bengali|bn|
|Urdu|ur|
|Bhojpuri|bho|
|Konkani|gom|

Google Cloud Translation's documentation lists support for these language codes, including experimental support for Odia in its Translation LLM offering. The standard translation model has broader support for several of these languages, including Bhojpuri and Konkani. We should validate the exact model and feature coverage for each language before launch.

![](https://www.google.com/s2/favicons?domain=https://docs.cloud.google.com&sz=32)

Google Cloud Documentation+1

The language selection must change:

- Chat responses.
    
- Buttons and navigation.
    
- Travel instructions.
    
- Itinerary descriptions.
    
- Notifications.
    
- Hotel and restaurant explanations.
    
- Voice interaction, if introduced.
    
- Document summaries.
    

Do not translate canonical place names, provider names, flight numbers or booking references incorrectly.

I recommend storing all internal data in normalized formats and translating only the presentation layer. Also provide proper right-to-left rendering for Urdu.

For Bhojpuri and Konkani, test native-speaker quality rather than relying solely on machine translation.

# **9. UI and city transition system**

Your idea of the Pune-to-Hyderabad transition is a strong product-design feature. It should become part of the application's identity.

**Screen 1 — Select departure city**

![Cuticon 2026 | Annual Conference Of Maharashtra State IADVL](https://images.openai.com/static-rsc-4/xOM6ae3wGMS5X-I_wyLmsd170vhOsEOR8uu8DSiOMaFnbV5DlJErMdssk6WWfHKNKOTpbwS4lYzkBxrbagh51LsVIP-Aq_P-RnLF6zFqHCtVK591_L_VW27czMHAqKZ87c-Rc7kYkmpsiUGSjpE_RWOCL_iDH8EZw0epm6Ur13g?purpose=inline)

# **Where are you travelling from?**

Pune · Maharashtra

**Screen 2 — Select destination**

![Best Study Abroad Consultancy in Hyderabad | MBBS & Masters Abroad](https://images.openai.com/static-rsc-4/kUtQ5pD1ksEvDxSLYnWTq_ybXJfJ2OBKzzWkys2gTl7uQHUbWp9_OrSnb5S75q1e9MHzbjKoWRReHSLGePJuXZWBxgXCS4JmgxZ2n1xrds9Rd8dBiUoETnIVgRjz4wPRe7HOJBVep7mtk0AFdrPW-qe7x7AcoEUpya0cxJZn7dk?purpose=inline)

# **Where to next?**

Hyderabad · Telangana

**Screen 3 — Destination transition**

![Shaniwar Wada: देशातील वक्त्यांच्या भाषणांनी दणाणून जाणारी ऐतिहासिक वास्तू; असा हा निवडणुकीतील शनिवारवाडा Pune Marathi News | A historic building resounding with the speeches of the country orators Such is the election shaniwar wada | Latest Pune News at Lokmat.com](https://images.openai.com/static-rsc-4/d8pBElR7p4rPzkOe4DdpX-g7xfecaaR08EQQSpQNbOpR8ZKq7oZCZlLb6xD7_Yha37oD99P_CsLpk264sbdbfkzVaDhq3srNvDxIQ2I4s5S1QnJV0msWXZ5OMFSPSMLczSU0j8AMtqzP72O-m7tfXvs4pmQTvNXXB0-sfSGeudg?purpose=inline)

Pune

![Roofandfloor - Buy, Sell or Rent Property in South India](https://images.openai.com/static-rsc-4/HBZ-_EFJNAEWJy1c3BZr-rDKHc_2O6qxWa7bN8be9uiftr7ZyPbNXhuniv0ngZxgk-OG7uUTdGB4r_li57RD6SJFwiD7MtWM4Tv3Dd4zDrUxPCMtcLaKrJGoe-AIvQkdqYc-f8cPBvlM5qRaeUqN_wHIhgpDQAkrmRG4que3H6I?purpose=inline)

Hyderabad

## **Pune** **Hyderabad**

A split-screen transition between departure and destination cities

### **How to implement this**

Use:

- React + Tailwind CSS for the interface.
    
- Framer Motion for transitions.
    
- Three.js / React Three Fiber for selected 3D scenes.
    
- GSAP for advanced transition timelines.
    
- Google Maps or Mapbox for interactive trip geography.
    

The city background assets should come from licensed photography or generated original artwork, with a reusable city asset library.

For the 18 cities you listed, build a city configuration registry rather than hardcoding each city into the UI.

Each city should have:

- Hero image.
    
- Famous landmarks.
    
- City name and state.
    
- Accent colour and visual theme.
    
- Popular attraction categories.
    
- Regional language options.
    

When the user selects Pune and Hyderabad, the application should dynamically compose both city assets and animate the transition. The same system should work for Chennai, Goa, Kolkata, Bengaluru, Mumbai, Delhi, Manali, Ahmedabad, Jaipur, Mysore, Pondicherry, Agra, Varanasi, Udaipur, Kochi, Srinagar, Shimla and Amritsar.

# **10. Final technology stack — what I recommend**

You listed Microsoft Agent Framework, CrewAI, LangGraph, LangChain, PydanticAI, FastAPI and Django.

I would not install all of them and make them orchestrate each other. They overlap substantially.

Here is the architecture I recommend.

|Layer|Technology|Responsibility|
|---|---|---|
|Frontend|React + TypeScript|Application UI|
|Styling|Tailwind CSS|Design system|
|Animation|Framer Motion + GSAP|City transitions|
|3D|Three.js / R3F|3D city experiences|
|Backend|FastAPI|API services|
|Database|PostgreSQL + PostGIS|Trips and geographical data|
|Vector database|pgvector|RAG and memory retrieval|
|Cache|Redis|Caching and background coordination|
|Orchestration|LangGraph|Central agent workflow|
|Agent framework|Microsoft Agent Framework|Alternative orchestration implementation|
|Specialized agents|CrewAI|Optional isolated multi-agent experiments|
|Structured AI|PydanticAI|Typed LLM interactions and validation|
|LLM integrations|LangChain|Model and retrieval integrations where useful|
|Tool integration|MCP|Standardized access to external tools|
|Optimization|Google OR-Tools|Scheduling and route optimization|
|Document processing|Docling / PyMuPDF|Document extraction|
|Background jobs|Celery|Scheduled and asynchronous tasks|
|Monitoring|OpenTelemetry|Tracing and observability|
|Deployment|Docker + GCP|Production infrastructure|

Microsoft Agent Framework supports agents, explicit workflows, MCP integrations and human-in-the-loop functionality. LangGraph already provides the stateful execution and checkpointing capabilities that our primary architecture needs.

![](https://www.google.com/s2/favicons?domain=https://learn.microsoft.com&sz=32)

Microsoft Learn+1

**My choice: LangGraph as the primary orchestrator.**

Use PydanticAI for structured model interactions where beneficial, LangChain for selected integrations, and MCP as the tool interface.

Keep Microsoft Agent Framework as an alternative or future migration candidate. Do not introduce CrewAI unless a particular workload benefits from its distinct capabilities.

I would also choose FastAPI over Django for this architecture. Django and FastAPI together would introduce unnecessary backend duplication. If we later need Django Admin, we can introduce it for a clearly separated administrative service.

# **11. API implementation priority**

Not every integration needs to be developed simultaneously.

## **Travel-Genie API roadmap**

Priority 1 · Core application

- Google Places API
    
- Google Routes API
    
- Google Geocoding API
    
- Amadeus Flight APIs
    
- Hotel inventory API
    
- Weather API
    
- Razorpay
    

Priority 2 · Execution

- Uber Riders API / deep links
    
- Hotel booking and management APIs
    
- Flight ticketing consolidator
    
- Bus booking partner API
    
- IRCTC authorized integration
    
- Push notifications
    

Priority 3 · Advanced intelligence

- Restaurant reservation integrations
    
- Voice recognition and speech synthesis
    
- Multilingual translation
    
- Live flight status
    
- Travel disruption monitoring
    
- Advanced personalization
    

# **12. Five architectural problems we must solve before implementation**

These are important because they can make an otherwise impressive demo fail as a real application.

**1. Booking provider availability**

Having an API key does not automatically mean we can issue tickets, reserve hotel rooms or book Uber rides. Commercial agreements, authorization, production approval and regional coverage must be verified.

**2. Budget feasibility**

₹30,000 for four people travelling by flight and staying six days may not be feasible. The system must calculate this before presenting the trip as achievable.

**3. Date-dependent planning**

Opening hours, prices, availability and traffic are dynamic. A plan generated weeks beforehand must be checked again before execution and adjusted during travel.

**4. Booking orchestration**

Suppose the flight succeeds but the hotel booking fails. The system must handle the partial transaction, inform the user and offer alternatives. It must not pretend the complete trip is booked.

**5. Geographic optimization**

The best itinerary isn't necessarily the one with the shortest distance. We must consider opening hours, visiting duration, traffic, accommodation location, meal times, cost and user priorities together.

# **13. Final product definition**

I would divide Travel-Genie into six major product systems:

# **Travel-Genie**

### Agentic Travel Operating System

![Vellora · Go beyond the trip. Journey.](https://images.openai.com/static-rsc-4/fZ6JifIJZ74ftlfnesFP4eTDm7MLfGLaKBtKtSpVmSJD365ETcif8snCRhQ5G3u7-gTlZFsgqZAuqjXepkIpCrkHW1QHkoayXwaeLX0wzPj3G9ZeuTX69mPBw8m-vfMwOI58kJ4e0YGkRknNIHZHYoCFNKLCRfNgS6TpC-DuU0M?purpose=inline)

**Travel Planner**

Conversational trip creation and itinerary generation

![Goodwings — Travel management](https://images.openai.com/static-rsc-4/bDqyVHsQ16Ul06VepZCAvFwsMDv4PClsHJQEWKoT4UtFERLVqVuRvvYlRftsykckA_623iQym8DV_prsVWsR3vR8i-nrgVQEYSVNEnPMpqzz-__UTGyOkI3Sy8d5mhGzwu6bo3eTcgu7XAyr5wq79DE_Nq0HITwjxvUaGvGMeZw?purpose=inline)

**Decision Engine**

Compare flights, hotels, restaurants and costs

![Your All-in-One Travel Platform - Adani One](https://images.openai.com/static-rsc-4/GwGzjHEFtB9g3oDcbaNuf7XfBWwaqGLI7elK3EHSp6Iqm1KOmRpbdm0NkPyAqj7ZLlFNIVqR5swMdc8oG1CNj67vW7Bc3EESm5En-4JQqKtFwXKREVMjXt4RBaUh0QX8MWboryK1CCBf3oUyOwzoK2VMVMbkrQ-yh0mJroourYw?purpose=inline)

**Execution Engine**

Authorized bookings and transaction management

![Globetrotter AI | Devpost](https://images.openai.com/static-rsc-4/0x_JzxeuuoeueI0FfqYdw819C5JMk8_x3jcZWu5ADXYSYr2treQBRVkHCZK6eTuo9IAjQHiUzwOecLdyDjx4Iw_I-nC5waD-BeU7efXsmK24bGYpdZ65Kdcol_-XipOT9YtoQCuBzIdQoznaSs3ZFLbJ5l_7mORzqaoUo3AeTrE?purpose=inline)

**AI Travel Companion**

Persistent conversation, RAG and personalized assistance

![Travel Budget Planning And Optimization Dashboard PPT Sample](https://images.openai.com/static-rsc-4/C-hCJYNRs0rdoue3jrPot_TN6C17Ngh-xAN7ilJeGEUUn_WaApzmjEm8EEEo9CI51vAMPea7mCmyjjl-wQ-r41hsd7kaCMQ_F2FTfm60gHceB9Z4ecILfHm0ub1jGcIHqtBo_3BiriXRTF5M_OSDP-FAy1_qMionxtmkTKow9rY?purpose=inline)

**Budget Intelligence**

Budget optimization and expense tracking

![World Traveller | Your Travel Map](https://images.openai.com/static-rsc-4/y7FWji59s77Bw_dEKO5d7szH9a3ByrJtCSVXqs42VD-OgBjlSPom4NBhn9rLp5hsLfOJ_u1X3KP12iYAnJHQuFVTvTHrdHa4_K5OzrUJ8a81nnJvsG0IeOMQC_P9ovP9dvnaiJF0qPRgoW8eUWfxQR6478MenaDQ6OADoQSwLJ0?purpose=inline)

**Multilingual Experience**

Indian languages and localized travel information

## **14. Our development strategy**

I recommend building in this order:

1. Complete conversational trip creation and persistent trip state.
    
2. Real attraction discovery and geographical optimization.
    
3. Six-day itinerary scheduling and opening-hour validation.
    
4. Hotel selection and budget intelligence.
    
5. Flight search and booking integration.
    
6. Restaurants and daily meal planning.
    
7. Airport transfers and local transportation.
    
8. Human-approved autonomous execution.
    
9. RAG, document uploads and long-term memory.
    
10. Multilingual experience and city transition UI.
    
11. Production monitoring, security and end-to-end testing.
    

**One important product decision:** Build the complete travel-planning and decision engine first, but design the backend around real booking integrations from day one. This prevents us from creating a beautiful itinerary demo that cannot eventually execute a real trip.

My next recommendation is to turn this specification into a detailed technical blueprint: database schema, agent state definitions, LangGraph workflow, API contracts, booking state machine, frontend pages and implementation milestones. That will give us a precise engineering foundation for building Travel-Genie rather than accumulating disconnected AI agents and APIs.