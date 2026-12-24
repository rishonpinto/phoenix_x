"""Train the spread model on simulated fires and save all model files.

Run from the project folder:  python models/train_model.py
Creates files in models/trained_models, models/checkpoints and models/weights.
"""
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # so "spread" imports work however this is run

from spread import spread_step  # noqa: E402
from models.model import (  # noqa: E402
    LogisticSpreadModel, chunk_features, save_weights_h5, save_pickle,
    TRAINED_DIR, CHECKPOINT_DIR, WEIGHTS_DIR, FEATURE_NAMES)


def make_dataset(n_scenarios=400, size=6, seed=1):
    """Simulate random fires and record, for each unburnt chunk, whether it caught fire."""
    rng = random.Random(seed)
    X, y = [], []
    for _ in range(n_scenarios):
        rate = rng.uniform(0.3, 4.0)
        wind = rng.choice("NSEW")
        moisture = rng.uniform(5, 35)
        slope = rng.uniform(0, 30)
        cells = [(r, c) for r in range(size) for c in range(size)]
        burning = {cell: 0 for cell in rng.sample(cells, rng.randint(1, 6))}
        newly = set(spread_step(burning, size, size, rate, wind, rng))
        for cell in cells:
            if cell in burning:
                continue
            X.append(chunk_features(burning, cell, size, size, wind, rate, moisture, slope))
            y.append(1 if cell in newly else 0)
    return np.array(X), np.array(y)


def main():
    X, y = make_dataset()
    rng = np.random.default_rng(0)
    order = rng.permutation(len(y))
    split = int(0.8 * len(y))
    train, test = order[:split], order[split:]

    model = LogisticSpreadModel().fit(X[train], y[train], epochs=300)
    preds = (model.predict_proba(X[test]) >= 0.5).astype(int)
    accuracy = float((preds == y[test]).mean())
    positive_rate = float(y.mean())
    baseline = float(max(positive_rate, 1 - positive_rate))  # always guessing the majority

    metrics = {"samples": int(len(y)), "test_accuracy": round(accuracy, 3),
               "baseline_accuracy": round(baseline, 3), "features": FEATURE_NAMES}

    save_weights_h5(model, TRAINED_DIR / "spread_model.h5")
    save_weights_h5(model, WEIGHTS_DIR / "spread_weights.h5")
    save_pickle({"w": model.w, "b": model.b, "mean": model.mean, "std": model.std},
                WEIGHTS_DIR / "spread_weights.pkl")
    save_pickle({"model": model, "metrics": metrics}, CHECKPOINT_DIR / "spread_checkpoint.pkl")

    print(f"Training samples: {len(y)}")
    print(f"Test accuracy: {accuracy:.3f} (always-guess baseline: {baseline:.3f})")
    print("Saved:")
    for p in [TRAINED_DIR / "spread_model.h5", WEIGHTS_DIR / "spread_weights.h5",
              WEIGHTS_DIR / "spread_weights.pkl", CHECKPOINT_DIR / "spread_checkpoint.pkl"]:
        print("  ", p.relative_to(ROOT))


if __name__ == "__main__":
    main()
