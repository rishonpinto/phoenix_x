"""Firefighting suppression actions (water/retardant drops and firebreaks)."""

from typing import Any, Dict
from environment.cell import CellState
from environment.grid import EnvironmentGrid


class SuppressionHandler:
    """Applies suppression actions from ground crews, engines, or aerial units."""

    @staticmethod
    def apply_suppression(
        grid: EnvironmentGrid,
        row: int,
        col: int,
        water_liters: float = 500.0,
        effectiveness: float = 0.6,
    ) -> Dict[str, Any]:
        """Reduce fire intensity or extinguish a burning cell; wet unburned cells."""
        if not grid.in_bounds(row, col):
            return {"success": False, "reason": "out_of_bounds"}

        state = CellState(int(grid.fire_state[row, col]))
        power = max(0.05, min(1.0, (water_liters / 1000.0) * effectiveness))

        if state == CellState.BURNING:
            new_intensity = max(0.0, float(grid.fire_intensity[row, col]) - power)
            grid.fire_intensity[row, col] = new_intensity
            if new_intensity <= 0.12:
                grid.fire_state[row, col] = int(CellState.SUPPRESSED)
                grid.fire_intensity[row, col] = 0.0
                grid.fuel_moisture[row, col] = min(1.0, float(grid.fuel_moisture[row, col]) + 0.35)
                return {"success": True, "outcome": "extinguished", "row": row, "col": col}
            return {
                "success": True,
                "outcome": "intensity_reduced",
                "remaining_intensity": round(new_intensity, 3),
                "row": row,
                "col": col,
            }

        if state == CellState.UNBURNED:
            # Pre-wetting / retardant line increases fuel moisture
            grid.fuel_moisture[row, col] = min(
                0.98, float(grid.fuel_moisture[row, col]) + (0.4 * power)
            )
            return {"success": True, "outcome": "pre_wetted", "row": row, "col": col}

        return {"success": False, "outcome": "no_effect", "state": state.name.lower()}

    @staticmethod
    def construct_firebreak(grid: EnvironmentGrid, row: int, col: int) -> bool:
        """Clear fuel from an unburned cell to establish a containment fireline."""
        if not grid.in_bounds(row, col):
            return False
        if CellState(int(grid.fire_state[row, col])) == CellState.UNBURNED:
            grid.fuel_load[row, col] = 0.0
            grid.fire_state[row, col] = int(CellState.NON_FUEL)
            return True
        return False

