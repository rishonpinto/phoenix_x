"""Thread-safe in-memory state registry for active simulations and runtime objects."""

from threading import RLock
from typing import Any, Dict, List, Optional


class StateManager:
    """Maintains active simulation sessions, grids, and runtime state in memory."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._simulations: Dict[str, Dict[str, Any]] = {}
        self._datasets: Dict[str, Dict[str, Any]] = {}

    def register_simulation(self, simulation_id: str, payload: Dict[str, Any]) -> None:
        with self._lock:
            self._simulations[simulation_id] = payload

    def get_simulation(self, simulation_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            return self._simulations.get(simulation_id)

    def update_simulation(self, simulation_id: str, updates: Dict[str, Any]) -> None:
        with self._lock:
            if simulation_id not in self._simulations:
                raise KeyError(f"Simulation '{simulation_id}' is not registered.")
            self._simulations[simulation_id].update(updates)

    def remove_simulation(self, simulation_id: str) -> None:
        with self._lock:
            self._simulations.pop(simulation_id, None)

    def list_simulation_ids(self) -> List[str]:
        with self._lock:
            return list(self._simulations.keys())

    def register_dataset(self, dataset_id: str, metadata: Dict[str, Any]) -> None:
        with self._lock:
            self._datasets[dataset_id] = metadata

    def get_dataset(self, dataset_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            return self._datasets.get(dataset_id)

    def clear_all(self) -> None:
        with self._lock:
            self._simulations.clear()
            self._datasets.clear()
