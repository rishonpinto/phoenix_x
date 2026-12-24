"""FastAPI application entry point for PHOENIX X - Fireline Intelligence."""

from contextlib import asynccontextmanager
from datetime import datetime
import heapq
import json
import math
from pathlib import Path
import random
import shutil
from typing import Any, AsyncIterator, Dict, List, Optional, Set, Tuple
import urllib.error
import urllib.parse
import urllib.request

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from benchmark_router import router as benchmark_router
from config import get_settings
from core.logger import get_logger
from core.system_manager import system_manager
from detectors import detect_fire_in_image, detect_grid_hotspots
from model_loader import get_spread_module, load_models, predict_spread_grid

logger = get_logger(__name__)
settings = get_settings()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "Data" if (BASE_DIR / "Data").exists() else BASE_DIR / "data"

_TERRAIN_SPREAD_FACTOR: Dict[str, float] = {
    "river": 0.0,
    "water": 0.0,
    "road": 0.0,
    "station": 0.0,
    "dry_grass": 1.25,
    "tree": 1.0,
    "wet_grass": 0.45,
    "grass": 0.65,
}

_TERRAIN_LABELS: Dict[str, str] = {
    "tree": "Trees",
    "wet_grass": "Wet Grass",
    "dry_grass": "Dry Grass",
    "grass": "Wet Grass",
    "river": "River",
    "water": "River",
    "road": "Road",
    "station": "Station",
}

_SUPPRESSION_EASE: Dict[str, float] = {
    "wet_grass": 1.0,
    "grass": 0.85,
    "dry_grass": 0.65,
    "tree": 0.55,
}

# Ground-crew traversal speeds (km/h); None means impassable (river without bridge)
_TERRAIN_TRAVEL_KMH: Dict[str, Optional[float]] = {
    "road": 42.0,
    "station": 32.0,
    "dry_grass": 15.0,
    "wet_grass": 13.0,
    "grass": 14.0,
    "tree": 9.0,
    "river": None,
}

_CLOCKWISE_WIND: Dict[str, str] = {"E": "S", "S": "W", "W": "N", "N": "E"}


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize local directories/dependencies and ML models on startup."""
    system_manager.startup()
    _app.state.models = load_models()
    logger.info(
        "Started %s v%s (offline_mode=%s, loaded_models=%s)",
        settings.app_name,
        settings.app_version,
        settings.offline_mode,
        list(_app.state.models.keys()),
    )
    try:
        yield
    finally:
        _app.state.models.clear()
        system_manager.shutdown()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Physics-based, multi-agent wildfire simulation and decision-support backend.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(benchmark_router, prefix="/api/benchmark", tags=["Benchmark"])


def _read_json(path: Path, default: Any) -> Any:
    """Safely read a JSON file, handling BOMs, empty files, and NaN/Infinity values."""
    if not path.exists():
        logger.warning("JSON file not found: %s", path)
        return default
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            raw = f.read().strip()
            if not raw:
                logger.warning("JSON file is empty: %s", path)
                return default
            return json.loads(raw, parse_constant=lambda _: None)
    except (json.JSONDecodeError, UnicodeDecodeError, OSError, ValueError) as exc:
        logger.exception("Failed to read JSON file %s: %s", path, exc)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to read {path.name}: {exc}",
        )


def _parse_burning_cells(raw_burning: Any, field_name: str = "burning") -> List[Tuple[int, int]]:
    """Parse cell coordinates from [[r, c], ...] or [{'row': r, 'col': c}, ...]."""
    if not isinstance(raw_burning, list):
        raise ValueError(f"'{field_name}' must be a list of [row, col] pairs")
    cells: List[Tuple[int, int]] = []
    for item in raw_burning:
        if isinstance(item, (list, tuple)) and len(item) == 2:
            cells.append((int(item[0]), int(item[1])))
        elif isinstance(item, dict) and "row" in item and "col" in item:
            cells.append((int(item["row"]), int(item["col"])))
        else:
            raise ValueError(f"Invalid {field_name} cell entry: {item!r}")
    return cells


def _norm_terrain(cell: Any) -> str:
    if not isinstance(cell, dict):
        return "tree"
    t = str(cell.get("terrain", "tree")).strip().lower()
    if t == "water":
        return "river"
    if t == "grass":
        return "wet_grass"
    return t


def _cell_spread_multiplier(cell: Any) -> float:
    """Return a terrain + fuel multiplier for a grid cell (0.0 for firebreaks)."""
    if not isinstance(cell, dict):
        return 1.0
    terrain = str(cell.get("terrain", "tree")).strip().lower()
    t_mult = _TERRAIN_SPREAD_FACTOR.get(terrain, 1.0)
    if t_mult == 0.0:
        return 0.0
    fuel = cell.get("fuel")
    if fuel is None:
        return t_mult
    try:
        fuel_val = float(fuel)
    except (TypeError, ValueError):
        return t_mult
    if fuel_val <= 0:
        return 0.0
    fuel_scale = max(0.25, min(1.3, fuel_val / 70.0))
    return t_mult * fuel_scale


def _compass_direction(dr: float, dc: float) -> Tuple[str, str]:
    """Return (short_code, full_name) for a grid movement vector (row=S+, col=E+)."""
    if abs(dr) < 1e-6 and abs(dc) < 1e-6:
        return ("CENTER", "Local / Stationary")
    angle = (math.degrees(math.atan2(-dr, dc)) + 360.0) % 360.0
    sectors = [
        ("E", "East"),
        ("NE", "North-East"),
        ("N", "North"),
        ("NW", "North-West"),
        ("W", "West"),
        ("SW", "South-West"),
        ("S", "South"),
        ("SE", "South-East"),
    ]
    idx = int(((angle + 22.5) % 360.0) // 45.0)
    return sectors[idx]


def _compute_crew_routing(
    stations: List[Tuple[int, int]],
    rows: int,
    cols: int,
    matrix: List[List[Any]],
    has_matrix: bool,
    cell_size_meters: float,
    burned_set: Set[Tuple[int, int]],
    fallback_speed_kmh: float,
) -> Tuple[
    List[List[float]],
    List[List[Optional[Tuple[int, int]]]],
    List[List[Optional[Tuple[int, int]]]],
]:
    """Run multi-source Dijkstra from all stations using road/terrain traversal speeds."""
    inf = float("inf")
    dist: List[List[float]] = [[inf for _ in range(cols)] for _ in range(rows)]
    parent: List[List[Optional[Tuple[int, int]]]] = [[None for _ in range(cols)] for _ in range(rows)]
    origin: List[List[Optional[Tuple[int, int]]]] = [[None for _ in range(cols)] for _ in range(rows)]

    if not stations:
        return dist, parent, origin

    dist_km = cell_size_meters / 1000.0
    heap: List[Tuple[float, int, int]] = []
    for sr, sc in stations:
        if 0 <= sr < rows and 0 <= sc < cols:
            dist[sr][sc] = 0.0
            origin[sr][sc] = (sr, sc)
            heapq.heappush(heap, (0.0, sr, sc))

    neighbors = ((-1, 0), (1, 0), (0, -1), (0, 1))
    while heap:
        cur_t, r, c = heapq.heappop(heap)
        if cur_t > dist[r][c]:
            continue
        cur_speed: Optional[float]
        if (r, c) in burned_set:
            cur_speed = 10.0
        elif has_matrix:
            cur_speed = _TERRAIN_TRAVEL_KMH.get(_norm_terrain(matrix[r][c]), fallback_speed_kmh)
        else:
            cur_speed = fallback_speed_kmh
        if cur_speed is None:
            continue

        for dr, dc in neighbors:
            nr, nc = r + dr, c + dc
            if not (0 <= nr < rows and 0 <= nc < cols):
                continue
            if (nr, nc) in burned_set:
                nxt_speed: Optional[float] = 10.0
            elif has_matrix:
                nxt_speed = _TERRAIN_TRAVEL_KMH.get(_norm_terrain(matrix[nr][nc]), fallback_speed_kmh)
            else:
                nxt_speed = fallback_speed_kmh
            if nxt_speed is None:
                continue

            avg_speed = 0.5 * (cur_speed + nxt_speed)
            step_min = (dist_km / max(1.0, avg_speed)) * 60.0
            new_t = cur_t + step_min
            if new_t < dist[nr][nc]:
                dist[nr][nc] = new_t
                parent[nr][nc] = (r, c)
                origin[nr][nc] = origin[r][c]
                heapq.heappush(heap, (new_t, nr, nc))

    return dist, parent, origin


@app.get("/api/info")
def read_root() -> Dict[str, Any]:
    """Return service metadata and grid configuration."""
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "offline_mode": settings.offline_mode,
        "grid_dimensions": f"{settings.grid_rows}x{settings.grid_cols}",
        "cell_size_meters": float(settings.cell_size_meters),
        "step_minutes": int(settings.simulation_step_minutes),
        "loaded_models": list(getattr(app.state, "models", {}).keys()),
        "docs_url": "/docs",
    }


@app.get("/health")
def health_check() -> Dict[str, Any]:
    """Return basic health status for local monitoring."""
    return {
        "status": "healthy",
        "service": settings.app_name,
        "initialized": system_manager.is_initialized,
    }


# --- Frontend Integration Endpoints ---


@app.get("/api/grid", tags=["Frontend"])
def get_grid() -> Any:
    grid_path = DATA_DIR / "processed" / "terrain" / "grid_64x64.json"
    return _read_json(grid_path, {"grid": []})


@app.get("/api/weather", tags=["Frontend"])
def get_weather() -> Any:
    weather_path = DATA_DIR / "raw" / "weather" / "weather_forecast_current.json"
    return _read_json(
        weather_path,
        {"weather_stations": [], "status": "no weather file found"},
    )


@app.get("/api/weather/live", tags=["Frontend"])
def get_live_weather(
    lat: float = 12.90,
    lon: float = 77.66,
    name: str = "Haralur, Bengaluru",
) -> Dict[str, Any]:
    """Fetch live weather for a region from Open-Meteo (no API key required)."""
    if not (math.isfinite(lat) and math.isfinite(lon) and -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        raise HTTPException(status_code=400, detail="Invalid latitude or longitude.")

    params = urllib.parse.urlencode(
        {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,weather_code",
            "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m",
            "forecast_hours": 12,
            "timezone": "auto",
        }
    )
    url = f"https://api.open-meteo.com/v1/forecast?{params}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "PhoenixX-FireWatch/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        logger.warning("Live weather lookup failed for (%s, %s): %s", lat, lon, exc)
        raise HTTPException(status_code=502, detail=f"Live weather lookup failed: {exc}")

    cur = payload.get("current") or {}
    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    hums = hourly.get("relative_humidity_2m") or []
    winds = hourly.get("wind_speed_10m") or []

    forecast = [
        {
            "time": times[i],
            "temperature": temps[i] if i < len(temps) else None,
            "humidity": hums[i] if i < len(hums) else None,
            "wind_speed": winds[i] if i < len(winds) else None,
        }
        for i in range(len(times))
    ]

    wind_deg = cur.get("wind_direction_10m")
    wind_dir_str = f"{round(float(wind_deg))}°" if isinstance(wind_deg, (int, float)) else "—"
    wmo_code = cur.get("weather_code")

    return {
        "status": "live",
        "source": "open-meteo",
        "weather_stations": [
            {
                "station_id": "LIVE-01",
                "name": name.strip() or "Selected Region",
                "latitude": payload.get("latitude", lat),
                "longitude": payload.get("longitude", lon),
                "temperature": cur.get("temperature_2m"),
                "humidity": cur.get("relative_humidity_2m"),
                "wind_speed": cur.get("wind_speed_10m"),
                "wind_direction": wind_dir_str,
                "condition": f"WMO {wmo_code}" if wmo_code is not None else "Live",
            }
        ],
        "forecast": forecast,
    }


@app.get("/api/alerts", tags=["Frontend"])
def get_alerts() -> Any:
    alerts_path = DATA_DIR / "alerts" / "current_alerts.json"
    return _read_json(alerts_path, {"alerts": []})


@app.post("/api/alerts", tags=["Frontend"])
def create_alert(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Append a new alert (e.g., manual chunk ignition) to current_alerts.json."""
    alerts_path = DATA_DIR / "alerts" / "current_alerts.json"
    alerts_path.parent.mkdir(parents=True, exist_ok=True)

    data = _read_json(alerts_path, {"alerts": []})
    if isinstance(data, list):
        alerts = data
    elif isinstance(data, dict):
        if not isinstance(data.get("alerts"), list):
            data["alerts"] = []
        alerts = data["alerts"]
    else:
        data = {"alerts": []}
        alerts = data["alerts"]

    alert = {
        "id": str(payload.get("id") or f"IGN-{int(datetime.now().timestamp() * 1000)}"),
        "title": str(payload.get("title") or "Manual Chunk Ignition"),
        "severity": str(payload.get("severity") or "High"),
        "status": str(payload.get("status") or "Active"),
        "location": str(payload.get("location") or "Live Map"),
        "timestamp": str(payload.get("timestamp") or datetime.now().strftime("%Y-%m-%d %H:%M IST")),
        "message": str(payload.get("message") or "Chunk ignited manually on Live Map."),
    }
    alerts.insert(0, alert)

    try:
        with open(alerts_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except OSError as exc:
        logger.exception("Failed to write alerts file %s: %s", alerts_path, exc)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to update {alerts_path.name}: {exc}",
        )

    return {"created": True, "alert": alert}


@app.put("/api/alerts/{alert_id}", tags=["Frontend"])
def acknowledge_alert(alert_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    alerts_path = DATA_DIR / "alerts" / "current_alerts.json"
    data = _read_json(alerts_path, {"alerts": []})
    raw_alerts = (
        data
        if isinstance(data, list)
        else data.get("alerts", [])
        if isinstance(data, dict)
        else []
    )
    alerts = raw_alerts if isinstance(raw_alerts, list) else []

    for alert in alerts:
        if isinstance(alert, dict) and str(alert.get("id")) == str(alert_id):
            alert["status"] = payload.get("status", "Acknowledged")
            try:
                with open(alerts_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            except OSError as exc:
                logger.exception("Failed to write alerts file %s: %s", alerts_path, exc)
                raise HTTPException(
                    status_code=500,
                    detail=f"Failed to update {alerts_path.name}: {exc}",
                )
            return {"updated": True, "alert": alert}

    raise HTTPException(status_code=404, detail="Alert not found")


@app.get("/api/models", tags=["Frontend"])
def list_models() -> Dict[str, Any]:
    models = getattr(app.state, "models", {})
    details: Dict[str, Any] = {}
    if "spread" in models:
        details["spread"] = {
            "type": "logistic_regression_h5",
            "task": "ensemble_fire_spread_and_optimal_fireline",
            "endpoint": "/api/predictions/run",
            "timeline_endpoint": "/api/predictions/timeline",
            "note": (
                "Simulated spread.py model enhanced with 24-trial Monte Carlo P10/P50/P90 cone, "
                "elevation slope gradients, road-routed Dijkstra ETAs, and greedy Top-3 containment"
            ),
        }
    if "detection" in models:
        det_obj = models["detection"]
        is_yolo = hasattr(det_obj, "predict")
        details["detection"] = {
            "type": "yolo_neural" if is_yolo else "spectral_heuristic_demo",
            "task": "image_fire_and_smoke_detection",
            "endpoint": "/api/detection/run",
            "note": (
                "Loaded trained YOLO weights from models/detection/fire_detection_v3.pt"
                if is_yolo
                else "Demo RGB/HSV heuristic (no .pt neural weights yet). Projects detections to 64x64."
            ),
        }
    details["grid_detector"] = {
        "type": "bfs_cluster_and_hazard_scanner",
        "task": "64x64_active_cluster_and_fuel_hotspot_detection",
        "endpoint": "/api/grid/detect",
        "note": "Clusters active fires, measures exposed perimeter, and ranks adjacent threats with spread_model.h5.",
    }
    return {"models": list(models.keys()), "details": details}


@app.post("/api/detection/run", tags=["Frontend"])
async def run_detection(
    file: UploadFile = File(...),
    model_name: Optional[str] = Form(None, alias="model"),
    conf_threshold: float = Form(0.35),
) -> Dict[str, Any]:
    models = getattr(app.state, "models", {})
    key = model_name or "detection"

    if key == "spread":
        raise HTTPException(
            status_code=400,
            detail=(
                "'spread' is a grid fire-spread model, not an image detector. "
                "Choose 'detection' to scan an uploaded photo or use Grid Detector below."
            ),
        )

    model = models.get(key) or models.get("detection")
    if model is None:
        raise HTTPException(status_code=503, detail="No image detector registered.")

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")

    raw_conf = float(conf_threshold) if math.isfinite(conf_threshold) else 0.35
    safe_conf = max(0.05, min(0.95, raw_conf))
    try:
        return detect_fire_in_image(
            image_bytes=image_bytes,
            filename=file.filename or "uploaded_image.png",
            model=model,
            conf_threshold=safe_conf,
            grid_rows=int(settings.grid_rows),
            grid_cols=int(settings.grid_cols),
        )
    except Exception as exc:
        logger.exception("Image detection failed: %s", exc)
        raise HTTPException(status_code=400, detail=f"Image detection failed: {exc}")


@app.post("/api/detection/apply-to-grid", tags=["Frontend"])
def apply_detection_to_grid(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Apply detected burning/burned coordinates onto grid_64x64.json (saves a backup first)."""
    grid_path = DATA_DIR / "processed" / "terrain" / "grid_64x64.json"
    backup_path = DATA_DIR / "processed" / "terrain" / "grid_64x64.backup.json"
    if not grid_path.exists():
        raise HTTPException(
            status_code=404,
            detail="grid_64x64.json not found; run generate_map.py first.",
        )

    try:
        burning_cells = set(_parse_burning_cells(payload.get("burning", []), "burning"))
        burned_cells = set(_parse_burning_cells(payload.get("burned", []), "burned"))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    try:
        if not backup_path.exists():
            shutil.copy2(grid_path, backup_path)
    except OSError as exc:
        logger.exception("Failed to back up %s: %s", grid_path, exc)
        raise HTTPException(status_code=500, detail=f"Failed to back up grid file: {exc}")

    data = _read_json(grid_path, {"grid": []})
    matrix = data if isinstance(data, list) else data.get("grid", [])
    if not isinstance(matrix, list) or not matrix or not isinstance(matrix[0], list):
        raise HTTPException(status_code=400, detail="Invalid 2D grid inside grid_64x64.json")

    applied_burning = 0
    applied_burned = 0
    skipped_barriers = 0

    for r, row_data in enumerate(matrix):
        if not isinstance(row_data, list):
            continue
        for c, cell in enumerate(row_data):
            if not isinstance(cell, dict):
                continue
            terrain = _norm_terrain(cell)
            if (r, c) in burning_cells:
                if terrain in ("river", "road", "station"):
                    skipped_barriers += 1
                    cell["fire"] = 0
                else:
                    cell["fire"] = 1
                    applied_burning += 1
            elif (r, c) in burned_cells:
                if terrain in ("river", "road", "station"):
                    skipped_barriers += 1
                    cell["fire"] = 0
                else:
                    cell["fire"] = 2
                    applied_burned += 1
            else:
                cell["fire"] = 0

    try:
        with open(grid_path, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except OSError as exc:
        logger.exception("Failed to write %s: %s", grid_path, exc)
        raise HTTPException(status_code=500, detail=f"Failed to save updated grid: {exc}")

    return {
        "updated": True,
        "applied_burning": applied_burning,
        "applied_burned": applied_burned,
        "skipped_firebreaks": skipped_barriers,
        "backup_created": backup_path.exists(),
    }


@app.post("/api/grid/restore", tags=["Frontend"])
def restore_original_grid() -> Dict[str, Any]:
    """Restore grid_64x64.json from its pre-detection backup."""
    grid_path = DATA_DIR / "processed" / "terrain" / "grid_64x64.json"
    backup_path = DATA_DIR / "processed" / "terrain" / "grid_64x64.backup.json"
    if not backup_path.exists():
        raise HTTPException(status_code=404, detail="No backup file found to restore.")
    try:
        shutil.copy2(backup_path, grid_path)
    except OSError as exc:
        logger.exception("Failed to restore %s: %s", grid_path, exc)
        raise HTTPException(status_code=500, detail=f"Failed to restore grid: {exc}")
    return {"restored": True}


@app.get("/api/grid/detect", tags=["Frontend"])
def run_grid_detect_get() -> Dict[str, Any]:
    return run_grid_detect({})


@app.post("/api/grid/detect", tags=["Frontend"])
def run_grid_detect(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Detect active fire clusters, burned scars, and high-risk fuel hotspots on the 64x64 grid."""
    grid_path = DATA_DIR / "processed" / "terrain" / "grid_64x64.json"
    raw_grid = payload.get("grid") if "grid" in payload else _read_json(grid_path, {"grid": []})
    models = getattr(app.state, "models", {})
    spread_model = models.get("spread")
    spread_mod = get_spread_module() if spread_model is not None else None
    try:
        return detect_grid_hotspots(
            raw_grid=raw_grid,
            spread_model=spread_model,
            spread_mod=spread_mod,
            wind=str(payload.get("wind", "E")),
            rate_kmh=float(payload.get("rate_kmh", 3.0)),
            moisture_pct=float(payload.get("moisture_pct", 8.0)),
            slope_deg=float(payload.get("slope_deg", 12.0)),
            fuel_threshold=float(payload.get("fuel_threshold", 75.0)),
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/predictions/run", tags=["Frontend"])
def run_prediction(payload: Dict[str, Any]) -> Dict[str, Any]:
    model = getattr(app.state, "models", {}).get("spread")
    if model is None:
        raise HTTPException(status_code=503, detail="Spread model not loaded")

    try:
        if "features" in payload:
            spread_mod = get_spread_module()
            X = np.atleast_2d(np.asarray(payload["features"], dtype=float))
            expected = len(spread_mod.FEATURE_NAMES)
            if (
                X.ndim != 2
                or X.shape[0] == 0
                or X.shape[1] != expected
                or not np.all(np.isfinite(X))
            ):
                raise ValueError(
                    f"Each feature row must have {expected} finite numbers: "
                    f"{spread_mod.FEATURE_NAMES}"
                )
            probs = [round(float(p), 4) for p in model.predict_proba(X)]
            return {
                "status": "completed",
                "model": "spread",
                "feature_names": spread_mod.FEATURE_NAMES,
                "probabilities": probs,
            }

        if payload.get("use_current_grid"):
            grid_path = DATA_DIR / "processed" / "terrain" / "grid_64x64.json"
            raw_grid = _read_json(grid_path, {"grid": []})
            matrix = (
                raw_grid
                if isinstance(raw_grid, list)
                else raw_grid.get("grid", [])
                if isinstance(raw_grid, dict)
                else []
            )
            if not isinstance(matrix, list) or not matrix or not isinstance(matrix[0], list):
                raise ValueError(
                    "grid_64x64.json is missing or not a 2D array; pass 'burning' explicitly."
                )
            rows = len(matrix)
            cols = len(matrix[0])
            burning_cells = [
                (r, c)
                for r, row_data in enumerate(matrix)
                if isinstance(row_data, list)
                for c, cell in enumerate(row_data)
                if isinstance(cell, dict) and cell.get("fire") == 1
            ]
        elif "burning" in payload:
            rows = int(payload.get("rows", 64))
            cols = int(payload.get("cols", 64))
            burning_cells = _parse_burning_cells(payload["burning"])
        else:
            raise ValueError(
                "Provide either 'burning' (with optional rows/cols), "
                "'use_current_grid': true, or 'features' (6 numbers)."
            )

        if rows < 1 or cols < 1 or rows * cols > 10000:
            raise ValueError("Grid dimensions must be positive and at most 10,000 cells.")

        top_k = max(1, min(100, int(payload.get("top_k", 15))))
        include_grid = bool(payload.get("include_grid", True))

        prediction = predict_spread_grid(
            model=model,
            burning_cells=burning_cells,
            rows=rows,
            cols=cols,
            wind=payload.get("wind", "E"),
            rate_kmh=float(payload.get("rate_kmh", 3.0)),
            moisture_pct=float(payload.get("moisture_pct", 8.0)),
            slope_deg=float(payload.get("slope_deg", 12.0)),
            top_k=top_k,
            include_grid=include_grid,
        )
    except HTTPException:
        raise
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.exception("Spread prediction failed: %s", exc)
        raise HTTPException(status_code=500, detail=f"Prediction failed: {exc}")

    return {"status": "completed", "model": "spread", "prediction": prediction}


@app.post("/api/predictions/timeline", tags=["Frontend"])
def run_prediction_timeline(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Forecast 10-min spread, Monte Carlo P10/P50/P90 cone, road-routed ETAs & greedy Top-3 plan."""
    model = getattr(app.state, "models", {}).get("spread")
    if model is None:
        raise HTTPException(status_code=503, detail="Spread model not loaded")

    try:
        spread_mod = get_spread_module()
        wind = str(payload.get("wind", "E")).strip().upper()
        if wind not in spread_mod.DIRS:
            raise ValueError(f"wind must be one of {sorted(spread_mod.DIRS.keys())}")

        rate_kmh = float(payload.get("rate_kmh", 3.0))
        moisture_pct = float(payload.get("moisture_pct", 8.0))
        slope_deg = float(payload.get("slope_deg", 12.0))
        step_minutes = max(1, min(60, int(payload.get("step_minutes", 10))))
        steps = max(1, min(36, int(payload.get("steps", 12))))
        threshold = float(payload.get("threshold", 0.45))
        burn_duration_minutes = max(step_minutes, int(payload.get("burn_duration_minutes", 60)))
        crew_speed_kmh = float(payload.get("crew_speed_kmh", 20.0))
        mobilisation_min = max(0.0, min(60.0, float(payload.get("mobilisation_min", 4.0))))
        mc_trials = max(0, min(40, int(payload.get("mc_trials", 24))))

        if not all(
            math.isfinite(v)
            for v in (rate_kmh, moisture_pct, slope_deg, threshold, crew_speed_kmh, mobilisation_min)
        ):
            raise ValueError("Numeric forecast parameters must be finite.")
        rate_kmh = max(0.0, min(50.0, rate_kmh))
        moisture_pct = max(0.0, min(100.0, moisture_pct))
        slope_deg = max(0.0, min(60.0, slope_deg))
        threshold = max(0.05, min(0.95, threshold))
        crew_speed_kmh = max(3.0, min(80.0, crew_speed_kmh))

        grid_path = DATA_DIR / "processed" / "terrain" / "grid_64x64.json"
        raw_grid = _read_json(grid_path, {"grid": [], "cell_size_meters": 100})
        cell_size_meters = float(
            raw_grid.get("cell_size_meters", 100) if isinstance(raw_grid, dict) else 100
        )
        if cell_size_meters <= 0:
            cell_size_meters = 100.0
        matrix = (
            raw_grid
            if isinstance(raw_grid, list)
            else raw_grid.get("grid", [])
            if isinstance(raw_grid, dict)
            else []
        )

        has_matrix = isinstance(matrix, list) and len(matrix) > 0 and isinstance(matrix[0], list)
        if has_matrix:
            rows = len(matrix)
            cols = len(matrix[0])
        elif "burning" in payload:
            rows = max(1, min(100, int(payload.get("rows", 64))))
            cols = max(1, min(100, int(payload.get("cols", 64))))
            matrix = []
        else:
            raise ValueError("grid_64x64.json is missing; run generate_map.py first.")

        if "burning" in payload:
            raw_burning = _parse_burning_cells(payload["burning"], "burning")
            initial_burning = [
                (r, c) for (r, c) in raw_burning if 0 <= r < rows and 0 <= c < cols
            ]
            custom_set = set(initial_burning)
            if "burned" in payload:
                initial_burned = {
                    (r, c)
                    for (r, c) in _parse_burning_cells(payload["burned"], "burned")
                    if 0 <= r < rows and 0 <= c < cols and (r, c) not in custom_set
                }
            elif has_matrix:
                initial_burned = {
                    (r, c)
                    for r, row_data in enumerate(matrix)
                    for c, cell in enumerate(row_data)
                    if isinstance(cell, dict) and cell.get("fire") == 2 and (r, c) not in custom_set
                }
            else:
                initial_burned = set()
        else:
            initial_burning = [
                (r, c)
                for r, row_data in enumerate(matrix)
                if isinstance(row_data, list)
                for c, cell in enumerate(row_data)
                if isinstance(cell, dict) and cell.get("fire") == 1
            ]
            initial_burned = {
                (r, c)
                for r, row_data in enumerate(matrix)
                if isinstance(row_data, list)
                for c, cell in enumerate(row_data)
                if isinstance(cell, dict) and cell.get("fire") == 2
            }

        mult_grid: List[List[float]] = [
            [
                _cell_spread_multiplier(matrix[r][c]) if has_matrix else 1.0
                for c in range(cols)
            ]
            for r in range(rows)
        ]
        elev_grid: List[List[Optional[float]]] = [
            [
                float(matrix[r][c]["elevation"])
                if has_matrix
                and isinstance(matrix[r][c], dict)
                and isinstance(matrix[r][c].get("elevation"), (int, float))
                else None
                for c in range(cols)
            ]
            for r in range(rows)
        ]
        stations: List[Tuple[int, int]] = []
        if has_matrix:
            for r in range(rows):
                for c in range(cols):
                    if _norm_terrain(matrix[r][c]) == "station":
                        stations.append((r, c))

        area_per_chunk_ha = (cell_size_meters * cell_size_meters) / 10000.0
        dt_frac = step_minutes / 60.0
        burn_duration_steps = max(1, int(round(burn_duration_minutes / step_minutes)))
        cardinal_offsets = list(spread_mod.DIRS.values())
        use_fast_lookup = len(getattr(spread_mod, "FEATURE_NAMES", [])) == 6

        def _build_prob_lookup(
            rate_s: float, moist_s: float, slope_s: float
        ) -> Dict[Tuple[int, float, float], float]:
            if not use_fast_lookup:
                return {}
            combo_keys: List[Tuple[int, float, float]] = []
            combo_features: List[List[float]] = []
            for bn in range(5):
                for dw in (0.0, 1.0):
                    for uw in (0.0, 1.0):
                        combo_keys.append((bn, dw, uw))
                        combo_features.append(
                            [float(bn), dw, uw, rate_s / 5.0, moist_s / 30.0, slope_s / 30.0]
                        )
            combo_probs = np.clip(
                model.predict_proba(np.asarray(combo_features, dtype=float)), 0.0, 0.9999
            )
            return {
                key: 1.0 - (1.0 - float(p_hr)) ** dt_frac
                for key, p_hr in zip(combo_keys, combo_probs)
            }

        def _slope_factor(r: int, c: int, active_set: Set[Tuple[int, int]]) -> float:
            """Local terrain slope adjustment: faster uphill, slower downhill."""
            target_elev = elev_grid[r][c]
            if target_elev is None:
                return 1.0
            diffs: List[float] = []
            for dr, dc in cardinal_offsets:
                nr, nc = r + dr, c + dc
                if (nr, nc) in active_set:
                    src_elev = elev_grid[nr][nc]
                    if src_elev is not None:
                        diffs.append(target_elev - src_elev)
            if not diffs:
                return 1.0
            avg_diff = sum(diffs) / len(diffs)
            local_deg = math.degrees(math.atan2(avg_diff, cell_size_meters))
            return max(0.75, min(1.5, 1.0 + 0.025 * local_deg))

        def _frontier_step_probs(
            active_set: Set[Tuple[int, int]],
            burned_set_ref: Set[Tuple[int, int]],
            blocked_set: Set[Tuple[int, int]],
            wind_s: str,
            rate_s: float,
            moist_s: float,
            slope_s: float,
            lookup_s: Dict[Tuple[int, float, float], float],
        ) -> Dict[Tuple[int, int], float]:
            if not active_set:
                return {}
            candidates: Set[Tuple[int, int]] = set()
            for (br, bc) in active_set:
                for dr, dc in cardinal_offsets:
                    nr, nc = br + dr, bc + dc
                    if 0 <= nr < rows and 0 <= nc < cols:
                        cell = (nr, nc)
                        if (
                            cell not in active_set
                            and cell not in burned_set_ref
                            and cell not in blocked_set
                        ):
                            candidates.add(cell)
            if not candidates:
                return {}

            out: Dict[Tuple[int, int], float] = {}
            down_dr, down_dc = spread_mod.DIRS[wind_s]
            up_dr, up_dc = spread_mod.DIRS[spread_mod.OPPOSITE[wind_s]]

            if use_fast_lookup and lookup_s:
                for cell in candidates:
                    r, c = cell
                    mult = mult_grid[r][c]
                    if mult <= 0.0:
                        out[cell] = 0.0
                        continue
                    bn = 0
                    for dr, dc in cardinal_offsets:
                        if (r + dr, c + dc) in active_set:
                            bn += 1
                    dw = 1.0 if (r + down_dr, c + down_dc) in active_set else 0.0
                    uw = 1.0 if (r + up_dr, c + up_dc) in active_set else 0.0
                    p_step = lookup_s[(bn, dw, uw)]
                    s_factor = _slope_factor(r, c, active_set)
                    out[cell] = min(0.99, p_step * mult * s_factor)
                return out

            ordered = list(candidates)
            feature_rows = [
                spread_mod.chunk_features(
                    active_set, cell, rows, cols, wind_s, rate_s, moist_s, slope_s
                )
                for cell in ordered
            ]
            hourly_probs = np.clip(
                model.predict_proba(np.asarray(feature_rows, dtype=float)), 0.0, 0.9999
            )
            for cell, p_hr in zip(ordered, hourly_probs):
                p_step = 1.0 - (1.0 - float(p_hr)) ** dt_frac
                mult = mult_grid[cell[0]][cell[1]]
                s_factor = _slope_factor(cell[0], cell[1], active_set)
                out[cell] = min(0.99, p_step * mult * s_factor) if mult > 0.0 else 0.0
            return out

        def _simulate(
            wind_s: str = wind,
            rate_s: float = rate_kmh,
            moist_s: float = moisture_pct,
            slope_s: float = slope_deg,
            lookup_s: Optional[Dict[Tuple[int, float, float], float]] = None,
            blocked_cells: Optional[Set[Tuple[int, int]]] = None,
            build_frames: bool = False,
            rng: Optional[random.Random] = None,
        ) -> Dict[str, Any]:
            blocked = blocked_cells or set()
            lp = lookup_s if lookup_s is not None else _build_prob_lookup(rate_s, moist_s, slope_s)
            burning_ages: Dict[Tuple[int, int], int] = {cell: 0 for cell in initial_burning}
            burned_set: Set[Tuple[int, int]] = set(initial_burned)
            survival: Dict[Tuple[int, int], float] = {}
            eta_map: Dict[Tuple[int, int], int] = {}
            max_cum_prob: Dict[Tuple[int, int], float] = {}
            ignited_cells: Set[Tuple[int, int]] = set()
            affected_by_step: List[int] = [len(burning_ages) + len(burned_set)]
            frames: List[Dict[str, Any]] = []

            def _record_frame(
                step_idx: int,
                newly_list: List[Tuple[int, int]],
                step_probs: Dict[Tuple[int, int], float],
                cum_probs: Dict[Tuple[int, int], float],
            ) -> None:
                if not build_frames:
                    return
                risk_entries: List[List[Any]] = []
                max_prob = 0.0
                for cell, cp in cum_probs.items():
                    if cell in burning_ages or cell in burned_set or cp <= 0.005:
                        continue
                    sp = step_probs.get(cell, 0.0)
                    if cp > max_prob:
                        max_prob = cp
                    risk_entries.append([cell[0], cell[1], round(sp, 3), round(cp, 3)])
                if len(risk_entries) > 1500:
                    risk_entries.sort(key=lambda item: item[3], reverse=True)
                    risk_entries = risk_entries[:1500]
                b_count = len(burning_ages)
                bd_count = len(burned_set)
                frames.append(
                    {
                        "step": step_idx,
                        "minute": step_idx * step_minutes,
                        "burning": [[r, c] for (r, c) in burning_ages.keys()],
                        "newly_ignited": [[r, c] for (r, c) in newly_list],
                        "burned": [[r, c] for (r, c) in burned_set],
                        "risk": risk_entries,
                        "stats": {
                            "burning_count": b_count,
                            "new_count": len(newly_list),
                            "burned_count": bd_count,
                            "affected_area_ha": round((b_count + bd_count) * area_per_chunk_ha, 2),
                            "at_risk_count": len(risk_entries),
                            "max_prob": round(max_prob, 3),
                        },
                    }
                )

            t0_step_probs = _frontier_step_probs(
                set(burning_ages.keys()), burned_set, blocked, wind_s, rate_s, moist_s, slope_s, lp
            )
            t0_cum_probs = {cell: p for cell, p in t0_step_probs.items() if p > 0.0}
            for cell, cp in t0_cum_probs.items():
                if cp > max_cum_prob.get(cell, 0.0):
                    max_cum_prob[cell] = cp
            _record_frame(0, [], t0_step_probs, t0_cum_probs)

            for step_idx in range(1, steps + 1):
                active_now = set(burning_ages.keys())
                step_probs = _frontier_step_probs(
                    active_now, burned_set, blocked, wind_s, rate_s, moist_s, slope_s, lp
                )

                newly_ignited: List[Tuple[int, int]] = []
                if rng is not None:
                    for cell, p_adj in step_probs.items():
                        if p_adj > 0.0 and rng.random() < p_adj:
                            newly_ignited.append(cell)
                            ignited_cells.add(cell)
                            if cell not in eta_map:
                                eta_map[cell] = step_idx * step_minutes
                else:
                    for cell, p_adj in step_probs.items():
                        if p_adj <= 0.0:
                            continue
                        new_surv = survival.get(cell, 1.0) * (1.0 - p_adj)
                        survival[cell] = new_surv
                        cum_p = 1.0 - new_surv
                        if cum_p > max_cum_prob.get(cell, 0.0):
                            max_cum_prob[cell] = cum_p
                        if cum_p >= threshold:
                            newly_ignited.append(cell)
                            ignited_cells.add(cell)
                            if cell not in eta_map:
                                eta_map[cell] = step_idx * step_minutes

                expired = [
                    cell for cell, age in burning_ages.items() if age + 1 >= burn_duration_steps
                ]
                for cell in list(burning_ages.keys()):
                    burning_ages[cell] += 1
                for cell in expired:
                    burning_ages.pop(cell, None)
                    burned_set.add(cell)
                    survival.pop(cell, None)

                for cell in newly_ignited:
                    burning_ages[cell] = 0
                    survival.pop(cell, None)

                affected_by_step.append(len(burning_ages) + len(burned_set))

                if build_frames:
                    next_step_probs = _frontier_step_probs(
                        set(burning_ages.keys()),
                        burned_set,
                        blocked,
                        wind_s,
                        rate_s,
                        moist_s,
                        slope_s,
                        lp,
                    )
                    cum_probs = {
                        cell: 1.0 - s
                        for cell, s in survival.items()
                        if cell not in burning_ages and cell not in burned_set
                    }
                    _record_frame(step_idx, newly_ignited, next_step_probs, cum_probs)

            return {
                "frames": frames,
                "eta_map": eta_map,
                "max_cum_prob": max_cum_prob,
                "ignited_cells": ignited_cells,
                "affected_by_step": affected_by_step,
                "new_count": len(eta_map),
            }

        base_lookup = _build_prob_lookup(rate_kmh, moisture_pct, slope_deg)
        baseline = _simulate(lookup_s=base_lookup, build_frames=True)
        frames = baseline["frames"]
        eta_map: Dict[Tuple[int, int], int] = baseline["eta_map"]
        max_cum_prob: Dict[Tuple[int, int], float] = baseline["max_cum_prob"]
        baseline_new_count: int = baseline["new_count"]
        baseline_affected_by_step: List[int] = baseline["affected_by_step"]

        mc_hit_counts: Dict[Tuple[int, int], int] = {}
        mc_step_matrix: List[List[int]] = []
        if mc_trials > 0 and initial_burning:
            mc_rng = random.Random(1337)
            for _ in range(mc_trials):
                trial = _simulate(lookup_s=base_lookup, build_frames=False, rng=mc_rng)
                mc_step_matrix.append(trial["affected_by_step"])
                for cell in trial["ignited_cells"]:
                    mc_hit_counts[cell] = mc_hit_counts.get(cell, 0) + 1
        else:
            mc_step_matrix.append(baseline_affected_by_step)

        mc_prob_map: Dict[Tuple[int, int], float] = (
            {cell: cnt / mc_trials for cell, cnt in mc_hit_counts.items()}
            if mc_trials > 0 and initial_burning
            else {}
        )

        for frame in frames:
            seen_coords: Set[Tuple[int, int]] = set()
            burning_now = {(r, c) for r, c in frame["burning"]}
            burned_now = {(r, c) for r, c in frame["burned"]}
            for entry in frame["risk"]:
                cell = (entry[0], entry[1])
                seen_coords.add(cell)
                entry.append(round(mc_prob_map.get(cell, 0.0), 3))
            if frame["step"] == 0 and mc_prob_map:
                extra_mc = sorted(
                    (
                        (cell, mp)
                        for cell, mp in mc_prob_map.items()
                        if cell not in seen_coords
                        and cell not in burning_now
                        and cell not in burned_now
                        and mp >= 0.15
                    ),
                    key=lambda kv: kv[1],
                    reverse=True,
                )[:300]
                for (r, c), mp in extra_mc:
                    frame["risk"].append([r, c, 0.0, 0.0, round(mp, 3)])

        arr_mc = np.asarray(mc_step_matrix, dtype=float)
        p10_vals = np.percentile(arr_mc, 10, axis=0)
        p50_vals = np.percentile(arr_mc, 50, axis=0)
        p90_vals = np.percentile(arr_mc, 90, axis=0)

        dist_grid, parent_grid, origin_grid = _compute_crew_routing(
            stations=stations,
            rows=rows,
            cols=cols,
            matrix=matrix,
            has_matrix=has_matrix,
            cell_size_meters=cell_size_meters,
            burned_set=initial_burned,
            fallback_speed_kmh=crew_speed_kmh,
        )

        def _crew_route_info(r: int, c: int) -> Dict[str, Any]:
            if stations and math.isfinite(dist_grid[r][c]):
                path: List[List[int]] = []
                cur: Optional[Tuple[int, int]] = (r, c)
                limit = rows * cols
                while cur is not None and len(path) < limit:
                    path.append([cur[0], cur[1]])
                    cur = parent_grid[cur[0]][cur[1]]
                path.reverse()
                st_orig = origin_grid[r][c]
                route_dist_m = max(0, (len(path) - 1) * cell_size_meters)
                eta_min = max(3, int(math.ceil(mobilisation_min + dist_grid[r][c])))
                return {
                    "row": st_orig[0] if st_orig else None,
                    "col": st_orig[1] if st_orig else None,
                    "distance_m": round(route_dist_m),
                    "crew_eta_min": eta_min,
                    "route_type": "road_routed",
                    "route_path": path,
                }
            if stations:
                best = min(stations, key=lambda st: math.hypot(r - st[0], c - st[1]))
                dist_m = math.hypot(r - best[0], c - best[1]) * cell_size_meters
                speed_m_per_min = (crew_speed_kmh * 1000.0) / 60.0
                return {
                    "row": best[0],
                    "col": best[1],
                    "distance_m": round(dist_m),
                    "crew_eta_min": max(3, int(math.ceil(mobilisation_min + (dist_m / speed_m_per_min)))),
                    "route_type": "direct_estimate",
                    "route_path": [[best[0], best[1]], [r, c]],
                }
            return {
                "row": None,
                "col": None,
                "distance_m": None,
                "crew_eta_min": int(math.ceil(mobilisation_min + 6)),
                "route_type": "default_estimate",
                "route_path": [],
            }

        def _adjacent_barriers(r: int, c: int) -> List[str]:
            found: Set[str] = set()
            for dr, dc in cardinal_offsets:
                nr, nc = r + dr, c + dc
                if not (0 <= nr < rows and 0 <= nc < cols):
                    continue
                if (nr, nc) in initial_burned:
                    found.add("burned scar")
                elif has_matrix:
                    nt = _norm_terrain(matrix[nr][nc])
                    if nt in ("river", "road", "station"):
                        found.add(nt)
            return sorted(found)

        eta_list = [
            [
                r,
                c,
                eta_min,
                round(max_cum_prob.get((r, c), 1.0), 3),
                round(mc_prob_map.get((r, c), 0.0), 3),
            ]
            for (r, c), eta_min in sorted(eta_map.items(), key=lambda kv: kv[1])
        ]

        if initial_burning and eta_map:
            c0_r = sum(r for r, _ in initial_burning) / len(initial_burning)
            c0_c = sum(c for _, c in initial_burning) / len(initial_burning)
            mean_dr = sum(r - c0_r for r, _ in eta_map.keys()) / len(eta_map)
            mean_dc = sum(c - c0_c for _, c in eta_map.keys()) / len(eta_map)
            dir_code, dir_label = _compass_direction(mean_dr, mean_dc)
            max_reach_m = max(
                math.hypot(r - c0_r, c - c0_c) * cell_size_meters for r, c in eta_map.keys()
            )
            next_ignition_eta_min: Optional[int] = min(eta_map.values())
        else:
            c0_r = sum(r for r, _ in initial_burning) / len(initial_burning) if initial_burning else 0.0
            c0_c = sum(c for _, c in initial_burning) / len(initial_burning) if initial_burning else 0.0
            dir_code, dir_label = ("CENTER", "No expansion predicted")
            max_reach_m = 0.0
            next_ignition_eta_min = None

        peak_new_count = 0
        peak_window = "Stable"
        for frame in frames[1:]:
            nc_ = frame["stats"]["new_count"]
            if nc_ > peak_new_count:
                peak_new_count = nc_
                m = frame["minute"]
                peak_window = f"T+{max(0, m - step_minutes)}m–T+{m}m (+{nc_} chunk{'s' if nc_ != 1 else ''})"

        station_threat: Optional[Dict[str, Any]] = None
        if stations and (initial_burning or eta_map):
            best_s_eta: Optional[int] = None
            best_s_coord: Optional[Tuple[int, int]] = None
            nearest_s_dist: Optional[float] = None
            nearest_s_coord: Optional[Tuple[int, int]] = None
            for (sr, sc) in stations:
                dist_m = math.hypot(sr - c0_r, sc - c0_c) * cell_size_meters
                if nearest_s_dist is None or dist_m < nearest_s_dist:
                    nearest_s_dist = dist_m
                    nearest_s_coord = (sr, sc)
                for dr, dc in cardinal_offsets:
                    nb = (sr + dr, sc + dc)
                    nb_eta = 0 if nb in initial_burning else eta_map.get(nb)
                    if nb_eta is not None and (best_s_eta is None or nb_eta < best_s_eta):
                        best_s_eta = nb_eta
                        best_s_coord = (sr, sc)
            chosen_s = best_s_coord or nearest_s_coord
            if chosen_s is not None:
                station_threat = {
                    "row": chosen_s[0],
                    "col": chosen_s[1],
                    "distance_m": round(math.hypot(chosen_s[0] - c0_r, chosen_s[1] - c0_c) * cell_size_meters),
                    "eta_min": best_s_eta,
                }

        tree_eta_min: Optional[int] = None
        barrier_contact_eta_min: Optional[int] = None
        if has_matrix and eta_map:
            for (r, c), eta_min in eta_map.items():
                if _norm_terrain(matrix[r][c]) == "tree":
                    if tree_eta_min is None or eta_min < tree_eta_min:
                        tree_eta_min = eta_min
                for dr, dc in cardinal_offsets:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < rows and 0 <= nc < cols:
                        if _norm_terrain(matrix[nr][nc]) in ("river", "road", "station"):
                            if barrier_contact_eta_min is None or eta_min < barrier_contact_eta_min:
                                barrier_contact_eta_min = eta_min

        initial_burning_set = set(initial_burning)
        candidate_pool: Set[Tuple[int, int]] = set()
        if eta_map:
            sorted_eta = sorted(
                eta_map.keys(),
                key=lambda cell: (
                    eta_map[cell],
                    -mc_prob_map.get(cell, 0.0),
                    -len(_adjacent_barriers(cell[0], cell[1])),
                ),
            )
            candidate_pool.update(sorted_eta[:18])
        else:
            mc_sorted = sorted(
                (
                    cell
                    for cell in set(max_cum_prob.keys()) | set(mc_prob_map.keys())
                    if cell not in initial_burning_set
                    and cell not in initial_burned
                    and mult_grid[cell[0]][cell[1]] > 0.0
                ),
                key=lambda cell: (mc_prob_map.get(cell, 0.0), max_cum_prob.get(cell, 0.0)),
                reverse=True,
            )
            candidate_pool.update(mc_sorted[:12])

        candidates = [
            cell
            for cell in candidate_pool
            if cell not in initial_burning_set
            and cell not in initial_burned
            and mult_grid[cell[0]][cell[1]] > 0.0
        ]

        def _score_candidate(
            cand: Tuple[int, int],
            saved_count: int,
            ref_max_saved: int,
        ) -> Dict[str, Any]:
            r, c = cand
            terrain_key = _norm_terrain(matrix[r][c]) if has_matrix else "tree"
            terrain_label = _TERRAIN_LABELS.get(terrain_key, terrain_key.replace("_", " ").title())
            fuel_val = matrix[r][c].get("fuel") if has_matrix and isinstance(matrix[r][c], dict) else None
            elev_val = matrix[r][c].get("elevation") if has_matrix and isinstance(matrix[r][c], dict) else None
            barriers = _adjacent_barriers(r, c)
            crew_info = _crew_route_info(r, c)
            fire_eta = eta_map.get(cand)
            cum_p = round(max_cum_prob.get(cand, 0.0), 3)
            mc_p = round(mc_prob_map.get(cand, 0.0), 3)

            ease = _SUPPRESSION_EASE.get(terrain_key, 0.7)
            if isinstance(fuel_val, (int, float)) and fuel_val > 0:
                ease *= max(0.7, min(1.15, 1.15 - (float(fuel_val) / 220.0)))

            crew_eta = crew_info["crew_eta_min"]
            if fire_eta is None:
                lead_margin: Optional[int] = None
                feasibility = 1.0
                urgency = "MONITOR"
                action_label = f"Stage / monitor ({round(max(cum_p, mc_p) * 100)}%)"
                recommended_action_at_min: Optional[int] = 0
            else:
                lead_margin = fire_eta - crew_eta
                if lead_margin < 0:
                    feasibility = 0.35
                    urgency = "FALLBACK"
                    action_label = f"Front leads by ~{abs(lead_margin)}m"
                    recommended_action_at_min = 0
                elif lead_margin <= 10:
                    feasibility = 0.9
                    urgency = "CRITICAL"
                    action_label = "Deploy NOW"
                    recommended_action_at_min = 0
                elif lead_margin <= 25:
                    feasibility = 1.0
                    urgency = "HIGH"
                    start_by = max(0, lead_margin - 5)
                    action_label = f"Start by T+{start_by}m"
                    recommended_action_at_min = start_by
                else:
                    feasibility = 1.0
                    urgency = "MEDIUM"
                    start_by = max(0, lead_margin - 10)
                    action_label = f"Start by T+{start_by}m"
                    recommended_action_at_min = start_by

            if barriers:
                tactic = f"Anchor fireline to {barriers[0]}"
            elif terrain_key == "wet_grass":
                tactic = "Wet-line buffer hold"
            elif terrain_key == "dry_grass":
                tactic = "Direct cut & douse"
            elif terrain_key == "tree":
                tactic = "Cut canopy break"
            else:
                tactic = "Direct flank attack"

            crews_needed = (
                2
                if (
                    saved_count >= 7
                    or (terrain_key == "tree" and isinstance(fuel_val, (int, float)) and fuel_val >= 75)
                )
                else 1
            )

            impact_pts = (
                (saved_count / ref_max_saved) * 55.0
                if ref_max_saved > 0
                else max(cum_p, mc_p) * 40.0
            )
            reach_pts = feasibility * 20.0
            anchor_pts = min(15.0, len(barriers) * 7.5)
            ease_pts = min(10.0, ease * 10.0)
            score = int(round(max(1.0, min(99.0, impact_pts + reach_pts + anchor_pts + ease_pts))))

            reason_parts = []
            if saved_count > 0:
                reason_parts.append(
                    f"Cuts ~{saved_count} chunk{'s' if saved_count != 1 else ''} ({round(saved_count * area_per_chunk_ha, 2)} ha)"
                )
            else:
                reason_parts.append(f"{round(max(cum_p, mc_p) * 100)}% risk")
            if barriers:
                reason_parts.append(f"anchored by {' & '.join(barriers)}")
            if crew_info["route_type"] == "road_routed":
                reason_parts.append(f"road-routed {crew_eta}m")
            if lead_margin is not None and lead_margin < 0:
                reason_parts.append("indirect flank line")

            return {
                "row": r,
                "col": c,
                "coords_m": [int(c * cell_size_meters), int(r * cell_size_meters)],
                "terrain": terrain_key,
                "terrain_label": terrain_label,
                "elevation": elev_val,
                "fuel": fuel_val,
                "fire_eta_min": fire_eta,
                "ignition_prob": cum_p,
                "mc_prob": mc_p,
                "nearest_station": crew_info,
                "crew_eta_min": crew_eta,
                "lead_margin_min": lead_margin,
                "recommended_action_at_min": recommended_action_at_min,
                "action_label": action_label,
                "urgency": urgency,
                "chunks_saved": saved_count,
                "marginal_chunks_saved": saved_count,
                "area_saved_ha": round(saved_count * area_per_chunk_ha, 2),
                "adjacent_barriers": barriers,
                "crews_needed": crews_needed,
                "tactic": tactic,
                "efficiency_score": score,
                "reason": "; ".join(reason_parts),
                "optimal_plan": False,
            }

        r1_savings: Dict[Tuple[int, int], int] = {}
        max_r1_saved = 0
        for cand in candidates:
            cf = _simulate(lookup_s=base_lookup, blocked_cells={cand}, build_frames=False)
            saved = max(0, baseline_new_count - cf["new_count"])
            r1_savings[cand] = saved
            if saved > max_r1_saved:
                max_r1_saved = saved

        r1_scored = [
            _score_candidate(cand, r1_savings[cand], max_r1_saved) for cand in candidates
        ]
        r1_scored.sort(
            key=lambda x: (
                -x["efficiency_score"],
                -x["chunks_saved"],
                x["fire_eta_min"] if x["fire_eta_min"] is not None else 9999,
            )
        )

        selected_optimal: List[Dict[str, Any]] = []
        locked_set: Set[Tuple[int, int]] = set()
        current_remaining = baseline_new_count

        if r1_scored:
            first_pick = dict(r1_scored[0])
            first_pick["optimal_plan"] = True
            first_pick["marginal_chunks_saved"] = first_pick["chunks_saved"]
            selected_optimal.append(first_pick)
            locked_set.add((first_pick["row"], first_pick["col"]))
            current_remaining = max(0, baseline_new_count - first_pick["chunks_saved"])

        for _round in range(2):
            if current_remaining <= 0 or len(locked_set) >= len(candidates):
                break
            remaining_cands = [c for c in candidates if c not in locked_set][:12]
            if not remaining_cands:
                break
            round_savings: Dict[Tuple[int, int], int] = {}
            max_m_saved = 0
            for cand in remaining_cands:
                cf = _simulate(lookup_s=base_lookup, blocked_cells=locked_set | {cand}, build_frames=False)
                m_saved = max(0, current_remaining - cf["new_count"])
                round_savings[cand] = m_saved
                if m_saved > max_m_saved:
                    max_m_saved = m_saved
            if max_m_saved <= 0:
                break

            round_scored = [
                _score_candidate(cand, round_savings[cand], max_m_saved)
                for cand in remaining_cands
            ]
            round_scored.sort(
                key=lambda x: (
                    -x["marginal_chunks_saved"],
                    -x["efficiency_score"],
                    x["fire_eta_min"] if x["fire_eta_min"] is not None else 9999,
                )
            )
            pick = dict(round_scored[0])
            pick["optimal_plan"] = True
            pick["chunks_saved"] = r1_savings.get((pick["row"], pick["col"]), pick["marginal_chunks_saved"])
            pick["area_saved_ha"] = round(pick["marginal_chunks_saved"] * area_per_chunk_ha, 2)
            if pick["marginal_chunks_saved"] > 0:
                pick["reason"] = (
                    f"+{pick['marginal_chunks_saved']} extra chunk{'s' if pick['marginal_chunks_saved'] != 1 else ''} saved after prior line; "
                    + pick["reason"].split("; ", 1)[-1]
                )
            selected_optimal.append(pick)
            locked_set.add((pick["row"], pick["col"]))
            current_remaining = max(0, current_remaining - pick["marginal_chunks_saved"])

        ai_recommendations: List[Dict[str, Any]] = []
        for idx, rec in enumerate(selected_optimal, start=1):
            rec["rank"] = idx
            ai_recommendations.append(rec)
        for backup in r1_scored:
            if len(ai_recommendations) >= 6:
                break
            if (backup["row"], backup["col"]) in locked_set:
                continue
            b_copy = dict(backup)
            b_copy["rank"] = len(ai_recommendations) + 1
            ai_recommendations.append(b_copy)

        optimal_cells = {(rec["row"], rec["col"]) for rec in selected_optimal}
        if optimal_cells and baseline_new_count > 0:
            cf_opt = _simulate(lookup_s=base_lookup, blocked_cells=optimal_cells, build_frames=False)
            with_ai_affected = cf_opt["affected_by_step"]
            saved_total = max(0, baseline_new_count - cf_opt["new_count"])
            reduction_pct = round((saved_total / baseline_new_count) * 100.0, 1)
            combined_plan: Dict[str, Any] = {
                "chunks_count": len(optimal_cells),
                "baseline_new_chunks": baseline_new_count,
                "projected_remaining_chunks": cf_opt["new_count"],
                "chunks_saved": saved_total,
                "area_saved_ha": round(saved_total * area_per_chunk_ha, 2),
                "reduction_pct": reduction_pct,
                "verdict": (
                    "High Containment"
                    if reduction_pct >= 65
                    else "Partial Containment"
                    if reduction_pct >= 30
                    else "Indirect Line Advised"
                ),
            }
        else:
            with_ai_affected = baseline_affected_by_step
            combined_plan = {
                "chunks_count": len(optimal_cells),
                "baseline_new_chunks": baseline_new_count,
                "projected_remaining_chunks": baseline_new_count,
                "chunks_saved": 0,
                "area_saved_ha": 0.0,
                "reduction_pct": 0.0,
                "verdict": "Stable / Monitor" if baseline_new_count == 0 else "Indirect Line Advised",
            }

        fan_chart = [
            {
                "minute": i * step_minutes,
                "p10_ha": round(float(p10_vals[i]) * area_per_chunk_ha, 2),
                "p50_ha": round(float(p50_vals[i]) * area_per_chunk_ha, 2),
                "p90_ha": round(float(p90_vals[i]) * area_per_chunk_ha, 2),
                "baseline_ha": round(float(baseline_affected_by_step[i]) * area_per_chunk_ha, 2),
                "with_ai_ha": round(float(with_ai_affected[i]) * area_per_chunk_ha, 2),
            }
            for i in range(len(baseline_affected_by_step))
        ]

        gust_rate = min(50.0, round(rate_kmh * 1.3, 2))
        gust_moist = max(0.0, round(moisture_pct - 3.0, 1))
        rot_wind = _CLOCKWISE_WIND.get(wind, "S")

        gust_sim = _simulate(
            wind_s=wind, rate_s=gust_rate, moist_s=gust_moist, slope_s=slope_deg, build_frames=False
        )
        shift_sim = _simulate(
            wind_s=rot_wind,
            rate_s=rate_kmh,
            moist_s=moisture_pct,
            slope_s=slope_deg,
            lookup_s=base_lookup,
            build_frames=False,
        )

        def _tree_hit(sim_eta: Dict[Tuple[int, int], int]) -> bool:
            return has_matrix and any(_norm_terrain(matrix[r][c]) == "tree" for (r, c) in sim_eta.keys())

        baseline_ha = round(baseline_new_count * area_per_chunk_ha, 2)
        sensitivity = [
            {
                "id": "current",
                "label": "Current Forecast",
                "params": f"Wind {wind} · {rate_kmh:.1f} km/h · {moisture_pct:.0f}%",
                "new_chunks": baseline_new_count,
                "area_ha": baseline_ha,
                "delta_ha": 0.0,
                "first_eta_min": min(eta_map.values()) if eta_map else None,
                "reaches_trees": _tree_hit(eta_map),
            },
            {
                "id": "gust_dry",
                "label": "Gust & Dry Spike",
                "params": f"Wind {wind} · {gust_rate:.1f} km/h · {gust_moist:.0f}%",
                "new_chunks": gust_sim["new_count"],
                "area_ha": round(gust_sim["new_count"] * area_per_chunk_ha, 2),
                "delta_ha": round((gust_sim["new_count"] - baseline_new_count) * area_per_chunk_ha, 2),
                "first_eta_min": min(gust_sim["eta_map"].values()) if gust_sim["eta_map"] else None,
                "reaches_trees": _tree_hit(gust_sim["eta_map"]),
            },
            {
                "id": "wind_shift",
                "label": f"90° Shift → {rot_wind}",
                "params": f"Wind {rot_wind} · {rate_kmh:.1f} km/h · {moisture_pct:.0f}%",
                "new_chunks": shift_sim["new_count"],
                "area_ha": round(shift_sim["new_count"] * area_per_chunk_ha, 2),
                "delta_ha": round((shift_sim["new_count"] - baseline_new_count) * area_per_chunk_ha, 2),
                "first_eta_min": min(shift_sim["eta_map"].values()) if shift_sim["eta_map"] else None,
                "reaches_trees": _tree_hit(shift_sim["eta_map"]),
            },
        ]

        risk_alerts: List[Dict[str, str]] = []
        if rate_kmh >= 3.5 and moisture_pct <= 10:
            risk_alerts.append(
                {
                    "level": "high",
                    "title": "Ember / Spotting Risk",
                    "detail": "Fast wind-driven spread with low fuel moisture raises jump risk across narrow breaks.",
                }
            )
        if station_threat and station_threat.get("eta_min") is not None:
            risk_alerts.append(
                {
                    "level": "critical",
                    "title": f"Station Proximity ETA T+{station_threat['eta_min']}m",
                    "detail": f"Front predicted adjacent to station R{station_threat['row']}, C{station_threat['col']}.",
                }
            )
        if ai_recommendations and ai_recommendations[0]["urgency"] == "FALLBACK":
            risk_alerts.append(
                {
                    "level": "high",
                    "title": "Crew Lead-Time Gap",
                    "detail": "Front reaches primary chunk before road crew; pivot to indirect anchor line.",
                }
            )
        if gust_sim["new_count"] > baseline_new_count + 3:
            extra_ha = round((gust_sim["new_count"] - baseline_new_count) * area_per_chunk_ha, 2)
            risk_alerts.append(
                {
                    "level": "medium",
                    "title": f"Gust Sensitivity (+{extra_ha} ha)",
                    "detail": "+30% wind & −3% moisture expands projected spread noticeably.",
                }
            )
        if not risk_alerts and baseline_new_count > 0:
            risk_alerts.append(
                {
                    "level": "low",
                    "title": "Manageable Growth Envelope",
                    "detail": f"No acute spotting or station breach detected inside {steps * step_minutes} min window.",
                }
            )

        spread_rate_ha_hr = round(
            (baseline_new_count * area_per_chunk_ha) / max(0.1, (steps * step_minutes) / 60.0), 2
        )

        spread_summary = {
            "dominant_direction_code": dir_code,
            "dominant_direction": dir_label,
            "next_ignition_eta_min": next_ignition_eta_min,
            "total_predicted_new_chunks": baseline_new_count,
            "total_predicted_new_ha": baseline_ha,
            "spread_rate_ha_hr": spread_rate_ha_hr,
            "peak_growth_window": peak_window,
            "max_reach_m": round(max_reach_m),
            "tree_eta_min": tree_eta_min,
            "barrier_contact_eta_min": barrier_contact_eta_min,
            "station_threat": station_threat,
            "crew_speed_kmh": crew_speed_kmh,
            "mobilisation_min": mobilisation_min,
            "mc_trials": mc_trials,
            "final_p10_ha": fan_chart[-1]["p10_ha"] if fan_chart else 0.0,
            "final_p50_ha": fan_chart[-1]["p50_ha"] if fan_chart else 0.0,
            "final_p90_ha": fan_chart[-1]["p90_ha"] if fan_chart else 0.0,
        }

    except HTTPException:
        raise
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.exception("Timeline prediction failed: %s", exc)
        raise HTTPException(status_code=500, detail=f"Timeline prediction failed: {exc}")

    return {
        "status": "completed",
        "model": "spread",
        "rows": rows,
        "cols": cols,
        "cell_size_meters": cell_size_meters,
        "step_minutes": step_minutes,
        "wind": wind,
        "rate_kmh": rate_kmh,
        "moisture_pct": moisture_pct,
        "slope_deg": slope_deg,
        "threshold": threshold,
        "note": (
            "Ensemble simulated forecast from spread_model.h5 (24 Monte Carlo trials, "
            "elevation slope gradients, Dijkstra road routing, sequential greedy fireline)."
        ),
        "steps": frames,
        "eta_list": eta_list,
        "fan_chart": fan_chart,
        "sensitivity": sensitivity,
        "risk_alerts": risk_alerts,
        "spread_summary": spread_summary,
        "ai_recommendations": ai_recommendations,
        "combined_plan": combined_plan,
    }


# --- Original Optional Routers ---


def _mount_optional_routers() -> None:
    router_modules = [
        ("api.system", "/api/system", "System"),
        ("api.data", "/api/data", "Data"),
        ("api.datasets", "/api/datasets", "Datasets"),
        ("api.simulation", "/api/simulation", "Simulation"),
        ("api.prediction", "/api/prediction", "Prediction"),
        ("api.agents", "/api/agents", "Agents"),
        ("api.resources", "/api/resources", "Resources"),
        ("api.scenarios", "/api/scenarios", "Scenarios"),
        ("api.analytics", "/api/analytics", "Analytics"),
        ("api.reports", "/api/reports", "Reports"),
    ]
    for module_name, prefix, tag in router_modules:
        try:
            mod = __import__(module_name, fromlist=["router"])
            if hasattr(mod, "router"):
                app.include_router(mod.router, prefix=prefix, tags=[tag])
        except Exception as e:
            logger.warning("Optional router %s skipped: %s", module_name, e)


_mount_optional_routers()

# --- Serve Built React Frontend on the Same Link ---
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
