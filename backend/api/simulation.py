"""Interactive wildfire simulation and multi-agent control endpoints."""

from typing import Any, Dict, List, Optional, Tuple
from fastapi import APIRouter
from pydantic import BaseModel, Field

from api.state import runtime
from resources.optimizer import ResourceOptimizer

router = APIRouter()


class InitSimulationRequest(BaseModel):
    seed: int = 42
    strategy: str = "phoenix_x_adaptive"
    spawn_fleet: bool = True
    ignition_points: List[Tuple[int, int]] = Field(default_factory=lambda: [(32, 32)])
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    wind_speed_ms: Optional[float] = None
    wind_direction_deg: Optional[float] = None


class StepRequest(BaseModel):
    steps: int = Field(default=1, ge=1, le=60)


@router.post("/init")
def init_simulation(req: InitSimulationRequest) -> Dict[str, Any]:
    runtime.reset(seed=req.seed, strategy=req.strategy, spawn_fleet=req.spawn_fleet)
    runtime.grid.weather.update(
        temperature_c=req.temperature_c,
        humidity_pct=req.humidity_pct,
        wind_speed_ms=req.wind_speed_ms,
        wind_direction_deg=req.wind_direction_deg,
    )
    ignition_result = runtime.engine.ignite(req.ignition_points)
    return {
        "message": "Simulation initialised.",
        "ignition": ignition_result,
        "grid_summary": runtime.grid.get_summary(),
    }


@router.post("/step")
def step_simulation(req: StepRequest) -> Dict[str, Any]:
    snapshots = []
    for _ in range(req.steps):
        snap = runtime.engine.step()
        pred = runtime.predictor.predict_horizon(runtime.grid, horizon_minutes=30)
        runtime.risk_scorer.compute_risk_map(runtime.grid, pred["probability_map"])
        if runtime.agent_manager is not None:
            runtime.agent_manager.step(runtime.grid, runtime.engine.current_step)
        snapshots.append(snap)
        if snap["is_contained"]:
            break

    return {
        "steps_executed": len(snapshots),
        "latest_snapshot": snapshots[-1],
        "fleet": runtime.agent_manager.get_fleet_summary() if runtime.agent_manager else None,
        "resource_recommendation": ResourceOptimizer.recommend_allocation(runtime.grid),
    }


@router.get("/state")
def get_simulation_state() -> Dict[str, Any]:
    return {
        "metrics": runtime.engine.get_metrics_snapshot(),
        "grid_summary": runtime.grid.get_summary(),
        "fleet": runtime.agent_manager.get_fleet_summary() if runtime.agent_manager else None,
    }
