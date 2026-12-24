import random

CHUNK_KM = 2.0  # rough width of one 64x64 chunk (64 pixels x about 30 m)
MOVES = {"N": (-1, 0), "S": (1, 0), "E": (0, 1), "W": (0, -1)}
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}


def frp_for_hours(hours):
    """Fire power grows the longer a chunk burns, capped at 200 MW."""
    return min(200.0, 40.0 + 25.0 * hours)


def spread_step(burning, rows, cols, rate_kmh, wind, rng: random.Random):
    """Return the chunks that catch fire this hour.

    burning: dict {(row, col): hours_burning}
    Each burning chunk tries to ignite its neighbours. Downwind neighbours are
    more likely to catch fire, upwind neighbours less likely.
    """
    base = min(1.0, rate_kmh / CHUNK_KM)
    newly = []
    for (r, c) in burning:
        for name, (dr, dc) in MOVES.items():
            nr, nc = r + dr, c + dc
            if not (0 <= nr < rows and 0 <= nc < cols):
                continue
            if (nr, nc) in burning or (nr, nc) in newly:
                continue
            if name == wind:
                p = min(1.0, base * 1.5)
            elif name == OPPOSITE[wind]:
                p = base * 0.5
            else:
                p = base
            if rng.random() < p:
                newly.append((nr, nc))
    return newly
