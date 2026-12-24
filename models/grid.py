import numpy as np
from config import GRID_SIZE, HABITAT_SPECIES


def split_into_chunks(raster, size=GRID_SIZE):
    """Yield (grid_row, grid_col, chunk) for each size x size tile.
    Edges are zero-padded so every tile is full size."""
    h, w = raster.shape[:2]
    pad_h, pad_w = (-h) % size, (-w) % size
    padded = np.pad(raster, ((0, pad_h), (0, pad_w)) + ((0, 0),) * (raster.ndim - 2))
    for r in range(0, padded.shape[0], size):
        for c in range(0, padded.shape[1], size):
            yield r // size, c // size, padded[r:r + size, c:c + size]


def build_chunk_index(fire_frp, habitat):
    """One record per chunk: fire info plus species present."""
    index = {}
    for gr, gc, frp in split_into_chunks(fire_frp):
        index[(gr, gc)] = {"max_frp": float(frp.max()),
                           "fire_pixels": int((frp > 0).sum())}
    for gr, gc, hab in split_into_chunks(habitat):
        species = sorted({s for cls in np.unique(hab)
                          for s in HABITAT_SPECIES.get(int(cls), [])})
        index[(gr, gc)]["species"] = species
    return index
