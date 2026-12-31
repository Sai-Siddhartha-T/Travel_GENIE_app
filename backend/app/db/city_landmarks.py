"""Curated 20-city verified attraction catalog with real GPS coordinates.

Used ONLY as a fallback when live Google Places / SerpApi discovery returns
zero attractions or fails due to upstream rate-limiting (HTTP 429/502).
All fallback records carry explicit ``source="curated_catalog"`` provenance.
"""

from __future__ import annotations

from typing import Any

# Each tuple: (name, category, latitude, longitude, rating, typical_minutes)
_RAW_LANDMARKS: dict[str, list[tuple[str, str, float, float, float, int]]] = {
    "udaipur": [
        ("City Palace", "heritage", 24.5764, 73.6835, 4.7, 120),
        ("Lake Pichola", "lake", 24.5713, 73.6790, 4.8, 90),
        ("Jag Mandir", "heritage", 24.5675, 73.6780, 4.6, 75),
        ("Saheliyon-ki-Bari", "garden", 24.6028, 73.6852, 4.5, 60),
        ("Sajjangarh Monsoon Palace", "viewpoint", 24.5936, 73.6396, 4.4, 75),
        ("Fateh Sagar Lake", "lake", 24.6003, 73.6736, 4.7, 60),
        ("Bagore Ki Haveli", "culture", 24.5797, 73.6805, 4.6, 60),
        ("Jagdish Temple", "temple", 24.5798, 73.6835, 4.7, 45),
    ],
    "jaipur": [
        ("Amber Fort", "heritage", 26.9855, 75.8513, 4.7, 120),
        ("Hawa Mahal", "heritage", 26.9239, 75.8267, 4.6, 60),
        ("City Palace", "heritage", 26.9258, 75.8237, 4.6, 90),
        ("Jantar Mantar", "museum", 26.9247, 75.8246, 4.5, 60),
        ("Nahargarh Fort", "viewpoint", 26.9373, 75.8155, 4.5, 75),
        ("Jal Mahal", "lake", 26.9535, 75.8462, 4.5, 45),
    ],
    "amritsar": [
        ("Golden Temple Harmandir Sahib", "temple", 31.6200, 74.8765, 4.9, 120),
        ("Jallianwala Bagh", "heritage", 31.6207, 74.8801, 4.7, 60),
        ("Attari-Wagah Border", "culture", 31.6048, 74.5729, 4.8, 120),
        ("Partition Museum", "museum", 31.6263, 74.8794, 4.7, 90),
        ("Gobindgarh Fort", "heritage", 31.6251, 74.8559, 4.5, 90),
        ("Durgiana Temple", "temple", 31.6277, 74.8673, 4.6, 45),
    ],
    "shimla": [
        ("The Ridge & Mall Road", "culture", 31.1048, 77.1734, 4.6, 90),
        ("Jakhoo Temple", "temple", 31.1008, 77.1844, 4.5, 75),
        ("Christ Church", "heritage", 31.1044, 77.1753, 4.6, 45),
        ("Kufri", "nature", 31.0979, 77.2678, 4.4, 120),
        ("Viceregal Lodge", "heritage", 31.1038, 77.1419, 4.5, 75),
        ("Green Valley", "viewpoint", 31.1056, 77.2391, 4.5, 45),
    ],
    "goa": [
        ("Baga Beach", "beach", 15.5553, 73.7517, 4.5, 120),
        ("Fort Aguada", "heritage", 15.4920, 73.7737, 4.5, 75),
        ("Basilica of Bom Jesus", "heritage", 15.5009, 73.9116, 4.7, 60),
        ("Calangute Beach", "beach", 15.5439, 73.7553, 4.4, 90),
        ("Chapora Fort", "viewpoint", 15.6063, 73.7366, 4.5, 60),
        ("Dona Paula Viewpoint", "viewpoint", 15.4561, 73.8025, 4.4, 45),
    ],
    "hyderabad": [
        ("Charminar", "heritage", 17.3616, 78.4747, 4.6, 75),
        ("Golconda Fort", "heritage", 17.3833, 78.4011, 4.6, 120),
        ("Salar Jung Museum", "museum", 17.3713, 78.4804, 4.6, 90),
        ("Hussain Sagar Lake", "lake", 17.4239, 78.4738, 4.5, 60),
        ("Birla Mandir", "temple", 17.4062, 78.4691, 4.7, 60),
        ("Chowmahalla Palace", "heritage", 17.3578, 78.4717, 4.6, 75),
    ],
    "pune": [
        ("Shaniwar Wada", "heritage", 18.5196, 73.8553, 4.5, 75),
        ("Aga Khan Palace", "heritage", 18.5525, 73.9015, 4.6, 75),
        ("Sinhagad Fort", "nature", 18.3663, 73.7559, 4.7, 120),
        ("Dagdusheth Halwai Ganpati", "temple", 18.5164, 73.8561, 4.8, 45),
        ("Osho Teerth Park", "park", 18.5362, 73.8878, 4.5, 60),
        ("Lal Mahal", "heritage", 18.5186, 73.8567, 4.4, 45),
    ],
    "delhi": [
        ("Red Fort", "heritage", 28.6562, 77.2410, 4.5, 90),
        ("Qutub Minar", "heritage", 28.5245, 77.1855, 4.6, 75),
        ("India Gate", "heritage", 28.6129, 77.2295, 4.7, 60),
        ("Humayun's Tomb", "heritage", 28.5933, 77.2507, 4.7, 75),
        ("Lotus Temple", "temple", 28.5535, 77.2588, 4.6, 60),
        ("Akshardham Temple", "temple", 28.6127, 77.2773, 4.8, 120),
    ],
    "mumbai": [
        ("Gateway of India", "heritage", 18.9220, 72.8347, 4.6, 60),
        ("Marine Drive", "viewpoint", 18.9432, 72.8235, 4.7, 60),
        ("Chhatrapati Shivaji Terminus", "heritage", 18.9398, 72.8355, 4.7, 45),
        ("Siddhivinayak Temple", "temple", 19.0169, 72.8304, 4.8, 60),
        ("Juhu Beach", "beach", 19.0988, 72.8264, 4.4, 75),
        ("Haji Ali Dargah", "culture", 18.9827, 72.8089, 4.6, 60),
    ],
    "bengaluru": [
        ("Lalbagh Botanical Garden", "park", 12.9507, 77.5848, 4.6, 90),
        ("Cubbon Park", "park", 12.9764, 77.5929, 4.6, 75),
        ("Bangalore Palace", "heritage", 12.9988, 77.5921, 4.4, 90),
        ("ISKCON Temple", "temple", 13.0098, 77.5511, 4.7, 60),
        ("Vidhana Soudha", "heritage", 12.9797, 77.5912, 4.7, 45),
        ("Bannerghatta Biological Park", "nature", 12.8007, 77.5777, 4.4, 120),
    ],
    "mysuru": [
        ("Mysore Palace", "heritage", 12.3052, 76.6552, 4.8, 120),
        ("Chamundi Hill Temple", "temple", 12.2724, 76.6708, 4.7, 75),
        ("Brindavan Gardens", "garden", 12.4214, 76.5728, 4.5, 90),
        ("St. Philomena's Church", "heritage", 12.3210, 76.6584, 4.6, 45),
        ("Mysore Zoo", "nature", 12.3022, 76.6641, 4.6, 120),
        ("Karanji Lake", "lake", 12.3042, 76.6731, 4.5, 60),
    ],
    "chennai": [
        ("Marina Beach", "beach", 13.0500, 80.2824, 4.5, 75),
        ("Kapaleeshwarar Temple", "temple", 13.0338, 80.2699, 4.8, 60),
        ("Fort St. George", "heritage", 13.0797, 80.2870, 4.4, 75),
        ("San Thome Basilica", "heritage", 13.0335, 80.2775, 4.6, 45),
        ("Government Museum", "museum", 13.0695, 80.2564, 4.5, 90),
        ("Elliot's Beach", "beach", 12.9999, 80.2722, 4.6, 60),
    ],
    "kolkata": [
        ("Victoria Memorial", "heritage", 22.5448, 88.3426, 4.7, 90),
        ("Howrah Bridge", "heritage", 22.5851, 88.3468, 4.7, 45),
        ("Dakshineswar Kali Temple", "temple", 22.6548, 88.3575, 4.8, 75),
        ("Indian Museum", "museum", 22.5579, 88.3511, 4.6, 90),
        ("Marble Palace", "heritage", 22.5821, 88.3600, 4.5, 60),
        ("Prinsep Ghat", "viewpoint", 22.5582, 88.3324, 4.6, 45),
    ],
    "kochi": [
        ("Fort Kochi", "heritage", 9.9658, 76.2421, 4.6, 90),
        ("Chinese Fishing Nets", "culture", 9.9682, 76.2427, 4.5, 45),
        ("Mattancherry Palace", "heritage", 9.9579, 76.2594, 4.5, 60),
        ("Paradesi Synagogue", "heritage", 9.9575, 76.2593, 4.6, 45),
        ("Marine Drive Kochi", "viewpoint", 9.9762, 76.2771, 4.5, 60),
        ("Cherai Beach", "beach", 10.1416, 76.1783, 4.5, 90),
    ],
    "varanasi": [
        ("Kashi Vishwanath Temple", "temple", 25.3109, 83.0107, 4.8, 90),
        ("Dashashwamedh Ghat", "culture", 25.3067, 83.0103, 4.8, 75),
        ("Sarnath", "heritage", 25.3811, 83.0214, 4.7, 120),
        ("Assi Ghat", "culture", 25.2896, 83.0067, 4.7, 60),
        ("Ramnagar Fort", "heritage", 25.2696, 83.0252, 4.4, 75),
        ("Tulsi Manas Mandir", "temple", 25.2869, 82.9991, 4.7, 45),
    ],
    "agra": [
        ("Taj Mahal", "heritage", 27.1751, 78.0421, 4.9, 150),
        ("Agra Fort", "heritage", 27.1795, 78.0211, 4.7, 90),
        ("Mehtab Bagh", "garden", 27.1800, 78.0422, 4.6, 60),
        ("Itimad-ud-Daulah Tomb", "heritage", 27.1929, 78.0309, 4.6, 60),
        ("Akbar's Tomb Sikandra", "heritage", 27.2205, 77.9505, 4.5, 75),
        ("Jama Masjid Agra", "heritage", 27.1818, 78.0156, 4.5, 45),
    ],
    "rishikesh": [
        ("Laxman Jhula", "culture", 30.1264, 78.3292, 4.6, 60),
        ("Triveni Ghat", "culture", 30.1045, 78.2994, 4.7, 75),
        ("Parmarth Niketan", "temple", 30.1197, 78.3125, 4.8, 75),
        ("Beatles Ashram", "culture", 30.1140, 78.3137, 4.5, 90),
        ("Ram Jhula", "viewpoint", 30.1235, 78.3144, 4.6, 45),
        ("Neelkanth Mahadev Temple", "temple", 30.0748, 78.3806, 4.7, 90),
    ],
    "darjeeling": [
        ("Tiger Hill", "viewpoint", 26.9951, 88.2845, 4.7, 90),
        ("Batasia Loop", "heritage", 27.0169, 88.2484, 4.6, 45),
        ("Darjeeling Himalayan Railway", "heritage", 27.0385, 88.2633, 4.7, 90),
        ("Peace Pagoda", "temple", 27.0285, 88.2584, 4.6, 60),
        ("Padmaja Naidu Himalayan Zoo", "nature", 27.0580, 88.2528, 4.6, 90),
        ("Happy Valley Tea Estate", "culture", 27.0468, 88.2557, 4.5, 75),
    ],
    "ahmedabad": [
        ("Sabarmati Ashram", "heritage", 23.0608, 72.5809, 4.7, 90),
        ("Adalaj Stepwell", "heritage", 23.1667, 72.5801, 4.7, 60),
        ("Kankaria Lake", "lake", 23.0063, 72.6026, 4.5, 75),
        ("Sidi Saiyyed Mosque", "heritage", 23.0273, 72.5813, 4.6, 45),
        ("Sabarmati Riverfront", "park", 23.0338, 72.5736, 4.6, 60),
        ("Calico Museum of Textiles", "museum", 23.0558, 72.5920, 4.6, 90),
    ],
    "jodhpur": [
        ("Mehrangarh Fort", "heritage", 26.2981, 73.0188, 4.8, 120),
        ("Umaid Bhawan Palace", "heritage", 26.2808, 73.0470, 4.7, 90),
        ("Jaswant Thada", "heritage", 26.3037, 73.0252, 4.6, 60),
        ("Mandore Gardens", "garden", 26.3522, 73.0365, 4.4, 75),
        ("Clock Tower & Sardar Market", "culture", 26.2951, 73.0239, 4.5, 60),
        ("Rao Jodha Desert Rock Park", "nature", 26.3007, 73.0156, 4.6, 75),
    ],
    "manali": [
        ("Hadimba Devi Temple", "temple", 32.2484, 77.1806, 4.7, 60),
        ("Solang Valley", "nature", 32.3164, 77.1574, 4.6, 120),
        ("Mall Road Manali", "culture", 32.2432, 77.1892, 4.5, 75),
        ("Jogini Waterfall", "nature", 32.2610, 77.1945, 4.6, 90),
        ("Vashisht Hot Springs", "culture", 32.2647, 77.1886, 4.4, 60),
        ("Old Manali Village", "culture", 32.2533, 77.1820, 4.5, 75),
    ],
    "pondicherry": [
        ("Promenade Rock Beach", "beach", 11.9338, 79.8355, 4.7, 75),
        ("Auroville Matrimandir", "culture", 12.0070, 79.8106, 4.6, 120),
        ("White Town French Quarter", "heritage", 11.9344, 79.8342, 4.7, 90),
        ("Sri Aurobindo Ashram", "culture", 11.9371, 79.8345, 4.6, 60),
        ("Paradise Beach", "beach", 11.8744, 79.8211, 4.5, 90),
        ("Basilica of the Sacred Heart", "heritage", 11.9261, 79.8295, 4.6, 45),
    ],
    "srinagar": [
        ("Dal Lake Shikara Ride", "lake", 34.0911, 74.8439, 4.8, 120),
        ("Mughal Gardens Nishat Bagh", "garden", 34.1243, 74.8808, 4.7, 90),
        ("Shalimar Bagh", "garden", 34.1494, 74.8726, 4.6, 75),
        ("Shankaracharya Temple", "temple", 34.0790, 74.8427, 4.7, 60),
        ("Hazratbal Shrine", "culture", 34.1297, 74.8424, 4.7, 60),
        ("Pari Mahal", "heritage", 34.0815, 74.8758, 4.6, 60),
    ],
}


_LANDMARK_ALIASES: dict[str, str] = {
    "mysore": "mysuru",
    "bangalore": "bengaluru",
    "bombay": "mumbai",
    "calcutta": "kolkata",
    "madras": "chennai",
    "puducherry": "pondicherry",
}


def get_curated_landmarks_for_city(city_name: str) -> list[dict[str, Any]]:
    """Return validated attraction dicts with real coordinates for all supported Indian cities."""
    raw_key = (city_name or "").strip().lower()
    key = _LANDMARK_ALIASES.get(raw_key, raw_key)
    rows = _RAW_LANDMARKS.get(key, [])
    items: list[dict[str, Any]] = []
    for idx, (name, cat, lat, lng, rating, mins) in enumerate(rows, start=1):
        items.append(
            {
                "place_id": f"curated-{key}-{idx}",
                "name": name,
                "category": cat,
                "latitude": lat,
                "longitude": lng,
                "rating": rating,
                "opening_hours_status": "not_verified",
                "source": "curated_city_catalog",
                "visit_duration_minutes": mins,
                "city": city_name,
            }
        )
    return items


def get_landmark_names_for_city(city_name: str) -> list[str]:
    raw_key = (city_name or "").strip().lower()
    key = _LANDMARK_ALIASES.get(raw_key, raw_key)
    return [row[0] for row in _RAW_LANDMARKS.get(key, [])]
