"""Vegetation categories, fuel load proxies, and fuel moisture defaults."""

from typing import Dict, Tuple
import numpy as np


VEGETATION_CATALOG: Dict[int, Dict[str, float | str]] = {
    0: {"name": "barren_water", "fuel_load": 0.0, "moisture": 0.95, "flammability": 0.0},
    1: {"name": "grassland", "fuel_load": 0.45, "moisture": 0.22, "flammability": 1.15},
    2: {"name": "shrubland", "fuel_load": 0.70, "moisture": 0.28, "flammability": 1.05},
    3: {"name": "dense_forest", "fuel_load": 1.00, "moisture": 0.35, "flammability": 0.95},
}


class VegetationModel:
    """Provides vegetation classification and documented fuel/moisture proxies."""

    @staticmethod
    def category_name(code: int) -> str:
        return str(VEGETATION_CATALOG.get(code, VEGETATION_CATALOG[1])["name"])

    @staticmethod
    def generate_default_layers(
        rows: int = 64, cols: int = 64, seed: int = 42
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Generate deterministic vegetation codes, fuel loads, and fuel moisture."""
        rng = np.random.default_rng(seed + 101)
        y, x = np.mgrid[0:rows, 0:cols]
        pattern = np.sin(x / 9.0) * np.cos(y / 11.0) + rng.normal(0.0, 0.25, (rows, cols))

        veg_code = np.ones((rows, cols), dtype=np.int8)
        veg_code[pattern > 0.35] = 3  # dense forest
        veg_code[(pattern >= -0.15) & (pattern <= 0.35)] = 2  # shrubland
        veg_code[pattern < -0.75] = 0  # barren/water firebreak

        fuel_load = np.zeros((rows, cols), dtype=np.float32)
        fuel_moisture = np.zeros((rows, cols), dtype=np.float32)
        for code, props in VEGETATION_CATALOG.items():
            mask = veg_code == code
            fuel_load[mask] = float(props["fuel_load"])
            fuel_moisture[mask] = float(props["moisture"])

        return veg_code, fuel_load, fuel_moisture
