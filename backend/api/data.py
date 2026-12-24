"""Dataset upload, validation, and project Data/scripts integration endpoints."""

from io import BytesIO
from pathlib import Path
from typing import Any, Dict
import pandas as pd
from fastapi import APIRouter, File, HTTPException, UploadFile

from api.state import runtime
from config import get_settings
from preprocessing.project_bridge import ProjectBridge
from preprocessing.validator import DatasetValidator

router = APIRouter()


@router.get("/catalog")
def get_project_data_catalog() -> Dict[str, Any]:
    """List all files discovered in ../Data and ../scripts."""
    return ProjectBridge.list_catalog()


@router.post("/sync-project-data")
def sync_project_data_to_grid() -> Dict[str, Any]:
    """Load ../Data/raw/weather files directly into the active 64x64 simulation grid."""
    applied = ProjectBridge.load_weather_into_grid(runtime.grid)
    return {
        "message": "Synced project Data/ folder into active 64x64 grid.",
        "applied": applied,
        "grid_summary": runtime.grid.get_summary(),
    }


@router.post("/run-validation-script")
def run_project_validation_script(script_name: str = "check_data_integrity.py") -> Dict[str, Any]:
    """Execute a validation script from ../scripts and return its live output."""
    try:
        return ProjectBridge.run_python_script(script_name)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/upload-grid")
async def upload_grid_dataset(file: UploadFile = File(...)) -> Dict[str, Any]:
    """Upload a CSV or JSON dataset, validate it, and apply it to the 64x64 grid."""
    filename = file.filename or "dataset.csv"
    ext = Path(filename).suffix.lower()

    if ext not in {".csv", ".json"}:
        raise HTTPException(status_code=400, detail="Only .csv and .json files are supported.")

    raw_bytes = await file.read()
    try:
        df = pd.read_csv(BytesIO(raw_bytes)) if ext == ".csv" else pd.read_json(BytesIO(raw_bytes))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse {filename}: {exc}") from exc

    validator = DatasetValidator()
    validation_report = validator.validate(df, required_columns=["row", "col"])
    if not validation_report["is_valid"]:
        raise HTTPException(status_code=422, detail=validation_report)

    uploads_dir = get_settings().data_path / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    saved_path = uploads_dir / filename
    saved_path.write_bytes(raw_bytes)

    grid = runtime.grid
    updated_cells = 0
    for _, r in df.iterrows():
        row_idx, col_idx = int(r["row"]), int(r["col"])
        if not grid.in_bounds(row_idx, col_idx):
            continue
        for field in ["elevation", "slope", "fuel_load", "fuel_moisture"]:
            if field in df.columns and pd.notna(r[field]):
                getattr(grid, field)[row_idx, col_idx] = float(r[field])
        if "fuel_load" in df.columns and pd.notna(r["fuel_load"]):
            grid.initial_fuel_load[row_idx, col_idx] = float(r["fuel_load"])
        updated_cells += 1

    weather_updates: Dict[str, float] = {}
    for w_col in ["temperature_c", "humidity_pct", "wind_speed_ms", "wind_direction_deg"]:
        if w_col in df.columns and df[w_col].notna().any():
            weather_updates[w_col] = float(df[w_col].dropna().mean())
    if weather_updates:
        grid.weather.update(**weather_updates)

    return {
        "message": f"Ingested '{filename}' into active 64x64 grid.",
        "saved_path": str(saved_path),
        "updated_cells": updated_cells,
        "weather_applied": weather_updates,
        "validation": validation_report,
        "grid_summary": grid.get_summary(),
    }
