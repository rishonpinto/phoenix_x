"""Temporal resampling to 10-minute simulation intervals."""

import pandas as pd


class TemporalAligner:
    """Aligns time-series environmental records to 10-minute simulation steps."""

    def __init__(self, step_minutes: int = 10) -> None:
        self.step_minutes = step_minutes

    def align(self, df: pd.DataFrame, timestamp_col: str = "timestamp") -> pd.DataFrame:
        """Parse timestamps and assign integer 'step' indices at 10-minute resolution."""
        aligned = df.copy()
        if timestamp_col not in aligned.columns:
            aligned["step"] = 0
            return aligned

        parsed = pd.to_datetime(aligned[timestamp_col], errors="coerce", utc=True)
        if parsed.isna().all():
            raise ValueError(f"Column '{timestamp_col}' could not be parsed as timestamps.")

        aligned[timestamp_col] = parsed.ffill().bfill()
        t0 = aligned[timestamp_col].min()
        delta_minutes = (aligned[timestamp_col] - t0).dt.total_seconds() / 60.0
        aligned["step"] = (delta_minutes // self.step_minutes).astype(int)
        return aligned.sort_values("step").reset_index(drop=True)
