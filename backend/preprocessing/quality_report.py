"""Combines validation and cleaning audits into a structured quality report."""

from datetime import datetime, timezone
from typing import Any, Dict


class QualityReportGenerator:
    """Produces transparent dataset quality and imputation reports."""

    def build(
        self,
        metadata: Dict[str, Any],
        validation: Dict[str, Any],
        cleaning: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Assemble a complete JSON-serializable dataset quality report."""
        total_cells = max(1, validation["row_count"] * max(1, validation["column_count"]))
        completeness = 1.0 - (validation["missing_value_count"] / total_cells)

        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "dataset_name": metadata.get("name"),
            "data_source_type": metadata.get("data_source_type", "observed"),
            "file_format": metadata.get("file_format"),
            "is_valid": validation["is_valid"],
            "completeness_score": round(float(completeness), 4),
            "validation": validation,
            "cleaning": cleaning,
            "imputation_policy": (
                "Missing values are never silently invented; every imputation is "
                "explicitly logged in cleaning.imputations."
            ),
        }
