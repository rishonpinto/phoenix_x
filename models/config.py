GRID_SIZE = 64

# Fire Radiative Power (MW per pixel) thresholds: <10 low, <50 medium, <150 high, else extreme
INTENSITY_THRESHOLDS = [10, 50, 150]

# Crews sent per intensity level (0..4)
CREWS_BY_LEVEL = {0: 0, 1: 1, 2: 2, 3: 4, 4: 6}

# Example fire stations (replace with your real data)
STATIONS = [
    {"name": "Station A", "lat": 37.10, "lon": -120.20, "crews": 5, "phone": "+10000000001"},
    {"name": "Station B", "lat": 37.25, "lon": -120.05, "crews": 3, "phone": "+10000000002"},
    {"name": "Station C", "lat": 36.95, "lon": -119.90, "crews": 4, "phone": "+10000000003"},
]

# Habitat class id -> species present (replace with your fauna/flora data)
HABITAT_SPECIES = {
    0: [],
    1: ["Oak woodland", "Mule deer"],
    2: ["Chaparral shrubs", "Coyote"],
    3: ["Grassland", "Pronghorn"],
}
