"""Lifecycle coordinator for simulation sessions (create, step, pause, resume, reset)."""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from config import get_settings
from core.logger import get_logger
from core.state_manager import StateManager
from database.connection import SessionLocal
from database.models import SimulationRunRecord
from database.repository import DatabaseRepository

logger = get_logger(__name__)


class SimulationManager:
    """Manages simulation lifecycle and synchronises state with local SQLite."""

    def __init__(self, state_manager: StateManager) -> None:
        self.settings = get_settings()
        self.state_manager = state_manager

    def create_session(
        self,
        name: str,
        strategy: str = "phoenix_x_adaptive",
        random_seed: Optional[int] = None,
        max_steps: Optional[int] = None,
        config_payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        simulation_id = f"sim_{uuid.uuid4().hex[:12]}"
        seed = (
            random_seed
            if random_seed is not None
            else self.settings.default_random_seed
        )
        steps = max_steps if max_steps is not None else self.settings.max_simulation_steps
        payload = config_payload or {}

        session_state = {
            "id": simulation_id,
            "name": name,
            "strategy": strategy,
            "status": "created",
            "random_seed": seed,
            "current_step": 0,
            "max_steps": steps,
            "grid_rows": self.settings.grid_rows,
            "grid_cols": self.settings.grid_cols,
            "step_minutes": self.settings.simulation_step_minutes,
            "config_payload": payload,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "engine": None,
            "grid": None,
            "agent_manager": None,
        }
        self.state_manager.register_simulation(simulation_id, session_state)

        with SessionLocal() as db:
            repo = DatabaseRepository(db)
            repo.save_simulation(
                SimulationRunRecord(
                    id=simulation_id,
                    name=name,
                    strategy=strategy,
                    status="created",
                    random_seed=seed,
                    current_step=0,
                    max_steps=steps,
                    grid_rows=self.settings.grid_rows,
                    grid_cols=self.settings.grid_cols,
                    step_minutes=self.settings.simulation_step_minutes,
                    config_payload=payload,
                )
            )
            repo.log_audit(
                event_type="simulation_created",
                entity_id=simulation_id,
                message=f"Created simulation '{name}' with strategy '{strategy}'.",
            )

        logger.info("Created simulation session %s (%s)", simulation_id, strategy)
        return session_state

    def set_status(self, simulation_id: str, status: str) -> Dict[str, Any]:
        session = self.state_manager.get_simulation(simulation_id)
        if not session:
            raise KeyError(f"Simulation '{simulation_id}' not found.")

        self.state_manager.update_simulation(simulation_id, {"status": status})
        with SessionLocal() as db:
            repo = DatabaseRepository(db)
            record = repo.get_simulation(simulation_id)
            if record:
                record.status = status
                record.current_step = session.get("current_step", 0)
                repo.save_simulation(record)
        return self.state_manager.get_simulation(simulation_id) or {}

    def get_status(self, simulation_id: str) -> Dict[str, Any]:
        session = self.state_manager.get_simulation(simulation_id)
        if not session:
            raise KeyError(f"Simulation '{simulation_id}' not found.")
        return {
            "id": session["id"],
            "name": session["name"],
            "strategy": session["strategy"],
            "status": session["status"],
            "current_step": session["current_step"],
            "max_steps": session["max_steps"],
            "elapsed_minutes": session["current_step"] * session["step_minutes"],
            "random_seed": session["random_seed"],
        }
