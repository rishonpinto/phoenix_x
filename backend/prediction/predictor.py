"""Multi-horizon wildfire spread predictor with ML model and physics fallback."""

from pathlib import Path
from typing import Any, Dict, Optional
import joblib
import numpy as np

from config import get_settings
from environment.cell import CellState
from environment.grid import EnvironmentGrid
from prediction.feature_extractor import GridFeatureExtractor
from simulation.spread_model import FireSpreadModel


class FireSpreadPredictor:
    """Predicts cell-level ignition probability maps across 10m, 30m, and 60m horizons."""

    def __init__(self, model_filename: str = "spread_rf_v1.joblib") -> None:
        self.settings = get_settings()
        self.model_path: Path = self.settings.models_path / model_filename
        self._artifact: Optional[Dict[str, Any]] = None
        self._physics_fallback = FireSpreadModel()
        self.load_model()

    def load_model(self) -> bool:
        """Load the persisted local RandomForest artifact if available."""
        if self.model_path.exists():
            self._artifact = joblib.load(self.model_path)
            return True
        self._artifact = None
        return False

    @property
    def is_ml_ready(self) -> bool:
        return self._artifact is not None

    def predict_next_step_map(self, grid: EnvironmentGrid) -> tuple[np.ndarray, str]:
        """Return a 64x64 probability matrix for the next 10-minute step."""
        prob_map = np.zeros((grid.rows, grid.cols), dtype=np.float32)
        prob_map[grid.fire_state == int(CellState.BURNING)] = 1.0

        cand_r, cand_c = GridFeatureExtractor.extract_candidate_indices(grid)
        if len(cand_r) == 0:
            source = "ml_random_forest" if self.is_ml_ready else "physics_baseline"
            return prob_map, source

        if self.is_ml_ready and self._artifact is not None:
            model = self._artifact["model"]
            full_x = GridFeatureExtractor.extract_matrix(grid)
            flat_idx = cand_r * grid.cols + cand_c
            probs = model.predict_proba(full_x[flat_idx])[:, 1]
            prob_map[cand_r, cand_c] = probs.astype(np.float32)
            return prob_map, "ml_random_forest"

        # Deterministic physics fallback when no local ML model is trained yet
        burning_coords = np.argwhere(grid.fire_state == int(CellState.BURNING))
        for r_raw, c_raw in burning_coords:
            r, c = int(r_raw), int(c_raw)
            for nr, nc, dist in grid.neighbourhood.get_neighbours(r, c):
                if int(grid.fire_state[nr, nc]) != int(CellState.UNBURNED):
                    continue
                p = self._physics_fallback.compute_spread_probability(grid, r, c, nr, nc, dist)
                prob_map[nr, nc] = max(float(prob_map[nr, nc]), p)

        return prob_map, "physics_baseline"

    def predict_horizon(
        self,
        grid: EnvironmentGrid,
        horizon_minutes: int = 30,
    ) -> Dict[str, Any]:
        """Estimate spread probabilities over 10, 30, or 60-minute horizons."""
        steps = max(1, horizon_minutes // self.settings.simulation_step_minutes)
        base_map, source = self.predict_next_step_map(grid)

        # Compound probability across horizon steps for unburned cells
        unburned = grid.fire_state == int(CellState.UNBURNED)
        horizon_map = base_map.copy()
        if steps > 1:
            horizon_map[unburned] = 1.0 - np.power(1.0 - base_map[unburned], min(steps, 6))

        high_prob_cells = int(np.sum((horizon_map >= 0.5) & unburned))
        confidence_mean = float(np.mean(horizon_map[horizon_map > 0.0])) if np.any(horizon_map > 0.0) else 0.0

        return {
            "horizon_minutes": horizon_minutes,
            "steps_ahead": steps,
            "prediction_source": source,
            "model_version": self._artifact["model_version"] if self._artifact else "physics_v1",
            "high_probability_cells": high_prob_cells,
            "confidence_mean": round(confidence_mean, 4),
            "probability_map": horizon_map,
        }
