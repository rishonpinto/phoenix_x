"""Executes a complete wildfire scenario under a chosen firefighting strategy."""

from typing import Any, Dict, List, Optional, Tuple

from agents.agent_manager import AgentManager
from environment.grid import EnvironmentGrid
from prediction.predictor import FireSpreadPredictor
from risk.risk_scorer import RiskScorer
from simulation.engine import WildfireSimulationEngine


class ScenarioRunner:
    """Runs an end-to-end simulation combining physics, AI risk, and multi-agent suppression."""

    def __init__(self) -> None:
        self.predictor = FireSpreadPredictor()
        self.risk_scorer = RiskScorer()

    def run_scenario(
        self,
        scenario_config: Dict[str, Any],
        strategy: str = "phoenix_x_adaptive",
        seed: int = 42,
        max_steps: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Run one deterministic episode and return final KPIs and step history."""
        grid = EnvironmentGrid(seed=seed)
        weather_cfg = scenario_config.get("weather", {})
        grid.weather.update(
            temperature_c=weather_cfg.get("temperature_c"),
            humidity_pct=weather_cfg.get("humidity_pct"),
            wind_speed_ms=weather_cfg.get("wind_speed_ms"),
            wind_direction_deg=weather_cfg.get("wind_direction_deg"),
        )

        engine = WildfireSimulationEngine(grid, seed=seed)
        ignitions: List[Tuple[int, int]] = [
            (int(r), int(c)) for r, c in scenario_config.get("ignition_points", [(32, 32)])
        ]
        engine.ignite(ignitions)

        fleet_cfg = scenario_config.get("fleet", {})
        agent_manager: Optional[AgentManager] = None
        if strategy != "no_intervention":
            agent_manager = AgentManager(strategy=strategy)
            agent_manager.spawn_default_fleet(
                ground_crews=int(fleet_cfg.get("ground_crews", 3)),
                fire_engines=int(fleet_cfg.get("fire_engines", 2)),
                aerial_tankers=int(fleet_cfg.get("aerial_tankers", 1)),
            )

        steps_limit = max_steps or int(scenario_config.get("max_steps", 18))
        containment_minutes: Optional[int] = None

        for step_idx in range(1, steps_limit + 1):
            snap = engine.step()
            pred = self.predictor.predict_horizon(grid, horizon_minutes=30)
            self.risk_scorer.compute_risk_map(grid, pred["probability_map"])

            if agent_manager is not None:
                agent_manager.step(grid, step_idx)

            if snap["is_contained"]:
                containment_minutes = snap["elapsed_minutes"]
                break

        final_snap = engine.get_metrics_snapshot()
        if final_snap["burning_cells"] == 0 and containment_minutes is None:
            containment_minutes = final_snap["elapsed_minutes"]

        fleet_summary = (
            agent_manager.get_fleet_summary()
            if agent_manager is not None
            else {
                "total_water_used_liters": 0.0,
                "total_travel_distance_km": 0.0,
                "suppression_success_rate": 0.0,
                "total_extinguished_cells": 0,
            }
        )

        return {
            "scenario_name": scenario_config.get("name", "Custom Scenario"),
            "strategy": strategy,
            "seed": seed,
            "steps_executed": engine.current_step,
            "containment_minutes": containment_minutes,
            "is_contained": final_snap["burning_cells"] == 0,
            "burned_cells": final_snap["total_affected_cells"],
            "burned_area_hectares": final_snap["burned_area_hectares"],
            "suppressed_cells": final_snap["suppressed_cells"],
            "resources_consumed_liters": fleet_summary["total_water_used_liters"],
            "total_travel_distance_km": fleet_summary["total_travel_distance_km"],
            "suppression_success_rate": fleet_summary["suppression_success_rate"],
            "history": engine.history,
        }
