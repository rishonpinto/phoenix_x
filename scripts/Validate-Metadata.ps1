# Simple Validation Script
$projectRoot = Split-Path -Parent $PSScriptRoot
$dataDir = Join-Path $projectRoot "data"

$passed = 0
$failed = 0

Write-Host "════════════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "VALIDATING METADATA FILES" -ForegroundColor Cyan
Write-Host "════════════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host ""

# Files to check
$files = @(
    "data\raw\satellite\manifest.json",
    "data\raw\satellite\sentinel2_2024_01_metadata.json",
    "data\raw\satellite\download_log.json",
    "data\raw\weather\weather_stations.json",
    "data\raw\weather\weather_forecast_current.json",
    "data\raw\terrain\terrain_metadata.json",
    "data\raw\terrain\land_cover.json",
    "data\raw\labels\fire_annotations_2023.geojson",
    "data\raw\labels\fauna_data.json",
    "data\raw\infrastructure\fire_stations.json",
    "data\raw\infrastructure\evacuation_zones.geojson",
    "data\processed\satellite\processing_log.json",
    "data\datasets\training\metadata.json",
    "data\datasets\training\class_distribution.json",
    "data\datasets\training\sample_statistics.json",
    "data\datasets\validation\metadata.json",
    "data\datasets\test\metadata.json",
    "data\datasets\test\ground_truth_2023.geojson",
    "data\validation\evaluation_metrics.json",
    "data\cache\feature_cache_manifest.json",
    "data\cache\normalization_params.json",
    "data\data_quality_report.json",
    "data\data_dictionary.json",
    "data\data_sources.json",
    "data\data_lineage.json"
)

foreach ($file in $files) {
    $fullPath = Join-Path $projectRoot $file
    
    if (Test-Path $fullPath) {
        $size = (Get-Item $fullPath).Length
        if ($size -gt 0) {
            Write-Host "✅ $file ($size bytes)" -ForegroundColor Green
            $passed++
        } else {
            Write-Host "❌ $file (empty)" -ForegroundColor Red
            $failed++
        }
    } else {
        Write-Host "❌ $file (not found)" -ForegroundColor Red
        $failed++
    }
}

Write-Host ""
Write-Host "════════════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "RESULTS" -ForegroundColor Cyan
Write-Host "════════════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host ""
Write-Host "Passed: $passed" -ForegroundColor Green
Write-Host "Failed: $failed" -ForegroundColor Red
Write-Host ""

if ($failed -eq 0) {
    Write-Host "✅ ALL VALIDATIONS PASSED!" -ForegroundColor Green
} else {
    Write-Host "❌ SOME VALIDATIONS FAILED" -ForegroundColor Red
}

Write-Host ""