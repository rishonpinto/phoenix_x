"""Extracts cell-level spatial, terrain, fuel, weather, and fire-neighbour features."""

from typing import List, Tuple
import numpy as np
from scipy.ndimage import convolve

from environment.cell import CellState
from environment.grid import EnvironmentGrid

FEATURE_NAMES: List[str] = [
    "elevation",
    "slope",
    "fuel_load",
    "fuel_moisture",
    "temperature_c",
    "humidity_pct",
    "wind_speed_ms",
    "wind_dir_sin",
    "wind_dir_cos",
    "burning_neighbours",
    "max_neighbour_intensity",
]

_NEIGHBOUR_KERNEL = np.array(
    [[1, 1, 1], [1, 0, 1], [1, 1, 1]],
    dtype=np.float32,
)


class GridFeatureExtractor:
    """Converts a 64x64 EnvironmentGrid state into a (4096, N) ML feature matrix."""

    @staticmethod
    def extract_matrix(grid: EnvironmentGrid) -> np.ndarray:
        """Return feature matrix of shape (rows * cols, len(FEATURE_NAMES))."""
        rows, cols = grid.rows, grid.cols
        burning_mask = (grid.fire_state == int(CellState.BURNING)).astype(np.float32)
        burning_neighbours = convolve(burning_mask, _NEIGHBOUR_KERNEL, mode="constant", cval=0.0)

        # Approximate local max burning intensity via 3x3 neighbourhood
        padded_int = np.pad(grid.fire_intensity, 1, mode="constant", constant_values=0.0)
        max_neighbour_int = np.zeros((rows, cols), dtype=np.float32)
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                shifted = padded_int[1 + dr : 1 + dr + rows, 1 + dc : 1 + dc + cols]
                max_neighbour_int = np.maximum(max_neighbour_int, shifted)

        wind_rad = np.deg2rad(grid.weather.wind_direction_deg)
        shape = (rows, cols)

        features = np.stack(
            [
                grid.elevation,
                grid.slope,
                grid.fuel_load,
                grid.fuel_moisture,
                np.full(shape, grid.weather.temperature_c, dtype=np.float32),
                np.full(shape, grid.weather.humidity_pct, dtype=np.float32),
                np.full(shape, grid.weather.wind_speed_ms, dtype=np.float32),
                np.full(shape, np.sin(wind_rad), dtype=np.float32),
                np.full(shape, np.cos(wind_rad), dtype=np.float32),
                burning_neighbours,
                max_neighbour_int,
            ],
            axis=-1,
        )
        return features.reshape(-1, len(FEATURE_NAMES))

    @staticmethod
    def extract_candidate_indices(grid: EnvironmentGrid) -> Tuple[np.ndarray, np.ndarray]:
        """Return (rows, cols) of unburned cells adjacent to at least one burning cell."""
        burning_mask = (grid.fire_state == int(CellState.BURNING)).astype(np.int8)
        adj_count = convolve(burning_mask, _NEIGHBOUR_KERNEL, mode="constant", cval=0)
        candidates = (grid.fire_state == int(CellState.UNBURNED)) & (adj_count > 0)
        coords = np.argwhere(candidates)
        return coords[:, 0], coords[:, 1]
