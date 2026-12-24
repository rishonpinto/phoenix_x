#!/bin/bash

# Comprehensive Validation Script
# Runs all validation and integrity checks

set -e  # Exit on error

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

echo "╔════════════════════════════════════════════════════════════════════════════╗"
echo "║   WILDFIRE DETECTION SYSTEM - COMPLETE VALIDATION SUITE                   ║"
echo "╚════════════════════════════════════════════════════════════════════════════╝"
echo ""
echo "Project Root: $PROJECT_ROOT"
echo "Start Time: $(date)"
echo ""

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Counters
TOTAL_TESTS=0
PASSED_TESTS=0
FAILED_TESTS=0

# Function to run a test
run_test() {
    local test_name=$1
    local test_command=$2
    
    TOTAL_TESTS=$((TOTAL_TESTS + 1))
    echo -e "${BLUE}[TEST $TOTAL_TESTS]${NC} Running: $test_name"
    echo "Command: $test_command"
    echo ""
    
    if eval "$test_command"; then
        PASSED_TESTS=$((PASSED_TESTS + 1))
        echo -e "${GREEN}✅ PASSED${NC}: $test_name"
    else
        FAILED_TESTS=$((FAILED_TESTS + 1))
        echo -e "${RED}❌ FAILED${NC}: $test_name"
    fi
    echo "─────────────────────────────────────────────────────────────────────────────"
    echo ""
}

# ============================================================================
# PHASE 1: DIRECTORY STRUCTURE VALIDATION
# ============================================================================
echo -e "${YELLOW}PHASE 1: DIRECTORY STRUCTURE VALIDATION${NC}"
echo ""

run_test "Data directory exists" "[ -d '$PROJECT_ROOT/data' ]"
run_test "Raw satellite directory exists" "[ -d '$PROJECT_ROOT/data/raw/satellite' ]"
run_test "Raw weather directory exists" "[ -d '$PROJECT_ROOT/data/raw/weather' ]"
run_test "Raw terrain directory exists" "[ -d '$PROJECT_ROOT/data/raw/terrain' ]"
run_test "Raw labels directory exists" "[ -d '$PROJECT_ROOT/data/raw/labels' ]"
run_test "Raw infrastructure directory exists" "[ -d '$PROJECT_ROOT/data/raw/infrastructure' ]"
run_test "Processed data directory exists" "[ -d '$PROJECT_ROOT/data/processed' ]"
run_test "Training datasets directory exists" "[ -d '$PROJECT_ROOT/data/datasets/training' ]"
run_test "Validation datasets directory exists" "[ -d '$PROJECT_ROOT/data/datasets/validation' ]"
run_test "Test datasets directory exists" "[ -d '$PROJECT_ROOT/data/datasets/test' ]"
run_test "Cache directory exists" "[ -d '$PROJECT_ROOT/data/cache' ]"
run_test "Config directory exists" "[ -d '$PROJECT_ROOT/config' ]"

# ============================================================================
# PHASE 2: FILE EXISTENCE VALIDATION
# ============================================================================
echo -e "${YELLOW}PHASE 2: FILE EXISTENCE VALIDATION${NC}"
echo ""

# Satellite files
run_test "Satellite manifest exists" "[ -f '$PROJECT_ROOT/data/raw/satellite/manifest.json' ]"
run_test "Satellite metadata exists" "[ -f '$PROJECT_ROOT/data/raw/satellite/sentinel2_2024_01_metadata.json' ]"
run_test "Download log exists" "[ -f '$PROJECT_ROOT/data/raw/satellite/download_log.json' ]"

# Weather files
run_test "Weather stations file exists" "[ -f '$PROJECT_ROOT/data/raw/weather/weather_stations.json' ]"
run_test "Weather data CSV exists" "[ -f '$PROJECT_ROOT/data/raw/weather/weather_2024_01.csv' ]"
run_test "Weather forecast exists" "[ -f '$PROJECT_ROOT/data/raw/weather/weather_forecast_current.json' ]"
run_test "Fuel moisture data exists" "[ -f '$PROJECT_ROOT/data/raw/weather/fuel_moisture_2024_01.csv' ]"

# Terrain files
run_test "Terrain metadata exists" "[ -f '$PROJECT_ROOT/data/raw/terrain/terrain_metadata.json' ]"
run_test "Terrain features CSV exists" "[ -f '$PROJECT_ROOT/data/raw/terrain/terrain_features.csv' ]"
run_test "Land cover file exists" "[ -f '$PROJECT_ROOT/data/raw/terrain/land_cover.json' ]"

# Fire labels
run_test "Fire annotations file exists" "[ -f '$PROJECT_ROOT/data/raw/labels/fire_annotations_2023.geojson' ]"
run_test "Vegetation indices file exists" "[ -f '$PROJECT_ROOT/data/raw/labels/vegetation_indices.csv' ]"
run_test "Fauna data file exists" "[ -f '$PROJECT_ROOT/data/raw/labels/fauna_data.json' ]"

# Infrastructure
run_test "Fire stations file exists" "[ -f '$PROJECT_ROOT/data/raw/infrastructure/fire_stations.json' ]"
run_test "Evacuation zones file exists" "[ -f '$PROJECT_ROOT/data/raw/infrastructure/evacuation_zones.geojson' ]"

# Processed data
run_test "Processing log exists" "[ -f '$PROJECT_ROOT/data/processed/satellite/processing_log.json' ]"

# Training data
run_test "Training metadata exists" "[ -f '$PROJECT_ROOT/data/datasets/training/metadata.json' ]"
run_test "Class distribution exists" "[ -f '$PROJECT_ROOT/data/datasets/training/class_distribution.json' ]"
run_test "Sample statistics exists" "[ -f '$PROJECT_ROOT/data/datasets/training/sample_statistics.json' ]"

# Validation/Test data
run_test "Validation metadata exists" "[ -f '$PROJECT_ROOT/data/datasets/validation/metadata.json' ]"
run_test "Test metadata exists" "[ -f '$PROJECT_ROOT/data/datasets/test/metadata.json' ]"
run_test "Ground truth file exists" "[ -f '$PROJECT_ROOT/data/datasets/test/ground_truth_2023.geojson' ]"
run_test "Evaluation metrics exist" "[ -f '$PROJECT_ROOT/data/validation/evaluation_metrics.json' ]"

# Cache
run_test "Feature cache manifest exists" "[ -f '$PROJECT_ROOT/data/cache/feature_cache_manifest.json' ]"
run_test "Normalization params exist" "[ -f '$PROJECT_ROOT/data/cache/normalization_params.json' ]"

# Configuration
run_test "Data manifest exists" "[ -f '$PROJECT_ROOT/data/data_manifest.yaml' ]"
run_test "Data dictionary exists" "[ -f '$PROJECT_ROOT/data/data_dictionary.json' ]"
run_test "Data quality report exists" "[ -f '$PROJECT_ROOT/data/data_quality_report.json' ]"
run_test "Data pipeline config exists" "[ -f '$PROJECT_ROOT/data/data_pipeline_config.yaml' ]"
run_test "Data sources file exists" "[ -f '$PROJECT_ROOT/data/data_sources.json' ]"
run_test "Data lineage file exists" "[ -f '$PROJECT_ROOT/data/data_lineage.json' ]"

# ============================================================================
# PHASE 3: JSON VALIDATION
# ============================================================================
echo -e "${YELLOW}PHASE 3: JSON FORMAT VALIDATION${NC}"
echo ""

validate_json() {
    local file=$1
    local name=$2
    run_test "JSON valid: $name" "python3 -m json.tool '$file' > /dev/null 2>&1"
}

validate_json "$PROJECT_ROOT/data/raw/satellite/manifest.json" "Satellite manifest"
validate_json "$PROJECT_ROOT/data/raw/weather/weather_stations.json" "Weather stations"
validate_json "$PROJECT_ROOT/data/raw/terrain/terrain_metadata.json" "Terrain metadata"
validate_json "$PROJECT_ROOT/data/raw/labels/fire_annotations_2023.geojson" "Fire annotations"
validate_json "$PROJECT_ROOT/data/raw/infrastructure/fire_stations.json" "Fire stations"
validate_json "$PROJECT_ROOT/data/datasets/training/metadata.json" "Training metadata"
validate_json "$PROJECT_ROOT/data/datasets/training/class_distribution.json" "Class distribution"
validate_json "$PROJECT_ROOT/data/cache/feature_cache_manifest.json" "Feature cache manifest"
validate_json "$PROJECT_ROOT/data/data_dictionary.json" "Data dictionary"
validate_json "$PROJECT_ROOT/data/data_sources.json" "Data sources"

# ============================================================================
# PHASE 4: CSV VALIDATION
# ============================================================================
echo -e "${YELLOW}PHASE 4: CSV FORMAT VALIDATION${NC}"
echo ""

validate_csv() {
    local file=$1
    local name=$2
    run_test "CSV valid: $name" "head -1 '$file' | grep -q ',' && wc -l < '$file' | grep -qE '[0-9]+'"
}

validate_csv "$PROJECT_ROOT/data/raw/weather/weather_2024_01.csv" "Weather data"
validate_csv "$PROJECT_ROOT/data/raw/terrain/terrain_features.csv" "Terrain features"
validate_csv "$PROJECT_ROOT/data/raw/labels/vegetation_indices.csv" "Vegetation indices"

# ============================================================================
# PHASE 5: PYTHON VALIDATION
# ============================================================================
echo -e "${YELLOW}PHASE 5: PYTHON SCRIPT VALIDATION${NC}"
echo ""

if command -v python3 &> /dev/null; then
    run_test "Metadata validator script exists" "[ -f '$PROJECT_ROOT/scripts/validate_metadata.py' ]"
    run_test "Data integrity checker exists" "[ -f '$PROJECT_ROOT/scripts/check_data_integrity.py' ]"
    
    # Run Python validators
    echo -e "${BLUE}Running Python Metadata Validator...${NC}"
    if python3 "$PROJECT_ROOT/scripts/validate_metadata.py"; then
        PASSED_TESTS=$((PASSED_TESTS + 1))
        echo -e "${GREEN}✅ Metadata validation passed${NC}"
    else
        FAILED_TESTS=$((FAILED_TESTS + 1))
        echo -e "${RED}❌ Metadata validation failed${NC}"
    fi
    TOTAL_TESTS=$((TOTAL_TESTS + 1))
    echo ""
    
    echo -e "${BLUE}Running Python Data Integrity Checker...${NC}"
    if python3 "$PROJECT_ROOT/scripts/check_data_integrity.py"; then
        PASSED_TESTS=$((PASSED_TESTS + 1))
        echo -e "${GREEN}✅ Integrity check passed${NC}"
    else
        FAILED_TESTS=$((FAILED_TESTS + 1))
        echo -e "${RED}❌ Integrity check failed${NC}"
    fi
    TOTAL_TESTS=$((TOTAL_TESTS + 1))
    echo ""
else
    echo -e "${YELLOW}⚠️  Python3 not found, skipping Python validation${NC}"
fi

# ============================================================================
# FINAL REPORT
# ============================================================================
echo ""
echo "╔════════════════════════════════════════════════════════════════════════════╗"
echo "║                        VALIDATION SUMMARY REPORT                           ║"
echo "╚════════════════════════════════════════════════════════════════════════════╝"
echo ""
echo "Total Tests:      $TOTAL_TESTS"
echo -e "Passed Tests:     ${GREEN}$PASSED_TESTS${NC}"
echo -e "Failed Tests:     ${RED}$FAILED_TESTS${NC}"
echo ""

if [ $TOTAL_TESTS -gt 0 ]; then
    SUCCESS_RATE=$((PASSED_TESTS * 100 / TOTAL_TESTS))
    echo "Success Rate:     $SUCCESS_RATE%"
fi

echo ""
echo "End Time: $(date)"
echo ""

if [ $FAILED_TESTS -eq 0 ]; then
    echo -e "${GREEN}✅ ALL VALIDATIONS PASSED!${NC}"
    echo ""
    exit 0
else
    echo -e "${RED}❌ SOME VALIDATIONS FAILED${NC}"
    echo ""
    exit 1
fi