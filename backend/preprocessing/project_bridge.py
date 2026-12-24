"""Bridge connecting backend/ with sibling Data/ and scripts/ directories."""

from pathlib import Path
import json
import subprocess
import sys
from typing import Any, Dict, List
import numpy as np
import pandas as pd

from environment.grid import EnvironmentGrid

# Resolve phoenix_x/ root from phoenix_x/backend/preprocessing/project_bridge.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXTERNAL_DATA_DIR = PROJECT_ROOT / "Data"
EXTERNAL_SCRIPTS_DIR = PROJECT_ROOT / "scripts"


class ProjectBridge:
    """Loads datasets from ../Data and executes validation scripts from ../scripts."""

    @staticmethod
    def list_catalog() -> Dict[str, Any]:
        """List all available files in ../Data and ../scripts."""
        data_files = (
            sorted(str(p.relative_to(EXTERNAL_DATA_DIR)) for p in EXTERNAL_DATA_DIR.rglob("*") if p.is_file())
            if EXTERNAL_DATA_DIR.exists()
            else []
        )
        script_files = (
            sorted(str(p.relative_to(EXTERNAL_SCRIPTS_DIR)) for p in EXTERNAL_SCRIPTS_DIR.rglob("*") if p.is_file())
            if EXTERNAL_SCRIPTS_DIR.exists()
            else []
        )
        return {
            "project_root": str(PROJECT_ROOT),
            "data_dir_exists": EXTERNAL_DATA_DIR.exists(),
            "scripts_dir_exists": EXTERNAL_SCRIPTS_DIR.exists(),
            "data_files": data_files,
            "script_files": script_files,
        }

    @staticmethod
    def _first_matching_col(df: pd.DataFrame, candidates: List[str]) -> str | None:
        lower_map = {c.lower().strip(): c for c in df.columns}
        for cand in candidates:
            if cand in lower_map:
                return lower_map[cand]
        return None

    @classmethod
    def load_weather_into_grid(cls, grid: EnvironmentGrid) -> Dict[str, Any]:
        """Apply weather_2024_01.csv, fuel_moisture_2024_01.csv, and forecast JSON to grid."""
        weather_dir = EXTERNAL_DATA_DIR / "raw" / "weather"
        applied: Dict[str, Any] = {
            "sources_loaded": [],
            "skipped_empty_files": [],
            "weather_updates": {},
            "fuel_moisture_mean": None,
        }

        # 1. Load weather CSV if present and non-empty
        weather_csv = weather_dir / "weather_2024_01.csv"
        if weather_csv.exists():
            if weather_csv.stat().st_size == 0:
                applied["skipped_empty_files"].append(str(weather_csv.relative_to(PROJECT_ROOT)))
            else:
                try:
                    df = pd.read_csv(weather_csv)
                    col_map = {
                        "temperature_c": ["temperature_c", "temperature", "temp_c", "temp"],
                        "humidity_pct": ["humidity_pct", "humidity", "relative_humidity", "rh"],
                        "wind_speed_ms": ["wind_speed_ms", "wind_speed", "wind_ms", "windspeed"],
                        "wind_direction_deg": ["wind_direction_deg", "wind_direction", "wind_dir", "winddir"],
                    }
                    for field, cands in col_map.items():
                        col = cls._first_matching_col(df, cands)
                        if col and df[col].notna().any():
                            applied["weather_updates"][field] = round(float(df[col].dropna().mean()), 2)
                    applied["sources_loaded"].append(str(weather_csv.relative_to(PROJECT_ROOT)))
                except pd.errors.EmptyDataError:
                    applied["skipped_empty_files"].append(str(weather_csv.relative_to(PROJECT_ROOT)))

        # 2. Override with current weather forecast JSON if present and non-empty
        forecast_json = weather_dir / "weather_forecast_current.json"
        if forecast_json.exists():
            if forecast_json.stat().st_size == 0:
                applied["skipped_empty_files"].append(str(forecast_json.relative_to(PROJECT_ROOT)))
            else:
                try:
                    with open(forecast_json, "r", encoding="utf-8") as fh:
                        payload = json.load(fh)
                    record = payload[0] if isinstance(payload, list) and payload else payload
                    if isinstance(record, dict):
                        current = record.get("current", record)
                        if isinstance(current, dict):
                            for key, target in [
                                ("temperature_c", "temperature_c"),
                                ("temperature", "temperature_c"),
                                ("humidity_pct", "humidity_pct"),
                                ("humidity", "humidity_pct"),
                                ("wind_speed_ms", "wind_speed_ms"),
                                ("wind_speed", "wind_speed_ms"),
                                ("wind_direction_deg", "wind_direction_deg"),
                                ("wind_direction", "wind_direction_deg"),
                            ]:
                                if key in current and isinstance(current[key], (int, float)):
                                    applied["weather_updates"][target] = float(current[key])
                    applied["sources_loaded"].append(str(forecast_json.relative_to(PROJECT_ROOT)))
                except json.JSONDecodeError:
                    applied["skipped_empty_files"].append(str(forecast_json.relative_to(PROJECT_ROOT)))

        if applied["weather_updates"]:
            grid.weather.update(**applied["weather_updates"])

        # 3. Apply fuel moisture CSV if present and non-empty
        moisture_csv = weather_dir / "fuel_moisture_2024_01.csv"
        if moisture_csv.exists():
            if moisture_csv.stat().st_size == 0:
                applied["skipped_empty_files"].append(str(moisture_csv.relative_to(PROJECT_ROOT)))
            else:
                try:
                    mdf = pd.read_csv(moisture_csv)
                    m_col = cls._first_matching_col(
                        mdf, ["fuel_moisture", "moisture", "fuel_moisture_pct", "fm", "value"]
                    )
                    if m_col and mdf[m_col].notna().any():
                        val = float(mdf[m_col].dropna().mean())
                        norm_val = val / 100.0 if val > 1.0 else val
                        norm_val = float(np.clip(norm_val, 0.05, 0.95))
                        grid.fuel_moisture[:, :] = norm_val
                        applied["fuel_moisture_mean"] = round(norm_val, 4)
                    applied["sources_loaded"].append(str(moisture_csv.relative_to(PROJECT_ROOT)))
                except pd.errors.EmptyDataError:
                    applied["skipped_empty_files"].append(str(moisture_csv.relative_to(PROJECT_ROOT)))

        return applied

    @staticmethod
    def run_python_script(script_name: str) -> Dict[str, Any]:
        """Run an allowed Python validation script from ../scripts and return its output."""
        allowed = {"check_data_integrity.py", "validate_metadata.py"}
        if script_name not in allowed:
            raise ValueError(f"Script '{script_name}' not allowed. Choose from: {sorted(allowed)}")

        script_path = EXTERNAL_SCRIPTS_DIR / script_name
        if not script_path.exists():
            raise FileNotFoundError(f"Script not found: {script_path}")

        proc = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=60,
        )
        return {
            "script": script_name,
            "return_code": proc.returncode,
            "success": proc.returncode == 0,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
        }
