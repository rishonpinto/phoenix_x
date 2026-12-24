"""Identifies and ranks top high-risk containment targets on the 64x64 grid."""

from typing import Any, Dict, List
import numpy as np

from environment.cell import CellState
from environment.grid import EnvironmentGrid


class PriorityZoneRanker:
    """Ranks burning and high-risk frontier cells for firefighting dispatch."""

    @staticmethod
    def get_top_priority_cells(
        grid: EnvironmentGrid,
        top_k: int = 10,
        min_risk: float = 0.45,
    ) -> List[Dict[str, Any]]:
        """Return the top-k highest-risk active or threatened cells."""
        eligible = np.isin(
            grid.fire_state, [int(CellState.BURNING), int(CellState.UNBURNED)]
        ) & (grid.risk_score >= min_risk)

        coords = np.argwhere(eligible)
        if coords.size == 0:
            return []

        scores = grid.risk_score[coords[:, 0], coords[:, 1]]
        order = np.argsort(scores)[::-1][:top_k]

        zones: List[Dict[str, Any]] = []
        for rank, idx in enumerate(order, start=1):
            r, c = int(coords[idx, 0]), int(coords[idx, 1])
            state = CellState(int(grid.fire_state[r, c]))
            zones.append(
                {
                    "rank": rank,
                    "row": r,
                    "col": c,
                    "risk_score": round(float(grid.risk_score[r, c]), 4),
                    "fire_state": state.name.lower(),
                    "fire_intensity": round(float(grid.fire_intensity[r, c]), 3),
                    "fuel_load": round(float(grid.fuel_load[r, c]), 3),
                }
            )
        return zones

