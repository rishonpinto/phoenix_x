"""Local raster and NumPy grid loader with optional rasterio support."""

from pathlib import Path
from typing import Optional
import numpy as np
import pandas as pd

from core.logger import get_logger

logger = get_logger(__name__)


class RasterProcessor:
    """Converts local raster files (.npy, .asc, or .tif if rasterio is installed) to DataFrames."""

    def __init__(self) -> None:
        self._rasterio: Optional[object] = None
        try:
            import rasterio  # type: ignore

            self._rasterio = rasterio
        except ImportError:
            self._rasterio = None

    @property
    def has_rasterio(self) -> bool:
        return self._rasterio is not None

    def load_to_dataframe(self, file_path: Path, value_column: str = "value") -> pd.DataFrame:
        """Load a 2D raster array into a row/col/value DataFrame."""
        suffix = file_path.suffix.lower()
        if suffix == ".npy":
            arr = np.load(file_path)
            if arr.ndim != 2:
                raise ValueError(f"Expected 2D NumPy array in {file_path}, got {arr.ndim}D.")
        elif suffix == ".asc":
            arr = self._load_esri_ascii(file_path)
        elif suffix in {".tif", ".tiff"}:
            if self._rasterio is None:
                raise RuntimeError(
                    "Optional dependency 'rasterio' is not installed. "
                    "Convert GeoTIFF to CSV or .npy offline, or install rasterio beforehand."
                )
            with self._rasterio.open(file_path) as src:  # type: ignore[attr-defined]
                arr = src.read(1).astype(float)
                if src.nodata is not None:
                    arr = np.where(arr == src.nodata, np.nan, arr)
        else:
            raise ValueError(f"Unsupported raster format: {suffix}")

        rows, cols = np.indices(arr.shape)
        return pd.DataFrame(
            {
                "row": rows.ravel(),
                "col": cols.ravel(),
                value_column: arr.ravel(),
            }
        )

    @staticmethod
    def _load_esri_ascii(file_path: Path) -> np.ndarray:
        """Parse a standard 6-line header ESRI ASCII (.asc) raster."""
        header = {}
        with open(file_path, "r", encoding="utf-8") as fh:
            for _ in range(6):
                line = fh.readline().strip().split()
                if len(line) >= 2:
                    header[line[0].lower()] = float(line[1])
            data = np.loadtxt(fh)
        nodata = header.get("nodata_value")
        if nodata is not None:
            data = np.where(data == nodata, np.nan, data)
        return data
