"""Centralized 50-Destination Canonical Indian Travel Registry.

Single source of truth consumed by:
- Within-City, Multi-Destination, and City-to-City planning engines
- Live trip replanning and destination reordering
- Catalog DB seeding & lookup
- Landmark fallback provenance (`source="curated_city_catalog"`)
- MCP discovery & planner servers
- Chitragupt voice/text tool resolver
- Frontend Discover OS & Plan Wizard (`GET /api/v1/destinations`)

Never fabricates live provider fares, availability, or opening hours.
"""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

DestinationType = Literal["city", "town", "hill_station", "region", "coastal_region"]


class LandmarkSpec(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    category: str
    latitude: float = Field(ge=6.0, le=38.0)
    longitude: float = Field(ge=68.0, le=98.0)
    rating: float = Field(ge=1.0, le=5.0)
    visit_duration_minutes: int = Field(ge=15, le=480)


class DestinationSpec(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    state: str
    region: str
    airport_code: str
    destination_type: DestinationType = "city"
    latitude: float = Field(ge=6.0, le=38.0)
    longitude: float = Field(ge=68.0, le=98.0)
    planning_radius_km: float = Field(default=35.0, ge=5.0, le=120.0)
    default_hub_name: str | None = None
    aliases: tuple[str, ...] = ()
    categories: tuple[str, ...] = ("Heritage", "Culture", "Food")
    languages: tuple[str, ...] = ("Hindi", "English")
    description: str
    visual_theme: str
    accent_color: str
    landmark_style: str = "fort"
    is_original_twenty: bool = False
    hero_image_url: str | None = None
    landmarks: tuple[LandmarkSpec, ...] = ()
    provider_coverage_notes: str = "Live search available when API keys are enabled; verified landmark guide available."


def _lm(name: str, cat: str, lat: float, lng: float, rating: float, mins: int) -> LandmarkSpec:
    return LandmarkSpec(
        name=name,
        category=cat,
        latitude=lat,
        longitude=lng,
        rating=rating,
        visit_duration_minutes=mins,
    )


_UNSPLASH_BY_THEME: dict[str, str] = {
    "heritage": "https://images.unsplash.com/photo-1524492412937-b28074a5d7da?auto=format&fit=crop&w=1400&q=80",
    "beach": "https://images.unsplash.com/photo-1512343879784-a960bf40e7f2?auto=format&fit=crop&w=1400&q=80",
    "mountain": "https://images.unsplash.com/photo-1506905925346-21bda4d32df4?auto=format&fit=crop&w=1400&q=80",
    "temple": "https://images.unsplash.com/photo-1561361513-2d000a50f0dc?auto=format&fit=crop&w=1400&q=80",
    "backwater": "https://images.unsplash.com/photo-1602216056096-3b40cc0c9944?auto=format&fit=crop&w=1400&q=80",
    "desert": "https://images.unsplash.com/photo-1477587458883-47145ed94245?auto=format&fit=crop&w=1400&q=80",
    "city": "https://images.unsplash.com/photo-1570168007204-dfb528c6958f?auto=format&fit=crop&w=1400&q=80",
    "tea": "https://images.unsplash.com/photo-1544735716-392fe2489ffa?auto=format&fit=crop&w=1400&q=80",
}


FIFTY_DESTINATIONS: tuple[DestinationSpec, ...] = (
    # ---------------- EXISTING 20 DESTINATIONS ----------------
    DestinationSpec(
        id="pune", name="Pune", state="Maharashtra", region="West", airport_code="PNQ",
        latitude=18.5204, longitude=73.8567, planning_radius_km=40,
        aliases=("poona",), categories=("Heritage", "Culture", "Food", "Nature"),
        languages=("Marathi", "Hindi", "English"),
        description="Deccan cultural capital blending Maratha forts, leafy boulevards, and vibrant cafe culture.",
        visual_theme="Deccan sandstone, monsoon greens, and warm lantern light", accent_color="#9a3412",
        landmark_style="fort", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["heritage"],
        landmarks=(
            _lm("Shaniwar Wada", "heritage", 18.5196, 73.8553, 4.5, 75),
            _lm("Aga Khan Palace", "heritage", 18.5525, 73.9015, 4.6, 75),
            _lm("Sinhagad Fort", "nature", 18.3663, 73.7559, 4.7, 120),
            _lm("Dagdusheth Halwai Ganpati", "temple", 18.5164, 73.8561, 4.8, 45),
            _lm("Osho Teerth Park", "park", 18.5362, 73.8878, 4.5, 60),
            _lm("Lal Mahal", "heritage", 18.5186, 73.8567, 4.4, 45),
        ),
    ),
    DestinationSpec(
        id="hyderabad", name="Hyderabad", state="Telangana", region="South", airport_code="HYD",
        latitude=17.3850, longitude=78.4867, planning_radius_km=40,
        aliases=("hyd", "cyberabad", "secunderabad"), categories=("Heritage", "Food", "Culture"),
        languages=("Telugu", "Urdu", "Hindi", "English"),
        description="City of Pearls where Qutb Shahi monuments meet bustling bazaars and iconic Deccani cuisine.",
        visual_theme="Charminar ivory, emerald lacquer, and old-city gold", accent_color="#0f5c4d",
        landmark_style="charminar", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["heritage"],
        landmarks=(
            _lm("Charminar", "heritage", 17.3616, 78.4747, 4.6, 75),
            _lm("Golconda Fort", "heritage", 17.3833, 78.4011, 4.6, 120),
            _lm("Salar Jung Museum", "museum", 17.3713, 78.4804, 4.6, 90),
            _lm("Hussain Sagar Lake", "lake", 17.4239, 78.4738, 4.5, 60),
            _lm("Birla Mandir", "temple", 17.4062, 78.4691, 4.7, 60),
            _lm("Chowmahalla Palace", "heritage", 17.3578, 78.4717, 4.6, 75),
        ),
    ),
    DestinationSpec(
        id="chennai", name="Chennai", state="Tamil Nadu", region="South", airport_code="MAA",
        latitude=13.0827, longitude=80.2707, planning_radius_km=35,
        aliases=("madras",), categories=("Heritage", "Beaches", "Culture", "Spiritual"),
        languages=("Tamil", "English", "Telugu"),
        description="Coastal gateway to South India, famed for Dravidian temples, Marina sands, and Carnatic music.",
        visual_theme="Temple vermilion, Bay of Bengal blue, and sunlit stone", accent_color="#b45309",
        landmark_style="temple-tower", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["temple"],
        landmarks=(
            _lm("Marina Beach", "beach", 13.0500, 80.2824, 4.5, 75),
            _lm("Kapaleeshwarar Temple", "temple", 13.0338, 80.2699, 4.8, 60),
            _lm("Fort St. George", "heritage", 13.0797, 80.2870, 4.4, 75),
            _lm("San Thome Basilica", "heritage", 13.0335, 80.2775, 4.6, 45),
            _lm("Government Museum", "museum", 13.0695, 80.2564, 4.5, 90),
            _lm("Elliot's Beach", "beach", 12.9999, 80.2722, 4.6, 60),
        ),
    ),
    DestinationSpec(
        id="goa", name="Goa", state="Goa", region="West", airport_code="GOI",
        destination_type="coastal_region", default_hub_name="Panaji",
        latitude=15.4909, longitude=73.8278, planning_radius_km=60,
        aliases=("panaji", "panjim", "north goa", "south goa"),
        categories=("Beaches", "Heritage", "Food", "Nature"),
        languages=("Konkani", "Marathi", "English", "Hindi"),
        description="Sun-drenched Konkan coast of golden beaches, Portuguese-era churches, and spice plantations.",
        visual_theme="Konkan sea glass, laterite red, and tropical gold", accent_color="#0369a1",
        landmark_style="basilica", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["beach"],
        landmarks=(
            _lm("Baga Beach", "beach", 15.5553, 73.7517, 4.5, 120),
            _lm("Fort Aguada", "heritage", 15.4920, 73.7737, 4.5, 75),
            _lm("Basilica of Bom Jesus", "heritage", 15.5009, 73.9116, 4.7, 60),
            _lm("Calangute Beach", "beach", 15.5439, 73.7553, 4.4, 90),
            _lm("Chapora Fort", "viewpoint", 15.6063, 73.7366, 4.5, 60),
            _lm("Dona Paula Viewpoint", "viewpoint", 15.4561, 73.8025, 4.4, 45),
        ),
    ),
    DestinationSpec(
        id="kolkata", name="Kolkata", state="West Bengal", region="East", airport_code="CCU",
        latitude=22.5726, longitude=88.3639, planning_radius_km=35,
        aliases=("calcutta",), categories=("Culture", "Heritage", "Food", "Spiritual"),
        languages=("Bengali", "Hindi", "English"),
        description="Literary and artistic hub along the Hooghly, celebrated for colonial architecture and sweets.",
        visual_theme="Hooghly dusk, ivory marble, and tramline burgundy", accent_color="#7c2d12",
        landmark_style="victoria-memorial", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["city"],
        landmarks=(
            _lm("Victoria Memorial", "heritage", 22.5448, 88.3426, 4.7, 90),
            _lm("Howrah Bridge", "heritage", 22.5851, 88.3468, 4.7, 45),
            _lm("Dakshineswar Kali Temple", "temple", 22.6548, 88.3575, 4.8, 75),
            _lm("Indian Museum", "museum", 22.5579, 88.3511, 4.6, 90),
            _lm("Marble Palace", "heritage", 22.5821, 88.3600, 4.5, 60),
            _lm("Prinsep Ghat", "viewpoint", 22.5582, 88.3324, 4.6, 45),
        ),
    ),
    DestinationSpec(
        id="bengaluru", name="Bengaluru", state="Karnataka", region="South", airport_code="BLR",
        latitude=12.9716, longitude=77.5946, planning_radius_km=40,
        aliases=("bangalore", "blr"), categories=("Nature", "Food", "Culture", "Heritage"),
        languages=("Kannada", "English", "Hindi", "Tamil"),
        description="Garden City of India pairing Victorian parks and royal palaces with a thriving culinary scene.",
        visual_theme="Garden greens, palace rose, and cool urban glass", accent_color="#15803d",
        landmark_style="palace", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["city"],
        landmarks=(
            _lm("Lalbagh Botanical Garden", "park", 12.9507, 77.5848, 4.6, 90),
            _lm("Cubbon Park", "park", 12.9764, 77.5929, 4.6, 75),
            _lm("Bangalore Palace", "heritage", 12.9988, 77.5921, 4.4, 90),
            _lm("ISKCON Temple", "temple", 13.0098, 77.5511, 4.7, 60),
            _lm("Vidhana Soudha", "heritage", 12.9797, 77.5912, 4.7, 45),
            _lm("Bannerghatta Biological Park", "nature", 12.8007, 77.5777, 4.4, 120),
        ),
    ),
    DestinationSpec(
        id="mumbai", name="Mumbai", state="Maharashtra", region="West", airport_code="BOM",
        latitude=19.0760, longitude=72.8777, planning_radius_km=45,
        aliases=("bombay", "bom"), categories=("Culture", "Heritage", "Food", "Beaches"),
        languages=("Marathi", "Hindi", "English", "Gujarati"),
        description="Energetic Arabian Sea metropolis of Art Deco promenades, historic docks, and street food.",
        visual_theme="Arabian Sea cobalt, Art Deco cream, and city-night amber", accent_color="#1d4ed8",
        landmark_style="gateway", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["city"],
        landmarks=(
            _lm("Gateway of India", "heritage", 18.9220, 72.8347, 4.6, 60),
            _lm("Marine Drive", "viewpoint", 18.9432, 72.8235, 4.7, 60),
            _lm("Chhatrapati Shivaji Terminus", "heritage", 18.9398, 72.8355, 4.7, 45),
            _lm("Siddhivinayak Temple", "temple", 19.0169, 72.8304, 4.8, 60),
            _lm("Juhu Beach", "beach", 19.0988, 72.8264, 4.4, 75),
            _lm("Haji Ali Dargah", "culture", 18.9827, 72.8089, 4.6, 60),
        ),
    ),
    DestinationSpec(
        id="delhi", name="Delhi", state="Delhi NCR", region="North", airport_code="DEL",
        latitude=28.6139, longitude=77.2090, planning_radius_km=45,
        aliases=("new delhi", "del", "ncr"), categories=("Heritage", "Culture", "Food", "Spiritual"),
        languages=("Hindi", "English", "Punjabi", "Urdu"),
        description="Layered capital uniting Mughal forts, Lutyens boulevards, and vibrant spice bazaars.",
        visual_theme="Red sandstone, brass dome glow, and misty winter avenues", accent_color="#9f1239",
        landmark_style="gateway", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["heritage"],
        landmarks=(
            _lm("Red Fort", "heritage", 28.6562, 77.2410, 4.5, 90),
            _lm("Qutub Minar", "heritage", 28.5245, 77.1855, 4.6, 75),
            _lm("India Gate", "heritage", 28.6129, 77.2295, 4.7, 60),
            _lm("Humayun's Tomb", "heritage", 28.5933, 77.2507, 4.7, 75),
            _lm("Lotus Temple", "temple", 28.5535, 77.2588, 4.6, 60),
            _lm("Akshardham Temple", "temple", 28.6127, 77.2773, 4.8, 120),
        ),
    ),
    DestinationSpec(
        id="manali", name="Manali", state="Himachal Pradesh", region="North", airport_code="KUU",
        destination_type="hill_station", latitude=32.2396, longitude=77.1887, planning_radius_km=35,
        aliases=("old manali", "solang"), categories=("Mountains", "Adventure", "Nature"),
        languages=("Hindi", "Pahadi", "English"),
        description="Alpine valley of cedar forests, snow-capped peaks, river rapids, and cozy cafes.",
        visual_theme="Glacier blue, deodar pine, and crisp alpine light", accent_color="#0e7490",
        landmark_style="mountain", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["mountain"],
        landmarks=(
            _lm("Hadimba Devi Temple", "temple", 32.2484, 77.1806, 4.7, 60),
            _lm("Solang Valley", "nature", 32.3164, 77.1574, 4.6, 120),
            _lm("Mall Road Manali", "culture", 32.2432, 77.1892, 4.5, 75),
            _lm("Jogini Waterfall", "nature", 32.2610, 77.1945, 4.6, 90),
            _lm("Vashisht Hot Springs", "culture", 32.2647, 77.1886, 4.4, 60),
            _lm("Old Manali Village", "culture", 32.2533, 77.1820, 4.5, 75),
        ),
    ),
    DestinationSpec(
        id="ahmedabad", name="Ahmedabad", state="Gujarat", region="West", airport_code="AMD",
        latitude=23.0225, longitude=72.5714, planning_radius_km=35,
        aliases=("amd", "amdavad"), categories=("Heritage", "Culture", "Food"),
        languages=("Gujarati", "Hindi", "English"),
        description="India's first UNESCO World Heritage city, famed for carved stepwells, textiles, and night markets.",
        visual_theme="Stepwell ochre, Sabarmati dusk, and handloom indigo", accent_color="#b45309",
        landmark_style="stepwell", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["heritage"],
        landmarks=(
            _lm("Sabarmati Ashram", "heritage", 23.0608, 72.5809, 4.7, 90),
            _lm("Adalaj Stepwell", "heritage", 23.1667, 72.5801, 4.7, 60),
            _lm("Kankaria Lake", "lake", 23.0063, 72.6026, 4.5, 75),
            _lm("Sidi Saiyyed Mosque", "heritage", 23.0273, 72.5813, 4.6, 45),
            _lm("Sabarmati Riverfront", "park", 23.0338, 72.5736, 4.6, 60),
            _lm("Calico Museum of Textiles", "museum", 23.0558, 72.5920, 4.6, 90),
        ),
    ),
    DestinationSpec(
        id="jaipur", name="Jaipur", state="Rajasthan", region="North", airport_code="JAI",
        latitude=26.9124, longitude=75.7873, planning_radius_km=40,
        aliases=("pink city", "jai"), categories=("Heritage", "Culture", "Food"),
        languages=("Hindi", "Rajasthani", "English"),
        description="The Pink City of hilltop forts, rose-terracotta palaces, royal observatories, and vibrant craft bazaars.",
        visual_theme="Terracotta rose, marigold gold, and desert sandstone", accent_color="#be123c",
        landmark_style="palace", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["desert"],
        landmarks=(
            _lm("Amber Fort", "heritage", 26.9855, 75.8513, 4.7, 120),
            _lm("Hawa Mahal", "heritage", 26.9239, 75.8267, 4.6, 60),
            _lm("City Palace", "heritage", 26.9258, 75.8237, 4.6, 90),
            _lm("Jantar Mantar", "museum", 26.9247, 75.8246, 4.5, 60),
            _lm("Nahargarh Fort", "viewpoint", 26.9373, 75.8155, 4.5, 75),
            _lm("Jal Mahal", "lake", 26.9535, 75.8462, 4.5, 45),
        ),
    ),
    DestinationSpec(
        id="mysore", name="Mysuru", state="Karnataka", region="South", airport_code="MYQ",
        latitude=12.2958, longitude=76.6394, planning_radius_km=30,
        aliases=("mysore", "mysuru"), categories=("Heritage", "Culture", "Nature"),
        languages=("Kannada", "English", "Hindi"),
        description="Royal heritage city celebrated for its illuminated palace, silk weaving, sandalwood, and hilltop temple.",
        visual_theme="Royal gold, ivory arches, and lush sandalwood green", accent_color="#a16207",
        landmark_style="palace", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["heritage"],
        landmarks=(
            _lm("Mysore Palace", "heritage", 12.3052, 76.6552, 4.8, 120),
            _lm("Chamundi Hill Temple", "temple", 12.2724, 76.6708, 4.7, 75),
            _lm("Brindavan Gardens", "garden", 12.4214, 76.5728, 4.5, 90),
            _lm("St. Philomena's Church", "heritage", 12.3210, 76.6584, 4.6, 45),
            _lm("Mysore Zoo", "nature", 12.3022, 76.6641, 4.6, 120),
            _lm("Karanji Lake", "lake", 12.3042, 76.6731, 4.5, 60),
        ),
    ),
    DestinationSpec(
        id="pondicherry", name="Pondicherry", state="Puducherry", region="South", airport_code="PNY",
        destination_type="coastal_region", latitude=11.9416, longitude=79.8083, planning_radius_km=25,
        aliases=("puducherry", "pondy", "white town"), categories=("Beaches", "Culture", "Food", "Spiritual"),
        languages=("Tamil", "English", "French"),
        description="Pastel-walled French Quarter by the Bay of Bengal, blending serene promenades, cafes, and Auroville.",
        visual_theme="Bougainvillea coral, sunlit mustard, and sea-foam blue", accent_color="#d97706",
        landmark_style="basilica", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["beach"],
        landmarks=(
            _lm("Promenade Rock Beach", "beach", 11.9338, 79.8355, 4.7, 75),
            _lm("Auroville Matrimandir", "culture", 12.0070, 79.8106, 4.6, 120),
            _lm("White Town French Quarter", "heritage", 11.9344, 79.8342, 4.7, 90),
            _lm("Sri Aurobindo Ashram", "culture", 11.9371, 79.8345, 4.6, 60),
            _lm("Paradise Beach", "beach", 11.8744, 79.8211, 4.5, 90),
            _lm("Basilica of the Sacred Heart", "heritage", 11.9261, 79.8295, 4.6, 45),
        ),
    ),
    DestinationSpec(
        id="agra", name="Agra", state="Uttar Pradesh", region="North", airport_code="AGR",
        latitude=27.1767, longitude=78.0081, planning_radius_km=30,
        aliases=("agr", "taj city"), categories=("Heritage", "Culture"),
        languages=("Hindi", "English", "Urdu"),
        description="Home of the timeless Taj Mahal, red sandstone Mughal forts, and serene Yamuna gardens.",
        visual_theme="White Makrana marble, Yamuna mist, and Mughal crimson", accent_color="#be123c",
        landmark_style="taj", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["heritage"],
        landmarks=(
            _lm("Taj Mahal", "heritage", 27.1751, 78.0421, 4.9, 150),
            _lm("Agra Fort", "heritage", 27.1795, 78.0211, 4.7, 90),
            _lm("Mehtab Bagh", "garden", 27.1800, 78.0422, 4.6, 60),
            _lm("Itimad-ud-Daulah Tomb", "heritage", 27.1929, 78.0309, 4.6, 60),
            _lm("Akbar's Tomb Sikandra", "heritage", 27.2205, 77.9505, 4.5, 75),
            _lm("Jama Masjid Agra", "heritage", 27.1818, 78.0156, 4.5, 45),
        ),
    ),
    DestinationSpec(
        id="varanasi", name="Varanasi", state="Uttar Pradesh", region="North", airport_code="VNS",
        latitude=25.3176, longitude=82.9739, planning_radius_km=30,
        aliases=("banaras", "benares", "kashi", "vns"), categories=("Spiritual", "Culture", "Heritage"),
        languages=("Hindi", "Bhojpuri", "English"),
        description="One of the world's oldest living cities, glowing with evening Ganga Aarti, silk looms, and ancient ghats.",
        visual_theme="Saffron lamp light, river dusk, and sandstone ghats", accent_color="#c2410c",
        landmark_style="ghat", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["temple"],
        landmarks=(
            _lm("Kashi Vishwanath Temple", "temple", 25.3109, 83.0107, 4.8, 90),
            _lm("Dashashwamedh Ghat", "culture", 25.3067, 83.0103, 4.8, 75),
            _lm("Sarnath", "heritage", 25.3811, 83.0214, 4.7, 120),
            _lm("Assi Ghat", "culture", 25.2896, 83.0067, 4.7, 60),
            _lm("Ramnagar Fort", "heritage", 25.2696, 83.0252, 4.4, 75),
            _lm("Tulsi Manas Mandir", "temple", 25.2869, 82.9991, 4.7, 45),
        ),
    ),
    DestinationSpec(
        id="udaipur", name="Udaipur", state="Rajasthan", region="North", airport_code="UDR",
        latitude=24.5854, longitude=73.7125, planning_radius_km=30,
        aliases=("city of lakes", "udr"), categories=("Heritage", "Culture", "Nature"),
        languages=("Hindi", "Rajasthani", "English"),
        description="City of Lakes framed by Aravalli hills, marble island palaces, and golden sunset boat rides.",
        visual_theme="Lake sapphire, warm cream marble, and royal sunset", accent_color="#0369a1",
        landmark_style="palace", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["desert"],
        landmarks=(
            _lm("City Palace", "heritage", 24.5764, 73.6835, 4.7, 120),
            _lm("Lake Pichola", "lake", 24.5713, 73.6790, 4.8, 90),
            _lm("Jag Mandir", "heritage", 24.5675, 73.6780, 4.6, 75),
            _lm("Saheliyon-ki-Bari", "garden", 24.6028, 73.6852, 4.5, 60),
            _lm("Sajjangarh Monsoon Palace", "viewpoint", 24.5936, 73.6396, 4.4, 75),
            _lm("Fateh Sagar Lake", "lake", 24.6003, 73.6736, 4.7, 60),
            _lm("Bagore Ki Haveli", "culture", 24.5797, 73.6805, 4.6, 60),
            _lm("Jagdish Temple", "temple", 24.5798, 73.6835, 4.7, 45),
        ),
    ),
    DestinationSpec(
        id="kochi", name="Kochi", state="Kerala", region="South", airport_code="COK",
        latitude=9.9312, longitude=76.2673, planning_radius_km=35,
        aliases=("cochin", "fort kochi", "ernakulam", "cok"), categories=("Culture", "Heritage", "Food", "Beaches"),
        languages=("Malayalam", "English", "Hindi"),
        description="Historic spice port of Chinese fishing nets, colonial lanes, art biennales, and coastal seafood.",
        visual_theme="Lagoon teal, spice-warehouse terracotta, and sunset net gold", accent_color="#0f766e",
        landmark_style="backwater", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["backwater"],
        landmarks=(
            _lm("Fort Kochi", "heritage", 9.9658, 76.2421, 4.6, 90),
            _lm("Chinese Fishing Nets", "culture", 9.9682, 76.2427, 4.5, 45),
            _lm("Mattancherry Palace", "heritage", 9.9579, 76.2594, 4.5, 60),
            _lm("Paradesi Synagogue", "heritage", 9.9575, 76.2593, 4.6, 45),
            _lm("Marine Drive Kochi", "viewpoint", 9.9762, 76.2771, 4.5, 60),
            _lm("Cherai Beach", "beach", 10.1416, 76.1783, 4.5, 90),
        ),
    ),
    DestinationSpec(
        id="srinagar", name="Srinagar", state="Jammu & Kashmir", region="North", airport_code="SXR",
        latitude=34.0837, longitude=74.7973, planning_radius_km=40,
        aliases=("dal lake", "sxr"), categories=("Nature", "Mountains", "Culture", "Heritage"),
        languages=("Kashmiri", "Urdu", "Hindi", "English"),
        description="Summer capital of Kashmir, renowned for shikaras on Dal Lake, terraced Mughal gardens, and saffron.",
        visual_theme="Chinar crimson, mirror-lake silver, and cedar houseboats", accent_color="#9f1239",
        landmark_style="lake", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["mountain"],
        landmarks=(
            _lm("Dal Lake Shikara Ride", "lake", 34.0911, 74.8439, 4.8, 120),
            _lm("Mughal Gardens Nishat Bagh", "garden", 34.1243, 74.8808, 4.7, 90),
            _lm("Shalimar Bagh", "garden", 34.1494, 74.8726, 4.6, 75),
            _lm("Shankaracharya Temple", "temple", 34.0790, 74.8427, 4.7, 60),
            _lm("Hazratbal Shrine", "culture", 34.1297, 74.8424, 4.7, 60),
            _lm("Pari Mahal", "heritage", 34.0815, 74.8758, 4.6, 60),
        ),
    ),
    DestinationSpec(
        id="shimla", name="Shimla", state="Himachal Pradesh", region="North", airport_code="SLV",
        destination_type="hill_station", latitude=31.1048, longitude=77.1734, planning_radius_km=35,
        aliases=("slv",), categories=("Mountains", "Heritage", "Nature"),
        languages=("Hindi", "Pahadi", "English"),
        description="Queen of Hills with Victorian ridge promenades, pine-clad trails, and the heritage toy train.",
        visual_theme="Misty cedar green, colonial ivory, and winter amber", accent_color="#166534",
        landmark_style="mountain", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["mountain"],
        landmarks=(
            _lm("The Ridge & Mall Road", "culture", 31.1048, 77.1734, 4.6, 90),
            _lm("Jakhoo Temple", "temple", 31.1008, 77.1844, 4.5, 75),
            _lm("Christ Church", "heritage", 31.1044, 77.1753, 4.6, 45),
            _lm("Kufri", "nature", 31.0979, 77.2678, 4.4, 120),
            _lm("Viceregal Lodge", "heritage", 31.1038, 77.1419, 4.5, 75),
            _lm("Green Valley", "viewpoint", 31.1056, 77.2391, 4.5, 45),
        ),
    ),
    DestinationSpec(
        id="amritsar", name="Amritsar", state="Punjab", region="North", airport_code="ATQ",
        latitude=31.6340, longitude=74.8723, planning_radius_km=40,
        aliases=("atq", "golden temple"), categories=("Spiritual", "Heritage", "Food", "Culture"),
        languages=("Punjabi", "Hindi", "English"),
        description="Spiritual heart of Punjab famed for the Golden Temple, rich heritage museums, and legendary kulchas.",
        visual_theme="Reflective gold, marble white, and warm saffron", accent_color="#ca8a04",
        landmark_style="temple-tower", is_original_twenty=True, hero_image_url=_UNSPLASH_BY_THEME["temple"],
        landmarks=(
            _lm("Golden Temple Harmandir Sahib", "temple", 31.6200, 74.8765, 4.9, 120),
            _lm("Jallianwala Bagh", "heritage", 31.6207, 74.8801, 4.7, 60),
            _lm("Attari-Wagah Border", "culture", 31.6048, 74.5729, 4.8, 120),
            _lm("Partition Museum", "museum", 31.6263, 74.8794, 4.7, 90),
            _lm("Gobindgarh Fort", "heritage", 31.6251, 74.8559, 4.5, 90),
            _lm("Durgiana Temple", "temple", 31.6277, 74.8673, 4.6, 45),
        ),
    ),

    # ---------------- 30 ADDITIONAL DESTINATIONS ----------------
    DestinationSpec(
        id="jodhpur", name="Jodhpur", state="Rajasthan", region="North", airport_code="JDH",
        latitude=26.2389, longitude=73.0243, planning_radius_km=35,
        aliases=("blue city", "jdh", "sun city"), categories=("Heritage", "Culture", "Food"),
        languages=("Hindi", "Rajasthani", "English"),
        description="The Blue City dominated by towering Mehrangarh Fort, indigo lanes, and desert spice markets.",
        visual_theme="Cobalt indigo lanes and towering sandstone gold", accent_color="#1d4ed8",
        landmark_style="fort", hero_image_url=_UNSPLASH_BY_THEME["desert"],
        landmarks=(
            _lm("Mehrangarh Fort", "heritage", 26.2981, 73.0188, 4.8, 120),
            _lm("Umaid Bhawan Palace", "heritage", 26.2808, 73.0470, 4.7, 90),
            _lm("Jaswant Thada", "heritage", 26.3037, 73.0252, 4.6, 60),
            _lm("Mandore Gardens", "garden", 26.3522, 73.0365, 4.4, 75),
            _lm("Clock Tower & Sardar Market", "culture", 26.2951, 73.0239, 4.5, 60),
        ),
    ),
    DestinationSpec(
        id="jaisalmer", name="Jaisalmer", state="Rajasthan", region="North", airport_code="JSA",
        destination_type="town", latitude=26.9157, longitude=70.9083, planning_radius_km=50,
        aliases=("golden city", "jsa", "sam dunes"), categories=("Heritage", "Adventure", "Culture"),
        languages=("Hindi", "Rajasthani", "English"),
        description="Thar Desert jewel famed for its living sandstone fort, intricately carved havelis, and sand dunes.",
        visual_theme="Warm Thar honey-gold and starry desert skies", accent_color="#b45309",
        landmark_style="fort", hero_image_url=_UNSPLASH_BY_THEME["desert"],
        landmarks=(
            _lm("Jaisalmer Fort", "heritage", 26.9124, 70.9127, 4.7, 120),
            _lm("Patwon Ki Haveli", "heritage", 26.9159, 70.9136, 4.6, 60),
            _lm("Sam Sand Dunes", "adventure", 26.8266, 70.5143, 4.7, 150),
            _lm("Gadisar Lake", "lake", 26.9062, 70.9225, 4.6, 60),
        ),
    ),
    DestinationSpec(
        id="rishikesh", name="Rishikesh", state="Uttarakhand", region="North", airport_code="DED",
        destination_type="town", latitude=30.0869, longitude=78.2676, planning_radius_km=30,
        aliases=("yoga capital",), categories=("Spiritual", "Adventure", "Nature"),
        languages=("Hindi", "English"),
        description="Himalayan gateway along the emerald Ganges known for suspension bridges, yoga retreats, and rafting.",
        visual_theme="Emerald Ganga currents and sunlit river ghats", accent_color="#0f766e",
        landmark_style="ghat", hero_image_url=_UNSPLASH_BY_THEME["temple"],
        landmarks=(
            _lm("Laxman Jhula", "culture", 30.1264, 78.3292, 4.6, 60),
            _lm("Triveni Ghat", "culture", 30.1045, 78.2994, 4.7, 75),
            _lm("Parmarth Niketan", "temple", 30.1197, 78.3125, 4.8, 75),
            _lm("Beatles Ashram", "culture", 30.1140, 78.3137, 4.5, 90),
            _lm("Ram Jhula", "viewpoint", 30.1235, 78.3144, 4.6, 45),
        ),
    ),
    DestinationSpec(
        id="dehradun", name="Dehradun", state="Uttarakhand", region="North", airport_code="DED",
        latitude=30.3165, longitude=78.0322, planning_radius_km=35,
        aliases=("ded", "doon valley"), categories=("Nature", "Mountains", "Culture"),
        languages=("Hindi", "Garhwali", "English"),
        description="Lush Doon Valley city flanked by Shivalik hills, historic institutes, caves, and mountain viewpoints.",
        visual_theme="Misty sal forests and cool valley breezes", accent_color="#15803d",
        landmark_style="mountain", hero_image_url=_UNSPLASH_BY_THEME["mountain"],
        landmarks=(
            _lm("Robber's Cave Guchhupani", "nature", 30.3765, 78.0604, 4.5, 90),
            _lm("Forest Research Institute", "heritage", 30.3438, 77.9999, 4.7, 90),
            _lm("Sahastradhara", "nature", 30.3872, 78.1316, 4.4, 75),
            _lm("Mindrolling Monastery", "spiritual", 30.2623, 77.9990, 4.7, 60),
        ),
    ),
    DestinationSpec(
        id="dharamshala", name="Dharamshala", state="Himachal Pradesh", region="North", airport_code="DHM",
        destination_type="hill_station", default_hub_name="McLeod Ganj",
        latitude=32.2190, longitude=76.3234, planning_radius_km=35,
        aliases=("mcleod ganj", "mcleodganj", "dhm", "dharamsala"), categories=("Mountains", "Spiritual", "Nature", "Adventure"),
        languages=("Hindi", "Tibetan", "Pahadi", "English"),
        description="Serene Dhauladhar hillside sanctuary of Tibetan monasteries, mountain cafés, and pine ridge treks.",
        visual_theme="Prayer-flag crimson, misty cedar, and snow peaks", accent_color="#991b1b",
        landmark_style="mountain", hero_image_url=_UNSPLASH_BY_THEME["mountain"],
        landmarks=(
            _lm("Tsuglagkhang Dalai Lama Temple", "spiritual", 32.2314, 76.3259, 4.8, 75),
            _lm("Bhagsu Waterfall", "nature", 32.2496, 76.3387, 4.5, 90),
            _lm("HPCA Cricket Stadium", "culture", 32.1976, 76.3259, 4.8, 60),
            _lm("Dal Lake Dharamshala", "lake", 32.2484, 76.3105, 4.4, 45),
        ),
    ),
    DestinationSpec(
        id="leh", name="Leh", state="Ladakh", region="North", airport_code="IXL",
        destination_type="region", latitude=34.1526, longitude=77.5771, planning_radius_km=90,
        aliases=("ladakh", "ixl", "leh ladakh"), categories=("Mountains", "Adventure", "Spiritual", "Nature"),
        languages=("Ladakhi", "Hindi", "English"),
        description="High-altitude Himalayan desert of dramatic passes, turquoise lakes, and cliffside Buddhist monasteries.",
        visual_theme="Cobalt high-altitude sky and stark golden ridges", accent_color="#1e40af",
        landmark_style="mountain", hero_image_url=_UNSPLASH_BY_THEME["mountain"],
        landmarks=(
            _lm("Shanti Stupa", "spiritual", 34.1737, 77.5752, 4.8, 75),
            _lm("Leh Palace", "heritage", 34.1660, 77.5861, 4.5, 75),
            _lm("Thiksey Monastery", "spiritual", 34.0564, 77.6673, 4.8, 90),
            _lm("Hall of Fame Museum", "museum", 34.1394, 77.5471, 4.8, 75),
        ),
    ),
    DestinationSpec(
        id="lucknow", name="Lucknow", state="Uttar Pradesh", region="North", airport_code="LKO",
        latitude=26.8467, longitude=80.9462, planning_radius_km=35,
        aliases=("lko", "city of nawabs"), categories=("Heritage", "Food", "Culture"),
        languages=("Hindi", "Urdu", "English"),
        description="Graceful City of Nawabs celebrated for Awadhi kebabs, chikankari craft, and monumental imambaras.",
        visual_theme="Ivory Mughal arches, warm ochre, and evening glow", accent_color="#92400e",
        landmark_style="palace", hero_image_url=_UNSPLASH_BY_THEME["heritage"],
        landmarks=(
            _lm("Bara Imambara", "heritage", 26.8693, 80.9125, 4.6, 90),
            _lm("Rumi Darwaza", "heritage", 26.8712, 80.9119, 4.6, 45),
            _lm("The Residency", "heritage", 26.8615, 80.9277, 4.6, 75),
            _lm("Hazratganj Market", "culture", 26.8505, 80.9467, 4.5, 75),
        ),
    ),
    DestinationSpec(
        id="ayodhya", name="Ayodhya", state="Uttar Pradesh", region="North", airport_code="AYJ",
        destination_type="town", latitude=26.7922, longitude=82.1998, planning_radius_km=25,
        aliases=("ayj", "faizabad"), categories=("Spiritual", "Heritage", "Culture"),
        languages=("Hindi", "Awadhi", "English"),
        description="Sacred city on the Sarayu River revered for grand temple architecture, river ghats, and heritage.",
        visual_theme="Sacred saffron sandstone and serene river light", accent_color="#c2410c",
        landmark_style="temple-tower", hero_image_url=_UNSPLASH_BY_THEME["temple"],
        landmarks=(
            _lm("Shri Ram Janmabhoomi Mandir", "temple", 26.7956, 82.1944, 4.9, 120),
            _lm("Hanuman Garhi", "temple", 26.7959, 82.2013, 4.8, 60),
            _lm("Ram Ki Paidi", "ghat", 26.8114, 82.2035, 4.7, 60),
            _lm("Kanak Bhawan", "temple", 26.7976, 82.1994, 4.8, 45),
        ),
    ),
    DestinationSpec(
        id="prayagraj", name="Prayagraj", state="Uttar Pradesh", region="North", airport_code="IXD",
        latitude=25.4358, longitude=81.8463, planning_radius_km=30,
        aliases=("allahabad", "prayag", "ixd"), categories=("Spiritual", "Heritage", "Culture"),
        languages=("Hindi", "English"),
        description="Historic confluence city where the Ganga, Yamuna, and mythical Saraswati meet at Triveni Sangam.",
        visual_theme="Confluence turquoise and timeless sandstone", accent_color="#0369a1",
        landmark_style="ghat", hero_image_url=_UNSPLASH_BY_THEME["temple"],
        landmarks=(
            _lm("Triveni Sangam", "spiritual", 25.4240, 81.8866, 4.7, 90),
            _lm("Anand Bhavan", "museum", 25.4601, 81.8602, 4.5, 75),
            _lm("Khusro Bagh", "heritage", 25.4422, 81.8208, 4.5, 60),
            _lm("Chandrashekhar Azad Park", "park", 25.4519, 81.8434, 4.5, 60),
        ),
    ),
    DestinationSpec(
        id="indore", name="Indore", state="Madhya Pradesh", region="Central", airport_code="IDR",
        latitude=22.7196, longitude=75.8577, planning_radius_km=35,
        aliases=("idr",), categories=("Food", "Heritage", "Culture"),
        languages=("Hindi", "English"),
        description="India's cleanest city and street-food capital, showcasing Holkar palaces and bustling night bazaars.",
        visual_theme="Malwa sandstone and lively night-market lanterns", accent_color="#b45309",
        landmark_style="palace", hero_image_url=_UNSPLASH_BY_THEME["heritage"],
        landmarks=(
            _lm("Rajwada Palace", "heritage", 22.7186, 75.8544, 4.5, 75),
            _lm("Sarafa Night Bazaar", "food", 22.7176, 75.8562, 4.7, 90),
            _lm("Lal Bagh Palace", "heritage", 22.7009, 75.8473, 4.5, 90),
            _lm("Chappan Dukan", "food", 22.7244, 75.8839, 4.6, 60),
        ),
    ),
    DestinationSpec(
        id="bhopal", name="Bhopal", state="Madhya Pradesh", region="Central", airport_code="BHO",
        latitude=23.2599, longitude=77.4126, planning_radius_km=40,
        aliases=("bho", "city of lakes mp"), categories=("Heritage", "Nature", "Culture"),
        languages=("Hindi", "Urdu", "English"),
        description="Scenic City of Lakes linking tranquil water promenades, tribal museums, and nearby ancient heritage.",
        visual_theme="Calm lake reflections and Malwa forest green", accent_color="#0f5c4d",
        landmark_style="lake", hero_image_url=_UNSPLASH_BY_THEME["city"],
        landmarks=(
            _lm("Upper Lake Bhojtal", "lake", 23.2520, 77.3500, 4.6, 75),
            _lm("Van Vihar National Park", "nature", 23.2281, 77.3652, 4.6, 120),
            _lm("Tribal Museum Bhopal", "museum", 23.2356, 77.3821, 4.8, 90),
            _lm("Taj-ul-Masajid", "heritage", 23.2623, 77.3921, 4.7, 60),
        ),
    ),
    DestinationSpec(
        id="nagpur", name="Nagpur", state="Maharashtra", region="Central", airport_code="NAG",
        latitude=21.1458, longitude=79.0882, planning_radius_km=40,
        aliases=("nag", "orange city"), categories=("Spiritual", "Nature", "Culture"),
        languages=("Marathi", "Hindi", "English"),
        description="Orange City at India's geographic heart with serene stupas, lakeside parks, and vibrant Vidarbha fare.",
        visual_theme="Citrus amber and Deccan lakeside calm", accent_color="#c2410c",
        landmark_style="temple-tower", hero_image_url=_UNSPLASH_BY_THEME["city"],
        landmarks=(
            _lm("Deekshabhoomi", "spiritual", 21.1282, 79.0669, 4.7, 75),
            _lm("Futala Lake", "lake", 21.1544, 79.0439, 4.5, 60),
            _lm("Ambazari Lake & Garden", "park", 21.1280, 79.0405, 4.4, 75),
            _lm("Zero Mile Stone", "heritage", 21.1498, 79.0806, 4.3, 30),
        ),
    ),
    DestinationSpec(
        id="nashik", name="Nashik", state="Maharashtra", region="West", airport_code="ISK",
        latitude=19.9975, longitude=73.7898, planning_radius_km=40,
        aliases=("isk", "nasik", "wine capital"), categories=("Spiritual", "Food", "Nature", "Heritage"),
        languages=("Marathi", "Hindi", "English"),
        description="Sahyadri city along the Godavari combining ancient river temples, rock-cut caves, and rolling vineyards.",
        visual_theme="Vineyard green, Sahyadri mist, and terracotta earth", accent_color="#7c2d12",
        landmark_style="temple-tower", hero_image_url=_UNSPLASH_BY_THEME["heritage"],
        landmarks=(
            _lm("Trimbakeshwar Shiva Temple", "temple", 19.9322, 73.5306, 4.8, 90),
            _lm("Sula Vineyards", "culture", 20.0054, 73.6889, 4.6, 120),
            _lm("Panchavati & Ramkund", "spiritual", 20.0074, 73.7924, 4.6, 75),
            _lm("Pandavleni Caves", "heritage", 19.9410, 73.7495, 4.6, 90),
        ),
    ),
    DestinationSpec(
        id="chhatrapati-sambhajinagar", name="Chhatrapati Sambhajinagar", state="Maharashtra", region="West", airport_code="IXU",
        latitude=19.8762, longitude=75.3433, planning_radius_km=60,
        aliases=("aurangabad", "sambhajinagar", "ixu", "ellora"), categories=("Heritage", "Culture"),
        languages=("Marathi", "Hindi", "Urdu", "English"),
        description="Heritage gateway to the magnificent UNESCO rock-cut caves of Ellora, Ajanta, and Bibi Ka Maqbara.",
        visual_theme="Basalt rock temples and Deccan sunset gold", accent_color="#9a3412",
        landmark_style="fort", hero_image_url=_UNSPLASH_BY_THEME["heritage"],
        landmarks=(
            _lm("Ellora Caves", "heritage", 20.0268, 75.1780, 4.9, 180),
            _lm("Bibi Ka Maqbara", "heritage", 19.9015, 75.3203, 4.6, 75),
            _lm("Daulatabad Fort", "heritage", 19.9428, 75.2133, 4.7, 120),
            _lm("Panchakki", "heritage", 19.8889, 75.3168, 4.4, 45),
        ),
    ),
    DestinationSpec(
        id="surat", name="Surat", state="Gujarat", region="West", airport_code="STV",
        latitude=21.1702, longitude=72.8311, planning_radius_km=35,
        aliases=("stv", "diamond city"), categories=("Food", "Beaches", "Culture", "Heritage"),
        languages=("Gujarati", "Hindi", "English"),
        description="Coastal Tapi River hub famed for rich street food, silk bazaars, historic forts, and breezy Dumas sands.",
        visual_theme="Golden estuary sheen and vibrant bazaar color", accent_color="#b45309",
        landmark_style="city", hero_image_url=_UNSPLASH_BY_THEME["city"],
        landmarks=(
            _lm("Dumas Beach", "beach", 21.0846, 72.7073, 4.2, 75),
            _lm("Surat Castle", "heritage", 21.1927, 72.8168, 4.4, 60),
            _lm("Dutch Garden", "garden", 21.1981, 72.8152, 4.3, 45),
            _lm("Gopi Talav", "lake", 21.1869, 72.8286, 4.5, 60),
        ),
    ),
    DestinationSpec(
        id="vadodara", name="Vadodara", state="Gujarat", region="West", airport_code="BDQ",
        latitude=22.3072, longitude=73.1812, planning_radius_km=35,
        aliases=("baroda", "bdq"), categories=("Heritage", "Culture", "Nature"),
        languages=("Gujarati", "Hindi", "English"),
        description="Cultural capital of Gujarat boasting opulent Laxmi Vilas Palace, museums, and manicured gardens.",
        visual_theme="Indo-Saracenic sandstone and palace lawn green", accent_color="#92400e",
        landmark_style="palace", hero_image_url=_UNSPLASH_BY_THEME["heritage"],
        landmarks=(
            _lm("Laxmi Vilas Palace", "heritage", 22.2939, 73.1920, 4.7, 120),
            _lm("Sayaji Baug", "park", 22.3119, 73.1897, 4.5, 75),
            _lm("Baroda Museum & Picture Gallery", "museum", 22.3110, 73.1891, 4.5, 90),
            _lm("Sursagar Lake", "lake", 22.3008, 73.2044, 4.4, 45),
        ),
    ),
    DestinationSpec(
        id="munnar", name="Munnar", state="Kerala", region="South", airport_code="COK",
        destination_type="hill_station", default_hub_name="Munnar Town",
        latitude=10.0889, longitude=77.0595, planning_radius_km=35,
        aliases=("munnar hills",), categories=("Mountains", "Nature", "Adventure"),
        languages=("Malayalam", "Tamil", "English"),
        description="Misty Western Ghats hill station draped in rolling tea estates, spice gardens, and cloud-kissed peaks.",
        visual_theme="Velvet tea-garden emerald and rolling morning mist", accent_color="#166534",
        landmark_style="mountain", hero_image_url=_UNSPLASH_BY_THEME["tea"],
        landmarks=(
            _lm("Eravikulam National Park", "nature", 10.1945, 77.0398, 4.7, 150),
            _lm("Mattupetty Dam", "lake", 10.1066, 77.1235, 4.4, 75),
            _lm("Tea Museum Munnar", "museum", 10.0987, 77.0537, 4.5, 60),
            _lm("Top Station Viewpoint", "viewpoint", 10.1256, 77.2450, 4.7, 90),
        ),
    ),
    DestinationSpec(
        id="alappuzha", name="Alappuzha", state="Kerala", region="South", airport_code="COK",
        destination_type="coastal_region", latitude=9.4981, longitude=76.3388, planning_radius_km=30,
        aliases=("alleppey", "alappuzha backwaters"), categories=("Nature", "Beaches", "Culture", "Food"),
        languages=("Malayalam", "English"),
        description="Serene backwater town of palm-lined canals, traditional houseboats, and sunlit Arabian Sea shores.",
        visual_theme="Palm-canal emerald and serene amber sunset", accent_color="#0f766e",
        landmark_style="backwater", hero_image_url=_UNSPLASH_BY_THEME["backwater"],
        landmarks=(
            _lm("Alleppey Backwaters Houseboat Point", "lake", 9.4981, 76.3388, 4.7, 180),
            _lm("Alappuzha Beach", "beach", 9.4926, 76.3177, 4.5, 75),
            _lm("Marari Beach", "beach", 9.6012, 76.2981, 4.7, 90),
            _lm("Revi Karunakaran Museum", "museum", 9.4959, 76.3270, 4.6, 60),
        ),
    ),
    DestinationSpec(
        id="thiruvananthapuram", name="Thiruvananthapuram", state="Kerala", region="South", airport_code="TRV",
        latitude=8.5241, longitude=76.9366, planning_radius_km=35,
        aliases=("trivandrum", "trv", "kovalam"), categories=("Heritage", "Beaches", "Spiritual", "Culture"),
        languages=("Malayalam", "Tamil", "English"),
        description="Coastal Kerala capital pairing iconic temple architecture with golden Kovalam cliffs and tranquil parks.",
        visual_theme="Laterite gold, palm canopy, and coastal azure", accent_color="#0369a1",
        landmark_style="temple-tower", hero_image_url=_UNSPLASH_BY_THEME["beach"],
        landmarks=(
            _lm("Sree Padmanabhaswamy Temple", "temple", 8.4830, 76.9436, 4.9, 90),
            _lm("Kovalam Lighthouse Beach", "beach", 8.3886, 76.9781, 4.6, 120),
            _lm("Napier Museum", "museum", 8.5089, 76.9551, 4.6, 75),
            _lm("Poovar Island Estuary", "nature", 8.3168, 77.0691, 4.6, 120),
        ),
    ),
    DestinationSpec(
        id="kozhikode", name="Kozhikode", state="Kerala", region="South", airport_code="CCJ",
        latitude=11.2588, longitude=75.7804, planning_radius_km=35,
        aliases=("calicut", "ccj"), categories=("Food", "Beaches", "Heritage", "Culture"),
        languages=("Malayalam", "English"),
        description="Legendary Malabar coast port celebrated for biryanis, halwa alleys, historic piers, and serene beaches.",
        visual_theme="Malabar sea breeze and warm spice-market amber", accent_color="#b45309",
        landmark_style="beach", hero_image_url=_UNSPLASH_BY_THEME["beach"],
        landmarks=(
            _lm("Kozhikode Beach", "beach", 11.2627, 75.7679, 4.6, 75),
            _lm("Kappad Beach", "beach", 11.3854, 75.7195, 4.6, 90),
            _lm("SM Street Sweet Meat Street", "food", 11.2547, 75.7825, 4.6, 75),
            _lm("Beypore Beach & Dockyard", "heritage", 11.1642, 75.8023, 4.5, 90),
        ),
    ),
    DestinationSpec(
        id="madurai", name="Madurai", state="Tamil Nadu", region="South", airport_code="IXM",
        latitude=9.9252, longitude=78.1198, planning_radius_km=30,
        aliases=("ixm", "temple city"), categories=("Spiritual", "Heritage", "Food", "Culture"),
        languages=("Tamil", "English"),
        description="Ancient Tamil cultural heart anchored by the soaring, polychrome Meenakshi Amman Temple.",
        visual_theme="Vibrant Dravidian gopuram colors and jasmine ivory", accent_color="#be123c",
        landmark_style="temple-tower", hero_image_url=_UNSPLASH_BY_THEME["temple"],
        landmarks=(
            _lm("Meenakshi Amman Temple", "temple", 9.9195, 78.1193, 4.9, 120),
            _lm("Thirumalai Nayakkar Palace", "heritage", 9.9151, 78.1238, 4.5, 75),
            _lm("Gandhi Memorial Museum", "museum", 9.9296, 78.1387, 4.7, 90),
            _lm("Vandiyur Mariamman Teppakulam", "lake", 9.9114, 78.1483, 4.6, 45),
        ),
    ),
    DestinationSpec(
        id="rameswaram", name="Rameswaram", state="Tamil Nadu", region="South", airport_code="IXM",
        destination_type="town", latitude=9.2876, longitude=79.3129, planning_radius_km=30,
        aliases=("rameshwaram", "pamban"), categories=("Spiritual", "Beaches", "Heritage"),
        languages=("Tamil", "English", "Hindi"),
        description="Sacred island town linked by the sweeping Pamban sea bridge, famed for pillared corridors and turquoise shoals.",
        visual_theme="Oceanic teal and sun-bleached coastal stone", accent_color="#0369a1",
        landmark_style="temple-tower", hero_image_url=_UNSPLASH_BY_THEME["beach"],
        landmarks=(
            _lm("Ramanathaswamy Temple", "temple", 9.2881, 79.3174, 4.9, 120),
            _lm("Dhanushkodi Ghost Town & Beach", "beach", 9.1795, 79.4184, 4.7, 120),
            _lm("Pamban Bridge Viewpoint", "viewpoint", 9.2827, 79.2225, 4.8, 45),
            _lm("Dr. A.P.J. Abdul Kalam Memorial", "museum", 9.2932, 79.2829, 4.8, 60),
        ),
    ),
    DestinationSpec(
        id="ooty", name="Ooty", state="Tamil Nadu", region="South", airport_code="CJB",
        destination_type="hill_station", latitude=11.4102, longitude=76.6950, planning_radius_km=30,
        aliases=("udhagamandalam", "nilgiris", "ootacamund"), categories=("Mountains", "Nature", "Culture"),
        languages=("Tamil", "English"),
        description="Classic Nilgiri hill retreat featuring botanical gardens, eucalyptus ridges, misty lakes, and heritage trains.",
        visual_theme="Blue-mountain haze, tea emerald, and botanical blooms", accent_color="#15803d",
        landmark_style="mountain", hero_image_url=_UNSPLASH_BY_THEME["tea"],
        landmarks=(
            _lm("Ooty Botanical Gardens", "garden", 11.4176, 76.7114, 4.5, 90),
            _lm("Ooty Lake & Boat House", "lake", 11.4046, 76.6879, 4.3, 75),
            _lm("Doddabetta Peak", "viewpoint", 11.4008, 76.7358, 4.5, 75),
            _lm("Nilgiri Mountain Railway", "heritage", 11.4063, 76.6968, 4.7, 90),
        ),
    ),
    DestinationSpec(
        id="kodaikanal", name="Kodaikanal", state="Tamil Nadu", region="South", airport_code="IXM",
        destination_type="hill_station", latitude=10.2381, longitude=77.4892, planning_radius_km=25,
        aliases=("kodai",), categories=("Mountains", "Nature", "Adventure"),
        languages=("Tamil", "English"),
        description="Princess of Hill Stations encircled by star-shaped lake paths, pine forests, and dramatic cloud-line cliffs.",
        visual_theme="Pine-valley fog and cool twilight indigo", accent_color="#0f766e",
        landmark_style="mountain", hero_image_url=_UNSPLASH_BY_THEME["mountain"],
        landmarks=(
            _lm("Kodaikanal Lake", "lake", 10.2345, 77.4856, 4.5, 90),
            _lm("Coaker's Walk", "viewpoint", 10.2311, 77.4926, 4.6, 60),
            _lm("Pillar Rocks", "viewpoint", 10.2121, 77.4666, 4.5, 60),
            _lm("Bryant Park", "garden", 10.2318, 77.4902, 4.4, 60),
        ),
    ),
    DestinationSpec(
        id="coimbatore", name="Coimbatore", state="Tamil Nadu", region="South", airport_code="CJB",
        latitude=11.0168, longitude=76.9558, planning_radius_km=40,
        aliases=("cjb", "kovai"), categories=("Spiritual", "Nature", "Culture"),
        languages=("Tamil", "English"),
        description="Thriving Western Ghats gateway city with hilltop shrines, textile heritage, and scenic foothills.",
        visual_theme="Western Ghats mist and warm temple brass", accent_color="#065f46",
        landmark_style="temple-tower", hero_image_url=_UNSPLASH_BY_THEME["mountain"],
        landmarks=(
            _lm("Adiyogi Shiva Statue", "spiritual", 10.9722, 76.7405, 4.8, 120),
            _lm("Marudhamalai Temple", "temple", 11.0462, 76.8524, 4.8, 75),
            _lm("Gass Forest Museum", "museum", 11.0145, 76.9329, 4.5, 60),
            _lm("VOC Park & Zoo", "park", 11.0033, 76.9686, 4.3, 60),
        ),
    ),
    DestinationSpec(
        id="visakhapatnam", name="Visakhapatnam", state="Andhra Pradesh", region="South", airport_code="VTZ",
        latitude=17.6868, longitude=83.2185, planning_radius_km=45,
        aliases=("vizag", "vtz", "waltair"), categories=("Beaches", "Nature", "Heritage"),
        languages=("Telugu", "English", "Hindi"),
        description="Port city along the Eastern Ghats where sweeping golden coves meet forested hills and maritime museums.",
        visual_theme="Eastern Ghats emerald meeting Bay of Bengal surf", accent_color="#0369a1",
        landmark_style="beach", hero_image_url=_UNSPLASH_BY_THEME["beach"],
        landmarks=(
            _lm("RK Beach", "beach", 17.7143, 83.3236, 4.6, 75),
            _lm("INS Kurusura Submarine Museum", "museum", 17.7175, 83.3302, 4.7, 75),
            _lm("Kailasagiri Hill Park", "viewpoint", 17.7492, 83.3422, 4.6, 90),
            _lm("Rushikonda Beach", "beach", 17.7825, 83.3851, 4.6, 90),
        ),
    ),
    DestinationSpec(
        id="bhubaneswar", name="Bhubaneswar", state="Odisha", region="East", airport_code="BBI",
        latitude=20.2961, longitude=85.8245, planning_radius_km=35,
        aliases=("bbi", "temple city of india"), categories=("Heritage", "Spiritual", "Culture"),
        languages=("Odia", "Hindi", "English"),
        description="Capital of Kalinga heritage housing sculpted stone temples, ancient caves, and contemporary art.",
        visual_theme="Carved laterite stone and tranquil temple tanks", accent_color="#9a3412",
        landmark_style="temple-tower", hero_image_url=_UNSPLASH_BY_THEME["temple"],
        landmarks=(
            _lm("Lingaraj Temple", "temple", 20.2382, 85.8338, 4.8, 75),
            _lm("Udayagiri & Khandagiri Caves", "heritage", 20.2632, 85.7859, 4.6, 90),
            _lm("Nandankanan Zoological Park", "nature", 20.3958, 85.8260, 4.6, 150),
            _lm("Mukteshwar Temple", "temple", 20.2427, 85.8404, 4.7, 45),
        ),
    ),
    DestinationSpec(
        id="puri", name="Puri", state="Odisha", region="East", airport_code="BBI",
        destination_type="coastal_region", latitude=19.8135, longitude=85.8312, planning_radius_km=35,
        aliases=("jagannath puri", "konark"), categories=("Spiritual", "Beaches", "Heritage"),
        languages=("Odia", "Hindi", "English"),
        description="Sacred Bay of Bengal pilgrimage shore famed for the Jagannath Temple, golden beaches, and nearby Konark.",
        visual_theme="Coastal gold, vermilion flags, and sea mist", accent_color="#c2410c",
        landmark_style="temple-tower", hero_image_url=_UNSPLASH_BY_THEME["temple"],
        landmarks=(
            _lm("Shree Jagannath Temple", "temple", 19.8049, 85.8179, 4.9, 120),
            _lm("Golden Beach Puri", "beach", 19.7975, 85.8286, 4.7, 90),
            _lm("Konark Sun Temple", "heritage", 19.8876, 86.0945, 4.8, 120),
            _lm("Chilika Lake Satapada", "nature", 19.6540, 85.4292, 4.6, 150),
        ),
    ),
    DestinationSpec(
        id="darjeeling", name="Darjeeling", state="West Bengal", region="East", airport_code="IXB",
        destination_type="hill_station", latitude=27.0410, longitude=88.2663, planning_radius_km=30,
        aliases=("ixb", "queen of hills east"), categories=("Mountains", "Nature", "Culture"),
        languages=("Nepali", "Bengali", "Hindi", "English"),
        description="Himalayan tea ridge famed for Kanchenjunga sunrises, heritage toy-train loops, and peaceful monasteries.",
        visual_theme="Tea-leaf jade and golden Himalayan dawn", accent_color="#166534",
        landmark_style="mountain", hero_image_url=_UNSPLASH_BY_THEME["tea"],
        landmarks=(
            _lm("Tiger Hill", "viewpoint", 26.9951, 88.2845, 4.7, 90),
            _lm("Batasia Loop", "heritage", 27.0169, 88.2484, 4.6, 45),
            _lm("Darjeeling Himalayan Railway", "heritage", 27.0385, 88.2633, 4.7, 90),
            _lm("Peace Pagoda", "temple", 27.0285, 88.2584, 4.6, 60),
            _lm("Happy Valley Tea Estate", "culture", 27.0468, 88.2557, 4.5, 75),
        ),
    ),
    DestinationSpec(
        id="gangtok", name="Gangtok", state="Sikkim", region="Northeast", airport_code="IXB",
        destination_type="hill_station", latitude=27.3389, longitude=88.6065, planning_radius_km=45,
        aliases=("sikkim", "pyg"), categories=("Mountains", "Nature", "Spiritual", "Adventure"),
        languages=("Nepali", "English", "Hindi"),
        description="Elevated Sikkimese capital offering sweeping alpine views, vibrant monasteries, cable cars, and glacial lakes.",
        visual_theme="Alpine slate, emerald valleys, and prayer-flag gold", accent_color="#0f766e",
        landmark_style="mountain", hero_image_url=_UNSPLASH_BY_THEME["mountain"],
        landmarks=(
            _lm("MG Marg Promenade", "culture", 27.3309, 88.6122, 4.6, 75),
            _lm("Rumtek Monastery", "spiritual", 27.2886, 88.5618, 4.7, 90),
            _lm("Tsomgo Lake", "lake", 27.3742, 88.7634, 4.7, 120),
            _lm("Namgyal Institute of Tibetology", "museum", 27.3161, 88.6048, 4.6, 60),
        ),
    ),
)

DESTINATIONS_BY_ID: dict[str, DestinationSpec] = {d.id: d for d in FIFTY_DESTINATIONS}

_ALIAS_INDEX: dict[str, str] = {}
for _d in FIFTY_DESTINATIONS:
    _ALIAS_INDEX[_d.id.casefold()] = _d.id
    _ALIAS_INDEX[_d.name.casefold()] = _d.id
    for _a in _d.aliases:
        _ALIAS_INDEX[_a.casefold()] = _d.id


def resolve_destination(raw: str | None) -> DestinationSpec | None:
    """Resolve any canonical ID, display name, airport code, or alias to its DestinationSpec."""
    if not raw:
        return None
    q = " ".join(str(raw).strip().casefold().split())
    if not q:
        return None
    if q in _ALIAS_INDEX:
        return DESTINATIONS_BY_ID[_ALIAS_INDEX[q]]
    for d in FIFTY_DESTINATIONS:
        if d.airport_code.casefold() == q and d.id in ("pune", "hyderabad", "chennai", "goa", "kolkata", "bengaluru", "mumbai", "delhi", "jaipur", "kochi", "udaipur", "varanasi", "agra", "amritsar", "ahmedabad", "jodhpur", "srinagar", "shimla", "lucknow", "indore", "bhopal", "nagpur", "surat", "vadodara", "thiruvananthapuram", "kozhikode", "madurai", "coimbatore", "visakhapatnam", "bhubaneswar", "leh", "jaisalmer", "dharamshala"):
            return d
    for d in FIFTY_DESTINATIONS:
        if q in d.name.casefold() or d.name.casefold() in q:
            return d
        for a in d.aliases:
            if len(a) >= 4 and (q in a.casefold() or a.casefold() in q):
                return d
    return None


def resolve_destination_name(raw: str | None) -> str | None:
    spec = resolve_destination(raw)
    if spec is not None:
        return spec.name
    return raw.strip().title() if raw and raw.strip() else None


def get_landmarks_for_destination(raw: str) -> list[dict[str, Any]]:
    spec = resolve_destination(raw)
    if spec is None:
        return []
    return [
        {
            "place_id": f"curated-{spec.id}-{idx}",
            "name": lm.name,
            "category": lm.category,
            "latitude": lm.latitude,
            "longitude": lm.longitude,
            "rating": lm.rating,
            "opening_hours_status": "not_verified",
            "source": "curated_city_catalog",
            "visit_duration_minutes": lm.visit_duration_minutes,
            "city": spec.name,
            "destination_id": spec.id,
        }
        for idx, lm in enumerate(spec.landmarks, start=1)
    ]


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in km between two WGS84 coordinates."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1 - a)))


def estimate_leg_transport(origin: DestinationSpec, dest: DestinationSpec) -> dict[str, Any]:
    """Deterministic distance & travel-mode advisory for planning when live fare feeds aren't queried."""
    km = round(haversine_km(origin.latitude, origin.longitude, dest.latitude, dest.longitude) * 1.18, 1)
    if km < 260:
        suggested = "DRIVE"
        duration_min = max(45, int(round(km / 52.0 * 60)))
    elif km < 700:
        suggested = "RAIL"
        duration_min = max(180, int(round(km / 65.0 * 60)))
    else:
        suggested = "FLIGHT"
        duration_min = max(95, int(round(km / 650.0 * 60)) + 90)
    return {
        "origin_id": origin.id,
        "origin_name": origin.name,
        "destination_id": dest.id,
        "destination_name": dest.name,
        "distance_km": km,
        "suggested_mode": suggested,
        "estimated_duration_minutes": duration_min,
        "is_live_quote": False,
        "source": "haversine_estimate",
    }


def validate_destination_registry() -> dict[str, Any]:
    """Validate all 50 destinations for completeness, coordinate bounds & duplicate aliases."""
    ids_seen: set[str] = set()
    aliases_seen: dict[str, str] = {}
    errors: list[str] = []
    for d in FIFTY_DESTINATIONS:
        if d.id in ids_seen:
            errors.append(f"Duplicate id: {d.id}")
        ids_seen.add(d.id)
        if not (6.0 <= d.latitude <= 38.0 and 68.0 <= d.longitude <= 98.0):
            errors.append(f"Out-of-India coords for {d.id}: ({d.latitude}, {d.longitude})")
        if not d.landmarks:
            errors.append(f"Missing landmarks for {d.id}")
        for key in (d.id.casefold(), d.name.casefold(), *(a.casefold() for a in d.aliases)):
            prev = aliases_seen.get(key)
            if prev is not None and prev != d.id:
                errors.append(f"Duplicate alias '{key}' shared by {prev} and {d.id}")
            aliases_seen[key] = d.id
    return {
        "valid": len(errors) == 0,
        "count": len(FIFTY_DESTINATIONS),
        "original_twenty_count": sum(1 for d in FIFTY_DESTINATIONS if d.is_original_twenty),
        "new_destinations_count": sum(1 for d in FIFTY_DESTINATIONS if not d.is_original_twenty),
        "errors": errors,
    }


def serialize_destination(d: DestinationSpec) -> dict[str, Any]:
    return {
        "id": d.id,
        "name": d.name,
        "state": d.state,
        "region": d.region,
        "airport_code": d.airport_code,
        "destination_type": d.destination_type,
        "latitude": d.latitude,
        "longitude": d.longitude,
        "planning_radius_km": d.planning_radius_km,
        "default_hub_name": d.default_hub_name or d.name,
        "aliases": list(d.aliases),
        "categories": list(d.categories),
        "languages": list(d.languages),
        "description": d.description,
        "visual_theme": d.visual_theme,
        "accent_color": d.accent_color,
        "landmark_style": d.landmark_style,
        "is_original_twenty": d.is_original_twenty,
        "hero_image_url": d.hero_image_url,
        "landmarks": [lm.model_dump() for lm in d.landmarks],
        "landmark_names": [lm.name for lm in d.landmarks],
        "provider_coverage_notes": d.provider_coverage_notes,
    }
