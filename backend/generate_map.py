"""Generate a synthetic 64x64 terrain grid for the FireWatch Live Map."""

from collections import Counter
import json
import math
from pathlib import Path
import random

ROWS, COLS = 64, 64
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "Data" if (BASE_DIR / "Data").exists() else BASE_DIR / "data"
OUT_PATH = DATA_DIR / "processed" / "terrain" / "grid_64x64.json"


def _in_ellipse(r: int, c: int, cr: float, cc: float, rr: float, rc: float, jitter: float) -> bool:
    return ((r - cr) / rr) ** 2 + ((c - cc) / rc) ** 2 + jitter < 1.0


def build_grid() -> list[list[dict]]:
    rng = random.Random(42)

    # Winding river column per row
    river_centers = [
        int(round(32 + 9 * math.sin(r / 8.5) + 3 * math.sin(r / 3.8)))
        for r in range(ROWS)
    ]

    # Dry grass clearings and extra wet meadow pockets
    dry_patches = [
        (16, 14, 9.5, 9.0),
        (48, 16, 10.0, 9.0),
        (18, 50, 9.0, 8.5),
        (50, 48, 8.5, 7.5),
    ]
    wet_patches = [
        (38, 10, 4.5, 4.5),
        (23, 55, 4.0, 4.0),
    ]

    grid: list[list[dict]] = []

    for r in range(ROWS):
        row_cells: list[dict] = []
        rc = river_centers[r]

        for c in range(COLS):
            jitter = rng.uniform(-0.18, 0.18)
            dist_river = abs(c - rc)

            # Base landscape: trees
            terrain = "tree"

            # Dry grass patches
            if any(_in_ellipse(r, c, cr, cc, rr, rc_, jitter) for cr, cc, rr, rc_ in dry_patches):
                terrain = "dry_grass"

            # Wet grass pockets
            if any(_in_ellipse(r, c, cr, cc, rr, rc_, jitter) for cr, cc, rr, rc_ in wet_patches):
                terrain = "wet_grass"

            # Wet grass banks flanking the river
            if dist_river <= 4 + (1 if rng.random() < 0.3 else 0):
                terrain = "wet_grass"

            # River channel (3 chunks wide)
            if dist_river <= 1:
                terrain = "river"

            # Connected roads (draws across the river as a bridge)
            if r == 30 or c == 14 or (c == 49 and 30 <= r <= 58):
                terrain = "road"

            # Fire stations positioned next to roads
            if (r, c) in {(29, 13), (46, 50)}:
                terrain = "station"

            # Elevation (meters)
            elev = int(
                round(
                    120
                    + 35 * math.sin(r / 12.0)
                    + 25 * math.cos(c / 14.0)
                    + rng.randint(-4, 4)
                )
            )
            if terrain == "river":
                elev = max(10, elev - 25)

            # Fuel load (%)
            fuel_map = {
                "river": 0,
                "road": 0,
                "station": 10,
                "wet_grass": rng.randint(20, 40),
                "dry_grass": rng.randint(75, 95),
                "tree": rng.randint(60, 88),
            }

            row_cells.append(
                {
                    "terrain": terrain,
                    "elevation": elev,
                    "fuel": fuel_map[terrain],
                    "fire": 0,
                }
            )
        grid.append(row_cells)

    # Small demo active fire and burned area inside the upper-left dry grass patch
    for r, c in [(15, 19), (16, 19), (16, 20)]:
        grid[r][c]["fire"] = 1
    for r, c in [(15, 18), (16, 18)]:
        grid[r][c]["fire"] = 2
        grid[r][c]["fuel"] = rng.randint(0, 8)

    return grid


def main() -> None:
    grid = build_grid()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(
            {
                "rows": ROWS,
                "cols": COLS,
                "cell_size_meters": 100,
                "grid": grid,
            },
            f,
        )

    counts = Counter(cell["terrain"] for row in grid for cell in row)
    print(f"Saved {ROWS}x{COLS} terrain grid to: {OUT_PATH}")
    print("Terrain counts:", dict(counts))


if __name__ == "__main__":
    main()
