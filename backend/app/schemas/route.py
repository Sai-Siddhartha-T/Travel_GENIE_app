from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, model_validator


class Point(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


TravelMode = Literal["DRIVE", "WALK", "BICYCLE", "TWO_WHEELER", "TRANSIT"]
Waypoints = Annotated[list[Point], Field(min_length=1, max_length=100)]


class MatrixInput(BaseModel):
    origins: Waypoints
    destinations: Waypoints
    travel_mode: TravelMode = "DRIVE"

    @model_validator(mode="after")
    def check_size(self):
        if len(self.origins) * len(self.destinations) > 100:
            raise ValueError("Route matrix supports at most 100 pairs per call")
        return self


class Route(BaseModel):
    origin: Point
    destination: Point
    travel_mode: TravelMode
    distance_meters: int | None = Field(default=None, strict=True, ge=0)
    duration_seconds: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    route_status: Literal["available", "unavailable", "provider_error"]
    source: Literal["google_routes", "openrouteservice", "haversine_city_estimate", "mock_fixture"]
    retrieved_at: AwareDatetime
    error_code: str | None = None
    geometry: list[list[float]] | None = None


class RouteMatrix(BaseModel):
    """Rows follow input origins; columns follow input destinations."""
    rows: list[list[Route]]
