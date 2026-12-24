"""Scenario preset listing, execution, and multi-strategy benchmarking endpoints."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field

from analytics.metrics import PerformanceAnalytics
from scenarios.benchmark import StrategyBenchmark
from scenarios.presets import get_preset, list_presets
from scenarios.runner import ScenarioRunner

router = APIRouter()


class BenchmarkRequest(BaseModel):
    preset_key: str = "standard_wind"
    seeds: List[int] = Field(default_factory=lambda: [42])
    max_steps: Optional[int] = Field(default=12, ge=1, le=60)


@router.get("/presets")
def get_scenario_presets() -> Dict[str, Any]:
    return {"presets": list_presets()}


@router.post("/run/{preset_key}")
def run_preset_scenario(
    preset_key: str,
    strategy: str = "phoenix_x_adaptive",
    seed: int = 42,
    max_steps: Optional[int] = None,
) -> Dict[str, Any]:
    cfg = get_preset(preset_key)
    result = ScenarioRunner().run_scenario(cfg, strategy=strategy, seed=seed, max_steps=max_steps)
    return {
        "kpis": PerformanceAnalytics.summarize_run(result),
        "steps_executed": result["steps_executed"],
    }


@router.post("/benchmark")
def benchmark_strategies(req: BenchmarkRequest) -> Dict[str, Any]:
    bench = StrategyBenchmark().compare(
        preset_key=req.preset_key,
        seeds=req.seeds,
        max_steps=req.max_steps,
    )
    gains = PerformanceAnalytics.compute_benchmark_gains(bench)
    return {"benchmark": bench, "gains": gains}
