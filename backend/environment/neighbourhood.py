"""8-connected Moore neighbourhood and boundary helpers for the 64x64 grid."""

import math
from typing import List, Tuple


MOORE_OFFSETS: List[Tuple[int, int, float]] = [
    (-1, 0, 1.0),
    (1, 0, 1.0),
    (0, -1, 1.0),
    (0, 1, 1.0),
    (-1, -1, math.sqrt(2.0)),
    (-1, 1, math.sqrt(2.0)),
    (1, -1, math.sqrt(2.0)),
    (1, 1, math.sqrt(2.0)),
]


class NeighbourhoodHelper:
    """Provides boundary checks and 8-direction neighbour coordinates."""

    def __init__(self, rows: int = 64, cols: int = 64) -> None:
        self.rows = rows
        self.cols = cols

    def in_bounds(self, row: int, col: int) -> bool:
        return 0 <= row < self.rows and 0 <= col < self.cols

    def get_neighbours(self, row: int, col: int) -> List[Tuple[int, int, float]]:
        """Return valid (n_row, n_col, cell_distance) tuples for Moore neighbours."""
        neighbours: List[Tuple[int, int, float]] = []
        for dr, dc, dist in MOORE_OFFSETS:
            nr, nc = row + dr, col + dc
            if self.in_bounds(nr, nc):
                neighbours.append((nr, nc, dist))
        return neighbours

    @staticmethod
    def direction_angle_deg(dr: int, dc: int) -> float:
        """Return azimuth in degrees (0=North, 90=East, 180=South, 270=West)."""
        angle = math.degrees(math.atan2(dc, -dr))
        return angle % 360.0
