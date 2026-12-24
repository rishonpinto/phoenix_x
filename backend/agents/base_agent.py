"""Firefighting agent model (ground crew, fire engine, aerial tanker)."""

from dataclasses import dataclass, field
import math
from typing import Any, Dict, Optional, Tuple


AGENT_PROFILES: Dict[str, Dict[str, float]] = {
    "ground_crew": {
        "water_capacity": 800.0,
        "drop_amount": 350.0,
        "speed_cells_per_step": 2.5,
        "effectiveness": 0.65,
    },
    "fire_engine": {
        "water_capacity": 2400.0,
        "drop_amount": 750.0,
        "speed_cells_per_step": 4.5,
        "effectiveness": 0.80,
    },
    "aerial_tanker": {
        "water_capacity": 4000.0,
        "drop_amount": 1200.0,
        "speed_cells_per_step": 10.0,
        "effectiveness": 0.95,
    },
}


@dataclass
class FirefightingAgent:
    """Represents a single autonomous firefighting unit on the 64x64 grid."""

    agent_id: str
    agent_type: str = "ground_crew"
    row: int = 0
    col: int = 0
    base_row: int = 0
    base_col: int = 0
    status: str = "idle"  # idle | en_route | suppressing | refilling
    target: Optional[Tuple[int, int]] = None
    water_capacity: float = 0.0
    water_remaining: float = 0.0
    drop_amount: float = 0.0
    speed_cells_per_step: float = 0.0
    effectiveness: float = 0.0
    total_distance_cells: float = 0.0
    water_used_liters: float = 0.0
    suppression_attempts: int = 0
    extinguished_count: int = 0
    history: list[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        profile = AGENT_PROFILES.get(self.agent_type, AGENT_PROFILES["ground_crew"])
        if self.water_capacity <= 0.0:
            self.water_capacity = profile["water_capacity"]
        if self.water_remaining <= 0.0:
            self.water_remaining = self.water_capacity
        if self.drop_amount <= 0.0:
            self.drop_amount = profile["drop_amount"]
        if self.speed_cells_per_step <= 0.0:
            self.speed_cells_per_step = profile["speed_cells_per_step"]
        if self.effectiveness <= 0.0:
            self.effectiveness = profile["effectiveness"]

    def distance_to(self, target_row: int, target_col: int) -> float:
        return math.hypot(target_row - self.row, target_col - self.col)

    def move_toward(self, target_row: int, target_col: int) -> bool:
        """Advance up to speed_cells_per_step toward target; return True if arrived."""
        dist = self.distance_to(target_row, target_col)
        if dist <= self.speed_cells_per_step:
            self.total_distance_cells += dist
            self.row = target_row
            self.col = target_col
            return True

        ratio = self.speed_cells_per_step / dist
        new_row = int(round(self.row + (target_row - self.row) * ratio))
        new_col = int(round(self.col + (target_col - self.col) * ratio))
        step_dist = math.hypot(new_row - self.row, new_col - self.col)
        self.total_distance_cells += step_dist
        self.row = max(0, min(63, new_row))
        self.col = max(0, min(63, new_col))
        return self.row == target_row and self.col == target_col

    def needs_refill(self) -> bool:
        return self.water_remaining < (self.drop_amount * 0.5)

    def refill(self) -> float:
        """Refill water tank at base station and return liters replenished."""
        added = self.water_capacity - self.water_remaining
        self.water_remaining = self.water_capacity
        self.status = "idle"
        return added

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "agent_type": self.agent_type,
            "row": self.row,
            "col": self.col,
            "status": self.status,
            "target": list(self.target) if self.target else None,
            "water_remaining": round(self.water_remaining, 1),
            "water_capacity": round(self.water_capacity, 1),
            "total_distance_km": round(self.total_distance_cells * 0.1, 3),
            "water_used_liters": round(self.water_used_liters, 1),
            "extinguished_count": self.extinguished_count,
        }
