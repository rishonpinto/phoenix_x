"""Computes cell-level composite wildfire risk scores in [0.0, 1.0]."""

from typing import Any, Dict, Optional
import numpy as np

from environment.cell import CellState
from environment.grid import EnvironmentGrid


class RiskScorer:
    """Combines predicted spread probability, fuel load, slope, and dryness into risk."""

    def compute_risk_map(
        self,
        grid: EnvironmentGrid,
        spread_probability_map: Optional[np.ndarray] = None,
    ) -> Dict[str, Any]:
        """Update grid.risk_score in place and return summary statistics."""
        prob = (
            spread_probability_map
            if spread_probability_map is not None
            else (grid.fire_state == int(CellState.BURNING)).astype(np.float32)
        )

        fuel_norm = np.clip(grid.fuel_load, 0.0, 1.0)
        slope_norm = np.clip(grid.slope / 45.0, 0.0, 1.0)
        dryness_norm = np.clip(1.0 - grid.fuel_moisture, 0.0, 1.0)

        composite = (
            0.55 * prob
            + 0.20 * fuel_norm
            + 0.15 * dryness_norm
            + 0.10 * slope_norm
        )

        # Non-fuel, burned-out, and suppressed cells carry zero active risk
        inactive = np.isin(
            grid.fire_state,
            [int(CellState.NON_FUEL), int(CellState.BURNED_OUT), int(CellState.SUPPRESSED)],
        )
        composite = np.where(inactive, 0.0, np.clip(composite, 0.0, 1.0)).astype(np.float32)
        grid.risk_score = composite

        active_vals = composite[~inactive]
        mean_risk = float(np.mean(active_vals)) if active_vals.size > 0 else 0.0
        max_risk = float(np.max(active_vals)) if active_vals.size > 0 else 0.0
        high_risk_count = int(np.sum(composite >= 0.65))

        return {
            "mean_risk": round(mean_risk, 4),
            "max_risk": round(max_risk, 4),
            "high_risk_cell_count": high_risk_count,
            "risk_map": composite,
        }
