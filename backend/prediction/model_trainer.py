"""Offline RandomForest trainer for next-step wildfire ignition probability."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List
import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import train_test_split

from config import get_settings
from core.logger import get_logger
from environment.cell import CellState
from environment.grid import EnvironmentGrid
from prediction.feature_extractor import FEATURE_NAMES, GridFeatureExtractor
from simulation.engine import WildfireSimulationEngine

logger = get_logger(__name__)


class SpreadModelTrainer:
    """Generates local training episodes from the physics engine and fits a RandomForest."""

    def __init__(self, model_filename: str = "spread_rf_v1.joblib") -> None:
        self.settings = get_settings()
        self.model_path: Path = self.settings.models_path / model_filename

    def generate_training_data(
        self,
        episodes: int = 3,
        steps_per_episode: int = 12,
        base_seed: int = 42,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Collect (X, y) samples for unburned cells adjacent to active fire."""
        x_batches: List[np.ndarray] = []
        y_batches: List[np.ndarray] = []

        for ep in range(episodes):
            seed = base_seed + ep * 17
            grid = EnvironmentGrid(seed=seed)
            grid.weather.update(
                wind_speed_ms=4.0 + (ep * 2.5),
                wind_direction_deg=(ep * 90.0) % 360.0,
            )
            engine = WildfireSimulationEngine(grid, seed=seed)
            engine.ignite([(32, 32), (30, 31)])

            for _ in range(steps_per_episode):
                cand_r, cand_c = GridFeatureExtractor.extract_candidate_indices(grid)
                if len(cand_r) == 0:
                    break

                full_x = GridFeatureExtractor.extract_matrix(grid)
                flat_idx = cand_r * grid.cols + cand_c
                step_x = full_x[flat_idx]

                engine.step()
                step_y = (grid.fire_state[cand_r, cand_c] == int(CellState.BURNING)).astype(
                    np.int8
                )

                x_batches.append(step_x)
                y_batches.append(step_y)

        if not x_batches:
            raise RuntimeError("No training samples collected from simulation episodes.")

        return np.vstack(x_batches), np.concatenate(y_batches)

    def train_and_save(
        self,
        episodes: int = 3,
        steps_per_episode: int = 12,
        seed: int = 42,
    ) -> Dict[str, Any]:
        """Train an offline RandomForestClassifier and persist it via joblib."""
        X, y = self.generate_training_data(
            episodes=episodes,
            steps_per_episode=steps_per_episode,
            base_seed=seed,
        )

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.25, random_state=seed, stratify=y if len(np.unique(y)) > 1 else None
        )

        model = RandomForestClassifier(
            n_estimators=60,
            max_depth=10,
            min_samples_leaf=3,
            random_state=seed,
            n_jobs=-1,
        )
        model.fit(X_train, y_train)

        preds = model.predict(X_test)
        acc = float(accuracy_score(y_test, preds))
        auc = (
            float(roc_auc_score(y_test, model.predict_proba(X_test)[:, 1]))
            if len(np.unique(y_test)) > 1
            else 0.5
        )

        artifact = {
            "model": model,
            "feature_names": FEATURE_NAMES,
            "model_version": "rf_v1",
            "trained_at": datetime.now(timezone.utc).isoformat(),
            "sample_count": int(len(y)),
            "metrics": {"accuracy": round(acc, 4), "roc_auc": round(auc, 4)},
        }
        self.model_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(artifact, self.model_path)
        logger.info("Saved offline spread model to %s (acc=%.4f, auc=%.4f)", self.model_path, acc, auc)

        return {
            "model_path": str(self.model_path),
            "model_version": artifact["model_version"],
            "sample_count": artifact["sample_count"],
            "metrics": artifact["metrics"],
        }
