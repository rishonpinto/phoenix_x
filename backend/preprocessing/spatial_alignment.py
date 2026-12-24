"""Spatial alignment of coordinate or grid datasets onto the 64x64 (100m) grid."""

from typing import Tuple
import numpy as np
import pandas as pd


class SpatialAligner:
    """Maps lat/lon, x/y, or raw row/col records onto a 64x64 spatial grid."""

    def __init__(self, rows: int = 64, cols: int = 64, cell_size_m: float = 100.0) -> None:
        self.rows = rows
        self.cols = cols
        self.cell_size_m = cell_size_m

    def align(self, df: pd.DataFrame) -> pd.DataFrame:
        """Ensure every record has valid integer 'row' and 'col' in [0, 63]."""
        aligned = df.copy()
        if {"row", "col"}.issubset(aligned.columns):
            aligned["row"] = np.clip(aligned["row"].astype(int), 0, self.rows - 1)
            aligned["col"] = np.clip(aligned["col"].astype(int), 0, self.cols - 1)
            return aligned

        coord_pair: Tuple[str, str] | None = None
        if {"lat", "lon"}.issubset(aligned.columns):
            coord_pair = ("lat", "lon")
        elif {"latitude", "longitude"}.issubset(aligned.columns):
            coord_pair = ("latitude", "longitude")
        elif {"y", "x"}.issubset(aligned.columns):
            coord_pair = ("y", "x")

        if coord_pair is None:
            raise ValueError(
                "Dataset must include ('row','col'), ('lat','lon'), ('latitude','longitude'), or ('x','y')."
            )

        y_col, x_col = coord_pair
        y_vals = aligned[y_col].astype(float)
        x_vals = aligned[x_col].astype(float)

        y_span = float(y_vals.max() - y_vals.min()) or 1.0
        x_span = float(x_vals.max() - x_vals.min()) or 1.0

        aligned["row"] = np.clip(
            np.floor(((y_vals - y_vals.min()) / y_span) * (self.rows - 1)).astype(int),
            0,
            self.rows - 1,
        )
        aligned["col"] = np.clip(
            np.floor(((x_vals - x_vals.min()) / x_span) * (self.cols - 1)).astype(int),
            0,
            self.cols - 1,
        )
        return aligned
