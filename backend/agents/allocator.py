"""Strategy-aware task allocation assigning firefighting agents to grid targets."""

from typing import Dict, List, Tuple
import numpy as np

from agents.base_agent import FirefightingAgent
from environment.cell import CellState
from environment.grid import EnvironmentGrid
from risk.priority_zones import PriorityZoneRanker


class TaskAllocator:
    """Matches available agents to high-priority burning or threatened cells."""

    def assign_targets(
        self,
        agents: List[FirefightingAgent],
        grid: EnvironmentGrid,
        strategy: str = "phoenix_x_adaptive",
    ) -> Dict[str, Tuple[int, int]]:
        """Assign unique targets to idle or retargetable agents based on strategy."""
        assignments: Dict[str, Tuple[int, int]] = {}
        claimed_targets: set[Tuple[int, int]] = set()

        # Build candidate pool based on strategy
        if strategy == "phoenix_x_adaptive":
            zones = PriorityZoneRanker.get_top_priority_cells(
                grid, top_k=max(15, len(agents) * 3), min_risk=0.35
            )
            candidates = [
                (z["row"], z["col"], float(z["risk_score"])) for z in zones
            ]
        else:
            # Reactive baseline: target only currently burning cells
            burning = np.argwhere(grid.fire_state == int(CellState.BURNING))
            candidates = [
                (int(r), int(c), float(grid.fire_intensity[r, c])) for r, c in burning
            ]

        if not candidates:
            return assignments

        for agent in agents:
            if agent.status == "refilling" or agent.needs_refill():
                continue

            best_target: Tuple[int, int] | None = None
            best_score = -1e9

            for r, c, priority_val in candidates:
                if (r, c) in claimed_targets:
                    continue
                dist = agent.distance_to(r, c)
                travel_steps = dist / max(0.5, agent.speed_cells_per_step)

                if strategy == "phoenix_x_adaptive":
                    # Balance risk priority against travel time and unit effectiveness
                    score = (priority_val * 2.5 * agent.effectiveness) - (0.18 * travel_steps)
                else:
                    # Nearest-fire reactive baseline
                    score = -dist

                if score > best_score:
                    best_score = score
                    best_target = (r, c)

            if best_target is not None:
                agent.target = best_target
                agent.status = "en_route"
                claimed_targets.add(best_target)
                assignments[agent.agent_id] = best_target

        return assignments
