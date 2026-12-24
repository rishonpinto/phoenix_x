"""Multi-seed strategy comparison (PHOENIX X adaptive vs reactive vs no intervention)."""

from typing import Any, Dict, List, Optional
import numpy as np

from scenarios.presets import get_preset
from scenarios.runner import ScenarioRunner


class StrategyBenchmark:
    """Benchmarks multiple firefighting strategies under identical seeds and weather."""

    DEFAULT_STRATEGIES = ["phoenix_x_adaptive", "reactive_nearest", "no_intervention"]

    def __init__(self) -> None:
        self.runner = ScenarioRunner()

    def compare(
        self,
        preset_key: str = "standard_wind",
        strategies: Optional[List[str]] = None,
        seeds: Optional[List[int]] = None,
        max_steps: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Run all strategies across identical seeds and compute aggregate KPIs."""
        scenario_cfg = get_preset(preset_key)
        strategy_list = strategies or list(self.DEFAULT_STRATEGIES)
        seed_list = seeds or [42, 101]

        per_strategy: Dict[str, Any] = {}
        for strat in strategy_list:
            runs = [
                self.runner.run_scenario(
                    scenario_config=scenario_cfg,
                    strategy=strat,
                    seed=s,
                    max_steps=max_steps,
                )
                for s in seed_list
            ]
            burned = [r["burned_area_hectares"] for r in runs]
            water = [r["resources_consumed_liters"] for r in runs]
            contained_rate = sum(1 for r in runs if r["is_contained"]) / len(runs)

            per_strategy[strat] = {
                "mean_burned_hectares": round(float(np.mean(burned)), 2),
                "mean_water_liters": round(float(np.mean(water)), 1),
                "containment_rate": round(contained_rate, 3),
                "runs": [
                    {
                        "seed": r["seed"],
                        "burned_area_hectares": r["burned_area_hectares"],
                        "containment_minutes": r["containment_minutes"],
                        "is_contained": r["is_contained"],
                        "resources_consumed_liters": r["resources_consumed_liters"],
                    }
                    for r in runs
                ],
            }

        best_strategy = min(
            per_strategy.keys(),
            key=lambda k: per_strategy[k]["mean_burned_hectares"],
        )

        return {
            "preset": preset_key,
            "scenario_name": scenario_cfg["name"],
            "seeds": seed_list,
            "best_strategy_by_burned_area": best_strategy,
            "comparison": per_strategy,
        }
