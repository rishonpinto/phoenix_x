"""Computes operational KPIs and strategy improvement deltas."""

from typing import Any, Dict, List
import numpy as np


class PerformanceAnalytics:
    """Evaluates wildfire containment efficiency, resource usage, and area saved."""

    @staticmethod
    def summarize_run(run_result: Dict[str, Any]) -> Dict[str, Any]:
        """Extract key operational metrics from a ScenarioRunner output."""
        history: List[Dict[str, Any]] = run_result.get("history", [])
        peak_burning = max((h.get("burning_cells", 0) for h in history), default=0)
        peak_intensity = max((h.get("total_intensity", 0.0) for h in history), default=0.0)

        burned_ha = float(run_result.get("burned_area_hectares", 0.0))
        water_l = float(run_result.get("resources_consumed_liters", 0.0))
        suppressed = int(run_result.get("suppressed_cells", 0))

        water_per_suppressed = (
            round(water_l / suppressed, 1) if suppressed > 0 else 0.0
        )

        return {
            "scenario_name": run_result.get("scenario_name"),
            "strategy": run_result.get("strategy"),
            "is_contained": bool(run_result.get("is_contained", False)),
            "containment_minutes": run_result.get("containment_minutes"),
            "burned_area_hectares": round(burned_ha, 2),
            "peak_burning_cells": int(peak_burning),
            "peak_total_intensity": round(float(peak_intensity), 3),
            "suppressed_cells": suppressed,
            "resources_consumed_liters": round(water_l, 1),
            "water_liters_per_suppressed_cell": water_per_suppressed,
            "suppression_success_rate": run_result.get("suppression_success_rate", 0.0),
        }

    @staticmethod
    def compute_benchmark_gains(benchmark_result: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate burned-area reduction of PHOENIX X adaptive vs baselines."""
        comp = benchmark_result.get("comparison", {})
        adaptive = comp.get("phoenix_x_adaptive")
        reactive = comp.get("reactive_nearest")
        no_int = comp.get("no_intervention")

        gains: Dict[str, Any] = {
            "preset": benchmark_result.get("preset"),
            "best_strategy": benchmark_result.get("best_strategy_by_burned_area"),
        }

        if adaptive and no_int and no_int["mean_burned_hectares"] > 0:
            saved = no_int["mean_burned_hectares"] - adaptive["mean_burned_hectares"]
            pct = (saved / no_int["mean_burned_hectares"]) * 100.0
            gains["hectares_saved_vs_no_intervention"] = round(saved, 2)
            gains["reduction_pct_vs_no_intervention"] = round(pct, 2)

        if adaptive and reactive and reactive["mean_burned_hectares"] > 0:
            saved_r = reactive["mean_burned_hectares"] - adaptive["mean_burned_hectares"]
            pct_r = (saved_r / reactive["mean_burned_hectares"]) * 100.0
            gains["hectares_saved_vs_reactive"] = round(saved_r, 2)
            gains["reduction_pct_vs_reactive"] = round(pct_r, 2)

        return gains
