"""Coordinates the firefighting fleet across each 10-minute simulation step."""

from typing import Any, Dict, List, Optional
from agents.allocator import TaskAllocator
from agents.base_agent import FirefightingAgent
from environment.grid import EnvironmentGrid
from resources.inventory import ResourceInventory
from simulation.suppression import SuppressionHandler


class AgentManager:
    """Manages fleet creation, dispatch, movement, suppression, and refilling."""

    def __init__(
        self,
        inventory: Optional[ResourceInventory] = None,
        strategy: str = "phoenix_x_adaptive",
    ) -> None:
        self.agents: List[FirefightingAgent] = []
        self.allocator = TaskAllocator()
        self.inventory = inventory or ResourceInventory()
        self.strategy = strategy

    def spawn_default_fleet(
        self,
        ground_crews: int = 3,
        fire_engines: int = 2,
        aerial_tankers: int = 1,
    ) -> List[Dict[str, Any]]:
        """Initialise a balanced firefighting fleet stationed along grid edges."""
        self.agents.clear()
        idx = 1

        for i in range(ground_crews):
            r, c = 4 + (i * 12) % 56, 4
            self.agents.append(
                FirefightingAgent(
                    agent_id=f"GC-{idx:02d}",
                    agent_type="ground_crew",
                    row=r,
                    col=c,
                    base_row=r,
                    base_col=c,
                )
            )
            idx += 1

        for i in range(fire_engines):
            r, c = 8 + (i * 20) % 52, 59
            self.agents.append(
                FirefightingAgent(
                    agent_id=f"FE-{idx:02d}",
                    agent_type="fire_engine",
                    row=r,
                    col=c,
                    base_row=r,
                    base_col=c,
                )
            )
            idx += 1

        for i in range(aerial_tankers):
            r, c = 2, 32 + (i * 4) % 24
            self.agents.append(
                FirefightingAgent(
                    agent_id=f"AT-{idx:02d}",
                    agent_type="aerial_tanker",
                    row=r,
                    col=c,
                    base_row=r,
                    base_col=c,
                )
            )
            idx += 1

        return [a.to_dict() for a in self.agents]

    def step(self, grid: EnvironmentGrid, current_step: int) -> Dict[str, Any]:
        """Execute one 10-minute coordination cycle for all agents."""
        self.allocator.assign_targets(self.agents, grid, strategy=self.strategy)

        actions: List[Dict[str, Any]] = []
        extinguished_this_step = 0
        water_dropped_this_step = 0.0

        for agent in self.agents:
            if agent.needs_refill():
                agent.status = "refilling"
                arrived_base = agent.move_toward(agent.base_row, agent.base_col)
                if arrived_base:
                    replenished = agent.refill()
                    self.inventory.consume("water_reserve", replenished)
                    actions.append(
                        {
                            "agent_id": agent.agent_id,
                            "action": "refilled",
                            "liters": round(replenished, 1),
                        }
                    )
                continue

            if agent.target is None:
                agent.status = "idle"
                continue

            tr, tc = agent.target
            arrived = agent.move_toward(tr, tc)
            if not arrived:
                agent.status = "en_route"
                continue

            # Apply suppression on arrival
            agent.status = "suppressing"
            drop = min(agent.drop_amount, agent.water_remaining)
            outcome = SuppressionHandler.apply_suppression(
                grid, tr, tc, water_liters=drop, effectiveness=agent.effectiveness
            )
            agent.water_remaining -= drop
            agent.water_used_liters += drop
            agent.suppression_attempts += 1
            water_dropped_this_step += drop

            if outcome.get("outcome") == "extinguished":
                agent.extinguished_count += 1
                extinguished_this_step += 1
                agent.target = None
                agent.status = "idle"

            actions.append(
                {
                    "agent_id": agent.agent_id,
                    "action": outcome.get("outcome", "suppression"),
                    "target": [tr, tc],
                    "water_liters": round(drop, 1),
                }
            )

        return {
            "step": current_step,
            "strategy": self.strategy,
            "active_agents": len(self.agents),
            "extinguished_this_step": extinguished_this_step,
            "water_dropped_liters": round(water_dropped_this_step, 1),
            "actions": actions,
        }

    def get_fleet_summary(self) -> Dict[str, Any]:
        total_attempts = sum(a.suppression_attempts for a in self.agents)
        total_extinguished = sum(a.extinguished_count for a in self.agents)
        total_water = sum(a.water_used_liters for a in self.agents)
        total_dist_km = sum(a.total_distance_cells for a in self.agents) * 0.1

        return {
            "strategy": self.strategy,
            "fleet_size": len(self.agents),
            "total_water_used_liters": round(total_water, 1),
            "total_travel_distance_km": round(total_dist_km, 3),
            "total_suppression_attempts": total_attempts,
            "total_extinguished_cells": total_extinguished,
            "suppression_success_rate": round(
                total_extinguished / total_attempts, 4
            )
            if total_attempts > 0
            else 0.0,
            "agents": [a.to_dict() for a in self.agents],
        }
