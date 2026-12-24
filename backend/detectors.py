"""Image fire/smoke detector (YOLO or demo spectral heuristic) and 64x64 grid hotspot detector."""

import base64
from collections import Counter, deque
import io
import math
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np
from PIL import Image, ImageDraw

SECTOR_ROWS = ("A", "B", "C", "D", "E", "F", "G", "H")
NON_BURNABLE_TERRAINS = {"river", "water", "road", "station"}
CARDINAL_DIRS = ((-1, 0), (1, 0), (0, -1), (0, 1))
_BILINEAR = getattr(Image, "Resampling", Image).BILINEAR


def _sector_code(row: int, col: int, rows: int, cols: int) -> str:
    band_h = max(1, math.ceil(rows / 8))
    band_w = max(1, math.ceil(cols / 8))
    r_idx = min(7, row // band_h)
    c_idx = min(7, col // band_w)
    return f"{SECTOR_ROWS[r_idx]}-{c_idx + 1}"


def _rgb_to_hsv_arrays(rgb_arr: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Convert uint8 RGB image array to normalized r,g,b and h (0..360), s, v (0..1)."""
    rgb = rgb_arr.astype(np.float32) / 255.0
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    delta = cmax - cmin

    s = np.where(cmax > 1e-6, delta / np.maximum(cmax, 1e-6), 0.0)
    v = cmax

    h = np.zeros_like(cmax)
    mask_d = delta > 1e-6
    idx_r = mask_d & (cmax == r)
    idx_g = mask_d & (cmax == g) & (~idx_r)
    idx_b = mask_d & (cmax == b) & (~idx_r) & (~idx_g)
    h[idx_r] = (60.0 * ((g[idx_r] - b[idx_r]) / delta[idx_r])) % 360.0
    h[idx_g] = 60.0 * ((b[idx_g] - r[idx_g]) / delta[idx_g] + 2.0)
    h[idx_b] = 60.0 * ((r[idx_b] - g[idx_b]) / delta[idx_b] + 4.0)
    return r, g, b, h, s, v


def _dilate_bool(mask: np.ndarray, iterations: int = 1) -> np.ndarray:
    """Simple 4-neighbour boolean dilation without scipy/opencv."""
    out = mask.copy()
    for _ in range(iterations):
        nxt = out.copy()
        nxt[1:, :] |= out[:-1, :]
        nxt[:-1, :] |= out[1:, :]
        nxt[:, 1:] |= out[:, :-1]
        nxt[:, :-1] |= out[:, 1:]
        out = nxt
    return out


def _local_gradient_map(gray: np.ndarray) -> np.ndarray:
    """Compute normalized local edge/texture strength (0..1) to reject flat sunset gradients."""
    h, w = gray.shape
    gx = np.zeros_like(gray)
    gy = np.zeros_like(gray)
    if w > 1:
        gx[:, :-1] = np.abs(gray[:, 1:] - gray[:, :-1])
        gx[:, -1] = gx[:, -2]
    if h > 1:
        gy[:-1, :] = np.abs(gray[1:, :] - gray[:-1, :])
        gy[-1, :] = gy[-2, :]
    grad = np.hypot(gx, gy)
    # 3x3 max-like local texture via shifted views
    tex = grad.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            y0, y1 = max(0, dy), min(h, h + dy)
            x0, x1 = max(0, dx), min(w, w + dx)
            sy0, sy1 = y0 - dy, y1 - dy
            sx0, sx1 = x0 - dx, x1 - dx
            tex[y0:y1, x0:x1] = np.maximum(tex[y0:y1, x0:x1], grad[sy0:sy1, sx0:sx1])
    return np.clip(tex / 0.28, 0.0, 1.0)


def _sky_band_mask(r: np.ndarray, g: np.ndarray, b: np.ndarray, s: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Estimate upper sky/horizon region so sunset skies are down-weighted."""
    h, w = v.shape
    y_norm = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    blue_sky = (b > r + 0.05) & (b > g + 0.03) & (v > 0.45)
    bright_haze = (s < 0.28) & (v > 0.68)
    horizon_band = (y_norm < 0.46) & (blue_sky | bright_haze)

    # Expand vertically from top edge if the upper sky is continuous
    sky = horizon_band.copy()
    top_rows = int(h * 0.35)
    if top_rows > 0:
        smooth_top = (v[:top_rows, :] > 0.55) & (s[:top_rows, :] < 0.65)
        sky[:top_rows, :] |= smooth_top
    return _dilate_bool(sky, iterations=2)


def _mask_to_boxes(
    mask: np.ndarray,
    label: str,
    grid_size: int = 16,
    min_cells: int = 2,
    cell_hit_ratio: float = 0.08,
    max_boxes: int = 8,
    conf_boost: float = 0.0,
    score_map: Optional[np.ndarray] = None,
) -> List[Dict[str, Any]]:
    """Group positive mask pixels into coarse connected bounding boxes."""
    h, w = mask.shape
    if h == 0 or w == 0:
        return []

    gh = min(grid_size, h)
    gw = min(grid_size, w)
    occ = np.zeros((gh, gw), dtype=bool)
    dens = np.zeros((gh, gw), dtype=np.float32)

    for gy in range(gh):
        y0 = int(gy * h / gh)
        y1 = max(y0 + 1, int((gy + 1) * h / gh))
        for gx in range(gw):
            x0 = int(gx * w / gw)
            x1 = max(x0 + 1, int((gx + 1) * w / gw))
            patch = score_map[y0:y1, x0:x1] if score_map is not None else mask[y0:y1, x0:x1].astype(np.float32)
            ratio = float(patch.mean())
            dens[gy, gx] = ratio
            if float(mask[y0:y1, x0:x1].mean()) >= cell_hit_ratio:
                occ[gy, gx] = True

    visited = np.zeros_like(occ, dtype=bool)
    boxes: List[Dict[str, Any]] = []

    for gy in range(gh):
        for gx in range(gw):
            if not occ[gy, gx] or visited[gy, gx]:
                continue
            q: deque[Tuple[int, int]] = deque([(gy, gx)])
            visited[gy, gx] = True
            comp: List[Tuple[int, int]] = []
            while q:
                cy, cx = q.popleft()
                comp.append((cy, cx))
                for dy, dx in CARDINAL_DIRS:
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < gh and 0 <= nx < gw and occ[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        q.append((ny, nx))

            if len(comp) < min_cells:
                continue

            min_gy = min(c[0] for c in comp)
            max_gy = max(c[0] for c in comp)
            min_gx = min(c[1] for c in comp)
            max_gx = max(c[1] for c in comp)

            x1 = int(min_gx * w / gw)
            y1 = int(min_gy * h / gh)
            x2 = int((max_gx + 1) * w / gw)
            y2 = int((max_gy + 1) * h / gh)

            mean_d = float(np.mean([dens[cy, cx] for cy, cx in comp]))
            raw_conf = min(0.95, max(0.22, 0.25 + mean_d * 0.78 + conf_boost))
            area_pct = round((len(comp) / (gh * gw)) * 100.0, 2)

            boxes.append(
                {
                    "label": label,
                    "confidence": round(raw_conf, 3),
                    "bbox_px": [x1, y1, x2, y2],
                    "bbox_norm": [
                        round(x1 / w, 4),
                        round(y1 / h, 4),
                        round(x2 / w, 4),
                        round(y2 / h, 4),
                    ],
                    "area_pct": area_pct,
                }
            )

    boxes.sort(key=lambda b: (b["confidence"], b["area_pct"]), reverse=True)
    return boxes[:max_boxes]


def _encode_png_data_url(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _severity_label(flame_pct: float, smoke_pct: float, sunset_like: bool) -> str:
    if flame_pct >= 6.0 or (flame_pct >= 2.5 and smoke_pct >= 15.0):
        return "CRITICAL"
    if flame_pct >= 1.5 or smoke_pct >= 18.0:
        return "HIGH"
    if flame_pct >= 0.25 or smoke_pct >= 5.0:
        return "MODERATE"
    return "SUNSET / LOW" if sunset_like else "LOW"


def _project_masks_to_grid(
    flame_mask: np.ndarray,
    burned_mask: np.ndarray,
    rows: int = 64,
    cols: int = 64,
) -> Dict[str, Any]:
    """Downsample 2D image masks onto a 64x64 coordinate list for MapCanvas / spread_model.h5."""
    f_small = np.asarray(
        Image.fromarray((flame_mask.astype(np.uint8) * 255)).resize((cols, rows), _BILINEAR)
    )
    fire_grid = f_small >= 36

    b_small = np.asarray(
        Image.fromarray((burned_mask.astype(np.uint8) * 255)).resize((cols, rows), _BILINEAR)
    )
    near_fire = _dilate_bool(fire_grid, iterations=6)
    burned_grid = (b_small >= 95) & near_fire & (~fire_grid)

    burning_cells = [[int(r), int(c)] for r, c in np.argwhere(fire_grid)][:1200]
    burned_cells = [[int(r), int(c)] for r, c in np.argwhere(burned_grid)][:1200]

    return {
        "rows": rows,
        "cols": cols,
        "burning_cells": burning_cells,
        "burned_cells": burned_cells,
        "burning_count": len(burning_cells),
        "burned_count": len(burned_cells),
    }


def _draw_annotations(
    preview: Image.Image,
    detections: List[Dict[str, Any]],
) -> Image.Image:
    annotated = preview.copy()
    draw = ImageDraw.Draw(annotated)
    w, h = annotated.size

    for det in detections:
        x1, y1, x2, y2 = det["bbox_norm"]
        px1, py1, px2, py2 = int(x1 * w), int(y1 * h), int(x2 * w), int(y2 * h)
        color = (220, 38, 38) if det["label"] == "fire" else (71, 85, 105)
        draw.rectangle([px1, py1, px2, py2], outline=color, width=3)

        tag = f"{det['label'].upper()} {int(round(det['confidence'] * 100))}%"
        tw = max(56, len(tag) * 7 + 8)
        ty1 = max(0, py1 - 18)
        draw.rectangle([px1, ty1, min(w, px1 + tw), ty1 + 17], fill=color)
        draw.text((px1 + 5, ty1 + 3), tag, fill=(255, 255, 255))

    return annotated


def detect_fire_in_image(
    image_bytes: bytes,
    filename: str,
    model: Any = None,
    conf_threshold: float = 0.35,
    grid_rows: int = 64,
    grid_cols: int = 64,
) -> Dict[str, Any]:
    """Run wildfire detection using YOLO weights if loaded, else a sunset-aware demo heuristic."""
    pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    orig_w, orig_h = pil_img.size

    preview = pil_img.copy()
    preview.thumbnail((720, 720), _BILINEAR)

    # Path A: Real Ultralytics YOLO model (when fire_detection_v3.pt is loaded)
    if model is not None and hasattr(model, "predict"):
        results = model.predict(pil_img, conf=conf_threshold, verbose=False)
        detections: List[Dict[str, Any]] = []
        flame_mask = np.zeros((grid_rows, grid_cols), dtype=bool)
        fire_pixels_ratio = 0.0
        smoke_pixels_ratio = 0.0

        for res in results:
            for box in res.boxes:
                cls_id = int(box.cls[0])
                raw_name = str(res.names.get(cls_id, cls_id)).lower()
                conf = float(box.conf[0])
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                nx1, ny1, nx2, ny2 = x1 / orig_w, y1 / orig_h, x2 / orig_w, y2 / orig_h
                area_pct = round(max(0.0, (nx2 - nx1) * (ny2 - ny1) * 100.0), 2)

                label = "smoke" if "smoke" in raw_name else "fire"
                detections.append(
                    {
                        "id": len(detections) + 1,
                        "label": label,
                        "raw_class": raw_name,
                        "confidence": round(conf, 3),
                        "bbox_px": [round(x1), round(y1), round(x2), round(y2)],
                        "bbox_norm": [round(nx1, 4), round(ny1, 4), round(nx2, 4), round(ny2, 4)],
                        "area_pct": area_pct,
                    }
                )
                if label == "fire":
                    fire_pixels_ratio += area_pct
                    gr1 = max(0, min(grid_rows - 1, int(ny1 * grid_rows)))
                    gr2 = max(gr1 + 1, min(grid_rows, int(math.ceil(ny2 * grid_rows))))
                    gc1 = max(0, min(grid_cols - 1, int(nx1 * grid_cols)))
                    gc2 = max(gc1 + 1, min(grid_cols, int(math.ceil(nx2 * grid_cols))))
                    flame_mask[gr1:gr2, gc1:gc2] = True
                else:
                    smoke_pixels_ratio += area_pct

        detections.sort(key=lambda d: d["confidence"], reverse=True)
        annotated = _draw_annotations(preview, detections)
        burning_cells = [[int(r), int(c)] for r, c in np.argwhere(flame_mask)][:1200]
        return {
            "status": "completed",
            "engine": "yolo_neural",
            "filename": filename,
            "image_size": [orig_w, orig_h],
            "detections": detections,
            "metrics": {
                "fire_detected": any(d["label"] == "fire" for d in detections),
                "flame_pct": round(min(100.0, fire_pixels_ratio), 2),
                "smoke_pct": round(min(100.0, smoke_pixels_ratio), 2),
                "burned_pct": 0.0,
                "severity": _severity_label(fire_pixels_ratio, smoke_pixels_ratio, False),
            },
            "grid_projection": {
                "rows": grid_rows,
                "cols": grid_cols,
                "burning_cells": burning_cells,
                "burned_cells": [],
                "burning_count": len(burning_cells),
                "burned_count": 0,
            },
            "annotated_image": _encode_png_data_url(annotated),
            "note": "Predictions generated by loaded YOLO detection weights.",
        }

    # Path B: Sunset-aware NumPy + Pillow spectral heuristic
    work_img = pil_img.copy()
    work_img.thumbnail((360, 360), _BILINEAR)
    rgb_arr = np.asarray(work_img, dtype=np.uint8)
    r, g, b, h, s, v = _rgb_to_hsv_arrays(rgb_arr)

    h_img, w_img = v.shape
    y_norm = np.linspace(0.0, 1.0, h_img, dtype=np.float32)[:, None]
    gray = 0.299 * r + 0.587 * g + 0.114 * b
    texture = _local_gradient_map(gray)
    sky_mask = _sky_band_mask(r, g, b, s, v)

    # Candidate warm/orange pixels
    warm_orange = (
        ((h <= 48.0) | (h >= 342.0))
        & (s >= 0.45)
        & (v >= 0.65)
        & (r >= 0.72)
        & (r > g + 0.08)
        & (r > b + 0.26)
    )

    # Fire core: high saturation + high brightness + crisp texture (not flat sky)
    flame_core = warm_orange & (v >= 0.78) & (texture >= 0.24) & (~sky_mask)

    # Sunset signature: broad smooth warm gradient in upper/mid image with low texture
    warm_pct = float(warm_orange.mean() * 100.0)
    upper_warm_ratio = float((warm_orange & (y_norm < 0.62)).sum()) / max(1.0, float(warm_orange.sum()))
    mean_warm_texture = float(texture[warm_orange].mean()) if warm_orange.any() else 0.0
    sky_ratio = float(sky_mask.mean())
    sunset_like = (
        warm_pct >= 6.0
        and upper_warm_ratio >= 0.55
        and mean_warm_texture < 0.34
        and (sky_ratio >= 0.10 or float(flame_core.mean() * 100.0) < 0.6)
    )

    if sunset_like:
        # Require much stricter evidence during a sunset so sky glow is ignored
        flame_mask = flame_core & (texture >= 0.46) & (g >= 0.36) & (y_norm >= 0.35)
    else:
        flame_mask = flame_core | (warm_orange & (texture >= 0.38) & (~sky_mask))

    # Smoke signature (outside sky band)
    chroma_diff = np.maximum(np.abs(r - g), np.maximum(np.abs(g - b), np.abs(r - b)))
    smoke_mask = (
        (s <= 0.22)
        & (v >= 0.40)
        & (v <= 0.89)
        & (chroma_diff <= 0.10)
        & (~flame_mask)
        & (~sky_mask)
    )

    # Burned/charred ground near detected flame cores
    burned_mask = (v <= 0.26) & (s <= 0.32) & (~flame_mask)

    flame_pct = round(float(flame_mask.mean() * 100.0), 2)
    smoke_pct = round(float(smoke_mask.mean() * 100.0), 2)
    burned_pct = round(float(burned_mask.mean() * 100.0), 2)

    flame_score = np.clip(v * 0.55 + texture * 0.45, 0.0, 1.0)
    smoke_score = np.clip((1.0 - s) * 0.6 + texture * 0.4, 0.0, 1.0)

    flame_boxes = _mask_to_boxes(
        flame_mask,
        "fire",
        grid_size=18,
        min_cells=2 if not sunset_like else 3,
        cell_hit_ratio=0.06 if not sunset_like else 0.14,
        max_boxes=6,
        conf_boost=0.06 if not sunset_like else -0.14,
        score_map=flame_score,
    )
    smoke_boxes = _mask_to_boxes(
        smoke_mask,
        "smoke",
        grid_size=12,
        min_cells=4,
        cell_hit_ratio=0.22,
        max_boxes=4,
        conf_boost=-0.05,
        score_map=smoke_score,
    )

    detections: List[Dict[str, Any]] = []
    for box in flame_boxes + smoke_boxes:
        if box["confidence"] < conf_threshold:
            continue
        nx1, ny1, nx2, ny2 = box["bbox_norm"]
        detections.append(
            {
                "id": len(detections) + 1,
                "label": box["label"],
                "confidence": box["confidence"],
                "bbox_px": [
                    round(nx1 * orig_w),
                    round(ny1 * orig_h),
                    round(nx2 * orig_w),
                    round(ny2 * orig_h),
                ],
                "bbox_norm": box["bbox_norm"],
                "area_pct": box["area_pct"],
            }
        )

    detections.sort(key=lambda d: (0 if d["label"] == "fire" else 1, -d["confidence"]))
    for i, d in enumerate(detections, start=1):
        d["id"] = i

    annotated = _draw_annotations(preview, detections)
    projection = _project_masks_to_grid(flame_mask, burned_mask, rows=grid_rows, cols=grid_cols)

    note = (
        "Sunset gradient detected in upper frame; suppressed flat sky orange unless sharp ground flame cores appear. "
        if sunset_like
        else "Sunset-aware RGB/HSV + texture demo heuristic (no trained .pt neural weights loaded yet). "
    ) + "Add phoenix_x/models/detection/fire_detection_v3.pt for reliable fire vs. sunset separation."

    return {
        "status": "completed",
        "engine": "spectral_heuristic_demo",
        "filename": filename,
        "image_size": [orig_w, orig_h],
        "detections": detections,
        "metrics": {
            "fire_detected": flame_pct >= 0.2 or any(d["label"] == "fire" for d in detections),
            "flame_pct": flame_pct,
            "smoke_pct": smoke_pct,
            "burned_pct": burned_pct,
            "sunset_suspected": sunset_like,
            "severity": _severity_label(flame_pct, smoke_pct, sunset_like),
        },
        "grid_projection": projection,
        "annotated_image": _encode_png_data_url(annotated),
        "note": note,
    }


def detect_grid_hotspots(
    raw_grid: Any,
    spread_model: Any = None,
    spread_mod: Any = None,
    wind: str = "E",
    rate_kmh: float = 3.0,
    moisture_pct: float = 8.0,
    slope_deg: float = 12.0,
    fuel_threshold: float = 75.0,
) -> Dict[str, Any]:
    """Scan a 64x64 terrain grid for active fire clusters, burned scars, and high-risk chunks."""
    matrix = (
        raw_grid
        if isinstance(raw_grid, list)
        else raw_grid.get("grid", [])
        if isinstance(raw_grid, dict)
        else []
    )
    if not isinstance(matrix, list) or not matrix or not isinstance(matrix[0], list):
        raise ValueError("Grid data is empty or not a 2D matrix.")

    rows = len(matrix)
    cols = len(matrix[0])
    cell_size_m = (
        float(raw_grid.get("cell_size_meters", 100))
        if isinstance(raw_grid, dict) and isinstance(raw_grid.get("cell_size_meters"), (int, float))
        else 100.0
    )
    area_ha = (cell_size_m * cell_size_m) / 10000.0

    burning_set: Set[Tuple[int, int]] = set()
    burned_count = 0
    for r in range(rows):
        row_data = matrix[r]
        if not isinstance(row_data, list):
            continue
        for c in range(len(row_data)):
            cell = row_data[c]
            if not isinstance(cell, dict):
                continue
            fire_val = cell.get("fire")
            if fire_val == 1:
                burning_set.add((r, c))
            elif fire_val == 2:
                burned_count += 1

    # 1. Active fire cluster detection (BFS connected components)
    visited: Set[Tuple[int, int]] = set()
    clusters: List[Dict[str, Any]] = []
    total_exposed_edges = 0

    for cell in sorted(burning_set):
        if cell in visited:
            continue
        q: deque[Tuple[int, int]] = deque([cell])
        visited.add(cell)
        comp: List[Tuple[int, int]] = []
        exposed_edges = 0

        while q:
            r, c = q.popleft()
            comp.append((r, c))
            for dr, dc in CARDINAL_DIRS:
                nr, nc = r + dr, c + dc
                if not (0 <= nr < rows and 0 <= nc < cols):
                    continue
                nb = (nr, nc)
                if nb in burning_set:
                    if nb not in visited:
                        visited.add(nb)
                        q.append(nb)
                else:
                    nb_cell = matrix[nr][nc] if isinstance(matrix[nr][nc], dict) else {}
                    nb_terrain = str(nb_cell.get("terrain", "")).strip().lower()
                    if nb_cell.get("fire") != 2 and nb_terrain not in NON_BURNABLE_TERRAINS:
                        exposed_edges += 1

        total_exposed_edges += exposed_edges
        avg_r = sum(x[0] for x in comp) / len(comp)
        avg_c = sum(x[1] for x in comp) / len(comp)
        terrains = Counter(
            str(matrix[r][c].get("terrain", "unknown")).strip().lower()
            for r, c in comp
            if isinstance(matrix[r][c], dict)
        )
        elevs = [
            float(matrix[r][c]["elevation"])
            for r, c in comp
            if isinstance(matrix[r][c], dict) and isinstance(matrix[r][c].get("elevation"), (int, float))
        ]
        fuels = [
            float(matrix[r][c]["fuel"])
            for r, c in comp
            if isinstance(matrix[r][c], dict) and isinstance(matrix[r][c].get("fuel"), (int, float))
        ]
        cr, cc = int(round(avg_r)), int(round(avg_c))
        clusters.append(
            {
                "cluster_id": len(clusters) + 1,
                "sector": _sector_code(cr, cc, rows, cols),
                "cell_count": len(comp),
                "area_ha": round(len(comp) * area_ha, 2),
                "centroid": [cr, cc],
                "bbox": [
                    min(x[0] for x in comp),
                    min(x[1] for x in comp),
                    max(x[0] for x in comp),
                    max(x[1] for x in comp),
                ],
                "perimeter_m": int(round(exposed_edges * cell_size_m)),
                "dominant_terrain": terrains.most_common(1)[0][0] if terrains else "unknown",
                "avg_elevation_m": round(sum(elevs) / len(elevs), 1) if elevs else None,
                "avg_fuel_pct": round(sum(fuels) / len(fuels), 1) if fuels else None,
            }
        )

    clusters.sort(key=lambda cl: cl["cell_count"], reverse=True)
    for i, cl in enumerate(clusters, start=1):
        cl["cluster_id"] = i

    # 2. Adjacent spread-threat hotspots (scored using spread_model.h5 when available)
    adjacent_cells: Set[Tuple[int, int]] = set()
    for (r, c) in burning_set:
        for dr, dc in CARDINAL_DIRS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and (nr, nc) not in burning_set:
                nb_cell = matrix[nr][nc] if isinstance(matrix[nr][nc], dict) else {}
                nb_terrain = str(nb_cell.get("terrain", "")).strip().lower()
                if nb_cell.get("fire") == 0 and nb_terrain not in NON_BURNABLE_TERRAINS:
                    adjacent_cells.add((nr, nc))

    spread_threats: List[Dict[str, Any]] = []
    if adjacent_cells:
        ordered_adj = sorted(adjacent_cells)
        probs: List[float] = [0.0] * len(ordered_adj)
        if spread_model is not None and spread_mod is not None:
            wind_dir = wind.strip().upper()
            if wind_dir not in spread_mod.DIRS:
                wind_dir = "E"
            feats = [
                spread_mod.chunk_features(
                    burning_set, cell, rows, cols, wind_dir, rate_kmh, moisture_pct, slope_deg
                )
                for cell in ordered_adj
            ]
            probs = [float(p) for p in spread_model.predict_proba(np.asarray(feats, dtype=float))]

        for (r, c), prob in zip(ordered_adj, probs):
            cell = matrix[r][c]
            spread_threats.append(
                {
                    "row": r,
                    "col": c,
                    "sector": _sector_code(r, c, rows, cols),
                    "terrain": str(cell.get("terrain", "unknown")),
                    "fuel": cell.get("fuel"),
                    "elevation": cell.get("elevation"),
                    "ignition_prob_1h": round(prob, 3),
                    "reason": "Direct fire-front neighbour",
                }
            )
        spread_threats.sort(key=lambda x: (x["ignition_prob_1h"], x["fuel"] or 0), reverse=True)

    # 3. High-fuel unburnt hazard zones across the entire 64x64 grid
    fuel_hazards: List[Dict[str, Any]] = []
    for r in range(rows):
        row_data = matrix[r]
        if not isinstance(row_data, list):
            continue
        for c in range(len(row_data)):
            cell = row_data[c]
            if not isinstance(cell, dict) or cell.get("fire") != 0:
                continue
            terrain = str(cell.get("terrain", "")).strip().lower()
            if terrain in NON_BURNABLE_TERRAINS:
                continue
            fuel = cell.get("fuel")
            if not isinstance(fuel, (int, float)) or fuel < fuel_threshold:
                continue
            terrain_weight = 1.2 if terrain == "dry_grass" else 1.0 if terrain == "tree" else 0.7
            elev = float(cell.get("elevation", 0)) if isinstance(cell.get("elevation"), (int, float)) else 0.0
            score = round(float(fuel) * terrain_weight + min(12.0, elev / 20.0), 1)
            fuel_hazards.append(
                {
                    "row": r,
                    "col": c,
                    "sector": _sector_code(r, c, rows, cols),
                    "terrain": terrain,
                    "fuel": fuel,
                    "elevation": cell.get("elevation"),
                    "hazard_score": score,
                }
            )

    fuel_hazards.sort(key=lambda x: x["hazard_score"], reverse=True)

    active_count = len(burning_set)
    if active_count >= 12 or len(clusters) >= 3:
        severity = "CRITICAL"
    elif active_count >= 4 or any(t["ignition_prob_1h"] >= 0.75 for t in spread_threats):
        severity = "HIGH"
    elif active_count >= 1:
        severity = "MODERATE"
    else:
        severity = "LOW"

    return {
        "status": "completed",
        "rows": rows,
        "cols": cols,
        "cell_size_meters": cell_size_m,
        "summary": {
            "severity": severity,
            "active_fire_cells": active_count,
            "active_fire_ha": round(active_count * area_ha, 2),
            "cluster_count": len(clusters),
            "exposed_perimeter_m": int(round(total_exposed_edges * cell_size_m)),
            "burned_cells": burned_count,
            "burned_area_ha": round(burned_count * area_ha, 2),
            "adjacent_threat_cells": len(spread_threats),
            "high_fuel_cells": len(fuel_hazards),
            "fuel_threshold": fuel_threshold,
        },
        "clusters": clusters,
        "spread_threat_cells": spread_threats[:12],
        "high_fuel_hotspots": fuel_hazards[:12],
    }
