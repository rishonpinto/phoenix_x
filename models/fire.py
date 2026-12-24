from config import INTENSITY_THRESHOLDS

RED_SHADES = {0: "#f5f5f5", 1: "#ffcccc", 2: "#ff6666", 3: "#ff3333", 4: "#8b0000"}
LEVEL_NAMES = {0: "none", 1: "low", 2: "medium", 3: "high", 4: "extreme"}


def classify_intensity(frp_mw):
    """Map Fire Radiative Power (MW) to an intensity level 0-4."""
    if frp_mw <= 0:
        return 0
    for level, limit in enumerate(INTENSITY_THRESHOLDS, start=1):
        if frp_mw < limit:
            return level
    return len(INTENSITY_THRESHOLDS) + 1


def chunk_color(level):
    return RED_SHADES[level]


def spread_rate_kmh(base_rate_kmh, wind_kmh, slope_deg, fuel_moisture_pct):
    """Simplified heuristic spread rate. Calibrate before real use."""
    wind_factor = 1 + 0.05 * wind_kmh
    slope_factor = 1 + 0.02 * max(slope_deg, 0)
    moisture_factor = max(0.1, (30 - fuel_moisture_pct) / 30)
    return base_rate_kmh * wind_factor * slope_factor * moisture_factor
