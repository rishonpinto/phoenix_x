"""Dataset schema, range, coordinate, and integrity validation."""

from typing import Any, Dict, List, Optional
import pandas as pd


class DatasetValidator:
    """Validates environmental and wildfire datasets before ingestion."""

    DEFAULT_RANGES: Dict[str, tuple[float, float]] = {
        "row": (0, 63),
        "col": (0, 63),
        "elevation": (-500.0, 9000.0),
        "slope": (0.0, 90.0),
        "aspect": (0.0, 360.0),
        "fuel_load": (0.0, 100.0),
        "fuel_moisture": (0.0, 1.0),
        "temperature_c": (-50.0, 70.0),
        "humidity_pct": (0.0, 100.0),
        "wind_speed_ms": (0.0, 100.0),
        "wind_direction_deg": (0.0, 360.0),
    }

    def validate(
        self,
        df: pd.DataFrame,
        required_columns: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Return a structured validation report without modifying the DataFrame."""
        errors: List[str] = []
        warnings: List[str] = []

        if df.empty:
            errors.append("Dataset contains zero rows.")

        req_cols = required_columns or []
        missing_cols = [c for c in req_cols if c not in df.columns]
        if missing_cols:
            errors.append(f"Missing required columns: {missing_cols}")

        missing_by_col = {col: int(df[col].isna().sum()) for col in df.columns}
        total_missing = sum(missing_by_col.values())
        if total_missing > 0:
            warnings.append(f"Detected {total_missing} missing values across columns.")

        duplicate_count = int(df.duplicated().sum())
        if duplicate_count > 0:
            warnings.append(f"Detected {duplicate_count} duplicate rows.")

        out_of_range: Dict[str, int] = {}
        for col, (low, high) in self.DEFAULT_RANGES.items():
            if col in df.columns:
                numeric = pd.to_numeric(df[col], errors="coerce")
                invalid_mask = numeric.notna() & ((numeric < low) | (numeric > high))
                count = int(invalid_mask.sum())
                if count > 0:
                    out_of_range[col] = count
                    warnings.append(
                        f"Column '{col}' has {count} values outside [{low}, {high}]."
                    )

        return {
            "is_valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "row_count": int(len(df)),
            "column_count": int(len(df.columns)),
            "missing_value_count": total_missing,
            "missing_by_column": missing_by_col,
            "duplicate_count": duplicate_count,
            "out_of_range_counts": out_of_range,
        }