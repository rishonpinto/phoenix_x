"""Built-in deterministic wildfire scenarios for offline evaluation."""

from typing import Any, Dict, List


SCENARIO_PRESETS: Dict[str, Dict[str, Any]] = {
    "standard_wind": {
        "name": "Standard Wind Spread",
        "description": "Moderate afternoon wind blowing East across mixed shrub and forest.",
        "ignition_points": [(32, 24), (32, 25)],
        "weather": {
            "temperature_c": 33.0,
            "humidity_pct": 28.0,
            "wind_speed_ms": 6.5,
            "wind_direction_deg": 90.0,
        },
        "fleet": {"ground_crews": 3, "fire_engines": 2, "aerial_tankers": 1},
        "max_steps": 18,
    },
    "high_wind_ridge": {
        "name": "High-Wind Ridge Assault",
        "description": "Strong northeast gusts pushing fire uphill toward dense forest.",
        "ignition_points": [(40, 20), (39, 21)],
        "weather": {
            "temperature_c": 37.0,
            "humidity_pct": 18.0,
            "wind_speed_ms": 11.0,
            "wind_direction_deg": 45.0,
        },
        "fleet": {"ground_crews": 4, "fire_engines": 2, "aerial_tankers": 2},
        "max_steps": 24,
    },
    "dry_heatwave": {
        "name": "Dry Heatwave Multi-Ignition",
        "description": "Two separate ignition fronts under extreme dryness and light wind.",
        "ignition_points": [(20, 20), (44, 42)],
        "weather": {
            "temperature_c": 41.0,
            "humidity_pct": 14.0,
            "wind_speed_ms": 4.5,
            "wind_direction_deg": 135.0,
        },
        "fleet": {"ground_crews": 4, "fire_engines": 3, "aerial_tankers": 1},
        "max_steps": 24,
    },
}


def get_preset(preset_key: str) -> Dict[str, Any]:
    """Return a copy of a named scenario preset or raise KeyError."""
    if preset_key not in SCENARIO_PRESETS:
        available = ", ".join(SCENARIO_PRESETS.keys())
        raise KeyError(f"Unknown scenario preset '{preset_key}'. Available: {available}")
    return dict(SCENARIO_PRESETS[preset_key])


def list_presets() -> List[Dict[str, Any]]:
    """Return metadata for all built-in scenario presets."""
    return [
        {"key": k, "name": v["name"], "description": v["description"], "max_steps": v["max_steps"]}
        for k, v in SCENARIO_PRESETS.items()
    ]
