import math
from config import CREWS_BY_LEVEL


def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def nearest_stations(lat, lon, stations, k=3):
    ranked = sorted(
        ({**s, "distance_km": haversine_km(lat, lon, s["lat"], s["lon"])} for s in stations),
        key=lambda s: s["distance_km"],
    )
    return ranked[:k]


def split_sectors(chunks, origin, n_crews):
    """Split chunks into n_crews sectors by bearing from the fire origin.
    chunks: list of (grid_key, lat, lon)."""
    if n_crews <= 0 or not chunks:
        return []
    olat, olon = origin
    ordered = sorted(chunks, key=lambda c: math.atan2(c[1] - olat, c[2] - olon))
    size = math.ceil(len(ordered) / n_crews)
    return [ordered[i:i + size] for i in range(0, len(ordered), size)]


def plan_dispatch(level, lat, lon, stations, chunks):
    crews_needed = CREWS_BY_LEVEL.get(level, 0)
    plan, remaining = [], crews_needed
    for st in nearest_stations(lat, lon, stations):
        if remaining <= 0:
            break
        assigned = min(st["crews"], remaining)
        plan.append({"station": st["name"], "phone": st["phone"],
                     "distance_km": round(st["distance_km"], 1), "crews": assigned})
        remaining -= assigned

    sectors = split_sectors(chunks, (lat, lon), crews_needed)
    for i, p in enumerate(plan):
        p["sector_chunks"] = [list(c[0]) for c in sectors[i]] if i < len(sectors) else []
    return plan
