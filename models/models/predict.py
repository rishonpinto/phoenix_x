"""Load the saved model and predict spread for a small grid.

Run from the project folder:  python models/predict.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from models.model import chunk_features, load_weights_h5, TRAINED_DIR  # noqa: E402


def predict_grid(model, burning, rows, cols, wind, rate_kmh, moisture_pct, slope_deg):
    """Return {cell: probability it catches fire next hour} for every unburnt chunk."""
    out = {}
    for r in range(rows):
        for c in range(cols):
            if (r, c) in burning:
                continue
            x = chunk_features(burning, (r, c), rows, cols, wind,
                               rate_kmh, moisture_pct, slope_deg)
            out[(r, c)] = float(model.predict_proba(x)[0])
    return out


def main():
    model = load_weights_h5(TRAINED_DIR / "spread_model.h5")
    rows = cols = 4
    burning = {(1, 1): 0}
    probs = predict_grid(model, burning, rows, cols, wind="E",
                         rate_kmh=3.0, moisture_pct=8, slope_deg=12)
    print("Fire at chunk (1,1), wind from the east, 3 km/h, moisture 8%")
    print("Chance each unburnt chunk catches fire next hour:")
    for r in range(rows):
        row = []
        for c in range(cols):
            row.append(" F  " if (r, c) in burning else f"{probs[(r, c)]:.2f} ")
        print("  " + " ".join(row))


if __name__ == "__main__":
    main()
