"""64x64 (4,096 cells, 100m x 100m) vectorized environmental grid."""

from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd

from environment.cell import CellState, GridCell
from environment.neighbourhood import NeighbourhoodHelper
from environment.terrain import TerrainModel
from environment.vegetation import VegetationModel
from environment.weather import WeatherState


class EnvironmentGrid:
    """Represents the 64x64 spatial grid with terrain, fuel, weather, and fire state."""

    def __init__(
        self,
        rows: int = 64,
        cols: int = 64,
        cell_size_m: float = 100.0,
        seed: int = 42,
    ) -> None:
        if rows != 64 or cols != 64:
            raise ValueError("PHOENIX X requires an exact 64x64 environmental grid.")
        self.rows = rows
        self.cols = cols
        self.cell_size_m = cell_size_m
        self.seed = seed
        self.neighbourhood = NeighbourhoodHelper(rows, cols)
        self.weather = WeatherState()

        # Terrain layers
        self.elevation: np.ndarray = TerrainModel.generate_default_elevation(rows, cols, seed)
        self.slope, self.aspect = TerrainModel.compute_slope_and_aspect(
            self.elevation, cell_size_m
        )

        # Vegetation & fuel layers
        self.veg_code, self.fuel_load, self.fuel_moisture = (
            VegetationModel.generate_default_layers(rows, cols, seed)
        )
        self.initial_fuel_load: np.ndarray = self.fuel_load.copy()

        # Fire & risk layers
        self.fire_state: np.ndarray = np.where(
            self.fuel_load > 0.0, int(CellState.UNBURNED), int(CellState.NON_FUEL)
        ).astype(np.int8)
        self.fire_intensity: np.ndarray = np.zeros((rows, cols), dtype=np.float32)
        self.burned_fuel: np.ndarray = np.zeros((rows, cols), dtype=np.float32)
        self.burn_duration_steps: np.ndarray = np.zeros((rows, cols), dtype=np.int16)
        self.risk_score: np.ndarray = np.zeros((rows, cols), dtype=np.float32)

    @property
    def total_cells(self) -> int:
        return self.rows * self.cols

    def in_bounds(self, row: int, col: int) -> bool:
        return self.neighbourhood.in_bounds(row, col)

    def get_cell(self, row: int, col: int) -> GridCell:
        """Return a structured GridCell object for (row, col)."""
        if not self.in_bounds(row, col):
            raise IndexError(f"Cell ({row}, {col}) is outside 64x64 grid bounds.")
        return GridCell(
            cell_id=row * self.cols + col,
            row=row,
            col=col,
            elevation=float(self.elevation[row, col]),
            slope=float(self.slope[row, col]),
            aspect=float(self.aspect[row, col]),
            vegetation_type=VegetationModel.category_name(int(self.veg_code[row, col])),
            fuel_load=float(self.fuel_load[row, col]),
            fuel_moisture=float(self.fuel_moisture[row, col]),
            fire_state=CellState(int(self.fire_state[row, col])),
            fire_intensity=float(self.fire_intensity[row, col]),
            burned_fuel=float(self.burned_fuel[row, col]),
            risk_score=float(self.risk_score[row, col]),
        )

    def apply_dataframe(self, df: pd.DataFrame) -> Dict[str, int]:
        """Overlay cleaned, spatially aligned DataFrame attributes onto the 64x64 grid."""
        if not {"row", "col"}.issubset(df.columns):
            raise ValueError("DataFrame must be spatially aligned with 'row' and 'col'.")

        updated_cells = 0
        for rec in df.itertuples(index=False):
            r, c = int(rec.row), int(rec.col)
            if not self.in_bounds(r, c):
                continue
            if hasattr(rec, "elevation"):
                self.elevation[r, c] = float(rec.elevation)
            if hasattr(rec, "fuel_load"):
                self.fuel_load[r, c] = max(0.0, float(rec.fuel_load))
                self.initial_fuel_load[r, c] = self.fuel_load[r, c]
                self.fire_state[r, c] = (
                    int(CellState.UNBURNED)
                    if self.fuel_load[r, c] > 0.0
                    else int(CellState.NON_FUEL)
                )
            if hasattr(rec, "fuel_moisture"):
                self.fuel_moisture[r, c] = max(0.0, min(1.0, float(rec.fuel_moisture)))
            updated_cells += 1

        self.slope, self.aspect = TerrainModel.compute_slope_and_aspect(
            self.elevation, self.cell_size_m
        )
        return {"updated_cells": updated_cells}

    def get_summary(self) -> Dict[str, Any]:
        """Return aggregate counts and weather metadata."""
        return {
            "rows": self.rows,
            "cols": self.cols,
            "total_cells": self.total_cells,
            "cell_size_meters": self.cell_size_m,
            "unburned_cells": int(np.sum(self.fire_state == int(CellState.UNBURNED))),
            "burning_cells": int(np.sum(self.fire_state == int(CellState.BURNING))),
            "burned_out_cells": int(np.sum(self.fire_state == int(CellState.BURNED_OUT))),
            "suppressed_cells": int(np.sum(self.fire_state == int(CellState.SUPPRESSED))),
            "non_fuel_cells": int(np.sum(self.fire_state == int(CellState.NON_FUEL))),
            "weather": self.weather.to_dict(),
        }
