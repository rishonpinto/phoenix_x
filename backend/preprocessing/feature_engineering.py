"""Wildfire environmental feature engineering (FWI proxy, wind vectors, dryness)."""

import numpy as np
import pandas as pd


class FeatureEngineer:
    """Derives physics-relevant wildfire features from cleaned environmental data."""

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add wind sin/cos components, dryness index, and Fire Weather Index proxy."""
        enriched = df.copy()

        if "wind_direction_deg" in enriched.columns:
            rad = np.deg2rad(enriched["wind_direction_deg"].astype(float))
            enriched["wind_dir_sin"] = np.sin(rad)
            enriched["wind_dir_cos"] = np.cos(rad)

        if {"temperature_c", "humidity_pct"}.issubset(enriched.columns):
            temp = enriched["temperature_c"].astype(float)
            hum = np.clip(enriched["humidity_pct"].astype(float), 1.0, 100.0)
            enriched["dryness_index"] = np.clip((temp + 10.0) / hum, 0.0, 5.0)

        if {"temperature_c", "humidity_pct", "wind_speed_ms"}.issubset(enriched.columns):
            temp = enriched["temperature_c"].astype(float)
            hum = np.clip(enriched["humidity_pct"].astype(float), 1.0, 100.0)
            wind = np.clip(enriched["wind_speed_ms"].astype(float), 0.0, 60.0)
            enriched["fwi_proxy"] = np.clip(((temp / hum) * (1.0 + 0.15 * wind)), 0.0, 10.0)

        return enriched
