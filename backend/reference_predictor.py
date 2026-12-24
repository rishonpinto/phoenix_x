"""Integrate historical_transitions, terrain, weather, and resources CSVs."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

GRID_SIZE = 64
NUM_CELLS = GRID_SIZE * GRID_SIZE
FT_TO_M = 0.3048


def load_and_clean_terrain(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["cell_idx"] = df["cell_id"].astype(str).str.strip().str.lstrip("C").astype(int)
    df["elevation"] = pd.to_numeric(df["elevation"], errors="coerce")
    is_ft = df["elevation_unit"].astype(str).str.strip().str.lower().eq("ft")
    df.loc[is_ft, "elevation"] = df.loc[is_ft, "elevation"] * FT_TO_M

    df["fuel_density"] = pd.to_numeric(df["fuel_density"], errors="coerce")
    df.loc[df["fuel_density"] < 0, "fuel_density"] = np.nan
    df["fuel_density"] = df["fuel_density"].fillna(df["fuel_density"].median())

    df["fuel_moisture"] = pd.to_numeric(df["fuel_moisture"], errors="coerce")
    df["fuel_moisture"] = df["fuel_moisture"].fillna(df["fuel_moisture"].median()).clip(0.0, 1.0)

    return (
        df.sort_values(["cell_idx", "fuel_density"], ascending=[True, False])
        .drop_duplicates("cell_idx", keep="first")
        .set_index("cell_idx")
        .reindex(range(NUM_CELLS))
    )


def load_and_clean_weather(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["wind_speed"] = pd.to_numeric(df["wind_speed"], errors="coerce")
    is_ms = df["speed_unit"].astype(str).str.strip().str.lower().isin(["m/s", "ms"])
    df["wind_speed_kmh"] = np.where(is_ms, df["wind_speed"] * 3.6, df["wind_speed"])
    df["wind_speed_kmh"] = df["wind_speed_kmh"].where((df["wind_speed_kmh"] >= 0) & (df["wind_speed_kmh"] <= 220))
    df["wind_speed_kmh"] = df["wind_speed_kmh"].fillna(df["wind_speed_kmh"].median())
    df["wind_from_deg"] = pd.to_numeric(df["wind_from_deg"], errors="coerce").fillna(90.0) % 360.0
    df["temp_c"] = pd.to_numeric(df["temp_c"], errors="coerce").fillna(25.0)
    df["humidity_pct"] = pd.to_numeric(df["humidity_pct"], errors="coerce").fillna(45.0).clip(0.0, 100.0)
    return df


def fit_transition_prior(path: Path) -> Dict[str, Any]:
    df = pd.read_csv(path)
    for col in ("fuel_density", "moisture", "slope_deg", "wind_toward_target_ms", "distance_m"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
        df[col] = df[col].fillna(df[col].median())

    raw_X = np.column_stack([
        df["fuel_density"].to_numpy(dtype=np.float64),
        df["moisture"].to_numpy(dtype=np.float64),
        df["slope_deg"].to_numpy(dtype=np.float64) / 30.0,
        df["wind_toward_target_ms"].to_numpy(dtype=np.float64) / 15.0,
        100.0 / np.maximum(df["distance_m"].to_numpy(dtype=np.float64), 1.0),
    ])
    mean = raw_X.mean(axis=0)
    std = np.where(raw_X.std(axis=0) < 1e-6, 1.0, raw_X.std(axis=0))
    X = np.column_stack([np.ones(len(raw_X)), (raw_X - mean) / std])
    y = pd.to_numeric(df["ignited_next_step"], errors="coerce").fillna(0).to_numpy(dtype=np.float64)

    w = np.zeros(X.shape[1], dtype=np.float64)
    for _ in range(400):
        p = 1.0 / (1.0 + np.exp(-np.clip(X @ w, -25.0, 25.0)))
        grad = (X.T @ (p - y)) / len(y) + 1e-2 * w
        grad[0] -= 1e-2 * w[0]
        w -= 0.25 * grad

    return {"w": w, "mean": mean, "std": std}


def predict_grid_prior(
    prior: Dict[str, Any],
    terrain_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    hour: int = 12,
    burning_mask: Optional[np.ndarray] = None,
) -> np.ndarray:
    w_slice = weather_df[weather_df["hour"] == (hour % 24)]
    if w_slice.empty:
        w_slice = weather_df
    wind_ms = float(w_slice["wind_speed_kmh"].median()) / 3.6
    wind_from_deg = float(w_slice["wind_from_deg"].median())
    wind_to_rad = np.deg2rad((wind_from_deg + 180.0) % 360.0)

    elev = terrain_df["elevation"].to_numpy(dtype=np.float64).reshape(GRID_SIZE, GRID_SIZE)
    fuel = terrain_df["fuel_density"].to_numpy(dtype=np.float64).reshape(GRID_SIZE, GRID_SIZE)
    moist = terrain_df["fuel_moisture"].to_numpy(dtype=np.float64).reshape(GRID_SIZE, GRID_SIZE)
    rock = terrain_df["land_cover"].astype(str).str.lower().eq("rock").to_numpy().reshape(GRID_SIZE, GRID_SIZE)

    burning = (
        np.zeros((GRID_SIZE, GRID_SIZE), dtype=bool)
        if burning_mask is None
        else burning_mask.reshape(GRID_SIZE, GRID_SIZE).astype(bool)
    )

    probs = np.zeros((GRID_SIZE, GRID_SIZE), dtype=np.float64)
    offsets = [(-1, 0, 100.0), (1, 0, 100.0), (0, -1, 100.0), (0, 1, 100.0),
               (-1, -1, 141.42), (-1, 1, 141.42), (1, -1, 141.42), (1, 1, 141.42)]

    for dr, dc, dist_m in offsets:
        src = np.roll(np.roll(burning, dr, axis=0), dc, axis=1)
        src_elev = np.roll(np.roll(elev, dr, axis=0), dc, axis=1)
        slope_deg = np.degrees(np.arctan2(elev - src_elev, dist_m))
        vec_angle = np.arctan2(dr, dc)
        wind_toward_ms = wind_ms * np.cos(vec_angle - wind_to_rad)

        feats = np.column_stack([
            fuel.ravel(),
            moist.ravel(),
            slope_deg.ravel() / 30.0,
            wind_toward_ms.ravel() / 15.0,
            np.full(NUM_CELLS, 100.0 / dist_m),
        ])
        X = np.column_stack([np.ones(NUM_CELLS), (feats - prior["mean"]) / prior["std"]])
        p = 1.0 / (1.0 + np.exp(-np.clip(X @ prior["w"], -25.0, 25.0))).reshape(GRID_SIZE, GRID_SIZE)
        probs = np.maximum(probs, p * src)

    probs[rock | burning] = 0.0
    return probs


def rank_resource_dispatch(resources_path: Path, target_cells: List[int]) -> List[Dict[str, Any]]:
    res = pd.read_csv(resources_path)
    targets = [int(str(c).lstrip("C")) for c in target_cells[:6]]
    if not targets:
        return []

    rows: List[Dict[str, Any]] = []
    for _, u in res.iterrows():
        s_idx = int(str(u["start_cell"]).lstrip("C"))
        sr, sc = divmod(s_idx, GRID_SIZE)
        best = min(
            targets,
            key=lambda t: np.hypot(divmod(t, GRID_SIZE)[0] - sr, divmod(t, GRID_SIZE)[1] - sc) * 100.0,
        )
        tr, tc = divmod(best, GRID_SIZE)
        dist_m = float(np.hypot(tr - sr, tc - sc) * 100.0)
        speed = max(float(u["speed_m_per_min"]), 1.0)
        rows.append({
            "unit_id": str(u["unit_id"]),
            "start_cell": str(u["start_cell"]),
            "target_cell": f"C{best:04d}",
            "distance_m": round(dist_m, 1),
            "eta_min": round(dist_m / speed, 1),
            "capacity_cells": int(u["capacity_cells"]),
            "cooldown_min": int(u["cooldown_min"]),
        })
    return sorted(rows, key=lambda r: r["eta_min"])
