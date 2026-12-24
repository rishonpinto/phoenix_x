"""Transparent data cleaning with explicit imputation logging."""

from typing import Any, Dict, List, Tuple
import pandas as pd

from preprocessing.validator import DatasetValidator


class DatasetCleaner:
    """Removes duplicates, coerces invalid values, and logs every imputation."""

    def clean(
        self,
        df: pd.DataFrame,
        numeric_strategy: str = "median",
        drop_duplicates: bool = True,
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """Clean a DataFrame and return both cleaned data and an audit log."""
        cleaned = df.copy()
        imputation_log: List[Dict[str, Any]] = []
        removed_duplicates = 0

        if drop_duplicates:
            before = len(cleaned)
            cleaned = cleaned.drop_duplicates().reset_index(drop=True)
            removed_duplicates = before - len(cleaned)

        # Clamp known physical ranges to NaN before documented imputation
        invalid_replaced: Dict[str, int] = {}
        for col, (low, high) in DatasetValidator.DEFAULT_RANGES.items():
            if col in cleaned.columns:
                series = pd.to_numeric(cleaned[col], errors="coerce")
                bad = series.notna() & ((series < low) | (series > high))
                bad_count = int(bad.sum())
                if bad_count > 0:
                    series = series.mask(bad)
                    invalid_replaced[col] = bad_count
                cleaned[col] = series

        for col in cleaned.columns:
            missing_count = int(cleaned[col].isna().sum())
            if missing_count == 0:
                continue

            if pd.api.types.is_numeric_dtype(cleaned[col]):
                if numeric_strategy == "mean":
                    fill_val = float(cleaned[col].mean())
                else:
                    fill_val = float(cleaned[col].median())
                if pd.isna(fill_val):
                    fill_val = 0.0
                cleaned[col] = cleaned[col].fillna(fill_val)
                imputation_log.append(
                    {
                        "column": col,
                        "missing_filled": missing_count,
                        "method": numeric_strategy,
                        "fill_value": round(fill_val, 6),
                    }
                )
            else:
                mode_series = cleaned[col].mode(dropna=True)
                fill_str = str(mode_series.iloc[0]) if not mode_series.empty else "unknown"
                cleaned[col] = cleaned[col].fillna(fill_str)
                imputation_log.append(
                    {
                        "column": col,
                        "missing_filled": missing_count,
                        "method": "mode",
                        "fill_value": fill_str,
                    }
                )

        summary = {
            "rows_after_cleaning": int(len(cleaned)),
            "removed_duplicates": removed_duplicates,
            "invalid_values_replaced": invalid_replaced,
            "imputations": imputation_log,
        }
        return cleaned, summary
