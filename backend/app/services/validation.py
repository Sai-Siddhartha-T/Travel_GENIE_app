"""Deterministic validation of domestic-India travel constraints."""

from app.core.config import settings
from app.data.destinations import FIFTY_DESTINATIONS, resolve_destination
from app.schemas.travel import TravelRequest

# Supported Indian origin/destination cities. Case-insensitive, alias-aware.
INDIAN_CITIES: frozenset[str] = frozenset({
    "agra", "ahmedabad", "aizawl", "amritsar", "bengaluru", "bhopal",
    "bhubaneswar", "chandigarh", "chennai", "coimbatore", "darjeeling",
    "dehradun", "delhi", "gangtok", "goa", "guwahati", "gwalior", "hampi",
    "haridwar", "hyderabad", "imphal", "indore", "itanagar", "jaipur",
    "jaisalmer", "jodhpur", "kanyakumari", "kochi", "kohima", "kolkata",
    "kozhikode", "leh", "lucknow", "madurai", "manali", "mangaluru",
    "mumbai", "mussoorie", "mysuru", "nagpur", "nashik", "new delhi",
    "ooty", "panaji", "patna", "pondicherry", "puducherry", "pune",
    "puri", "raipur", "ranchi", "rishikesh", "shillong", "shimla",
    "srinagar", "surat", "thiruvananthapuram", "udaipur", "varanasi",
    "vijayawada", "visakhapatnam",
})

CITY_ALIASES: dict[str, str] = {
    "bangalore": "bengaluru",
    "bombay": "mumbai",
    "calcutta": "kolkata",
    "gurgaon": "gurugram",
    "gurugram": "gurugram",
    "mysore": "mysuru",
    "trivandrum": "thiruvananthapuram",
    "vizag": "visakhapatnam",
    "pondicherry": "puducherry",
    "cochin": "kochi",
}

# Extend with all 50 canonical destinations and aliases from the centralized registry
_REGISTRY_CITIES: set[str] = set()
for _spec in FIFTY_DESTINATIONS:
    _REGISTRY_CITIES.add(_spec.id.casefold())
    _REGISTRY_CITIES.add(_spec.name.casefold())
    for _al in _spec.aliases:
        _REGISTRY_CITIES.add(_al.casefold())

# The alias targets above and centralized 50-destination registry must all be supported.
INDIAN_CITIES = INDIAN_CITIES | frozenset(CITY_ALIASES.values()) | frozenset(_REGISTRY_CITIES)


class DomesticTravelError(ValueError):
    """Raised when a request violates the India-only product constraint."""


class TripConstraintError(ValueError):
    """Raised when a request violates deterministic trip constraints."""


def normalize_city(value: str) -> str:
    """Normalize a city name for deterministic comparison."""
    normalized = " ".join(value.strip().casefold().split())
    return CITY_ALIASES.get(normalized, normalized)


def ensure_india_only(request: TravelRequest) -> None:
    """Reject any origin or destination outside the supported Indian cities."""
    for field, value in (("origin", request.origin), ("destination", request.destination)):
        if normalize_city(value) not in INDIAN_CITIES and resolve_destination(value) is None:
            raise DomesticTravelError(
                f"{field.capitalize()} must be a supported Indian city; '{value}' is not supported"
            )


def validate_trip_constraints(request: TravelRequest) -> None:
    """Apply deterministic product constraints beyond schema validation."""
    ensure_india_only(request)
    if request.currency != "INR":
        raise TripConstraintError("Currency must be INR for domestic Indian travel")
    duration_days = (request.return_date - request.departure_date).days + 1
    if duration_days > settings.max_trip_duration_days:
        raise TripConstraintError(
            f"Trip duration must not exceed {settings.max_trip_duration_days} days"
        )
    if request.travellers > settings.max_travellers:
        raise TripConstraintError(
            f"Group size must not exceed {settings.max_travellers} travellers"
        )
