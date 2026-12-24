"""Tracks local water reserves, retardant stock, and fuel consumption."""

from typing import Any, Dict


class ResourceInventory:
    """Manages finite firefighting supplies for a simulation session."""

    def __init__(
        self,
        water_reserve_liters: float = 100_000.0,
        retardant_liters: float = 20_000.0,
        fuel_liters: float = 15_000.0,
    ) -> None:
        self._totals: Dict[str, float] = {
            "water_reserve": float(water_reserve_liters),
            "retardant": float(retardant_liters),
            "fuel": float(fuel_liters),
        }
        self._available: Dict[str, float] = dict(self._totals)

    def consume(self, resource_type: str, amount: float) -> float:
        """Deduct up to `amount` from available stock and return actual amount used."""
        if resource_type not in self._available or amount <= 0.0:
            return 0.0
        actual = min(self._available[resource_type], float(amount))
        self._available[resource_type] -= actual
        return actual

    def get_status(self) -> Dict[str, Dict[str, float]]:
        status: Dict[str, Dict[str, float]] = {}
        for key, total in self._totals.items():
            avail = self._available[key]
            used = total - avail
            status[key] = {
                "total": round(total, 1),
                "available": round(avail, 1),
                "used": round(used, 1),
                "utilization_pct": round((used / total) * 100.0, 2) if total > 0 else 0.0,
            }
        return status
