"""Predefined wildfire scenarios, single-run execution, and strategy benchmarking."""

from scenarios.presets import SCENARIO_PRESETS, get_preset
from scenarios.runner import ScenarioRunner
from scenarios.benchmark import StrategyBenchmark

__all__ = [
    "SCENARIO_PRESETS",
    "get_preset",
    "ScenarioRunner",
    "StrategyBenchmark",
]
