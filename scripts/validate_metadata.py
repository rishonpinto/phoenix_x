"""
Comprehensive Data Metadata Validation Script
Validates all JSON/YAML configuration and metadata files
"""

import json
import yaml
import os
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple, Any
import hashlib

class MetadataValidator:
    """Validates all metadata files in the system"""
    
    def __init__(self):
        self.project_root = Path(__file__).parent.parent
        self.data_dir = self.project_root / "data"
        self.config_dir = self.project_root / "config"
        self.results = {
            "timestamp": datetime.now().isoformat(),
            "total_files": 0,
            "valid_files": 0,
            "invalid_files": 0,
            "warnings": 0,
            "errors": 0,
            "file_results": [],
            "summary": {}
        }
        
    def validate_all(self):
        """Run all validations"""
        print("=" * 80)
        print("🔍 WILDFIRE DETECTION SYSTEM - METADATA VALIDATION")
        print("=" * 80)
        print(f"⏱️  Started at: {self.results['timestamp']}\n")
        
        # Validate each category
        self._validate_satellite_data()
        self._validate_weather_data()
        self._validate_terrain_data()
        self._validate_fire_labels()
        self._validate_infrastructure_data()
        self._validate_processed_data()
        self._validate_training_data()
        self._validate_validation_data()
        self._validate_cache_data()
        self._validate_config_files()
        
        # Generate report
        self._generate_report()
        
    def _validate_satellite_data(self):
        """Validate satellite data metadata"""
        print("\n📡 VALIDATING SATELLITE DATA...")
        
        files_to_check = [
            "data/raw/satellite/manifest.json",
            "data/raw/satellite/sentinel2_2024_01_metadata.json",
            "data/raw/satellite/download_log.json"
        ]
        
        for file_path in files_to_check:
            full_path = self.project_root / file_path
            self._validate_json_file(full_path, "Satellite")
            
    def _validate_weather_data(self):
        """Validate weather data metadata"""
        print("\n🌤️  VALIDATING WEATHER DATA...")
        
        files_to_check = [
            "data/raw/weather/weather_stations.json",
            "data/raw/weather/weather_2024_01.csv",
            "data/raw/weather/weather_forecast_current.json",
            "data/raw/weather/fuel_moisture_2024_01.csv"
        ]
        
        for file_path in files_to_check:
            full_path = self.project_root / file_path
            if file_path.endswith('.json'):
                self._validate_json_file(full_path, "Weather")
            elif file_path.endswith('.csv'):
                self._validate_csv_file(full_path, "Weather")
                
    def _validate_terrain_data(self):
        """Validate terrain data metadata"""
        print("\n⛰️  VALIDATING TERRAIN DATA...")
        
        files_to_check = [
            "data/raw/terrain/terrain_metadata.json",
            "data/raw/terrain/terrain_features.csv",
            "data/raw/terrain/land_cover.json"
        ]
        
        for file_path in files_to_check:
            full_path = self.project_root / file_path
            if file_path.endswith('.json'):
                self._validate_json_file(full_path, "Terrain")
            elif file_path.endswith('.csv'):
                self._validate_csv_file(full_path, "Terrain")
                
    def _validate_fire_labels(self):
        """Validate fire label metadata"""
        print("\n🔥 VALIDATING FIRE LABELS...")
        
        files_to_check = [
            "data/raw/labels/fire_annotations_2023.geojson",
            "data/raw/labels/vegetation_indices.csv",
            "data/raw/labels/fauna_data.json"
        ]
        
        for file_path in files_to_check:
            full_path = self.project_root / file_path
            if file_path.endswith('.json') or file_path.endswith('.geojson'):
                self._validate_json_file(full_path, "Fire Labels")
            elif file_path.endswith('.csv'):
                self._validate_csv_file(full_path, "Fire Labels")
                
    def _validate_infrastructure_data(self):
        """Validate infrastructure data metadata"""
        print("\n🏢 VALIDATING INFRASTRUCTURE DATA...")
        
        files_to_check = [
            "data/raw/infrastructure/fire_stations.json",
            "data/raw/infrastructure/evacuation_zones.geojson"
        ]
        
        for file_path in files_to_check:
            full_path = self.project_root / file_path
            self._validate_json_file(full_path, "Infrastructure")
            
    def _validate_processed_data(self):
        """Validate processed data metadata"""
        print("\n⚙️  VALIDATING PROCESSED DATA...")
        
        files_to_check = [
            "data/processed/satellite/processing_log.json"
        ]
        
        for file_path in files_to_check:
            full_path = self.project_root / file_path
            self._validate_json_file(full_path, "Processed Data")
            
    def _validate_training_data(self):
        """Validate training data metadata"""
        print("\n📚 VALIDATING TRAINING DATA...")
        
        files_to_check = [
            "data/datasets/training/metadata.json",
            "data/datasets/training/class_distribution.json",
            "data/datasets/training/sample_statistics.json"
        ]
        
        for file_path in files_to_check:
            full_path = self.project_root / file_path
            self._validate_json_file(full_path, "Training Data")
            
    def _validate_validation_data(self):
        """Validate validation/test data metadata"""
        print("\n✅ VALIDATING VALIDATION DATA...")
        
        files_to_check = [
            "data/datasets/validation/metadata.json",
            "data/datasets/test/metadata.json",
            "data/datasets/test/ground_truth_2023.geojson",
            "data/validation/evaluation_metrics.json"
        ]
        
        for file_path in files_to_check:
            full_path = self.project_root / file_path
            self._validate_json_file(full_path, "Validation Data")
            
    def _validate_cache_data(self):
        """Validate cache metadata"""
        print("\n💾 VALIDATING CACHE DATA...")
        
        files_to_check = [
            "data/cache/feature_cache_manifest.json",
            "data/cache/normalization_params.json"
        ]
        
        for file_path in files_to_check:
            full_path = self.project_root / file_path
            self._validate_json_file(full_path, "Cache")
            
    def _validate_config_files(self):
        """Validate configuration files"""
        print("\n⚙️  VALIDATING CONFIGURATION FILES...")
        
        files_to_check = [
            "data/data_manifest.yaml",
            "data/data_dictionary.json",
            "data/data_quality_report.json",
            "data/data_pipeline_config.yaml",
            "data/data_sources.json",
            "data/data_lineage.json",
            "config/settings.yaml"
        ]
        
        for file_path in files_to_check:
            full_path = self.project_root / file_path
            if file_path.endswith('.json'):
                self._validate_json_file(full_path, "Configuration")
            elif file_path.endswith('.yaml'):
                self._validate_yaml_file(full_path, "Configuration")
                
    def _validate_json_file(self, file_path: Path, category: str) -> bool:
        """Validate a JSON file"""
        try:
            if not file_path.exists():
                self._log_error(f"❌ {category}: File not found - {file_path.name}")
                return False
            
            with open(file_path, 'r') as f:
                data = json.load(f)
            
            # Basic validation
            if not isinstance(data, (dict, list)):
                self._log_error(f"❌ {category}: Invalid JSON structure - {file_path.name}")
                return False
            
            # Check file size
            file_size = file_path.stat().st_size
            if file_size == 0:
                self._log_error(f"❌ {category}: Empty file - {file_path.name}")
                return False
            
            # Calculate checksum
            checksum = self._calculate_checksum(file_path)
            
            self._log_success(f"✅ {category}: {file_path.name} ({file_size} bytes)")
            self._record_result(file_path.name, "VALID", category, file_size, checksum)
            return True
            
        except json.JSONDecodeError as e:
            self._log_error(f"❌ {category}: JSON parsing error - {file_path.name}: {str(e)}")
            return False
        except Exception as e:
            self._log_error(f"❌ {category}: Unexpected error - {file_path.name}: {str(e)}")
            return False
    
    def _validate_yaml_file(self, file_path: Path, category: str) -> bool:
        """Validate a YAML file"""
        try:
            if not file_path.exists():
                self._log_error(f"❌ {category}: File not found - {file_path.name}")
                return False
            
            with open(file_path, 'r') as f:
                data = yaml.safe_load(f)
            
            if data is None:
                self._log_error(f"❌ {category}: Empty YAML file - {file_path.name}")
                return False
            
            file_size = file_path.stat().st_size
            checksum = self._calculate_checksum(file_path)
            
            self._log_success(f"✅ {category}: {file_path.name} ({file_size} bytes)")
            self._record_result(file_path.name, "VALID", category, file_size, checksum)
            return True
            
        except yaml.YAMLError as e:
            self._log_error(f"❌ {category}: YAML parsing error - {file_path.name}: {str(e)}")
            return False
        except Exception as e:
            self._log_error(f"❌ {category}: Unexpected error - {file_path.name}: {str(e)}")
            return False
    
    def _validate_csv_file(self, file_path: Path, category: str) -> bool:
        """Validate a CSV file"""
        try:
            if not file_path.exists():
                self._log_error(f"❌ {category}: File not found - {file_path.name}")
                return False
            
            with open(file_path, 'r') as f:
                lines = f.readlines()
            
            if len(lines) < 2:  # At least header + 1 row
                self._log_error(f"❌ {category}: CSV file too small - {file_path.name}")
                return False
            
            # Check header
            header = lines[0].strip()
            if not header:
                self._log_error(f"❌ {category}: Missing CSV header - {file_path.name}")
                return False
            
            # Check for consistent columns
            header_cols = len(header.split(','))
            for i, line in enumerate(lines[1:5], 1):  # Check first 5 rows
                cols = len(line.strip().split(','))
                if cols != header_cols:
                    self._log_error(f"❌ {category}: Inconsistent columns at row {i} - {file_path.name}")
                    return False
            
            file_size = file_path.stat().st_size
            checksum = self._calculate_checksum(file_path)
            row_count = len(lines) - 1  # Exclude header
            
            self._log_success(f"✅ {category}: {file_path.name} ({row_count} rows, {file_size} bytes)")
            self._record_result(file_path.name, "VALID", category, file_size, checksum, row_count)
            return True
            
        except Exception as e:
            self._log_error(f"❌ {category}: CSV validation error - {file_path.name}: {str(e)}")
            return False
    
    def _calculate_checksum(self, file_path: Path) -> str:
        """Calculate SHA256 checksum of file"""
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()[:16]  # Return first 16 chars
    
    def _log_success(self, message: str):
        """Log success message"""
        print(f"  {message}")
        self.results["valid_files"] += 1
    
    def _log_error(self, message: str):
        """Log error message"""
        print(f"  {message}")
        self.results["errors"] += 1
        self.results["invalid_files"] += 1
    
    def _record_result(self, filename: str, status: str, category: str, 
                      size: int, checksum: str, rows: int = None):
        """Record validation result"""
        result = {
            "filename": filename,
            "status": status,
            "category": category,
            "size_bytes": size,
            "checksum": checksum,
            "timestamp": datetime.now().isoformat()
        }
        if rows:
            result["rows"] = rows
        self.results["file_results"].append(result)
    
    def _generate_report(self):
        """Generate validation report"""
        print("\n" + "=" * 80)
        print("📊 VALIDATION REPORT")
        print("=" * 80)
        
        self.results["total_files"] = self.results["valid_files"] + self.results["invalid_files"]
        
        print(f"\n✅ Valid Files:     {self.results['valid_files']}")
        print(f"❌ Invalid Files:   {self.results['invalid_files']}")
        print(f"📁 Total Files:     {self.results['total_files']}")
        print(f"⚠️  Errors:         {self.results['errors']}")
        
        # Calculate success rate
        if self.results["total_files"] > 0:
            success_rate = (self.results["valid_files"] / self.results["total_files"]) * 100
            print(f"📈 Success Rate:    {success_rate:.1f}%")
        
        # Category summary
        print("\n📂 FILES BY CATEGORY:")
        categories = {}
        for result in self.results["file_results"]:
            cat = result["category"]
            if cat not in categories:
                categories[cat] = {"valid": 0, "invalid": 0}
            if result["status"] == "VALID":
                categories[cat]["valid"] += 1
            else:
                categories[cat]["invalid"] += 1
        
        for cat in sorted(categories.keys()):
            valid = categories[cat]["valid"]
            invalid = categories[cat]["invalid"]
            total = valid + invalid
            print(f"  {cat:20s}: {valid}/{total} ✅")
        
        # Save report to file
        self._save_report()
        
        print("\n" + "=" * 80)
        if self.results["errors"] == 0:
            print("✅ ALL VALIDATIONS PASSED!")
            print("=" * 80)
            return 0
        else:
            print("❌ SOME VALIDATIONS FAILED - SEE ABOVE")
            print("=" * 80)
            return 1
    
    def _save_report(self):
        """Save validation report to file"""
        report_path = self.project_root / "data" / "validation_report.json"
        with open(report_path, 'w') as f:
            json.dump(self.results, f, indent=2)
        print(f"\n📄 Report saved to: {report_path}")


def main():
    """Main entry point"""
    validator = MetadataValidator()
    exit_code = validator.validate_all()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()