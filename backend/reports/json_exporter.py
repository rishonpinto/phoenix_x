"""Exports structured simulation, analytics, and benchmark reports to local JSON files."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict

from config import get_settings


class JsonReportExporter:
    """Writes formatted JSON reports to the local exports directory."""

    def __init__(self) -> None:
        settings = get_settings()
        self.output_dir: Path = settings.data_path / "reports"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export(self, payload: Dict[str, Any], prefix: str = "phoenix_report") -> Path:
        """Persist payload as a timestamped JSON file and return its path."""
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        file_path = self.output_dir / f"{prefix}_{stamp}.json"
        envelope = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "platform": "PHOENIX X - Fireline Intelligence",
            "offline_mode": True,
            "data": payload,
        }
        with open(file_path, "w", encoding="utf-8") as fh:
            json.dump(envelope, fh, indent=2)
        return file_path
