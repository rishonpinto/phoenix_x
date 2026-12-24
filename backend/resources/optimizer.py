"""Recommends optimal firefighting unit deployment based on fire severity."""

from typing import Any, Dict
import numpy as np

from environment.cell import CellState
from environment.grid import EnvironmentGrid


class ResourceOptimizer:
    """Computes recommended fleet sizing and water budget for current fire conditions."""

    @staticmethod
    def recommend_allocation(grid: EnvironmentGrid) -> Dict[str, Any]:
        """Estimate required crews, engines, and tankers from active fire & risk."""
        burning_cells = int(np.sum(grid.fire_state == int(CellState.BURNING)))
        high_risk_cells = int(np.sum(grid.risk_score >= 0.65))
        mean_intensity = (
            float(np.mean(grid.fire_intensity[grid.fire_state == int(CellState.BURNING)]))
            if burning_cells > 0
            else 0.0
        )

        severity_index = burning_cells + (0.4 * high_risk_cells) + (10.0 * mean_intensity)

        rec_ground = max(1, min(10, int(round(severity_index / 8.0)) + 1))
        rec_engines = max(1, min(6, int(round(severity_index / 14.0)) + 1))
        rec_aerial = 0 if severity_index < 12.0 else min(4, int(round(severity_index / 25.0)) + 1)
        est_water_liters = round((burning_cells * 1200.0) + (high_risk_cells * 300.0), 1)

        return {
            "burning_cells": burning_cells,
            "high_risk_cells": high_risk_cells,
            "severity_index": round(severity_index, 2),
            "recommended_fleet": {
                "ground_crews": rec_ground,
                "fire_engines": rec_engines,
                "aerial_tankers": rec_aerial,
            },
            "estimated_water_required_liters": est_water_liters,
        }
