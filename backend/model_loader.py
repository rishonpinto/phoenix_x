"""Load trained ML models once at backend startup without config.py collisions."""

import importlib.util
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np
import torch

from core.logger import get_logger

logger = get_logger(__name__)

# Points to phoenix_x/
BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"

# Nested standalone spread-model project: phoenix_x/models/models/
SPREAD_CODE_PATH = MODELS_DIR / "models" / "model.py"
SPREAD_H5_CANDIDATES = [
    MODELS_DIR / "models" / "trained_models" / "spread_model.h5",
    MODELS_DIR / "models" / "weights" / "spread_weights.h5",
]

_SPREAD_MODULE: Optional[Any] = None


def _import_spread_module() -> Any:
    """Import phoenix_x/models/models/model.py directly to avoid colliding with backend/config.py."""
    global _SPREAD_MODULE
    if _SPREAD_MODULE is not None:
        return _SPREAD_MODULE

    if not SPREAD_CODE_PATH.exists():
        raise FileNotFoundError(f"Spread model code not found at {SPREAD_CODE_PATH}")

    module_name = "phoenix_spread_model"
    spec = importlib.util.spec_from_file_location(module_name, str(SPREAD_CODE_PATH))
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not create module spec for {SPREAD_CODE_PATH}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    _SPREAD_MODULE = module
    return module


def get_spread_module() -> Any:
    """Return the loaded spread model module (FEATURE_NAMES, DIRS, chunk_features)."""
    return _import_spread_module()


def load_models() -> Dict[str, Any]:
    """Load available trained models (and fallback demo image detector) once into memory."""
    loaded: Dict[str, Any] = {}

    # 1. Fire-spread logistic regression model (NumPy + HDF5)
    spread_path = next((p for p in SPREAD_H5_CANDIDATES if p.exists()), None)
    if spread_path is not None:
        try:
            spread_mod = _import_spread_module()
            loaded["spread"] = spread_mod.load_weights_h5(spread_path)
            logger.info("Loaded spread model from %s", spread_path)
        except Exception as exc:
            logger.exception("Failed to load spread model from %s: %s", spread_path, exc)
    else:
        logger.warning(
            "No spread HDF5 file found. Checked: %s",
            ", ".join(str(p) for p in SPREAD_H5_CANDIDATES),
        )

    # 2. Image fire/smoke detector (YOLO .pt if added, else clearly marked demo heuristic)
    detection_path = MODELS_DIR / "detection" / "fire_detection_v3.pt"
    if detection_path.exists():
        try:
            from ultralytics import YOLO

            loaded["detection"] = YOLO(str(detection_path))
            logger.info("Loaded YOLO detection model from %s", detection_path)
        except Exception as yolo_exc:
            logger.warning("YOLO load skipped (%s); trying torch.load", yolo_exc)
            try:
                model = torch.load(detection_path, map_location="cpu", weights_only=False)
                if hasattr(model, "eval"):
                    model.eval()
                loaded["detection"] = model
                logger.info("Loaded PyTorch detection model from %s", detection_path)
            except Exception as torch_exc:
                logger.exception("Failed to load %s: %s", detection_path, torch_exc)

    if "detection" not in loaded:
        loaded["detection"] = {"engine": "spectral_heuristic_demo"}
        logger.info("No .pt detection weights found; registered demo spectral heuristic.")

    return loaded


def predict_spread_grid(
    model: Any,
    burning_cells: Iterable[Tuple[int, int]],
    rows: int,
    cols: int,
    wind: str,
    rate_kmh: float,
    moisture_pct: float,
    slope_deg: float,
    top_k: int = 15,
    include_grid: bool = True,
) -> Dict[str, Any]:
    """Compute next-hour ignition probabilities for unburnt chunks in a grid."""
    spread_mod = _import_spread_module()
    wind_dir = str(wind).strip().upper()
    if wind_dir not in spread_mod.DIRS:
        raise ValueError(f"wind must be one of {sorted(spread_mod.DIRS.keys())}")

    burning_set = {
        (int(r), int(c))
        for (r, c) in burning_cells
        if 0 <= int(r) < rows and 0 <= int(c) < cols
    }

    unburnt_cells: List[Tuple[int, int]] = []
    feature_rows: List[List[float]] = []

    for r in range(rows):
        for c in range(cols):
            if (r, c) in burning_set:
                continue
            unburnt_cells.append((r, c))
            feature_rows.append(
                spread_mod.chunk_features(
                    burning_set,
                    (r, c),
                    rows,
                    cols,
                    wind_dir,
                    float(rate_kmh),
                    float(moisture_pct),
                    float(slope_deg),
                )
            )

    probability_grid: List[List[Optional[float]]] = [
        [None for _ in range(cols)] for _ in range(rows)
    ]
    ranked: List[Dict[str, Any]] = []

    if unburnt_cells:
        X = np.asarray(feature_rows, dtype=float)
        probs = model.predict_proba(X)
        for (r, c), prob in zip(unburnt_cells, probs):
            val = round(float(prob), 4)
            probability_grid[r][c] = val
            ranked.append({"row": r, "col": c, "probability": val})
        ranked.sort(key=lambda item: item["probability"], reverse=True)

    result: Dict[str, Any] = {
        "rows": rows,
        "cols": cols,
        "wind": wind_dir,
        "burning_count": len(burning_set),
        "top_risk_chunks": ranked[:top_k],
    }
    if include_grid:
        result["probability_grid"] = probability_grid
    return result
