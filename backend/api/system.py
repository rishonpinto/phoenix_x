"""System status and offline dependency endpoints."""

from typing import Any, Dict
from fastapi import APIRouter

from config import get_settings
from core.system_manager import system_manager

router = APIRouter()


@router.get("/status")
def get_system_status() -> Dict[str, Any]:
    settings = get_settings()
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "offline_mode": settings.offline_mode,
        "initialized": system_manager.is_initialized,
        "started_at": system_manager.started_at,
        "dependencies": system_manager.verify_offline_dependencies(),
    }
