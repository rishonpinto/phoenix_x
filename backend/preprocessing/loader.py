"""CSV and optional local raster dataset loader with provenance tracking."""

from pathlib import Path
from typing import Any, Dict, Tuple
import pandas as pd

from core.logger import get_logger
from preprocessing.raster_processor import RasterProcessor

logger = get_logger(__name__)


class DatasetLoader:
    """Loads local CSV or raster datasets without requiring network access."""

    SUPPORTED_TABULAR = {".csv", ".tsv"}
    SUPPORTED_RASTER = {".tif", ".tiff", ".asc", ".npy"}

    def __init__(self) -> None:
        self.raster_processor = RasterProcessor()

    def load(self, file_path: Path, data_source_type: str = "observed") -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """Load a dataset into a DataFrame along with provenance metadata."""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Dataset file not found: {path}")

        suffix = path.suffix.lower()
        if suffix in self.SUPPORTED_TABULAR:
            sep = "\t" if suffix == ".tsv" else ","
            df = pd.read_csv(path, sep=sep)
            file_format = suffix.lstrip(".")
        elif suffix in self.SUPPORTED_RASTER:
            df = self.raster_processor.load_to_dataframe(path)
            file_format = suffix.lstrip(".")
        else:
            raise ValueError(f"Unsupported dataset format: '{suffix}'")

        metadata: Dict[str, Any] = {
            "name": path.name,
            "file_path": str(path.resolve()),
            "file_format": file_format,
            "data_source_type": data_source_type,
            "row_count": int(len(df)),
            "column_count": int(len(df.columns)),
            "columns": list(df.columns),
        }
        logger.info("Loaded dataset '%s' (%d rows, %d cols)", path.name, len(df), len(df.columns))
        return df, metadata
