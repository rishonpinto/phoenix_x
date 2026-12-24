from config import STATIONS
from fire import classify_intensity, chunk_color, spread_rate_kmh, LEVEL_NAMES
from dispatch import plan_dispatch
from notify import send_alert


def run_fire_report(report, chunk_index, grid_coords):
    level = classify_intensity(report["frp_mw"])
    rate = spread_rate_kmh(report["base_rate_kmh"], report["wind_kmh"],
                           report["slope_deg"], report["moisture_pct"])

    affected = []
    for key, info in chunk_index.items():
        if info["max_frp"] > 0 or key == report["grid_key"]:
            lat, lon = grid_coords[key]
            affected.append((key, lat, lon))

    plan = plan_dispatch(level, report["lat"], report["lon"], STATIONS, affected)

    stations_by_name = {s["name"]: s for s in STATIONS}
    for p in plan:
        msg = (f"{LEVEL_NAMES[level].upper()} intensity fire at "
               f"{report['lat']:.4f}, {report['lon']:.4f}. "
               f"Spread about {rate:.1f} km/h. Your crews: {p['crews']}, "
               f"sector chunks: {len(p['sector_chunks'])}.")
        send_alert(stations_by_name[p["station"]], msg)

    return {
        "intensity_level": level,
        "intensity_name": LEVEL_NAMES[level],
        "color": chunk_color(level),
        "spread_rate_kmh": round(rate, 2),
        "affected_chunks": len(affected),
        "dispatch": plan,
    }
