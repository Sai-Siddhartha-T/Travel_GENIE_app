import pytest
from pydantic import ValidationError

from app.schemas.attraction import Attraction
from app.schemas.travel import TravelRequest
from app.tools.attraction_data import MOCK_ATTRACTIONS


REQUEST = dict(origin="Pune", destination="Hyderabad", departure_date="2027-01-10",
               return_date="2027-01-12", travellers=4, budget=30000, currency="INR")


def test_valid_request() -> None:
    request = TravelRequest.model_validate(REQUEST)
    assert request.departure_date.isoformat() == REQUEST["departure_date"]
    assert request.interests == []


@pytest.mark.parametrize(("field", "value"), [
    ("departure_date", "2027-02-30"), ("return_date", "2027-01-09"),
    ("return_date", "2027-01-10"), ("travellers", 0), ("travellers", 51),
    ("travellers", True), ("travellers", 2.5), ("budget", 0), ("budget", -1),
    ("budget", float("inf")), ("budget", float("nan")), ("budget", True),
    ("currency", "ZZZ"), ("currency", "inr"), ("currency", "EURO"),
])
def test_invalid_request(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        TravelRequest.model_validate({**REQUEST, field: value})


@pytest.mark.parametrize(("field", "value"), [
    ("latitude", -90.01), ("latitude", 90.01), ("longitude", -180.01),
    ("longitude", 180.01), ("longitude", float("nan")), ("latitude", True),
])
def test_invalid_coordinates(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        Attraction.model_validate({**MOCK_ATTRACTIONS["hyderabad"][0], field: value})
