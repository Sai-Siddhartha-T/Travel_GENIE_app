"""Curated catalog seed data (50 canonical destinations, imagery, food & hotel templates)."""

from __future__ import annotations

from app.data.destinations import FIFTY_DESTINATIONS

CANONICAL_DESTINATIONS: list[dict[str, str]] = [
    {"id": d.id, "name": d.name, "state": d.state, "code": d.airport_code}
    for d in FIFTY_DESTINATIONS
]

# Curated real-world Unsplash imagery for transport modes, hotels, and cafes
FLIGHT_IMAGES = [
    "https://images.unsplash.com/photo-1436491865332-7a61a109cc05?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1569154941061-e231b4725ef1?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1542296332-2e4473faf563?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1540962351504-03099e0a754b?auto=format&fit=crop&w=900&q=80",
]

RAIL_IMAGES = [
    "https://images.unsplash.com/photo-1474487548417-781cb71495f3?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1515165562839-978bbcf18277?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1532105956626-9569c03602f6?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1527684651001-731c474bbb5a?auto=format&fit=crop&w=900&q=80",
]

BUS_IMAGES = [
    "https://images.unsplash.com/photo-1544620347-c4fd4a3d5957?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1570125909232-eb263c188f7e?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1557223562-6c77ef16210f?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1509749837427-ac94a2553d0e?auto=format&fit=crop&w=900&q=80",
]

HOTEL_IMAGES = [
    "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1582719508461-905c673771fd?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1542314831-068cd1dbfeeb?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1551882547-ff40c63fe5fa?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1618773928121-c32242e63f39?auto=format&fit=crop&w=900&q=80",
]

FOOD_IMAGES = [
    "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1554118811-1e0d58224f24?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1585937421612-70a008356fbe?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1555396273-367ea4eb4db5?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1509042239860-f550ce710b93?auto=format&fit=crop&w=900&q=80",
]

# Real-world iconic food & cafe spots across all 20 Indian cities (8 per city across 4 price tiers)
# Tuple: (name, category, signature_dish, avg_cost_for_two_inr, rating_out_of_5, review_count, neighbourhood, price_tier)
CITY_FOOD_CURATED: dict[str, list[tuple[str, str, str, int, float, int, str, str]]] = {
    "pune": [
        ("Vohuman Cafe", "Morning Bakery", "Cheese Omelette & Irani Chai", 300, 4.7, 4120, "Sassoon Road", "budget"),
        ("Cafe Goodluck", "Heritage Cafe", "Bun Maska & Irani Chai", 350, 4.6, 8950, "Deccan Gymkhana", "budget"),
        ("Vaishali", "Iconic Cafe", "SPDP & Mysore Masala Dosa", 480, 4.7, 14200, "FC Road", "casual"),
        ("Blue Tokai Coffee Roasters", "Specialty Roastery", "Pour Over & Sourdough Toast", 750, 4.5, 1680, "Koregaon Park", "casual"),
        ("Shabree", "Maharashtrian Thali", "Authentic Pune Veg Thali", 950, 4.6, 3410, "Shivajinagar", "midrange"),
        ("Malaka Spice", "Southeast Asian", "Khao Suey & Crispy Lotus Stem", 1450, 4.6, 5200, "Koregaon Park", "midrange"),
        ("Paasha (JW Marriott)", "Rooftop Fine Dining", "North-West Frontier Kebabs", 2800, 4.7, 2190, "Senapati Bapat Road", "fine_dining"),
        ("Baan Tao (Hyatt Pune)", "Luxury Asian", "Dim Sum & Thai Curry", 2600, 4.6, 1840, "Kalyani Nagar", "fine_dining"),
    ],
    "hyderabad": [
        ("Nimrah Cafe & Bakery", "Iconic Cafe", "Irani Chai & Osmania Biscuits", 240, 4.8, 12600, "Charminar", "budget"),
        ("Ram Ki Bandi", "Street Breakfast", "Butter Cheese Dosa & Idli", 280, 4.6, 7400, "Nampally", "budget"),
        ("Chutneys", "South Indian", "Guntur Idli & MLA Pesarattu", 650, 4.6, 9800, "Jubilee Hills", "casual"),
        ("Roastery Coffee House", "Specialty Cafe", "Cranberry Espresso & Pasta", 850, 4.7, 4320, "Banjara Hills", "casual"),
        ("Paradise Biryani", "Heritage Restaurant", "Hyderabadi Dum Biryani", 980, 4.5, 22400, "Secunderabad", "midrange"),
        ("Bawarchi", "Classic Dining", "Mutton Dum Biryani & Haleem", 900, 4.6, 16800, "RTC X Roads", "midrange"),
        ("Jewel of Nizam (Golkonda)", "Royal Dining", "Nizami Shikampuri & Dum Biryani", 2800, 4.7, 1950, "Masab Tank", "fine_dining"),
        ("Adaa (Taj Falaknuma)", "Palace Fine Dining", "Hyderabadi Royal Tasting Menu", 3500, 4.9, 1420, "Falaknuma", "fine_dining"),
    ],
    "chennai": [
        ("Ratna Cafe", "Heritage Eatery", "Sambar Idli & Pongal", 320, 4.6, 9200, "Triplicane", "budget"),
        ("Murugan Idli Shop", "South Indian", "Soft Idli & Jigarthanda", 380, 4.7, 11400, "T. Nagar", "budget"),
        ("Writers' Cafe", "Book Cafe", "Wood-Fired Pizza & Cold Brew", 750, 4.5, 3150, "Gopalapuram", "casual"),
        ("Sandy's Chocolate Laboratory", "Dessert Cafe", "Hot Chocolate & Pancakes", 850, 4.5, 2890, "Nungambakkam", "casual"),
        ("Amethyst Cafe", "Garden Cafe", "Filter Coffee & Brioche", 1150, 4.6, 4620, "Royapettah", "midrange"),
        ("Southern Spice (Taj Coromandel)", "South Indian Classic", "Appam & Chettinad Curry", 1500, 4.7, 2340, "Nungambakkam", "midrange"),
        ("Dakshin (Crowne Plaza)", "Fine Dining", "Chettinad & Coastal Thali", 2400, 4.7, 1980, "Alwarpet", "fine_dining"),
        ("Avartana (ITC Grand Chola)", "Modern South Indian", "Chef's Degustation Menu", 3400, 4.9, 1650, "Guindy", "fine_dining"),
    ],
    "goa": [
        ("Vinayak Family Restaurant", "Local Fish Thali", "Goan Fish Thali & Chonak Fry", 400, 4.7, 5600, "Assagao", "budget"),
        ("Cafe Bhonsle", "Heritage Breakfast", "Bhaji Pav & Mirchi", 260, 4.5, 3800, "Panaji", "budget"),
        ("Artjuna", "Garden Cafe", "Shakshuka & Smoothie Bowls", 850, 4.6, 6120, "Anjuna", "casual"),
        ("Ritz Classic", "Goan Seafood", "Goan Fish Thali & Rava Fry", 850, 4.6, 7900, "Panaji", "casual"),
        ("Baba Au Rhum", "Artisan Bakery", "Croissants & Wood-Fired Burgers", 1150, 4.6, 4950, "Anjuna", "midrange"),
        ("Gunpowder", "Regional Kitchen", "Appam & Kerala/Goan Curry", 1480, 4.7, 5400, "Assagao", "midrange"),
        ("Thalassa", "Coastal Lounge", "Greek Meze & Sunset Cocktails", 2400, 4.5, 8700, "Siolim", "fine_dining"),
        ("Tuscan Table / Jamun", "Heritage Fine Dining", "Goan Chorizo & Prawn Balchao", 2200, 4.7, 2100, "Assagao", "fine_dining"),
    ],
    "kolkata": [
        ("Indian Coffee House", "Literary Cafe", "Infusion Coffee & Mutton Cutlet", 280, 4.5, 11200, "College Street", "budget"),
        ("Paramount Sherbets", "Heritage Cooler", "Daab Sherbet & Malai", 220, 4.7, 4500, "College Street", "budget"),
        ("8th Day Cafe & Bakery", "Specialty Cafe", "Cinnamon Roll & Pour Over", 750, 4.6, 3600, "Southern Avenue", "casual"),
        ("Sienna Store & Cafe", "Artisan Cafe", "Sourdough Tartines & Iced Latte", 850, 4.6, 2450, "Hindustan Park", "casual"),
        ("Flurys", "Heritage Tearoom", "Rum Ball & English Breakfast", 1200, 4.6, 13400, "Park Street", "midrange"),
        ("6 Ballygunge Place", "Bengali Cuisine", "Daab Chingri & Kosha Mangsho", 1400, 4.6, 8900, "Ballygunge", "midrange"),
        ("Peter Cat", "Iconic Dining", "Chelo Kebab & Sizzlers", 1850, 4.7, 17200, "Park Street", "fine_dining"),
        ("Oh! Calcutta", "Fine Bengali Dining", "Smoked Hilsa & Chingri Malai", 2300, 4.7, 4100, "Elgin Road", "fine_dining"),
    ],
    "bengaluru": [
        ("Vidyarthi Bhavan", "Iconic Dosa", "Crispy Masala Dosa", 280, 4.8, 19800, "Basavanagudi", "budget"),
        ("CTR (Shri Sagar)", "Heritage Tiffin", "Benne Masala Dosa & Filter Kaapi", 300, 4.8, 15600, "Malleshwaram", "budget"),
        ("MTR (Mavalli Tiffin Rooms)", "Heritage Tiffin", "Rava Idli & Filter Kaapi", 480, 4.8, 21200, "Lalbagh Road", "casual"),
        ("Third Wave Coffee", "Specialty Roastery", "Sea Salt Mocha & Bagels", 700, 4.5, 4800, "Indiranagar", "casual"),
        ("Koshy's", "Heritage Cafe", "Appam Stew & Cold Coffee", 950, 4.5, 8700, "St. Marks Road", "midrange"),
        ("MTR / Nagarjuna", "Andhra Meals", "Banana Leaf Meals & Chilli Chicken", 1100, 4.6, 9400, "Residency Road", "midrange"),
        ("Toit Brewpub", "Craft Kitchen", "Wood-Fired Pizza & Craft Brews", 1900, 4.7, 16500, "Indiranagar", "fine_dining"),
        ("Karavalli (Taj Gateway)", "Coastal Fine Dining", "Appam & Karimeen Roast", 3200, 4.8, 3200, "Residency Road", "fine_dining"),
    ],
    "jaipur": [
        ("Rawat Mishthan Bhandar", "Iconic Snack", "Pyaaz Kachori & Mawa Kachori", 300, 4.7, 14500, "Station Road", "budget"),
        ("Lassiwala (MI Road)", "Heritage Lassi", "Kulhad Sweet Lassi", 180, 4.7, 9200, "MI Road", "budget"),
        ("Curious Life Coffee", "Specialty Roastery", "Single-Origin Pour Over", 650, 4.6, 2900, "C-Scheme", "casual"),
        ("Tapri Central", "Rooftop Cafe", "Vada Pav & Cutting Chai", 780, 4.7, 11800, "C-Scheme", "casual"),
        ("Laxmi Misthan Bhandar", "Heritage Sweets", "Dal Baati Churma & Ghewar", 1050, 4.5, 13400, "Johari Bazaar", "midrange"),
        ("Spice Court", "Rajasthani Dining", "Jungli Maas & Keema Baati", 1400, 4.6, 4200, "Civil Lines", "midrange"),
        ("Bar Palladio", "Heritage Lounge", "Handmade Pasta & Aperitivos", 2500, 4.6, 6300, "Narain Niwas", "fine_dining"),
        ("Suvarna Mahal (Rambagh)", "Royal Palace Dining", "Royal Rajputana Thali", 3500, 4.9, 1850, "Bhawani Singh Road", "fine_dining"),
    ],
    "kochi": [
        ("Pai Brothers Fast Food", "Street Dosa", "36-Variety Dosa & Chutney", 320, 4.6, 4200, "MG Road", "budget"),
        ("Loafers Corner Cafe", "Bakery Cafe", "Banana Pancakes & Espresso", 480, 4.5, 2100, "Princess Street", "budget"),
        ("Teapot Cafe", "Heritage Cafe", "Spiced Masala Chai & Scones", 650, 4.5, 2950, "Fort Kochi", "casual"),
        ("Kashi Art Cafe", "Art Gallery Cafe", "Chocolate Cake & French Toast", 800, 4.7, 6800, "Fort Kochi", "casual"),
        ("Paragon Restaurant", "Malabar Dining", "Malabar Biryani & Appam", 980, 4.8, 18900, "Edappally", "midrange"),
        ("Fusion Bay", "Coastal Seafood", "Karimeen Pollichathu", 1300, 4.6, 3700, "Fort Kochi", "midrange"),
        ("History Restaurant (Brunton)", "Colonial Fine Dining", "First-Class Railway Mutton Curry", 2400, 4.7, 1520, "Fort Kochi", "fine_dining"),
        ("Rice Boat (Taj Malabar)", "Waterfront Dining", "Lobster Moilee & Appam", 3100, 4.8, 1290, "Willingdon Island", "fine_dining"),
    ],
    "udaipur": [
        ("Paliwal Restaurant", "Morning Street Food", "Kachori & Kadhi", 200, 4.6, 3100, "Jagdish Chowk", "budget"),
        ("Sun & Moon Cafe", "Rooftop Cafe", "Masala Chai & Breakfast Platter", 450, 4.5, 1950, "Lal Ghat", "budget"),
        ("Jheel's Ginger Coffee Bar", "Lakeside Cafe", "Cold Coffee & Wood-Fired Pizza", 750, 4.6, 4800, "Gangaur Ghat", "casual"),
        ("Natraj Dining Hall", "Rajasthani Thali", "Unlimited Mewari Thali", 700, 4.6, 6200, "City Station Road", "casual"),
        ("Millets of Mewar", "Organic Kitchen", "Millet Thali & Vegan Bowls", 920, 4.6, 3400, "Hanuman Ghat", "midrange"),
        ("1559 AD", "Heritage Bistro", "Laal Maas & Rajasthani Platter", 1450, 4.6, 3900, "Fateh Sagar", "midrange"),
        ("Ambrai Restaurant", "Lakeside Dining", "Laal Maas & Lake Pichola View", 2100, 4.7, 9400, "Amet Haveli", "fine_dining"),
        ("Sheesh Mahal (Leela Palace)", "Palace Fine Dining", "Royal Mewari Degustation", 3500, 4.9, 1740, "Lake Pichola", "fine_dining"),
    ],
    "mumbai": [
        ("Kyani & Co.", "Irani Bakery", "Keema Ghotala & Mawa Cake", 380, 4.6, 9800, "Marine Lines", "budget"),
        ("Bademiya", "Street Kebabs", "Seekh Kebab & Baida Roti", 420, 4.5, 12400, "Colaba", "budget"),
        ("Subko Cacao & Craft", "Specialty Roastery", "Pod-to-Bar Chocolate & Coffee", 850, 4.7, 3900, "Bandra West", "casual"),
        ("Kala Ghoda Cafe", "Artisan Cafe", "Waffles & Organic Filter Coffee", 950, 4.7, 6700, "Fort", "casual"),
        ("Britannia & Co.", "Parsi Heritage", "Berry Pulao & Caramel Custard", 1400, 4.7, 11200, "Ballard Estate", "midrange"),
        ("Leopold Cafe", "Heritage Cafe", "Keema Pav & Cold Beer", 1550, 4.5, 18400, "Colaba", "midrange"),
        ("Trishna", "Coastal Fine Dining", "Butter Pepper Garlic Crab", 2600, 4.7, 7200, "Kala Ghoda", "fine_dining"),
        ("Masala Library by Jiggs Kalra", "Modern Indian", "Molecular Gastronomic Tasting", 3400, 4.7, 4600, "BKC", "fine_dining"),
    ],
    "varanasi": [
        ("Blue Lassi Shop", "Heritage Lassi", "Pomegranate & Saffron Lassi", 200, 4.8, 7800, "Kachori Gali", "budget"),
        ("Kashi Chat Bhandar", "Iconic Street Food", "Tamatar Chaat & Palak Patta", 250, 4.7, 11400, "Godowlia", "budget"),
        ("Deena Chaat Bhandar", "Street Food", "Dahi Bhalla & Golgappe", 280, 4.6, 5200, "Luxa Road", "budget"),
        ("Brown Bread Bakery", "Rooftop Cafe", "Organic Bakery & Lassi", 650, 4.5, 3400, "Dashashwamedh", "casual"),
        ("Pizzeria Vaatika Cafe", "Ghatside Cafe", "Apple Pie & Wood-Fired Pizza", 780, 4.6, 6100, "Assi Ghat", "casual"),
        ("Baati Chokha", "Regional Kitchen", "Litti Chokha & Banarasi Thali", 950, 4.6, 4900, "Teliyabagh", "midrange"),
        ("Canton Royale (Surya)", "Garden Dining", "Banarasi & North Indian", 1500, 4.5, 1900, "Cantonment", "midrange"),
        ("Darbhanga (BrijRama Palace)", "Ghat Heritage Dining", "Banarasi Satvik Royal Thali", 2600, 4.8, 1240, "Munshi Ghat", "fine_dining"),
    ],
    "delhi": [
        ("Indian Coffee House", "Heritage Cafe", "Filter Coffee & Mutton Dosa", 350, 4.5, 8900, "Connaught Place", "budget"),
        ("Paranthe Wali Gali (Pt. Gaya Prasad)", "Old Delhi Street", "Stuffed Paratha & Rabri Lassi", 320, 4.4, 10200, "Chandni Chowk", "budget"),
        ("Saravana Bhavan", "South Indian", "Rava Masala Dosa & Filter Coffee", 600, 4.6, 16400, "Janpath", "casual"),
        ("Blue Tokai Coffee", "Specialty Roastery", "Iced Pour Over & Croissant", 750, 4.6, 3800, "Khan Market", "casual"),
        ("Karim's", "Mughlai Heritage", "Mutton Burra & Nihari", 1100, 4.6, 21500, "Jama Masjid", "midrange"),
        ("Diggin Cafe", "Garden Cafe", "Zucchini Fries & Pasta", 1450, 4.6, 9800, "Chanakyapuri", "midrange"),
        ("Bukhara (ITC Maurya)", "Iconic Fine Dining", "Dal Bukhara & Sikandari Raan", 3500, 4.8, 7400, "Diplomatic Enclave", "fine_dining"),
        ("Indian Accent", "Contemporary Indian", "Chef's Tasting Menu", 3500, 4.9, 6200, "Lodhi Road", "fine_dining"),
    ],
    "agra": [
        ("Deviram Sweets", "Morning Heritage", "Bedai & Jalebi", 240, 4.6, 6400, "Pratappura", "budget"),
        ("Bhagat Halwai", "Local Breakfast", "Kachori Sabzi & Lassi", 280, 4.5, 4200, "MG Road", "budget"),
        ("Sheroes Hangout", "Social Impact Cafe", "Masala Chai & Sandwiches", 500, 4.8, 5300, "Fatehabad Road", "casual"),
        ("Good Vibes Cafe", "Traveler Cafe", "Pancakes & Fresh Smoothies", 650, 4.5, 2900, "Tajganj", "casual"),
        ("Taj Terrace / Joney's Place", "Rooftop View", "Banana Lassi & Masala Thali", 850, 4.6, 3100, "Tajganj", "midrange"),
        ("Pinch of Spice", "Fine North Indian", "Butter Chicken & Dal Makhani", 1400, 4.7, 11800, "Fatehabad Road", "midrange"),
        ("Peshawri (ITC Mughal)", "Luxury Dining", "Dal Bukhara & Sikandari Raan", 3200, 4.8, 2800, "Tajganj", "fine_dining"),
        ("Esphahan (Oberoi Amarvilas)", "Taj-View Fine Dining", "Mughlai Kebabs & Biryani", 3500, 4.9, 1620, "Taj East Gate", "fine_dining"),
    ],
    "amritsar": [
        ("Giani Tea Stall", "Morning Chai", "Kesar Chai & Bun Makkhan", 200, 4.7, 5100, "Cooper Road", "budget"),
        ("Ahuja Milk Bhandar", "Iconic Lassi", "Kesar Peda Lassi", 250, 4.7, 6800, "Dhab Khatikan", "budget"),
        ("Bharawan Da Dhaba", "Heritage Punjabi", "Amritsari Kulcha & Lassi", 650, 4.6, 13200, "Town Hall", "casual"),
        ("Kesar Da Dhaba", "Century-Old Dhaba", "Dal Makhani & Lachha Paratha", 720, 4.7, 18900, "Chowk Passian", "casual"),
        ("Brother's Dhaba", "Classic Dhaba", "Sarson Ka Saag & Makki Roti", 850, 4.6, 9400, "Golden Temple Road", "midrange"),
        ("Crystal Restaurant", "Classic Dining", "Tandoori Chicken & Paneer Tikka", 1250, 4.5, 4100, "Queens Road", "midrange"),
        ("Ziva (Taj Swarna)", "Luxury Dining", "Amritsari Fish & Kebabs", 2400, 4.7, 1480, "Basant Avenue", "fine_dining"),
        ("The Yellow Chilli", "Upscale Indian", "Shaam Savera & Lalla Mussa Dal", 1900, 4.6, 3200, "Ranjit Avenue", "fine_dining"),
    ],
    "rishikesh": [
        ("Chotiwala Restaurant", "Ganga Dining", "North Indian Thali & Lassi", 450, 4.4, 8400, "Swarg Ashram", "budget"),
        ("Madras Cafe", "Riverfront Tiffin", "Filter Coffee & Masala Dosa", 350, 4.5, 2800, "Ram Jhula", "budget"),
        ("Ganga View Cafe", "Scenic Cafe", "Banana Pancakes & Masala Chai", 550, 4.5, 3200, "Tapovan", "casual"),
        ("Pumpernickel German Bakery", "Artisan Bakery", "Yak Cheese Sandwich & Espresso", 650, 4.5, 4100, "Laxman Jhula", "casual"),
        ("The Beatles Cafe", "Riverside Cafe", "Avocado Toast & Herbal Tea", 850, 4.6, 5600, "Laxman Jhula", "midrange"),
        ("Little Buddha Cafe", "Treehouse Cafe", "Wood-Fired Pizza & Smoothies", 950, 4.6, 6200, "Laxman Jhula", "midrange"),
        ("Ganga Kinare Dining", "Riverside Fine Dining", "Garhwali Satvik Thali", 1800, 4.6, 1450, "Veerbhadra Road", "fine_dining"),
        ("Amritara / Taj Rishikesh", "Himalayan Fine Dining", "Pahadi Tasting Platter", 2900, 4.8, 1120, "Tapovan", "fine_dining"),
    ],
    "shimla": [
        ("Indian Coffee House", "Heritage Cafe", "Mutton Cutlet & Filter Coffee", 350, 4.5, 7600, "The Mall", "budget"),
        ("Sita Ram & Son", "Street Classic", "Chole Bhature & Lassi", 260, 4.6, 4800, "Lakkar Bazaar", "budget"),
        ("Hide Out Cafe", "Cozy Cafe", "Momos & Ginger Honey Lemon Tea", 550, 4.5, 3400, "Mall Road", "casual"),
        ("Baljees & Fascination", "Iconic Bakery", "Chana Bhatura & Gulab Jamun", 650, 4.5, 6100, "The Mall", "casual"),
        ("Wake & Bake Cafe", "Mall Road Cafe", "Crepes, Waffles & Hot Chocolate", 900, 4.6, 7200, "The Mall", "midrange"),
        ("Cafe Simla Times", "Hilltop Bistro", "Wood-Fired Pizza & Live Music", 1350, 4.6, 5900, "The Mall", "midrange"),
        ("Ashiana & Goofa", "Circular Heritage", "Himachali Dham & Tandoor", 1800, 4.5, 2200, "The Ridge", "fine_dining"),
        ("1873 (Oberoi Cecil)", "Colonial Fine Dining", "Himachali Trout & Roast", 3200, 4.9, 1380, "Chaura Maidan", "fine_dining"),
    ],
    "darjeeling": [
        ("Kunga Restaurant", "Tibetan Kitchen", "Steamed Momos & Thukpa", 420, 4.8, 6900, "Gandhi Road", "budget"),
        ("Hot Stimulating Cafe", "Hillside Tea", "Darjeeling Tea & Pork Momos", 350, 4.7, 2400, "Lebong Cart Road", "budget"),
        ("Sonam's Kitchen", "Cozy Cafe", "Homemade Bread & Hash Browns", 550, 4.7, 3800, "Zakir Hussain Road", "casual"),
        ("Nathmulls Tea Room", "Tea Tasting", "Single-Estate First Flush Tea", 600, 4.6, 2900, "Laden La Road", "casual"),
        ("Keventers", "Heritage Terrace", "Hot Chocolate & Breakfast Platter", 850, 4.6, 11400, "Nehru Road", "midrange"),
        ("Glenary's Bakery & Cafe", "Colonial Heritage", "Darjeeling First Flush & Croissants", 1050, 4.7, 14200, "Nehru Road", "midrange"),
        ("Gatty's Cafe", "Live Music Bistro", "Sizzlers & Himalayan Platter", 1450, 4.5, 2100, "Dr. Zakir Hussain Rd", "fine_dining"),
        ("The Elgin Dining Room", "Heritage Fine Dining", "Colonial Roast & Tea-Infused Menu", 2500, 4.8, 1290, "HD Lama Road", "fine_dining"),
    ],
    "mysuru": [
        ("Mylari Hotel", "Iconic Dosa", "Benne Masala Dosa & Filter Coffee", 240, 4.8, 13400, "Nazarbad", "budget"),
        ("Vinayaka Mylari", "Heritage Tiffin", "Butter Dosa & Chutney", 250, 4.7, 9800, "Nazarbad", "budget"),
        ("Sapa Sourdough & Pastry", "Artisan Bakery", "Cardamom Bun & Espresso", 700, 4.7, 2900, "Vijayanagar", "casual"),
        ("RRR Restaurant", "Andhra & South Indian", "Banana Leaf Meals & Biryani", 780, 4.6, 8600, "Gandhi Square", "casual"),
        ("Oyster Bay", "Garden Bistro", "Coastal Curry & Craft Mocktails", 1150, 4.5, 4200, "Gokulam", "midrange"),
        ("The Old House", "Garden Cafe", "Wood-Fired Pizza & Tiramisu", 1200, 4.6, 3700, "JLB Road", "midrange"),
        ("By The Way", "Outdoor Grill", "Tandoori Platter & Mysore Pak", 1800, 4.6, 2400, "Hunsur Road", "fine_dining"),
        ("Royal Dining (Lalitha Mahal)", "Palace Fine Dining", "Mysore Royal Thali", 2700, 4.7, 1680, "Lalitha Mahal Road", "fine_dining"),
    ],
    "ahmedabad": [
        ("Manek Chowk Night Market", "Street Food Hub", "Ghughra Sandwich & Kulfi", 320, 4.6, 15200, "Old City", "budget"),
        ("Lucky Tea Stall", "Heritage Chai", "Bun Maska & Irani Chai", 220, 4.5, 6400, "Lal Darwaza", "budget"),
        ("Zen Cafe", "Artisan Cafe", "Cold Brew & Pesto Panini", 650, 4.6, 3800, "University Road", "casual"),
        ("Swati Snacks", "Gujarati Classics", "Panki & Handvo", 850, 4.7, 11400, "Law Garden", "casual"),
        ("Project Cafe", "Design Cafe", "Artisanal Chai & Bruschetta", 980, 4.5, 3100, "Ambawadi", "midrange"),
        ("Gordhan Thal", "Gujarati Thali", "Unlimited Kathiyawadi & Gujarati Thali", 1100, 4.6, 9800, "SG Highway", "midrange"),
        ("Agashiye (House of MG)", "Heritage Rooftop", "Royal Gujarati Thali", 2200, 4.8, 7600, "Lal Darwaza", "fine_dining"),
        ("Vishalla", "Village Heritage Dining", "Traditional Gujarati & Folk Experience", 2100, 4.6, 5400, "Vasna", "fine_dining"),
    ],
    "jodhpur": [
        ("Janta Sweet Home", "Iconic Snack", "Mirchi Vada & Mawa Kachori", 250, 4.7, 14600, "Station Road", "budget"),
        ("Shandar Sweet Home", "Heritage Eatery", "Gulab Jamun Sabzi & Chapati", 400, 4.6, 6200, "Jalori Gate", "budget"),
        ("Gypsy Dining Hall", "Rajasthani Thali", "32-Item Marwari Thali", 780, 4.7, 11800, "Sardarpura", "casual"),
        ("Stepwell Cafe", "Heritage View Cafe", "Cold Coffee & Wood-Fired Pizza", 880, 4.6, 4900, "Toorji Ka Jhalra", "casual"),
        ("Jhankar Choti Haveli", "Courtyard Dining", "Ker Sangri & Dal Baati", 1250, 4.6, 2900, "Clock Tower", "midrange"),
        ("On The Rocks", "Open-Air Grill", "Laal Maas & Tandoori Platters", 1450, 4.5, 3800, "Circuit House Rd", "midrange"),
        ("Indique (Pal Haveli)", "Fort-View Dining", "Ker Sangri & Laal Maas", 2100, 4.7, 5400, "Clock Tower", "fine_dining"),
        ("Darikhana (Raas Jodhpur)", "Mehrangarh View Dining", "Marwari Royal Tasting Menu", 3200, 4.8, 1720, "Tunwar Ji Ka Jhalra", "fine_dining"),
    ],
    "manali": [
        ("Khyber / Chopsticks", "Tibetan & Himachali", "Momos & Thukpa", 450, 4.4, 2400, "Mall Road", "budget"),
        ("Dylan's Toasted & Roasted", "Mountain Cafe", "Roasted Coffee & Bagels", 650, 4.6, 3800, "Old Manali", "casual"),
        ("Cafe 1947", "Riverside Cafe", "Wood-Fired Pizza & Trout", 1100, 4.6, 7400, "Old Manali", "midrange"),
        ("Johnson's Cafe", "Heritage Lodge Dining", "Himachali River Trout", 1800, 4.5, 6200, "Circuit House Road", "fine_dining"),
    ],
    "pondicherry": [
        ("Surguru", "South Indian Tiffin", "Ghee Roast Dosa & Filter Coffee", 350, 4.6, 8900, "Mission Street", "budget"),
        ("Cafe des Arts", "Courtyard Cafe", "Crepes & Baguette Sandwiches", 750, 4.5, 4200, "White Town", "casual"),
        ("Baker Street", "French Bakery", "Croissants & Quiche", 850, 4.6, 5100, "Bussy Street", "midrange"),
        ("Villa Shanti", "Boutique Fine Dining", "Coastal Seafood & Franco-Tamil Plates", 2200, 4.7, 3600, "Suffren Street", "fine_dining"),
    ],
    "srinagar": [
        ("Krishna Dhaba", "Local Kashmiri", "Rajma Chawal & Haak", 350, 4.6, 4800, "Durga Nag", "budget"),
        ("Chai Jaai", "Heritage Tearoom", "Kashmiri Kahwa & Noon Chai", 650, 4.6, 3100, "Residency Road", "casual"),
        ("Mughal Darbar", "Kashmiri Wazwan", "Rogan Josh & Yakhni", 1150, 4.5, 6400, "Residency Road", "midrange"),
        ("Ahdoos", "Century-Old Dining", "Traditional Wazwan Trami", 1900, 4.6, 7200, "Residency Road", "fine_dining"),
    ],
    "jaisalmer": [
        ("Jaisal Treat / Free Tibet", "Rajasthani & Tibetan", "Dal Baati & Momos", 450, 4.5, 1900, "Fort Area", "budget"),
        ("KB Cafe", "Rooftop Cafe", "Masala Chai & Thali", 650, 4.6, 1500, "Inside Fort", "casual"),
        ("Trio", "Heritage Courtyard", "Ker Sangri & Laal Maas", 1200, 4.5, 3200, "Gandhi Chowk", "midrange"),
        ("Suryagarh Dining", "Palace Fine Dining", "Royal Thar Thali", 2800, 4.8, 1200, "Kahala Phanta", "fine_dining"),
    ],
    "dehradun": [
        ("Chetan Puri Wala", "Street Breakfast", "Puri Sabzi & Lassi", 250, 4.5, 2200, "Hanuman Chowk", "budget"),
        ("Ellora's Melting Moments", "Heritage Bakery", "Stick Jaws & Pastries", 500, 4.6, 4100, "Rajpur Road", "casual"),
        ("Kalsang Friends Corner", "Tibetan & Asian", "Steamed Momos & Noodles", 950, 4.6, 6800, "Rajpur Road", "midrange"),
        ("Orchard", "Hillside Fine Dining", "Tibetan & Pan-Asian Plates", 1800, 4.6, 2900, "Rajpur Road", "fine_dining"),
    ],
    "dharamshala": [
        ("Lung Ta", "Japanese Kitchen", "Veg Ramen & Bento", 450, 4.6, 1600, "McLeod Ganj", "budget"),
        ("Illiterati Books & Coffee", "Book Cafe", "Pour Over & Wood-Fired Pizza", 750, 4.7, 3400, "Jogiwara Road", "casual"),
        ("Nick's Italian Kitchen", "Classic Cafe", "Quiche & Homemade Pasta", 950, 4.5, 3900, "Bhagsu Road", "midrange"),
        ("Tibet Kitchen", "Himachal-Tibetan", "Tingmo, Shaphaley & Thukpa", 1250, 4.7, 5600, "Main Square", "fine_dining"),
    ],
    "leh": [
        ("Tibetan Kitchen", "Ladakhi & Tibetan", "Thukpa & Momos", 550, 4.7, 4100, "Fort Road", "budget"),
        ("Gesmo Restaurant", "Bakery & Cafe", "Yak Cheese Pizza & Apple Pie", 750, 4.5, 2800, "Fort Road", "casual"),
        ("Bon Appetit", "Mountain Bistro", "Apricot Chicken & Pasta", 1300, 4.6, 2200, "Changspa", "midrange"),
        ("Alchi Kitchen (Leh)", "Modern Ladakhi", "Traditional Skyu & Chutagi", 1700, 4.8, 1500, "Main Bazaar", "fine_dining"),
    ],
    "lucknow": [
        ("Sharma Tea Stall", "Heritage Chai", "Bun Maska & Kulhad Chai", 200, 4.6, 6400, "Lalbagh", "budget"),
        ("Tunday Kababi", "Iconic Mughlai", "Galouti Kebab & Ulte Tawe Ka Paratha", 550, 4.7, 19800, "Aminabad", "casual"),
        ("Royal Cafe", "Classic Dining", "Basket Chaat & Awadhi Thali", 900, 4.5, 11400, "Hazratganj", "midrange"),
        ("Oudhyana (Taj Mahal Lucknow)", "Royal Awadhi", "Awadhi Dum Biryani & Kakori", 2900, 4.8, 2100, "Gomti Nagar", "fine_dining"),
    ],
    "ayodhya": [
        ("Ram Ki Paidi Chaat Stalls", "Local Street Food", "Samosa Chaat & Jalebi", 200, 4.4, 1800, "Ram Ki Paidi", "budget"),
        ("Makan Malai Restaurant", "Vegetarian Classic", "North Indian Thali", 550, 4.4, 1200, "Civil Lines", "casual"),
        ("AURA / Ramprastha Dining", "Satvik Family", "Awadhi Veg Thali", 950, 4.4, 900, "Nayaghat", "midrange"),
        ("The Ramayana Hotel Dining", "Heritage Veg Dining", "Royal Satvik Platter", 1750, 4.6, 800, "Booth No 4", "fine_dining"),
    ],
    "prayagraj": [
        ("Netram Mulchand & Sons", "Heritage Breakfast", "Kachori Sabzi & Jalebi", 240, 4.6, 4800, "Katra", "budget"),
        ("El Chico", "Iconic Cafe", "Pastries & Continental Plates", 700, 4.5, 3600, "Civil Lines", "casual"),
        ("Eat On", "Local Classic", "North Indian Curries & Kebabs", 950, 4.4, 4100, "Civil Lines", "midrange"),
        ("Dewsis / Legend Hotel Dining", "Upscale Dining", "Awadhi Veg & Tandoor", 1800, 4.5, 1100, "Civil Lines", "fine_dining"),
    ],
    "indore": [
        ("Sarafa Bazaar Night Market", "Night Street Food", "Bhutte Ka Kees & Garadu", 300, 4.7, 14200, "Sarafa Bazaar", "budget"),
        ("56 Dukan (Chhappan)", "Street Food Hub", "Poha Jalebi & Hot Dog", 350, 4.7, 16800, "New Palasia", "casual"),
        ("Nafees Restaurant", "Classic Dining", "North Indian & Seekh Kebabs", 1100, 4.5, 5200, "Bhawar Kuan", "midrange"),
        ("Mediterra (Sayaji)", "Fine Dining", "Global & Malwa Heritage Menu", 2400, 4.6, 1900, "Vijay Nagar", "fine_dining"),
    ],
    "bhopal": [
        ("Raju Tea Stall", "Street Classic", "Poha & Sulaimani Chai", 200, 4.5, 2900, "Peer Gate", "budget"),
        ("Bake N Shake", "Local Bakery Cafe", "Sandwiches & Cold Coffee", 600, 4.5, 4200, "Arera Colony", "casual"),
        ("Bapu Ki Kutia", "Vegetarian Thali", "MP Veg Thali & Dal Bafla", 900, 4.5, 7600, "MP Nagar", "midrange"),
        ("Under The Mango Tree (Jehan Numa)", "Heritage Dining", "Bhopali Bhuna Gosht", 2400, 4.7, 1600, "Shamla Hills", "fine_dining"),
    ],
    "nagpur": [
        ("Dolly Ki Tapri", "Iconic Chai", "Cutting Chai & Snacks", 180, 4.5, 4100, "Sadar", "budget"),
        ("Haldiram's Thaat Baat", "Sweets & Tiffin", "Tarri Poha & Orange Barfi", 500, 4.5, 8400, "Dharampeth", "casual"),
        ("Barbeque Restaurant", "Classic Grill", "Saoji Specials & Tandoor", 1150, 4.4, 3200, "Sadar", "midrange"),
        ("Ashok / Radisson Blu Dining", "Upscale Dining", "Vidarbha & Pan-Indian", 2200, 4.6, 1700, "Wardha Road", "fine_dining"),
    ],
    "nashik": [
        ("Sadhana Chulivarchi Misal", "Regional Classic", "Wood-Fire Nashik Misal Pav", 280, 4.6, 11800, "Satpur", "budget"),
        ("Ambika Misal", "Iconic Breakfast", "Spicy Kala Misal", 250, 4.6, 4500, "Panchavati", "casual"),
        ("Barbeque Ville / Soma Terrace", "Casual Dining", "Maharashtrian & Vineyard Plates", 1250, 4.5, 2900, "Gangapur Road", "midrange"),
        ("The Source at Sula", "Vineyard Fine Dining", "Farm-to-Table Pairing Menu", 2400, 4.7, 3400, "Govardhan", "fine_dining"),
    ],
    "chhatrapati-sambhajinagar": [
        ("Tara Pan / Local Irani Cafe", "Local Snack", "Bun Maska & Chai", 220, 4.3, 1200, "Nirala Bazaar", "budget"),
        ("Yalla Yalla", "Contemporary Cafe", "Mediterranean & Burgers", 750, 4.5, 2100, "Town Center", "casual"),
        ("Bhoj Thali", "Maharashtrian Thali", "Unlimited Veg Thali", 850, 4.6, 5400, "Nirala Bazaar", "midrange"),
        ("Naivedya (Vivanta / Rama)", "Heritage Dining", "Marathwada Royal Platter", 1900, 4.6, 1300, "Rauza Bagh", "fine_dining"),
    ],
    "surat": [
        ("Jani Locho House", "Iconic Street Food", "Butter Cheese Locho", 220, 4.6, 7200, "Parle Point", "budget"),
        ("Sasuma Gujarati Thali", "Gujarati Thali", "Unlimited Surti Thali", 750, 4.5, 6800, "Piplod", "casual"),
        ("Coffee King / Meraki", "Specialty Cafe", "Cold Brew & Artisan Pasta", 950, 4.5, 2900, "Vesu", "midrange"),
        ("Spice Villa / Marriott Dining", "Upscale Dining", "Modern Gujarati & Global", 2300, 4.6, 1900, "Athwa Lines", "fine_dining"),
    ],
    "vadodara": [
        ("Jagdish Farsan", "Heritage Snacks", "Bhakarwadi & Lilo Chevdo", 240, 4.6, 8400, "Old City", "budget"),
        ("Mandap", "Gujarati Thali", "Classic Gujarati Thali", 800, 4.6, 5200, "Alkapuri", "casual"),
        ("Brewery / Brewer's The Coffee Bar", "Specialty Cafe", "Espresso & Wood-Fired Pizza", 950, 4.5, 2400, "Alkapuri", "midrange"),
        ("Peshawri (ITC Welcomhotel)", "Fine Dining", "Dal Bukhara & Kebabs", 2600, 4.7, 1700, "Alkapuri", "fine_dining"),
    ],
    "munnar": [
        ("Saravana Bhavan Munnar", "South Indian Tiffin", "Masala Dosa & Filter Coffee", 380, 4.4, 3800, "MG Road", "budget"),
        ("Rapsy Restaurant", "Local Eatery", "Kerala Parotta & Stew", 550, 4.5, 4200, "Munnar Town", "casual"),
        ("Rochas Restaurant", "Hillside Casual", "Malabar Curry & Appam", 950, 4.5, 1900, "Old Munnar", "midrange"),
        ("Eastend / Windermere Dining", "Estate Fine Dining", "Planter's Kitchen Tasting", 2200, 4.7, 1300, "Pothamedu", "fine_dining"),
    ],
    "alappuzha": [
        ("Indian Coffee House Alappuzha", "Heritage Cafe", "Filter Coffee & Dosa", 280, 4.4, 3100, "Mullakkal", "budget"),
        ("Cassia Restaurant", "Casual Coastal", "Kerala Fish Curry & Appam", 750, 4.5, 2200, "Near Beach", "casual"),
        ("Thaff Delicacy", "Malabar Kitchen", "Karimeen Fry & Biryani", 950, 4.5, 4100, "Mullakkal", "midrange"),
        ("Marari / Punnamada Dining", "Backwater Fine Dining", "Traditional Sadhya & Seafood", 2100, 4.7, 1400, "Finishing Point", "fine_dining"),
    ],
    "thiruvananthapuram": [
        ("Mothers Veg Plaza", "Traditional Kerala", "Kerala Sadhya on Banana Leaf", 420, 4.6, 8900, "Bakery Junction", "budget"),
        ("Indian Coffee House", "Architectural Cafe", "Masala Dosa & Coffee", 300, 4.5, 6200, "Thampanoor", "casual"),
        ("Villa Maya", "Heritage Kitchen", "Travancore Seafood Platter", 1450, 4.7, 6800, "Eanchakkal", "midrange"),
        ("Bait / Taj Kovalam Dining", "Coastal Fine Dining", "Malabar Catch & Appam", 2600, 4.7, 1600, "Kovalam Road", "fine_dining"),
    ],
    "kozhikode": [
        ("Sagar Restaurant", "Classic Malabar", "Ghee Rice & Chicken Roast", 380, 4.5, 7400, "Mavoor Road", "budget"),
        ("Bombay Hotel", "Heritage Tea House", "Halwa, Unnakaya & Sulaimani", 450, 4.6, 5100, "Beach Road", "casual"),
        ("Paragon Restaurant", "Iconic Malabar", "Kozhikodan Dum Biryani", 950, 4.8, 22400, "Kannur Road", "midrange"),
        ("The Raviz Calicut Dining", "Upscale Dining", "Malabar Royal Tasting", 2200, 4.6, 1800, "Mavoor Road", "fine_dining"),
    ],
    "madurai": [
        ("Famous Jigarthanda", "Iconic Dessert", "Traditional Madurai Jigarthanda", 200, 4.7, 9400, "East Marret Street", "budget"),
        ("Murugan Idli Shop Madurai", "Heritage Tiffin", "Idli, Podi & Chutney", 360, 4.6, 11200, "West Masi Street", "casual"),
        ("Sree Sabarees", "South Indian Classic", "Temple Town Veg Meals", 650, 4.5, 5800, "West Perumal Maistry", "midrange"),
        ("Banyan (Heritage Madurai)", "Fine Dining", "Chettinad & Pandya Feast", 2200, 4.7, 1500, "Melakkal Road", "fine_dining"),
    ],
    "rameswaram": [
        ("Sri Saravana Bhavan", "Pilgrim Tiffin", "Filter Coffee & Meals", 280, 4.4, 2400, "West Car Street", "budget"),
        ("Ahaan Restaurant", "Casual Family", "South Indian & Veg Thali", 650, 4.5, 1600, "Near Temple", "casual"),
        ("Gujarat Bhavan", "Vegetarian Classic", "Gujarati & South Indian Thali", 750, 4.4, 1900, "East Car Street", "midrange"),
        ("Coral / Daiwik Dining", "Coastal Veg Dining", "Ramanathapuram Tasting", 1600, 4.6, 1100, "Madurai Road", "fine_dining"),
    ],
    "ooty": [
        ("Moddy's Chocolates & Cafe", "Artisan Bakery", "Homemade Chocolates & Coffee", 350, 4.5, 3200, "Commercial Road", "budget"),
        ("Place To Bee", "Organic Cafe", "Wood-Fired Pizza & Honey Cake", 750, 4.6, 2800, "Club Road", "casual"),
        ("Earl's Secret (Kings Cliff)", "Heritage Kitchen", "Nilgiri Tea & Continental", 1350, 4.6, 3600, "Havelock Road", "midrange"),
        ("The Dining Room (Savoy IHCL)", "Colonial Fine Dining", "Anglo-Indian Roast & Tea", 2600, 4.8, 1300, "Sylks Road", "fine_dining"),
    ],
    "kodaikanal": [
        ("Astoria Veg", "South Indian Tiffin", "Dosa & Hot Coffee", 350, 4.4, 2600, "Anna Salai", "budget"),
        ("Altaf's Cafe", "Valley-View Cafe", "Hummus, Pita & Ginger Tea", 650, 4.6, 3400, "Vattakanal", "casual"),
        ("Cloud Street", "Bakery Bistro", "Wood-Fired Pizza & Brownies", 950, 4.6, 3900, "PT Road", "midrange"),
        ("The Carlton Dining", "Lakeside Fine Dining", "Hill Station Continental", 2400, 4.7, 1500, "Lake Road", "fine_dining"),
    ],
    "coimbatore": [
        ("Sree Annapoorna", "Iconic Tiffin", "Ghee Roast & Filter Kaapi", 320, 4.7, 18200, "RS Puram", "budget"),
        ("Hari Bhavanam", "Kongunadu Kitchen", "Kongu Veg & Non-Veg Meals", 650, 4.5, 6400, "Peelamedu", "casual"),
        ("Valarmathi Kongunadu", "Regional Classic", "Traditional Kongu Curry", 950, 4.6, 3900, "Race Course", "midrange"),
        ("Pavilion (Residency Towers)", "Fine Dining", "South Indian & Global Buffet", 2200, 4.6, 1700, "Avinashi Road", "fine_dining"),
    ],
    "visakhapatnam": [
        ("Venkatadri Vantillu", "Tiffin Classic", "Pesarattu Upma & Idli", 280, 4.6, 5400, "Siripuram", "budget"),
        ("Bean Board", "Coastal Coffee", "Filter Cold Brew & Snacks", 550, 4.5, 3200, "Beach Road", "casual"),
        ("Dharani / Kamat Coastal", "Andhra Dining", "Andhra Meals & Bamboo Chicken", 950, 4.5, 4200, "Beach Road", "midrange"),
        ("Horizon (Novotel Vizag)", "Oceanfront Dining", "Coastal Seafood & Andhra Grill", 2400, 4.7, 1900, "RK Beach Road", "fine_dining"),
    ],
    "bhubaneswar": [
        ("Truptee", "Classic Veg", "Odia Meals & Dosa", 350, 4.4, 3400, "Unit 4", "budget"),
        ("Bocce / Kruti Coffee", "Specialty Roastery", "Koraput Single-Origin Coffee", 650, 4.6, 2100, "Saheed Nagar", "casual"),
        ("Dalma", "Iconic Odia Cuisine", "Dalma, Pakhala & Chhena Poda", 850, 4.6, 7800, "Unit 4", "midrange"),
        ("Kanika (Mayfair Lagoon)", "Royal Odia Dining", "Traditional Odia Thali", 2300, 4.8, 2200, "Jaydev Vihar", "fine_dining"),
    ],
    "puri": [
        ("Wildgrass Restaurant", "Garden Cafe", "Odia Thali & Seafood", 650, 4.5, 2900, "VIP Road", "budget"),
        ("Honey Bee Bakery & Pizzeria", "Traveler Cafe", "Coffee & Pancakes", 550, 4.5, 2400, "CT Road", "casual"),
        ("Chung Wah / Bhojohori Manna", "Coastal Classic", "Prawns & Bengali/Odia Thali", 950, 4.4, 2100, "Marine Drive", "midrange"),
        ("Tamarind (Mayfair Heritage)", "Beachfront Dining", "Coastal Odia Tasting", 2200, 4.7, 1500, "Chakratirtha Road", "fine_dining"),
    ],
    "gangtok": [
        ("Taste of Tibet", "Tibetan Classic", "Pork/Veg Momos & Thukpa", 420, 4.7, 6200, "MG Marg", "budget"),
        ("Baker's Cafe", "Hillside Bakery", "Pastries & Sikkimese Tea", 600, 4.6, 4800, "MG Marg", "casual"),
        ("Nimtho", "Sikkimese Heritage", "Gundruk, Kinema & Sikkimese Thali", 1100, 4.7, 3600, "MG Marg", "midrange"),
        ("Orchid (Mayfair Spa Resort)", "Himalayan Fine Dining", "Organic Sikkimese Tasting", 2600, 4.8, 1200, "Lower Samdur", "fine_dining"),
    ],
}

# Hotel templates per city across 4 distinct budget/price tiers (8 hotels per city = 160 total)
HOTEL_TIER_SPECS: list[tuple[str, str, float, int, int, str]] = [
    ("budget", "Backpacker & Transit Inn", 4.0, 1150, 0, "Clean compact AC rooms, free Wi-Fi, 24h check-in near transit hub"),
    ("budget", "Express Inn & Hostel", 4.1, 1650, 1, "Smart AC rooms, free Wi-Fi, 24h check-in, central transit access"),
    ("standard", "Urban Comfort Stay", 4.3, 2750, 2, "Complimentary breakfast, work desk, high-speed Wi-Fi, central location"),
    ("standard", "Residency Boutique Hotel", 4.4, 3850, 3, "Breakfast included, spacious deluxe rooms, fitness lounge, concierge"),
    ("premium", "Signature Plaza Hotel", 4.6, 5600, 4, "Rooftop cafe, gym, airport/station transfer, premium city views"),
    ("premium", "Grand Heritage Suites", 4.7, 7400, 5, "Pool & spa, signature dining, airport/station transfer, skyline view"),
    ("luxury", "Imperial Luxury Retreat", 4.8, 11500, 0, "Club lounge access, heated pool, fine dining, chauffeur service"),
    ("luxury", "Royal Palace & Resort", 4.9, 16500, 2, "Butler service, heritage suites, infinity pool, private dining"),
]



# Deprecated alias retained for backwards compatibility with external callers.
TWENTY_CITIES: list[dict[str, str]] = CANONICAL_DESTINATIONS
