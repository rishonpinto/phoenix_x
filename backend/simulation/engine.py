"""Deterministic 10-minute step wildfire simulation engine for the 64x64 grid."""

from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from environment.cell import CellState
from environment.grid import EnvironmentGrid
from simulation.ignition import IgnitionManager
from simulation.intensity import FireIntensityModel
from simulation.spread_model import FireSpreadModel
from simulation.suppression import SuppressionHandler


class WildfireSimulationEngine:
    """Runs step-by-step physics-based wildfire propagation on a 64x64 grid."""

    def __init__(
        self,
        grid: EnvironmentGrid,
        seed: int = 42,
        step_minutes: int = 10,
    ) -> None:
        self.grid = grid
        self.seed = seed
        self.step_minutes = step_minutes
        self.rng = np.random.default_rng(seed)

        self.spread_model = FireSpreadModel()
        self.intensity_model = FireIntensityModel()
        self.suppression = SuppressionHandler()

        self.current_step: int = 0
        self.history: List[Dict[str, Any]] = []

    def ignite(
        self, points: List[Tuple[int, int]], initial_intensity: float = 0.65
    ) -> Dict[str, List[Tuple[int, int]]]:
        """Set initial ignition points and record step 0 snapshot."""
        result = IgnitionManager.ignite_cells(self.grid, points, initial_intensity)
        if not self.history:
            self.history.append(self.get_metrics_snapshot())
        return result

    def step(self) -> Dict[str, Any]:
        """Advance the wildfire simulation by one 10-minute interval."""
        self.current_step += 1

        burning_coords = np.argwhere(self.grid.fire_state == int(CellState.BURNING))
        newly_ignited: List[Tuple[int, int, float]] = []

        # 1. Evaluate spread from all currently burning cells to unburned neighbours
        for r_raw, c_raw in burning_coords:
            r, c = int(r_raw), int(c_raw)
            for nr, nc, dist in self.grid.neighbourhood.get_neighbours(r, c):
                if int(self.grid.fire_state[nr, nc]) != int(CellState.UNBURNED):
                    continue
                prob = self.spread_model.compute_spread_probability(
                    self.grid, r, c, nr, nc, dist
                )
                if prob > 0.0 and self.rng.random() < prob:
                    init_intensity = max(0.35, min(1.0, prob * 1.15))
                    newly_ignited.append((nr, nc, init_intensity))

        # 2. Update existing burning cells (fuel consumption & burnout)
        burned_out_this_step = self.intensity_model.update_burning_cells(self.grid)

        # 3. Apply new ignitions simultaneously
        new_ignition_count = 0
        for nr, nc, intensity in newly_ignited:
            if int(self.grid.fire_state[nr, nc]) == int(CellState.UNBURNED):
                self.grid.fire_state[nr, nc] = int(CellState.BURNING)
                self.grid.fire_intensity[nr, nc] = intensity
                self.grid.burn_duration_steps[nr, nc] = 1
                new_ignition_count += 1

        snapshot = self.get_metrics_snapshot(
            newly_ignited=new_ignition_count,
            burned_out_this_step=burned_out_this_step,
        )
        self.history.append(snapshot)
        return snapshot

    def run(self, steps: int) -> List[Dict[str, Any]]:
        """Execute multiple consecutive 10-minute steps, stopping early if fire is out."""
        results: List[Dict[str, Any]] = []
        for _ in range(steps):
            snap = self.step()
            results.append(snap)
            if snap["is_contained"]:
                break
        return results

    def get_active_fire_cells(self) -> List[Tuple[int, int]]:
        """Return list of (row, col) coordinates currently burning."""
        coords = np.argwhere(self.grid.fire_state == int(CellState.BURNING))
        return [(int(r), int(c)) for r, c in coords]

    def get_metrics_snapshot(
        self,
        newly_ignited: int = 0,
        burned_out_this_step: int = 0,
    ) -> Dict[str, Any]:
        """Compute step-level wildfire metrics (1 cell = 100m x 100m = 1.0 hectare)."""
        burning = int(np.sum(self.grid.fire_state == int(CellState.BURNING)))
        burned_out = int(np.sum(self.grid.fire_state == int(CellState.BURNED_OUT)))
        suppressed = int(np.sum(self.grid.fire_state == int(CellState.SUPPRESSED)))
        total_affected = burning + burned_out + suppressed
        cell_hectares = (self.grid.cell_size_m ** 2) / 10_000.0

        return {
            "step": self.current_step,
            "elapsed_minutes": self.current_step * self.step_minutes,
            "burning_cells": burning,
            "burned_out_cells": burned_out,
            "suppressed_cells": suppressed,
            "newly_ignited": newly_ignited,
            "burned_out_this_step": burned_out_this_step,
            "total_affected_cells": total_affected,
            "burned_area_hectares": round(total_affected * cell_hectares, 2),
            "total_intensity": round(float(np.sum(self.grid.fire_intensity)), 3),
            "is_contained": burning == 0 and self.current_step > 0,
        }
