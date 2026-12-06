
from app.schemas.attraction import AttractionSearchResult
from app.tools.attraction_data import MOCK_ATTRACTIONS


def test_hyderabad_fixture_exists():
    assert "hyderabad" in MOCK_ATTRACTIONS


def test_attraction_coordinates_are_valid():
    for attraction in MOCK_ATTRACTIONS["hyderabad"]:
        assert -90 <= attraction["latitude"] <= 90
        assert -180 <= attraction["longitude"] <= 180


def test_mock_data_has_provenance():
    for attraction in MOCK_ATTRACTIONS["hyderabad"]:
        assert attraction["source"] == "mock_fixture"


def test_attraction_result_schema():
    result = AttractionSearchResult.model_validate({
        "destination": "Hyderabad",
        "attractions": MOCK_ATTRACTIONS["hyderabad"],
        "is_mock": True,
    })

    assert len(result.attractions) == 3
    assert result.is_mock is True


def test_missing_destination_returns_empty_list():
    assert MOCK_ATTRACTIONS.get("unknown_city", []) == []

