"""Causal multi-sensor fusion, CAL01 calibration, and BLIND01/BLIND02 forecasting."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

GRID_SIZE = 64
NUM_CELLS = GRID_SIZE * GRID_SIZE

SOURCE_WEIGHTS: Dict[str, float] = {
    "GROUND_A": 1.15,
    "SAT_A": 1.00,
    "DRONE_A": 0.90,
    "DRONE_B": 0.90,
}

CARDINAL_DIRS: Dict[str, Tuple[int, int]] = {
    "N": (-1, 0),
    "E": (0, 1),
    "S": (1, 0),
    "W": (0, -1),
}


def deg_to_cardinal(deg: float) -> str:
    d = float(deg) % 360.0
    if d < 45.0 or d >= 315.0:
        return "N"
    if d < 135.0:
        return "E"
    if d < 225.0:
        return "S"
    return "W"


def clean_thermal_packets(
    df: pd.DataFrame,
    scenario_id: str,
    cutoff_step: int,
    sources_df: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    sub = df[
        (df["scenario_id"] == scenario_id)
        & (pd.to_numeric(df["available_step"], errors="coerce") <= cutoff_step)
    ].copy()
    if sub.empty:
        return pd.DataFrame(columns=["cell_idx", "fused_thermal", "packet_count", "max_step"])

    sub["thermal_value"] = pd.to_numeric(sub["thermal_value"], errors="coerce")
    sub["quality_hint"] = pd.to_numeric(sub["quality_hint"], errors="coerce").fillna(0.5).clip(0.0, 1.0)
    sub["event_step"] = pd.to_numeric(sub["event_step"], errors="coerce").fillna(cutoff_step)

    unit = sub["thermal_unit"].astype(str).str.strip().str.lower()
    valid_pct = (unit == "pct") & (sub["thermal_value"] >= 0.0) & (sub["thermal_value"] <= 100.0)
    valid_frac = (unit == "fraction") & (sub["thermal_value"] >= 0.0) & (sub["thermal_value"] <= 1.0)
    sub = sub[valid_pct | valid_frac].copy()
    if sub.empty:
        return pd.DataFrame(columns=["cell_idx", "fused_thermal", "packet_count", "max_step"])

    sub["norm_thermal"] = np.where(
        unit.loc[sub.index] == "pct",
        sub["thermal_value"] / 100.0,
        sub["thermal_value"],
    )

    weights_map = dict(SOURCE_WEIGHTS)
    if sources_df is not None and {"source_id", "thermal_units"}.issubset(sources_df.columns):
        for _, row in sources_df.iterrows():
            sid = str(row["source_id"]).strip()
            if sid not in weights_map:
                weights_map[sid] = 0.85

    src_w = sub["source_id"].astype(str).map(lambda s: weights_map.get(s, 0.85))
    recency = np.exp(-np.maximum(0.0, cutoff_step - sub["event_step"]) / 18.0)
    sub["w"] = (src_w * (0.25 + 0.75 * sub["quality_hint"]) * (0.35 + 0.65 * recency)).clip(1e-4, 5.0)
    sub["weighted_val"] = sub["norm_thermal"] * sub["w"]
    sub["cell_idx"] = sub["cell_id"].astype(str).str.strip().str.lstrip("C").astype(int)

    grouped = sub.groupby("cell_idx", as_index=False).agg(
        weighted_sum=("weighted_val", "sum"),
        weight_sum=("w", "sum"),
        packet_count=("packet_id", "count"),
        max_step=("event_step", "max"),
    )
    grouped["fused_thermal"] = (grouped["weighted_sum"] / grouped["weight_sum"]).clip(0.0, 1.0)
    return grouped[["cell_idx", "fused_thermal", "packet_count", "max_step"]]


def summarize_weather_causal(
    df: pd.DataFrame,
    scenario_id: str,
    cutoff_step: int,
) -> Dict[str, float]:
    sub = df[
        (df["scenario_id"] == scenario_id)
        & (pd.to_numeric(df["available_step"], errors="coerce") <= cutoff_step)
    ].copy()
    if sub.empty:
        return {
            "wind_speed_kmh": 10.8,
            "wind_from_deg": 90.0,
            "temp_c": 25.0,
            "humidity_pct": 45.0,
            "packet_count": 0.0,
        }

    for col in ("wind_speed", "wind_from_deg", "temp_c", "humidity_pct"):
        sub[col] = pd.to_numeric(sub[col], errors="coerce")

    unit = sub["speed_unit"].astype(str).str.strip().str.lower()
    speed_kmh = np.where(unit == "m/s", sub["wind_speed"] * 3.6, sub["wind_speed"])
    speed_series = pd.Series(speed_kmh, index=sub.index)
    speed_series = speed_series.where((speed_series >= 0.0) & (speed_series <= 220.0))

    deg_series = sub["wind_from_deg"].where((sub["wind_from_deg"] >= 0.0) & (sub["wind_from_deg"] <= 360.0))
    deg_series = deg_series % 360.0
    temp_series = sub["temp_c"].where((sub["temp_c"] >= -40.0) & (sub["temp_c"] <= 65.0))
    hum_series = sub["humidity_pct"].where((sub["humidity_pct"] >= 0.0) & (sub["humidity_pct"] <= 100.0))

    rads = np.deg2rad(deg_series.dropna().to_numpy())
    if len(rads) > 0:
        mean_deg = float(np.rad2deg(np.arctan2(np.mean(np.sin(rads)), np.mean(np.cos(rads)))) % 360.0)
    else:
        mean_deg = 90.0

    return {
        "wind_speed_kmh": float(speed_series.median()) if speed_series.notna().any() else 10.8,
        "wind_from_deg": mean_deg,
        "temp_c": float(temp_series.median()) if temp_series.notna().any() else 25.0,
        "humidity_pct": float(hum_series.median()) if hum_series.notna().any() else 45.0,
        "packet_count": float(len(sub)),
    }


def build_cell_features(
    thermal_df: pd.DataFrame,
    weather: Dict[str, float],
    burnable_mask: Optional[np.ndarray] = None,
    prior_burning: Optional[np.ndarray] = None,
    prior_affected: Optional[np.ndarray] = None,
) -> np.ndarray:
    grid_t = np.zeros(NUM_CELLS, dtype=np.float32)
    grid_cnt = np.zeros(NUM_CELLS, dtype=np.float32)
    if not thermal_df.empty:
        idx = thermal_df["cell_idx"].to_numpy(dtype=int)
        valid = (idx >= 0) & (idx < NUM_CELLS)
        grid_t[idx[valid]] = thermal_df["fused_thermal"].to_numpy(dtype=np.float32)[valid]
        grid_cnt[idx[valid]] = np.log1p(thermal_df["packet_count"].to_numpy(dtype=np.float32)[valid])

    t2d = grid_t.reshape(GRID_SIZE, GRID_SIZE)
    active2d = (t2d >= 0.55).astype(np.float32)
    if prior_burning is not None:
        active2d = np.maximum(active2d, prior_burning.reshape(GRID_SIZE, GRID_SIZE).astype(np.float32))

    up_dr, up_dc = CARDINAL_DIRS[deg_to_cardinal(weather["wind_from_deg"])]
    upwind_shift = np.roll(np.roll(active2d, shift=-up_dr, axis=0), shift=-up_dc, axis=1)
    nb_sum = (
        np.roll(active2d, 1, axis=0)
        + np.roll(active2d, -1, axis=0)
        + np.roll(active2d, 1, axis=1)
        + np.roll(active2d, -1, axis=1)
    )
    nb_thermal = (
        np.roll(t2d, 1, axis=0)
        + np.roll(t2d, -1, axis=0)
        + np.roll(t2d, 1, axis=1)
        + np.roll(t2d, -1, axis=1)
    ) / 4.0

    burnable = (
        np.ones(NUM_CELLS, dtype=np.float32)
        if burnable_mask is None
        else burnable_mask.astype(np.float32)
    )
    aff = (
        np.zeros(NUM_CELLS, dtype=np.float32)
        if prior_affected is None
        else prior_affected.astype(np.float32)
    )

    return np.column_stack(
        [
            np.ones(NUM_CELLS, dtype=np.float32),
            grid_t,
            active2d.ravel(),
            nb_sum.ravel() / 4.0,
            nb_thermal.ravel(),
            upwind_shift.ravel(),
            grid_cnt,
            burnable,
            1.0 - aff,
            np.full(NUM_CELLS, weather["wind_speed_kmh"] / 50.0, dtype=np.float32),
            np.full(NUM_CELLS, weather["humidity_pct"] / 100.0, dtype=np.float32),
            np.full(NUM_CELLS, weather["temp_c"] / 45.0, dtype=np.float32),
        ]
    )


def fit_logistic_l2(
    X: np.ndarray,
    y: np.ndarray,
    lr: float = 0.25,
    reg: float = 1e-2,
    epochs: int = 400,
) -> np.ndarray:
    w = np.zeros(X.shape[1], dtype=np.float64)
    for _ in range(epochs):
        z = np.clip(X @ w, -25.0, 25.0)
        p = 1.0 / (1.0 + np.exp(-z))
        grad = (X.T @ (p - y)) / len(y) + reg * w
        grad[0] -= reg * w[0]
        w -= lr * grad
    return w


def predict_logistic(X: np.ndarray, w: np.ndarray) -> np.ndarray:
    z = np.clip(X @ w, -25.0, 25.0)
    return 1.0 / (1.0 + np.exp(-z))


def brier_score(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    return float(np.mean((y_true - y_prob) ** 2))


def best_f1_threshold(y_true: np.ndarray, y_prob: np.ndarray) -> Tuple[float, float]:
    best_t, best_f1 = 0.5, 0.0
    for t in np.linspace(0.05, 0.65, 61):
        pred = y_prob >= t
        tp = float(np.sum(pred & (y_true == 1)))
        fp = float(np.sum(pred & (y_true == 0)))
        fn = float(np.sum((~pred) & (y_true == 1)))
        denom = 2.0 * tp + fp + fn
        f1 = (2.0 * tp / denom) if denom > 0 else 0.0
        if f1 > best_f1:
            best_f1, best_t = f1, float(t)
    return round(best_t, 3), round(best_f1, 4)


def _calibrate_models(
    cal_truth: pd.DataFrame,
    checkpoints: pd.DataFrame,
    thermal_packets: pd.DataFrame,
    weather_packets: pd.DataFrame,
    sources: pd.DataFrame,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, Dict[str, float], List[Dict[str, Any]]]:
    cal_rows = checkpoints[checkpoints["scenario_id"] == "CAL01"].sort_values("cutoff_step")
    X_cal_list: List[np.ndarray] = []
    y3_list: List[np.ndarray] = []
    y6_list: List[np.ndarray] = []
    audit_records: List[Dict[str, Any]] = []

    for _, ck in cal_rows.iterrows():
        cutoff = int(ck["cutoff_step"])
        truth_slice = cal_truth[
            (cal_truth["scenario_id"] == "CAL01") & (cal_truth["cutoff_step"] == cutoff)
        ].copy()
        if truth_slice.empty:
            continue
        truth_slice["cell_idx"] = truth_slice["cell_id"].str.lstrip("C").astype(int)
        truth_slice = truth_slice.sort_values("cell_idx")

        t_fused = clean_thermal_packets(thermal_packets, "CAL01", cutoff, sources)
        w_sum = summarize_weather_causal(weather_packets, "CAL01", cutoff)

        prior_burn = truth_slice["burning_now"].to_numpy(dtype=np.float32)
        prior_aff = truth_slice["affected_now"].to_numpy(dtype=np.float32)
        b_mask = truth_slice["burnable"].to_numpy(dtype=np.float32)

        X = build_cell_features(t_fused, w_sum, b_mask, prior_burn, prior_aff)
        eligible = prior_aff == 0
        X_cal_list.append(X[eligible])
        y3_list.append(truth_slice["new_affected_3"].to_numpy(dtype=np.float64)[eligible])
        y6_list.append(truth_slice["new_affected_6"].to_numpy(dtype=np.float64)[eligible])

        audit_records.append(
            {
                "scenario_id": "CAL01",
                "cutoff_step": cutoff,
                "fused_thermal_cells": int(len(t_fused)),
                "weather_packets_used": int(w_sum["packet_count"]),
                "wind_speed_kmh": round(w_sum["wind_speed_kmh"], 2),
                "wind_from_deg": round(w_sum["wind_from_deg"], 1),
            }
        )

    X_cal = np.vstack(X_cal_list)
    y3_cal = np.concatenate(y3_list)
    y6_cal = np.concatenate(y6_list)

    w3 = fit_logistic_l2(X_cal, y3_cal)
    w6 = fit_logistic_l2(X_cal, y6_cal)
    p3_cal = predict_logistic(X_cal, w3)
    p6_cal = predict_logistic(X_cal, w6)

    t3, f1_3 = best_f1_threshold(y3_cal, p3_cal)
    t6, f1_6 = best_f1_threshold(y6_cal, p6_cal)

    metrics = {
        "brier_new_affected_3": round(brier_score(y3_cal, p3_cal), 5),
        "brier_new_affected_6": round(brier_score(y6_cal, p6_cal), 5),
        "f1_new_affected_3": f1_3,
        "f1_new_affected_6": f1_6,
        "best_threshold_3": t3,
        "best_threshold_6": t6,
    }
    return w3, w6, p3_cal, p6_cal, metrics, audit_records


def run_benchmark(data_dir: Path, output_dir: Path, threshold: float = 0.2) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)

    cal_truth = pd.read_csv(data_dir / "calibration_truth.csv")
    checkpoints = pd.read_csv(data_dir / "checkpoints.csv")
    catalog = pd.read_csv(data_dir / "scenario_catalog.csv")
    sources = pd.read_csv(data_dir / "sensor_sources.csv")
    thermal_packets = pd.read_csv(data_dir / "thermal_packets.csv")
    weather_packets = pd.read_csv(data_dir / "weather_packets.csv")

    burnable_by_cell = (
        cal_truth.groupby("cell_id")["burnable"].max().to_dict()
        if {"cell_id", "burnable"}.issubset(cal_truth.columns)
        else {}
    )
    burnable_mask = np.array(
        [float(burnable_by_cell.get(f"C{i:04d}", 1)) for i in range(NUM_CELLS)],
        dtype=np.float32,
    )

    w3, w6, _, _, cal_metrics, audit_records = _calibrate_models(
        cal_truth, checkpoints, thermal_packets, weather_packets, sources
    )

    t3 = float(threshold) if threshold is not None else cal_metrics["best_threshold_3"]
    t6 = float(threshold) if threshold is not None else cal_metrics["best_threshold_6"]

    blind_rows = checkpoints[checkpoints["scenario_id"] != "CAL01"].sort_values(
        ["scenario_id", "cutoff_step"]
    )
    out_frames: List[pd.DataFrame] = []
    cumulative_affected: Dict[str, np.ndarray] = {
        sid: np.zeros(NUM_CELLS, dtype=np.float32)
        for sid in blind_rows["scenario_id"].unique()
    }

    for _, ck in blind_rows.iterrows():
        sid = str(ck["scenario_id"])
        cutoff = int(ck["cutoff_step"])
        t_fused = clean_thermal_packets(thermal_packets, sid, cutoff, sources)
        w_sum = summarize_weather_causal(weather_packets, sid, cutoff)

        aff_prev = cumulative_affected[sid]
        X = build_cell_features(t_fused, w_sum, burnable_mask, None, aff_prev)

        p3 = predict_logistic(X, w3) * burnable_mask * (1.0 - aff_prev)
        p6 = np.maximum(p3, predict_logistic(X, w6) * burnable_mask * (1.0 - aff_prev))

        newly_est = ((p6 >= t6) & (burnable_mask > 0)).astype(np.float32)
        cumulative_affected[sid] = np.maximum(aff_prev, newly_est)

        cell_ids = [f"C{i:04d}" for i in range(NUM_CELLS)]
        out_frames.append(
            pd.DataFrame(
                {
                    "scenario_id": sid,
                    "cutoff_step": cutoff,
                    "cell_id": cell_ids,
                    "prob_new_affected_3": np.round(p3, 4),
                    "pred_new_affected_3": (p3 >= t3).astype(int),
                    "prob_new_affected_6": np.round(p6, 4),
                    "pred_new_affected_6": (p6 >= t6).astype(int),
                }
            )
        )
        audit_records.append(
            {
                "scenario_id": sid,
                "cutoff_step": cutoff,
                "fused_thermal_cells": int(len(t_fused)),
                "weather_packets_used": int(w_sum["packet_count"]),
                "pred_pos_3": int((p3 >= t3).sum()),
                "pred_pos_6": int((p6 >= t6).sum()),
            }
        )

    predictions_df = pd.concat(out_frames, ignore_index=True) if out_frames else pd.DataFrame()
    pred_path = output_dir / "benchmark_predictions.csv"
    predictions_df.to_csv(pred_path, index=False)

    report = {
        "scenarios_in_catalog": catalog.to_dict(orient="records"),
        "calibration_metrics": cal_metrics,
        "prediction_rows": int(len(predictions_df)),
        "predictions_file": str(pred_path),
        "checkpoint_audit": audit_records,
    }
    report_path = output_dir / "benchmark_audit_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def get_benchmark_map_snapshot(
    data_dir: Path,
    scenario_id: str = "CAL01",
    cutoff_step: int = 18,
    threshold: float = 0.2,
) -> Dict[str, Any]:
    """Build a 64x64 (100m, 10-min step) spread map snapshot from the CSV packets & truth."""
    sid = str(scenario_id).strip().upper()
    cutoff = int(cutoff_step)
    thresh = float(threshold)

    checkpoints = pd.read_csv(data_dir / "checkpoints.csv")
    sources = pd.read_csv(data_dir / "sensor_sources.csv")
    thermal_packets = pd.read_csv(data_dir / "thermal_packets.csv")
    weather_packets = pd.read_csv(data_dir / "weather_packets.csv")
    cal_path = data_dir / "calibration_truth.csv"
    cal_truth = pd.read_csv(cal_path) if cal_path.exists() else pd.DataFrame()

    burnable_by_cell = (
        cal_truth.groupby("cell_id")["burnable"].max().to_dict()
        if not cal_truth.empty and {"cell_id", "burnable"}.issubset(cal_truth.columns)
        else {}
    )
    burnable_mask = np.array(
        [float(burnable_by_cell.get(f"C{i:04d}", 1)) for i in range(NUM_CELLS)],
        dtype=np.float32,
    )

    if not cal_truth.empty:
        w3, w6, _, _, _, _ = _calibrate_models(
            cal_truth, checkpoints, thermal_packets, weather_packets, sources
        )
    else:
        w3 = np.zeros(12, dtype=np.float64)
        w6 = np.zeros(12, dtype=np.float64)

    t_fused = clean_thermal_packets(thermal_packets, sid, cutoff, sources)
    w_sum = summarize_weather_causal(weather_packets, sid, cutoff)

    thermal_grid = np.zeros(NUM_CELLS, dtype=np.float32)
    if not t_fused.empty:
        idx = t_fused["cell_idx"].to_numpy(dtype=int)
        valid = (idx >= 0) & (idx < NUM_CELLS)
        thermal_grid[idx[valid]] = t_fused["fused_thermal"].to_numpy(dtype=np.float32)[valid]

    truth_slice = (
        cal_truth[(cal_truth["scenario_id"] == sid) & (cal_truth["cutoff_step"] == cutoff)].copy()
        if not cal_truth.empty
        else pd.DataFrame()
    )

    if not truth_slice.empty:
        truth_slice["cell_idx"] = truth_slice["cell_id"].str.lstrip("C").astype(int)
        truth_slice = truth_slice.sort_values("cell_idx")
        burning_now = truth_slice["burning_now"].to_numpy(dtype=int)
        affected_now = truth_slice["affected_now"].to_numpy(dtype=int)
        burnable_now = truth_slice["burnable"].to_numpy(dtype=int)
        truth_3 = truth_slice["new_affected_3"].to_numpy(dtype=int).tolist()
        truth_6 = truth_slice["new_affected_6"].to_numpy(dtype=int).tolist()
        has_truth = True
    else:
        burning_now = (thermal_grid >= 0.55).astype(int)
        affected_now = (thermal_grid >= 0.35).astype(int)
        burnable_now = burnable_mask.astype(int)
        truth_3 = None
        truth_6 = None
        has_truth = False

    X_now = build_cell_features(
        t_fused,
        w_sum,
        burnable_now.astype(np.float32),
        burning_now.astype(np.float32),
        affected_now.astype(np.float32),
    )
    unaff = (affected_now == 0) & (burnable_now > 0)
    p3 = np.where(unaff, predict_logistic(X_now, w3), 0.0)
    p6 = np.where(unaff, np.maximum(p3, predict_logistic(X_now, w6)), 0.0)

    pred3 = ((p3 >= thresh) & unaff).astype(int)
    pred6 = ((p6 >= thresh) & unaff).astype(int)

    ckpt_row = checkpoints[
        (checkpoints["scenario_id"] == sid) & (checkpoints["cutoff_step"] == cutoff)
    ]
    cutoff_minute = int(ckpt_row["cutoff_minute"].iloc[0]) if not ckpt_row.empty else cutoff * 10

    return {
        "scenario_id": sid,
        "cutoff_step": cutoff,
        "cutoff_minute": cutoff_minute,
        "rows": GRID_SIZE,
        "cols": GRID_SIZE,
        "cell_size_meters": 100,
        "step_minutes": 10,
        "horizon_steps": [3, 6],
        "horizon_minutes": [30, 60],
        "threshold": thresh,
        "has_ground_truth": has_truth,
        "weather": {
            "wind_speed_kmh": round(w_sum["wind_speed_kmh"], 2),
            "wind_from_deg": round(w_sum["wind_from_deg"], 1),
            "temp_c": round(w_sum["temp_c"], 1),
            "humidity_pct": round(w_sum["humidity_pct"], 1),
            "packets_used": int(w_sum["packet_count"]),
        },
        "counts": {
            "burning_now": int(burning_now.sum()),
            "affected_now": int(affected_now.sum()),
            "pred_new_3": int(pred3.sum()),
            "pred_new_6": int(pred6.sum()),
            "truth_new_3": int(sum(truth_3)) if truth_3 is not None else None,
            "truth_new_6": int(sum(truth_6)) if truth_6 is not None else None,
        },
        "grid": {
            "burning_now": burning_now.tolist(),
            "affected_now": affected_now.tolist(),
            "burnable": burnable_now.tolist(),
            "thermal": np.round(thermal_grid, 3).tolist(),
            "prob_new_3": np.round(p3, 3).tolist(),
            "pred_new_3": pred3.tolist(),
            "prob_new_6": np.round(p6, 3).tolist(),
            "pred_new_6": pred6.tolist(),
            "truth_new_3": truth_3,
            "truth_new_6": truth_6,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run PHOENIX X causal benchmark pipeline.")
    parser.add_argument("--data-dir", type=Path, required=True, help="Folder containing the 6 CSVs.")
    parser.add_argument("--output-dir", type=Path, default=Path("benchmark_out"))
    parser.add_argument("--threshold", type=float, default=0.2)
    args = parser.parse_args()
    report = run_benchmark(args.data_dir, args.output_dir, threshold=args.threshold)
    print(json.dumps(report["calibration_metrics"], indent=2))
    print("Saved predictions to:", report["predictions_file"])


if __name__ == "__main__":
    main()
