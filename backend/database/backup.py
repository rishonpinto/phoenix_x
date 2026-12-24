"""Local SQLite backup and recovery utilities."""

import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from config import get_settings
from core.logger import get_logger

logger = get_logger(__name__)


class DatabaseBackupManager:
    """Creates and restores local timestamped copies of the SQLite database."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.backup_dir = self.settings.data_path / "backups"
        self.backup_dir.mkdir(parents=True, exist_ok=True)

    @property
    def db_path(self) -> Path:
        url = self.settings.resolved_database_url
        if not url.startswith("sqlite:///"):
            raise ValueError("DatabaseBackupManager only supports local SQLite URLs.")
        return Path(url.replace("sqlite:///", "", 1))

    def create_backup(self, tag: str = "manual") -> Path:
        source = self.db_path
        if not source.exists():
            raise FileNotFoundError(f"SQLite database not found at {source}")
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        destination = self.backup_dir / f"phoenix_x_{tag}_{timestamp}.db"
        shutil.copy2(source, destination)
        logger.info("Created SQLite backup at %s", destination)
        return destination

    def list_backups(self) -> List[Path]:
        return sorted(
            self.backup_dir.glob("phoenix_x_*.db"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )

    def restore_backup(self, backup_file: Path) -> Path:
        if not backup_file.exists():
            raise FileNotFoundError(f"Backup file not found: {backup_file}")
        shutil.copy2(backup_file, self.db_path)
        logger.warning("Restored SQLite database from %s", backup_file)
        return self.db_path
