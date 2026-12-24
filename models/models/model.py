"""Spread prediction model: a small logistic regression written with numpy.

Predicts whether a chunk that is not burning will catch fire in the next hour.
It is trained on simulated fires from spread.py, so it learns the simulator,
not real fires. Validate it on real fire records before any real use.
"""
import pickle
from pathlib import Path

import h5py
import numpy as np

MODELS_DIR = Path(__file__).resolve().parent
TRAINED_DIR = MODELS_DIR / "trained_models"
CHECKPOINT_DIR = MODELS_DIR / "checkpoints"
WEIGHTS_DIR = MODELS_DIR / "weights"

FEATURE_NAMES = ["burning_neighbours", "downwind_burning", "upwind_burning",
                 "spread_rate_norm", "moisture_norm", "slope_norm"]
DIRS = {"N": (-1, 0), "S": (1, 0), "E": (0, 1), "W": (0, -1)}
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}


def chunk_features(burning, cell, rows, cols, wind, rate_kmh, moisture_pct, slope_deg):
    """Turn one chunk and its surroundings into model inputs (same order every time)."""
    r, c = cell
    burning_neighbours = 0
    for dr, dc in DIRS.values():
        nr, nc = r + dr, c + dc
        if 0 <= nr < rows and 0 <= nc < cols and (nr, nc) in burning:
            burning_neighbours += 1
    down = (r + DIRS[wind][0], c + DIRS[wind][1])
    up = (r + DIRS[OPPOSITE[wind]][0], c + DIRS[OPPOSITE[wind]][1])
    return [
        burning_neighbours,
        1.0 if down in burning else 0.0,
        1.0 if up in burning else 0.0,
        rate_kmh / 5.0,
        moisture_pct / 30.0,
        slope_deg / 30.0,
    ]


class LogisticSpreadModel:
    def __init__(self):
        self.w = np.zeros(len(FEATURE_NAMES))
        self.b = 0.0
        self.mean = np.zeros(len(FEATURE_NAMES))
        self.std = np.ones(len(FEATURE_NAMES))

    def _normalise(self, X):
        return (X - self.mean) / self.std

    def predict_proba(self, X):
        X = np.atleast_2d(np.asarray(X, dtype=float))
        z = self._normalise(X) @ self.w + self.b
        return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))

    def fit(self, X, y, epochs=300, lr=0.1, l2=1e-3):
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float)
        self.mean = X.mean(axis=0)
        self.std = X.std(axis=0) + 1e-9
        Xn = self._normalise(X)
        for _ in range(epochs):
            p = 1.0 / (1.0 + np.exp(-np.clip(Xn @ self.w + self.b, -30, 30)))
            err = p - y
            self.w -= lr * (Xn.T @ err / len(y) + l2 * self.w)
            self.b -= lr * err.mean()
        return self


def save_weights_h5(model, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with h5py.File(path, "w") as f:
        f.create_dataset("w", data=model.w)
        f.create_dataset("b", data=np.array([model.b]))
        f.create_dataset("mean", data=model.mean)
        f.create_dataset("std", data=model.std)
        f.attrs["features"] = ",".join(FEATURE_NAMES)


def load_weights_h5(path):
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run: python models/train_model.py")
    model = LogisticSpreadModel()
    with h5py.File(path, "r") as f:
        model.w = np.array(f["w"])
        model.b = float(np.array(f["b"])[0])
        model.mean = np.array(f["mean"])
        model.std = np.array(f["std"])
    return model


def save_pickle(obj, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump(obj, f)


def load_pickle(path):
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run: python models/train_model.py")
    with open(path, "rb") as f:
        return pickle.load(f)
