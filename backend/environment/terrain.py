"""Terrain elevation, slope (degrees), and aspect (degrees) calculations."""

from typing import Tuple
import numpy as np


class TerrainModel:
    """Generates or computes terrain derivatives from an elevation matrix."""

    @staticmethod
    def compute_slope_and_aspect(
        elevation: np.ndarray, cell_size_m: float = 100.0
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Compute slope (0-90 deg) and aspect (0-360 deg) using central gradients."""
        dz_dy, dz_dx = np.gradient(elevation, cell_size_m)
        slope_rad = np.arctan(np.hypot(dz_dx, dz_dy))
        slope_deg = np.rad2deg(slope_rad)
        aspect_deg = (np.rad2deg(np.arctan2(dz_dx, -dz_dy)) + 360.0) % 360.0
        return slope_deg.astype(np.float32), aspect_deg.astype(np.float32)

    @staticmethod
    def generate_default_elevation(
        rows: int = 64, cols: int = 64, seed: int = 42
    ) -> np.ndarray:
        """Create a deterministic, realistic synthetic hill/ridge terrain when no DEM is provided."""
        rng = np.random.default_rng(seed)
        y, x = np.mgrid[0:rows, 0:cols]
        ridge_1 = 420.0 * np.exp(-(((x - 22) ** 2 + (y - 24) ** 2) / 320.0))
        ridge_2 = 350.0 * np.exp(-(((x - 46) ** 2 + (y - 42) ** 2) / 280.0))
        slope_trend = 3.5 * x + 2.0 * y
        noise = rng.normal(0.0, 6.0, size=(rows, cols))
        elevation = 200.0 + ridge_1 + ridge_2 + slope_trend + noise
        return np.clip(elevation, 0.0, 4000.0).astype(np.float32)
