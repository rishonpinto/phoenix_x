"""Central backend initialiser and offline environment verifier."""

import importlib
from datetime import datetime, timezone
from typing import Any, Dict, List

from config import get_settings
from core.logger import get_logger, setup_logging
from core.simulation_manager import SimulationManager
from core.state_manager import StateManager
from database.connection import init_db

logger = get_logger(__name__)

REQUIRED_PACKAGES = [
    "fastapi",
    "numpy",
    "pandas",
    "scipy",
    "sklearn",
    "sqlalchemy",
    "pydantic",
    "joblib",
    "matplotlib",
]


class SystemManager:
    """Coordinates startup, offline verification, and shared backend services."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.state_manager = StateManager()
        self.simulation_manager = SimulationManager(self.state_manager)
        self.started_at: str = ""
        self.is_initialized: bool = False

    def verify_offline_dependencies(self) -> Dict[str, Any]:
        missing: List[str] = []
        installed: List[str] = []
        for pkg in REQUIRED_PACKAGES:
            try:
                importlib.import_module(pkg)
                installed.append(pkg)
            except ImportError:
                missing.append(pkg)
        return {
            "offline_mode": self.settings.offline_mode,
            "all_required_installed": len(missing) == 0,
            "installed": installed,
            "missing": missing,
        }

    def startup(self) -> None:
        setup_logging()
        self.settings.ensure_directories()
        init_db()
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.is_initialized = True
        logger.info(
            "%s v%s started in offline_mode=%s",
            self.settings.app_name,
            self.settings.app_version,
            self.settings.offline_mode,
        )

    def shutdown(self) -> None:
        logger.info("Shutting down %s", self.settings.app_name)
        self.is_initialized = False


system_manager = SystemManager()
