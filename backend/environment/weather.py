"""Dynamic weather state affecting wildfire propagation."""

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class WeatherState:
    """Atmospheric conditions for a 10-minute simulation step."""

    temperature_c: float = 32.0
    humidity_pct: float = 28.0
    wind_speed_ms: float = 6.5
    wind_direction_deg: float = 90.0  # blowing toward East (90 deg)

    def update(
        self,
        temperature_c: float | None = None,
        humidity_pct: float | None = None,
        wind_speed_ms: float | None = None,
        wind_direction_deg: float | None = None,
    ) -> None:
        if temperature_c is not None:
            self.temperature_c = float(temperature_c)
        if humidity_pct is not None:
            self.humidity_pct = max(1.0, min(100.0, float(humidity_pct)))
        if wind_speed_ms is not None:
            self.wind_speed_ms = max(0.0, float(wind_speed_ms))
        if wind_direction_deg is not None:
            self.wind_direction_deg = float(wind_direction_deg) % 360.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "temperature_c": round(self.temperature_c, 2),
            "humidity_pct": round(self.humidity_pct, 2),
            "wind_speed_ms": round(self.wind_speed_ms, 2),
            "wind_direction_deg": round(self.wind_direction_deg, 2),
        }
