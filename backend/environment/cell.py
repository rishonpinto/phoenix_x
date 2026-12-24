"""Cell state enumeration and single-cell data structure."""

from dataclasses import dataclass
from enum import IntEnum
from typing import Any, Dict


class CellState(IntEnum):
    """Discrete physical fire states for each 100m x 100m cell."""

    NON_FUEL = 0
    UNBURNED = 1
    BURNING = 2
    BURNED_OUT = 3
    SUPPRESSED = 4


@dataclass
class GridCell:
    """Snapshot view of a single cell in the 64x64 environment grid."""

    cell_id: int
    row: int
    col: int
    elevation: float
    slope: float
    aspect: float
    vegetation_type: str
    fuel_load: float
    fuel_moisture: float
    fire_state: CellState
    fire_intensity: float
    burned_fuel: float
    risk_score: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cell_id": self.cell_id,
            "row": self.row,
            "col": self.col,
            "elevation": round(self.elevation, 2),
            "slope": round(self.slope, 2),
            "aspect": round(self.aspect, 2),
            "vegetation_type": self.vegetation_type,
            "fuel_load": round(self.fuel_load, 3),
            "fuel_moisture": round(self.fuel_moisture, 3),
            "fire_state": int(self.fire_state),
            "fire_state_name": self.fire_state.name.lower(),
            "fire_intensity": round(self.fire_intensity, 3),
            "burned_fuel": round(self.burned_fuel, 3),
            "risk_score": round(self.risk_score, 4),
        }
