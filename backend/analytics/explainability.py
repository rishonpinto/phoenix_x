"""Generates human-readable rationales for risk scores and agent dispatch decisions."""

from typing import Any, Dict, List
from environment.grid import EnvironmentGrid


class DecisionExplainer:
    """Produces transparent, factor-based explanations for wildfire decisions."""

    @staticmethod
    def explain_cell_risk(grid: EnvironmentGrid, row: int, col: int) -> Dict[str, Any]:
        """Break down the exact physical drivers behind a cell's risk score."""
        cell = grid.get_cell(row, col)
        factors: List[str] = []

        if cell.fire_state.name == "BURNING":
            factors.append(f"Active fire with intensity {cell.fire_intensity:.2f}.")
        if cell.fuel_load >= 0.7:
            factors.append(f"High fuel load ({cell.fuel_load:.2f}, {cell.vegetation_type}).")
        if cell.fuel_moisture <= 0.25:
            factors.append(f"Low fuel moisture ({cell.fuel_moisture:.2f}) increases ignition likelihood.")
        if cell.slope >= 15.0:
            factors.append(f"Steep terrain slope ({cell.slope:.1f} deg) accelerates uphill spread.")
        if grid.weather.wind_speed_ms >= 8.0:
            factors.append(
                f"Strong wind ({grid.weather.wind_speed_ms:.1f} m/s toward {grid.weather.wind_direction_deg:.0f} deg)."
            )

        if not factors:
            factors.append("Moderate baseline environmental risk under current weather.")

        return {
            "row": row,
            "col": col,
            "risk_score": cell.risk_score,
            "fire_state": cell.fire_state.name.lower(),
            "key_drivers": factors,
        }

    @staticmethod
    def explain_dispatch(
        agent_id: str,
        agent_type: str,
        target_row: int,
        target_col: int,
        risk_score: float,
        distance_cells: float,
        strategy: str,
    ) -> Dict[str, Any]:
        """Build an auditable rationale for why an agent was assigned to a target."""
        dist_km = round(distance_cells * 0.1, 2)
        if strategy == "phoenix_x_adaptive":
            rationale = (
                f"Assigned {agent_id} ({agent_type}) to ({target_row}, {target_col}) "
                f"due to high composite risk ({risk_score:.2f}) balanced against "
                f"{dist_km} km travel distance."
            )
        else:
            rationale = (
                f"Assigned {agent_id} ({agent_type}) to nearest active fire at "
                f"({target_row}, {target_col}), {dist_km} km away."
            )

        return {
            "agent_id": agent_id,
            "target": [target_row, target_col],
            "strategy": strategy,
            "risk_score": round(risk_score, 4),
            "distance_km": dist_km,
            "rationale": rationale,
        }
