"""Feature scaling and min-max/z-score normalization utilities."""

from typing import Dict, List, Optional, Tuple
import pandas as pd


class DatasetNormalizer:
    """Normalizes numeric columns while recording exact scaling parameters."""

    def normalize(
        self,
        df: pd.DataFrame,
        columns: Optional[List[str]] = None,
        method: str = "minmax",
    ) -> Tuple[pd.DataFrame, Dict[str, Dict[str, float]]]:
        """Scale specified numeric columns and return scaling metadata."""
        result = df.copy()
        target_cols = columns or [
            c
            for c in result.columns
            if pd.api.types.is_numeric_dtype(result[c]) and c not in {"row", "col"}
        ]
        params: Dict[str, Dict[str, float]] = {}

        for col in target_cols:
            if col not in result.columns:
                continue
            series = result[col].astype(float)
            if method == "zscore":
                mean = float(series.mean())
                std = float(series.std()) or 1.0
                result[col] = (series - mean) / std
                params[col] = {"method_code": 1.0, "mean": mean, "std": std}
            else:
                min_v = float(series.min())
                max_v = float(series.max())
                denom = (max_v - min_v) if (max_v - min_v) != 0.0 else 1.0
                result[col] = (series - min_v) / denom
                params[col] = {"method_code": 0.0, "min": min_v, "max": max_v}

        return result, params
