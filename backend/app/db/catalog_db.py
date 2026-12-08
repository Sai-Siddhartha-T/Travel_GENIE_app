"""Separate PostgreSQL catalog & booking database with pgvector support for 20 Indian cities."""

from __future__ import annotations

import hashlib
import json
import math
import threading
from typing import Any
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

from app.core.config import settings

try:
    from pgvector.psycopg import register_vector  # type: ignore[import-untyped]
except Exception:  # pragma: no cover - optional runtime helper
    register_vector = None

_INIT_LOCK = threading.Lock()
_INITIALIZED = False
_HAS_PGVECTOR = False

TWENTY_CITIES: list[dict[str, str]] = [
    {"id": "pune", "name": "Pune", "state": "Maharashtra", "code": "PNQ"},
    {"id": "hyderabad", "name": "Hyderabad", "state": "Telangana", "code": "HYD"},
    {"id": "chennai", "name": "Chennai", "state": "Tamil Nadu", "code": "MAA"},
    {"id": "goa", "name": "Goa", "state": "Goa", "code": "GOI"},
    {"id": "kolkata", "name": "Kolkata", "state": "West Bengal", "code": "CCU"},
    {"id": "bengaluru", "name": "Bengaluru", "state": "Karnataka", "code": "BLR"},
    {"id": "jaipur", "name": "Jaipur", "state": "Rajasthan", "code": "JAI"},
    {"id": "kochi", "name": "Kochi", "state": "Kerala", "code": "COK"},
    {"id": "udaipur", "name": "Udaipur", "state": "Rajasthan", "code": "UDR"},
    {"id": "mumbai", "name": "Mumbai", "state": "Maharashtra", "code": "BOM"},
    {"id": "varanasi", "name": "Varanasi", "state": "Uttar Pradesh", "code": "VNS"},
    {"id": "delhi", "name": "Delhi", "state": "Delhi NCR", "code": "DEL"},
    {"id": "agra", "name": "Agra", "state": "Uttar Pradesh", "code": "AGR"},
    {"id": "amritsar", "name": "Amritsar", "state": "Punjab", "code": "ATQ"},
    {"id": "rishikesh", "name": "Rishikesh", "state": "Uttarakhand", "code": "DED"},
    {"id": "shimla", "name": "Shimla", "state": "Himachal Pradesh", "code": "SLV"},
    {"id": "darjeeling", "name": "Darjeeling", "state": "West Bengal", "code": "IXB"},
    {"id": "mysuru", "name": "Mysuru", "state": "Karnataka", "code": "MYQ"},
    {"id": "ahmedabad", "name": "Ahmedabad", "state": "Gujarat", "code": "AMD"},
    {"id": "jodhpur", "name": "Jodhpur", "state": "Rajasthan", "code": "JDH"},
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


def _raw_catalog_dsn() -> str:
    url = settings.catalog_database_url
    return url.replace("postgresql+psycopg://", "postgresql://")


def compute_catalog_embedding(*parts: str, numeric_price: float = 0.0) -> list[float]:
    """Deterministic 16-dim normalized vector for pgvector / cosine similarity."""
    raw = "|".join(p.strip().lower() for p in parts if p)
    digest = hashlib.sha256(raw.encode("utf-8")).digest()
    vec = [((digest[i] / 255.0) * 2.0 - 1.0) for i in range(15)]
    # 16th dim encodes normalized price band (0..1)
    vec.append(min(1.0, max(0.0, numeric_price / 20000.0)))
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def _get_conn() -> psycopg.Connection[Any]:
    conn = psycopg.connect(_raw_catalog_dsn(), row_factory=dict_row)
    if _HAS_PGVECTOR and register_vector is not None:
        register_vector(conn)
    return conn


def ensure_catalog_db_ready() -> None:
    """Create catalog tables if missing and seed 20-city hotels & food/cafes."""
    global _INITIALIZED, _HAS_PGVECTOR
    if _INITIALIZED:
        return

    with _INIT_LOCK:
        if _INITIALIZED:
            return
        with psycopg.connect(_raw_catalog_dsn(), autocommit=True, row_factory=dict_row) as conn:
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")
            has_ext = cur.fetchone() is not None
            if has_ext:
                cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
                _HAS_PGVECTOR = True
                if register_vector is not None:
                    register_vector(conn)
                vec_col = "vector(16)"
            else:
                _HAS_PGVECTOR = False
                vec_col = "DOUBLE PRECISION[]"

            cur.execute(
                f"""
                CREATE TABLE IF NOT EXISTS catalog_travel_modes (
                    id TEXT PRIMARY KEY,
                    mode_type TEXT NOT NULL,
                    origin_city TEXT NOT NULL,
                    destination_city TEXT NOT NULL,
                    provider_name TEXT NOT NULL,
                    service_code TEXT NOT NULL,
                    tier TEXT NOT NULL,
                    cabin_class TEXT NOT NULL,
                    departure_time TEXT NOT NULL,
                    arrival_time TEXT NOT NULL,
                    duration_label TEXT NOT NULL,
                    price_inr INTEGER NOT NULL,
                    amenities JSONB NOT NULL DEFAULT '[]'::jsonb,
                    image_url TEXT NOT NULL,
                    embedding {vec_col}
                );
                CREATE INDEX IF NOT EXISTS idx_catalog_travel_pair
                    ON catalog_travel_modes (LOWER(origin_city), LOWER(destination_city), mode_type);

                CREATE TABLE IF NOT EXISTS catalog_hotels (
                    id TEXT PRIMARY KEY,
                    city_id TEXT NOT NULL,
                    city_name TEXT NOT NULL,
                    hotel_name TEXT NOT NULL,
                    tier TEXT NOT NULL,
                    star_rating NUMERIC(2,1) NOT NULL,
                    nightly_inr INTEGER NOT NULL,
                    neighbourhood TEXT NOT NULL,
                    amenities JSONB NOT NULL DEFAULT '[]'::jsonb,
                    description TEXT NOT NULL,
                    image_url TEXT NOT NULL,
                    embedding {vec_col}
                );
                CREATE INDEX IF NOT EXISTS idx_catalog_hotels_city
                    ON catalog_hotels (LOWER(city_name), nightly_inr);

                CREATE TABLE IF NOT EXISTS catalog_food_cafes (
                    id TEXT PRIMARY KEY,
                    city_id TEXT NOT NULL,
                    city_name TEXT NOT NULL,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    signature_dish TEXT NOT NULL,
                    avg_cost_for_two_inr INTEGER NOT NULL,
                    rating NUMERIC(2,1) NOT NULL,
                    review_count INTEGER NOT NULL DEFAULT 640,
                    price_tier TEXT NOT NULL DEFAULT 'casual',
                    neighbourhood TEXT NOT NULL,
                    image_url TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    embedding {vec_col}
                );
                ALTER TABLE catalog_food_cafes ADD COLUMN IF NOT EXISTS review_count INTEGER NOT NULL DEFAULT 640;
                ALTER TABLE catalog_food_cafes ADD COLUMN IF NOT EXISTS price_tier TEXT NOT NULL DEFAULT 'casual';
                CREATE INDEX IF NOT EXISTS idx_catalog_food_city
                    ON catalog_food_cafes (LOWER(city_name));

                CREATE TABLE IF NOT EXISTS booking_passenger_forms (
                    id TEXT PRIMARY KEY,
                    trip_id TEXT NOT NULL UNIQUE,
                    travel_mode_id TEXT NOT NULL,
                    travel_mode_type TEXT NOT NULL,
                    provider_name TEXT NOT NULL,
                    service_code TEXT NOT NULL,
                    travel_price_inr INTEGER NOT NULL,
                    hotel_id TEXT NOT NULL,
                    hotel_name TEXT NOT NULL,
                    hotel_nightly_inr INTEGER NOT NULL,
                    nights INTEGER NOT NULL DEFAULT 2,
                    total_amount_inr INTEGER NOT NULL,
                    traveller_details JSONB NOT NULL,
                    status TEXT NOT NULL DEFAULT 'form_saved',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS booking_tickets (
                    id TEXT PRIMARY KEY,
                    trip_id TEXT NOT NULL UNIQUE,
                    form_id TEXT NOT NULL REFERENCES booking_passenger_forms(id),
                    razorpay_order_id TEXT NOT NULL,
                    razorpay_payment_id TEXT NOT NULL,
                    razorpay_signature TEXT NOT NULL,
                    payment_status TEXT NOT NULL,
                    amount_paise INTEGER NOT NULL,
                    currency TEXT NOT NULL DEFAULT 'INR',
                    travel_pnr TEXT NOT NULL,
                    travel_ticket JSONB NOT NULL,
                    hotel_confirmation_code TEXT NOT NULL,
                    hotel_voucher JSONB NOT NULL,
                    provider_execution_mode TEXT NOT NULL DEFAULT 'sandbox_simulated',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """
            )

            _seed_hotels_and_food(cur)
        _INITIALIZED = True


def _seed_hotels_and_food(cur: psycopg.Cursor[Any]) -> None:
    cur.execute("SELECT COUNT(*) AS cnt FROM catalog_hotels")
    hotel_cnt = int((cur.fetchone() or {}).get("cnt", 0))
    if hotel_cnt < 160:
        for city_idx, city in enumerate(TWENTY_CITIES):
            cid = city["id"]
            cname = city["name"]
            for t_idx, (tier, suffix, rating, base_price, img_offset, desc) in enumerate(HOTEL_TIER_SPECS):
                # Deterministic per-city price variation
                nightly = base_price + ((city_idx * 173 + t_idx * 97) % 350)
                hid = f"hotel-{cid}-{t_idx + 1}-{tier}"
                hname = f"{cname} {suffix}"
                img = HOTEL_IMAGES[(city_idx + img_offset) % len(HOTEL_IMAGES)]
                amenities = (
                    ["Free Wi-Fi", "AC", "24h Desk"]
                    if tier == "budget"
                    else ["Breakfast Included", "Free Wi-Fi", "Fitness Centre"]
                    if tier == "standard"
                    else ["Pool & Spa", "Airport Transfer", "Rooftop Dining", "Breakfast"]
                    if tier == "premium"
                    else ["Private Butler", "Infinity Pool", "Heritage Spa", "Chauffeur Pick-up"]
                )
                emb = compute_catalog_embedding("hotel", cid, tier, hname, numeric_price=float(nightly))
                cur.execute(
                    """
                    INSERT INTO catalog_hotels (
                        id, city_id, city_name, hotel_name, tier, star_rating,
                        nightly_inr, neighbourhood, amenities, description, image_url, embedding
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        hotel_name = EXCLUDED.hotel_name,
                        tier = EXCLUDED.tier,
                        star_rating = EXCLUDED.star_rating,
                        nightly_inr = EXCLUDED.nightly_inr,
                        amenities = EXCLUDED.amenities,
                        description = EXCLUDED.description,
                        image_url = EXCLUDED.image_url,
                        embedding = EXCLUDED.embedding
                    """,
                    (
                        hid,
                        cid,
                        cname,
                        hname,
                        tier,
                        rating,
                        nightly,
                        f"Central {cname}",
                        json.dumps(amenities),
                        desc,
                        img,
                        emb,
                    ),
                )

    cur.execute("SELECT COUNT(*) AS cnt FROM catalog_food_cafes")
    food_cnt = int((cur.fetchone() or {}).get("cnt", 0))
    if food_cnt < 160:
        for city_idx, city in enumerate(TWENTY_CITIES):
            cid = city["id"]
            cname = city["name"]
            spots = CITY_FOOD_CURATED.get(cid, [])
            for f_idx, (name, cat, dish, cost, rating, reviews, hood, price_tier) in enumerate(spots):
                fid = f"food-{cid}-{f_idx + 1}"
                img = FOOD_IMAGES[(city_idx + f_idx) % len(FOOD_IMAGES)]
                src = f"https://www.google.com/maps/search/{name.replace(' ', '+')}+{cname.replace(' ', '+')}"
                emb = compute_catalog_embedding("food", cid, cat, name, dish, price_tier, numeric_price=float(cost))
                cur.execute(
                    """
                    INSERT INTO catalog_food_cafes (
                        id, city_id, city_name, name, category, signature_dish,
                        avg_cost_for_two_inr, rating, review_count, price_tier, neighbourhood,
                        image_url, source_url, embedding
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        name = EXCLUDED.name,
                        category = EXCLUDED.category,
                        signature_dish = EXCLUDED.signature_dish,
                        avg_cost_for_two_inr = EXCLUDED.avg_cost_for_two_inr,
                        rating = EXCLUDED.rating,
                        review_count = EXCLUDED.review_count,
                        price_tier = EXCLUDED.price_tier,
                        neighbourhood = EXCLUDED.neighbourhood,
                        image_url = EXCLUDED.image_url,
                        source_url = EXCLUDED.source_url,
                        embedding = EXCLUDED.embedding
                    """,
                    (fid, cid, cname, name, cat, dish, cost, rating, reviews, price_tier, hood, img, src, emb),
                )


def _city_code(city_name: str) -> str:
    lower = city_name.strip().lower()
    for c in TWENTY_CITIES:
        if c["name"].lower() == lower or c["id"].lower() == lower:
            return c["code"]
    return lower[:3].upper() or "IND"


def _ensure_travel_modes_for_pair(origin: str, destination: str) -> None:
    ensure_catalog_db_ready()
    o_clean = origin.strip()
    d_clean = destination.strip()
    o_code = _city_code(o_clean)
    d_code = _city_code(d_clean)
    seed_hash = sum(ord(ch) for ch in (o_clean.lower() + d_clean.lower()))

    with _get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT COUNT(*) AS cnt FROM catalog_travel_modes
            WHERE LOWER(origin_city) = LOWER(%s) AND LOWER(destination_city) = LOWER(%s)
            """,
            (o_clean, d_clean),
        )
        if int((cur.fetchone() or {}).get("cnt", 0)) >= 12:
            return

        # 4 price ranges for FLIGHT, 4 for RAIL, 4 for BUS = 12 rich options per route pair
        specs = [
            # Flights
            ("FLIGHT", "budget", "Air India Express", f"IX-{210 + seed_hash % 70}", "Saver Economy", "06:15", "08:05", "1h 50m", 3290 + (seed_hash % 400), ["Cabin Bag 7kg", "Web Check-in"], FLIGHT_IMAGES[0]),
            ("FLIGHT", "standard", "IndiGo", f"6E-{405 + seed_hash % 90}", "Economy Flex", "10:30", "12:15", "1h 45m", 4650 + (seed_hash % 600), ["15kg Check-in", "Free Seat Select", "Snack"], FLIGHT_IMAGES[1]),
            ("FLIGHT", "premium", "Akasa Air", f"QP-{1120 + seed_hash % 80}", "Stretch / XL Seat", "15:40", "17:25", "1h 45m", 6450 + (seed_hash % 700), ["Extra Legroom", "Priority Boarding", "Hot Meal"], FLIGHT_IMAGES[2]),
            ("FLIGHT", "luxury", "Air India (Vistara)", f"AI-{802 + seed_hash % 60}", "Business Class", "19:10", "20:55", "1h 45m", 12900 + (seed_hash % 1500), ["Lounge Access", "35kg Baggage", "Gourmet Dining"], FLIGHT_IMAGES[3]),
            # Railways
            ("RAIL", "budget", "Indian Railways Express", f"121{10 + seed_hash % 80}", "Sleeper (SL) / 2S", "21:15", "09:45 (+1)", "12h 30m", 485 + (seed_hash % 120), ["Reserved Berth", "IRCTC E-Catering"], RAIL_IMAGES[0]),
            ("RAIL", "standard", "Superfast AC Express", f"129{20 + seed_hash % 70}", "3A AC Three Tier", "22:10", "08:50 (+1)", "10h 40m", 1280 + (seed_hash % 240), ["AC Coach", "Bedding Included", "Charging Point"], RAIL_IMAGES[1]),
            ("RAIL", "premium", "Rajdhani / Duronto", f"122{30 + seed_hash % 60}", "2A AC Two Tier", "18:30", "06:10 (+1)", "11h 40m", 2150 + (seed_hash % 320), ["Curtained Berth", "Meals Included", "Wi-Fi Lounge"], RAIL_IMAGES[2]),
            ("RAIL", "luxury", "Vande Bharat Express", f"209{10 + seed_hash % 40}", "Executive Chair Car (EC)", "06:00", "13:15", "7h 15m", 2950 + (seed_hash % 450), ["180° Revolving Seats", "Gourmet Meal", "Automatic Doors"], RAIL_IMAGES[3]),
            # Buses
            ("BUS", "budget", "RedBus Classic Express", f"RB-{101 + seed_hash % 89}", "AC Seater Pushback", "22:00", "07:30 (+1)", "9h 30m", 790 + (seed_hash % 180), ["Charging Port", "Live GPS Track"], BUS_IMAGES[0]),
            ("BUS", "standard", "IntrCity SmartBus", f"IC-{310 + seed_hash % 75}", "AC Sleeper 2+1", "21:30", "06:45 (+1)", "9h 15m", 1320 + (seed_hash % 220), ["Private Cabin", "Washroom Onboard", "Blanket & Water"], BUS_IMAGES[1]),
            ("BUS", "premium", "NueGo Electric Coach", f"NG-{505 + seed_hash % 65}", "EV Luxury Recliner", "14:00", "22:10", "8h 10m", 1680 + (seed_hash % 260), ["Zero-Emission EV", "Lounge Boarding", "Noise-Free Cabin"], BUS_IMAGES[2]),
            ("BUS", "luxury", "Zingbus Maxx Volvo 9600", f"ZM-{900 + seed_hash % 50}", "Volvo 9600 Multi-Axle Sleeper", "20:45", "05:40 (+1)", "8h 55m", 2290 + (seed_hash % 350), ["Gold Class Meals", "Air Suspension", "Concierge"], BUS_IMAGES[3]),
        ]

        for mode_type, tier, provider, code, cabin, dep, arr, dur, price, amenities, img in specs:
            row_id = f"{mode_type.lower()}-{o_code.lower()}-{d_code.lower()}-{tier}"
            emb = compute_catalog_embedding(mode_type, o_clean, d_clean, tier, provider, numeric_price=float(price))
            cur.execute(
                """
                INSERT INTO catalog_travel_modes (
                    id, mode_type, origin_city, destination_city, provider_name, service_code,
                    tier, cabin_class, departure_time, arrival_time, duration_label,
                    price_inr, amenities, image_url, embedding
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)
                ON CONFLICT (id) DO NOTHING
                """,
                (
                    row_id,
                    mode_type,
                    o_clean,
                    d_clean,
                    provider,
                    code,
                    tier,
                    cabin,
                    dep,
                    arr,
                    dur,
                    price,
                    json.dumps(amenities),
                    img,
                    emb,
                ),
            )
        conn.commit()


def query_travel_modes(
    *,
    origin: str,
    destination: str,
    mode_type: str | None = None,
    max_budget: int | None = None,
) -> list[dict[str, Any]]:
    _ensure_travel_modes_for_pair(origin, destination)
    with _get_conn() as conn:
        cur = conn.cursor()
        clauses = ["LOWER(origin_city) = LOWER(%s)", "LOWER(destination_city) = LOWER(%s)"]
        params: list[Any] = [origin.strip(), destination.strip()]
        if mode_type and mode_type.upper() in {"FLIGHT", "RAIL", "BUS"}:
            clauses.append("mode_type = %s")
            params.append(mode_type.upper())
        if max_budget and max_budget > 0:
            clauses.append("price_inr <= %s")
            params.append(max_budget)

        sql_str = f"""
            SELECT id, mode_type, origin_city, destination_city, provider_name, service_code,
                   tier, cabin_class, departure_time, arrival_time, duration_label,
                   price_inr, amenities, image_url
            FROM catalog_travel_modes
            WHERE {' AND '.join(clauses)}
            ORDER BY mode_type ASC, price_inr ASC
        """
        cur.execute(sql_str, params)
        rows = cur.fetchall()
        # If budget filter hid everything, return all options so user can still pick
        if not rows and max_budget:
            return query_travel_modes(origin=origin, destination=destination, mode_type=mode_type, max_budget=None)
        return [dict(r) for r in rows]


def query_hotels(*, city: str, max_budget: int | None = None) -> list[dict[str, Any]]:
    ensure_catalog_db_ready()
    with _get_conn() as conn:
        cur = conn.cursor()
        clauses = ["(LOWER(city_name) = LOWER(%s) OR LOWER(city_id) = LOWER(%s))"]
        params: list[Any] = [city.strip(), city.strip()]
        if max_budget and max_budget > 0:
            clauses.append("nightly_inr <= %s")
            params.append(max_budget)

        cur.execute(
            f"""
            SELECT id, city_id, city_name, hotel_name, tier, star_rating::float AS star_rating,
                   nightly_inr, neighbourhood, amenities, description, image_url
            FROM catalog_hotels
            WHERE {' AND '.join(clauses)}
            ORDER BY nightly_inr ASC
            """,
            params,
        )
        rows = cur.fetchall()
        if not rows and max_budget:
            return query_hotels(city=city, max_budget=None)
        return [dict(r) for r in rows]


def query_food_cafes(*, city: str) -> list[dict[str, Any]]:
    ensure_catalog_db_ready()
    with _get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id, city_id, city_name, name, category, signature_dish,
                   avg_cost_for_two_inr, rating::float AS rating, review_count,
                   price_tier, neighbourhood, image_url, source_url
            FROM catalog_food_cafes
            WHERE LOWER(city_name) = LOWER(%s) OR LOWER(city_id) = LOWER(%s)
            ORDER BY avg_cost_for_two_inr ASC, rating DESC
            """,
            (city.strip(), city.strip()),
        )
        return [dict(r) for r in cur.fetchall()]


def save_booking_form_record(
    *,
    trip_id: str,
    travel_mode_id: str,
    travel_mode_type: str,
    provider_name: str,
    service_code: str,
    travel_price_inr: int,
    hotel_id: str,
    hotel_name: str,
    hotel_nightly_inr: int,
    nights: int,
    traveller_details: dict[str, Any],
) -> dict[str, Any]:
    ensure_catalog_db_ready()
    total_inr = max(1, travel_price_inr + (hotel_nightly_inr * max(1, nights)))
    form_id = str(uuid4())
    with _get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO booking_passenger_forms (
                id, trip_id, travel_mode_id, travel_mode_type, provider_name, service_code,
                travel_price_inr, hotel_id, hotel_name, hotel_nightly_inr, nights,
                total_amount_inr, traveller_details, status
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, 'form_saved'
            )
            ON CONFLICT (trip_id) DO UPDATE SET
                travel_mode_id = EXCLUDED.travel_mode_id,
                travel_mode_type = EXCLUDED.travel_mode_type,
                provider_name = EXCLUDED.provider_name,
                service_code = EXCLUDED.service_code,
                travel_price_inr = EXCLUDED.travel_price_inr,
                hotel_id = EXCLUDED.hotel_id,
                hotel_name = EXCLUDED.hotel_name,
                hotel_nightly_inr = EXCLUDED.hotel_nightly_inr,
                nights = EXCLUDED.nights,
                total_amount_inr = EXCLUDED.total_amount_inr,
                traveller_details = EXCLUDED.traveller_details,
                status = 'form_saved',
                updated_at = NOW()
            RETURNING id, trip_id, travel_mode_id, travel_mode_type, provider_name, service_code,
                      travel_price_inr, hotel_id, hotel_name, hotel_nightly_inr, nights,
                      total_amount_inr, traveller_details, status, created_at, updated_at
            """,
            (
                form_id,
                trip_id,
                travel_mode_id,
                travel_mode_type,
                provider_name,
                service_code,
                travel_price_inr,
                hotel_id,
                hotel_name,
                hotel_nightly_inr,
                max(1, nights),
                total_inr,
                json.dumps(traveller_details),
            ),
        )
        row = dict(cur.fetchone() or {})
        conn.commit()
        return row


def get_booking_state_for_trip(trip_id: str) -> dict[str, Any]:
    ensure_catalog_db_ready()
    with _get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id, trip_id, travel_mode_id, travel_mode_type, provider_name, service_code,
                   travel_price_inr, hotel_id, hotel_name, hotel_nightly_inr, nights,
                   total_amount_inr, traveller_details, status, created_at, updated_at
            FROM booking_passenger_forms
            WHERE trip_id = %s
            """,
            (trip_id,),
        )
        form_row = cur.fetchone()
        cur.execute(
            """
            SELECT id, trip_id, form_id, razorpay_order_id, razorpay_payment_id,
                   payment_status, amount_paise, currency, travel_pnr, travel_ticket,
                   hotel_confirmation_code, hotel_voucher, provider_execution_mode, created_at
            FROM booking_tickets
            WHERE trip_id = %s
            """,
            (trip_id,),
        )
        ticket_row = cur.fetchone()
        return {
            "form": dict(form_row) if form_row else None,
            "ticket": dict(ticket_row) if ticket_row else None,
        }


def save_issued_tickets(
    *,
    trip_id: str,
    form_id: str,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
    amount_paise: int,
    currency: str,
    travel_pnr: str,
    travel_ticket: dict[str, Any],
    hotel_confirmation_code: str,
    hotel_voucher: dict[str, Any],
    provider_execution_mode: str = "sandbox_simulated",
) -> dict[str, Any]:
    ensure_catalog_db_ready()
    ticket_id = str(uuid4())
    with _get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO booking_tickets (
                id, trip_id, form_id, razorpay_order_id, razorpay_payment_id,
                razorpay_signature, payment_status, amount_paise, currency,
                travel_pnr, travel_ticket, hotel_confirmation_code, hotel_voucher,
                provider_execution_mode
            ) VALUES (
                %s, %s, %s, %s, %s, %s, 'captured', %s, %s, %s, %s::jsonb, %s, %s::jsonb, %s
            )
            ON CONFLICT (trip_id) DO UPDATE SET
                razorpay_order_id = EXCLUDED.razorpay_order_id,
                razorpay_payment_id = EXCLUDED.razorpay_payment_id,
                razorpay_signature = EXCLUDED.razorpay_signature,
                payment_status = 'captured',
                amount_paise = EXCLUDED.amount_paise,
                travel_pnr = EXCLUDED.travel_pnr,
                travel_ticket = EXCLUDED.travel_ticket,
                hotel_confirmation_code = EXCLUDED.hotel_confirmation_code,
                hotel_voucher = EXCLUDED.hotel_voucher,
                provider_execution_mode = EXCLUDED.provider_execution_mode
            RETURNING id, trip_id, form_id, razorpay_order_id, razorpay_payment_id,
                      payment_status, amount_paise, currency, travel_pnr, travel_ticket,
                      hotel_confirmation_code, hotel_voucher, provider_execution_mode, created_at
            """,
            (
                ticket_id,
                trip_id,
                form_id,
                razorpay_order_id,
                razorpay_payment_id,
                razorpay_signature,
                amount_paise,
                currency,
                travel_pnr,
                json.dumps(travel_ticket),
                hotel_confirmation_code,
                json.dumps(hotel_voucher),
                provider_execution_mode,
            ),
        )
        ticket_row = dict(cur.fetchone() or {})
        cur.execute(
            "UPDATE booking_passenger_forms SET status = 'ticket_issued', updated_at = NOW() WHERE id = %s",
            (form_id,),
        )
        conn.commit()
        return ticket_row
