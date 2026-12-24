"""AI spread prediction, offline model training, and risk priority endpoints."""

from typing import Any, Dict
from fastapi import APIRouter
from pydantic import BaseModel, Field

from analytics.explainability import DecisionExplainer
from api.state import runtime
from prediction.model_trainer import SpreadModelTrainer
from risk.priority_zones import PriorityZoneRanker

router = APIRouter()


class TrainRequest(BaseModel):
    episodes: int = Field(default=3, ge=1, le=20)
    steps_per_episode: int = Field(default=10, ge=3, le=30)
    seed: int = 42


@router.post("/train")
def train_offline_model(req: TrainRequest) -> Dict[str, Any]:
    trainer = SpreadModelTrainer()
    result = trainer.train_and_save(
        episodes=req.episodes,
        steps_per_episode=req.steps_per_episode,
        seed=req.seed,
    )
    runtime.predictor.load_model()
    return result


@router.get("/forecast")
def get_spread_forecast(horizon_minutes: int = 30, top_k: int = 10) -> Dict[str, Any]:
    pred = runtime.predictor.predict_horizon(runtime.grid, horizon_minutes=horizon_minutes)
    risk = runtime.risk_scorer.compute_risk_map(runtime.grid, pred["probability_map"])
    zones = PriorityZoneRanker.get_top_priority_cells(runtime.grid, top_k=top_k)

    return {
        "horizon_minutes": pred["horizon_minutes"],
        "prediction_source": pred["prediction_source"],
        "model_version": pred["model_version"],
        "high_probability_cells": pred["high_probability_cells"],
        "confidence_mean": pred["confidence_mean"],
        "risk_summary": {
            "mean_risk": risk["mean_risk"],
            "max_risk": risk["max_risk"],
            "high_risk_cell_count": risk["high_risk_cell_count"],
        },
        "priority_zones": zones,
    }


@router.get("/explain/{row}/{col}")
def explain_cell(row: int, col: int) -> Dict[str, Any]:
    return DecisionExplainer.explain_cell_risk(runtime.grid, row, col)
