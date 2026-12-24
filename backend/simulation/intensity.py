"""Fireline intensity evolution, fuel consumption, and burnout transitions."""

import numpy as np

from environment.cell import CellState
from environment.grid import EnvironmentGrid


class FireIntensityModel:
    """Updates burning cell intensity and fuel depletion over each 10-minute step."""

    def __init__(
        self,
        fuel_burn_rate_per_step: float = 0.22,
        min_active_intensity: float = 0.08,
    ) -> None:
        self.fuel_burn_rate_per_step = fuel_burn_rate_per_step
        self.min_active_intensity = min_active_intensity

    def update_burning_cells(self, grid: EnvironmentGrid) -> int:
        """Consume fuel in burning cells and transition depleted cells to BURNED_OUT."""
        burning_mask = grid.fire_state == int(CellState.BURNING)
        if not np.any(burning_mask):
            return 0

        wind_boost = 1.0 + min(0.8, grid.weather.wind_speed_ms * 0.03)
        dryness_boost = max(0.5, 1.2 - (grid.weather.humidity_pct / 120.0))

        # Fuel consumed this step
        consumption = (
            self.fuel_burn_rate_per_step
            * wind_boost
            * dryness_boost
            * np.maximum(0.25, grid.fire_intensity)
        )
        actual_consumed = np.minimum(grid.fuel_load, consumption)

        grid.fuel_load = np.where(
            burning_mask, grid.fuel_load - actual_consumed, grid.fuel_load
        )
        grid.burned_fuel = np.where(
            burning_mask, grid.burned_fuel + actual_consumed, grid.burned_fuel
        )
        grid.burn_duration_steps = np.where(
            burning_mask, grid.burn_duration_steps + 1, grid.burn_duration_steps
        )

        # Recompute fire intensity based on remaining fuel fraction
        safe_initial = np.maximum(grid.initial_fuel_load, 1e-4)
        remaining_ratio = np.clip(grid.fuel_load / safe_initial, 0.0, 1.0)
        new_intensity = np.clip(
            remaining_ratio * wind_boost * dryness_boost, 0.0, 1.0
        )
        grid.fire_intensity = np.where(burning_mask, new_intensity, grid.fire_intensity)

        # Transition exhausted cells to BURNED_OUT
        exhausted = burning_mask & (
            (grid.fuel_load <= 0.02) | (grid.fire_intensity < self.min_active_intensity)
        )
        grid.fire_state = np.where(exhausted, int(CellState.BURNED_OUT), grid.fire_state)
        grid.fire_intensity = np.where(exhausted, 0.0, grid.fire_intensity)

        return int(np.sum(exhausted))
