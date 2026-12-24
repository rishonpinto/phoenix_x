"""Physics-inspired wildfire spread probability model (wind, slope, fuel, moisture)."""

import math
import numpy as np

from environment.grid import EnvironmentGrid
from environment.neighbourhood import NeighbourhoodHelper


class FireSpreadModel:
    """Calculates directional spread probability between burning and unburned neighbours."""

    def __init__(
        self,
        base_spread_prob: float = 0.28,
        wind_weight: float = 0.08,
        slope_weight: float = 0.045,
    ) -> None:
        self.base_spread_prob = base_spread_prob
        self.wind_weight = wind_weight
        self.slope_weight = slope_weight

    def compute_spread_probability(
        self,
        grid: EnvironmentGrid,
        src_row: int,
        src_col: int,
        dst_row: int,
        dst_col: int,
        cell_distance: float,
    ) -> float:
        """Compute ignition probability from (src_row, src_col) to (dst_row, dst_col)."""
        dst_fuel = float(grid.fuel_load[dst_row, dst_col])
        if dst_fuel <= 0.0:
            return 0.0

        dst_moisture = float(grid.fuel_moisture[dst_row, dst_col])
        src_intensity = float(grid.fire_intensity[src_row, src_col])

        # 1. Wind alignment factor (cos of angle between spread vector and wind direction)
        dr = dst_row - src_row
        dc = dst_col - src_col
        spread_azimuth = NeighbourhoodHelper.direction_angle_deg(dr, dc)
        angle_diff_rad = math.radians(spread_azimuth - grid.weather.wind_direction_deg)
        wind_alignment = math.cos(angle_diff_rad)
        wind_factor = math.exp(
            self.wind_weight * grid.weather.wind_speed_ms * wind_alignment
        )

        # 2. Terrain slope factor (uphill accelerates spread, downhill dampens it)
        elev_diff = float(grid.elevation[dst_row, dst_col] - grid.elevation[src_row, src_col])
        horizontal_dist_m = cell_distance * grid.cell_size_m
        local_slope_deg = math.degrees(math.atan2(elev_diff, horizontal_dist_m))
        slope_factor = math.exp(self.slope_weight * local_slope_deg)

        # 3. Weather dryness & fuel moisture damping
        temp_factor = 1.0 + max(0.0, (grid.weather.temperature_c - 20.0) * 0.015)
        humidity_factor = max(0.25, 1.25 - (grid.weather.humidity_pct / 100.0))
        moisture_damping = max(0.05, 1.0 - (dst_moisture * 0.85))
        fuel_factor = min(1.4, 0.4 + dst_fuel)

        # 4. Diagonal distance penalty (1.0 for cardinal, 1/sqrt(2) for diagonal)
        distance_factor = 1.0 / cell_distance

        raw_prob = (
            self.base_spread_prob
            * src_intensity
            * wind_factor
            * slope_factor
            * temp_factor
            * humidity_factor
            * moisture_damping
            * fuel_factor
            * distance_factor
        )
        return float(np.clip(raw_prob, 0.0, 0.98))
