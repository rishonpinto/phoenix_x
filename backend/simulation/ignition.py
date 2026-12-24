"""Ignition point validation and initialisation on the 64x64 grid."""

from typing import Dict, List, Tuple
from environment.cell import CellState
from environment.grid import EnvironmentGrid


class IgnitionManager:
    """Manages initial and secondary fire ignition points."""

    @staticmethod
    def ignite_cells(
        grid: EnvironmentGrid,
        points: List[Tuple[int, int]],
        initial_intensity: float = 0.65,
    ) -> Dict[str, List[Tuple[int, int]]]:
        """Ignite valid unburned fuel cells and report ignited vs skipped coordinates."""
        ignited: List[Tuple[int, int]] = []
        skipped: List[Tuple[int, int]] = []

        clamped_intensity = max(0.1, min(1.0, float(initial_intensity)))

        for row, col in points:
            if not grid.in_bounds(row, col):
                skipped.append((row, col))
                continue

            state = CellState(int(grid.fire_state[row, col]))
            if state == CellState.UNBURNED and grid.fuel_load[row, col] > 0.0:
                grid.fire_state[row, col] = int(CellState.BURNING)
                grid.fire_intensity[row, col] = clamped_intensity
                grid.burn_duration_steps[row, col] = 1
                ignited.append((row, col))
            else:
                skipped.append((row, col))

        return {"ignited": ignited, "skipped": skipped}
