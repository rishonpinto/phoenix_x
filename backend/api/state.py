"""Shared in-memory runtime state for interactive API sessions."""

from typing import Optional

from agents.agent_manager import AgentManager
from environment.grid import EnvironmentGrid
from prediction.predictor import FireSpreadPredictor
from risk.risk_scorer import RiskScorer
from simulation.engine import WildfireSimulationEngine


class RuntimeSession:
    """Holds the active 64x64 grid, simulation engine, predictor, and fleet."""

    def __init__(self) -> None:
        self.grid: EnvironmentGrid = EnvironmentGrid(seed=42)
        self.engine: WildfireSimulationEngine = WildfireSimulationEngine(self.grid, seed=42)
        self.predictor: FireSpreadPredictor = FireSpreadPredictor()
        self.risk_scorer: RiskScorer = RiskScorer()
        self.agent_manager: Optional[AgentManager] = None

    def reset(
        self,
        seed: int = 42,
        strategy: str = "phoenix_x_adaptive",
        spawn_fleet: bool = True,
    ) -> None:
        self.grid = EnvironmentGrid(seed=seed)
        self.engine = WildfireSimulationEngine(self.grid, seed=seed)
        self.predictor.load_model()
        if spawn_fleet:
            self.agent_manager = AgentManager(strategy=strategy)
            self.agent_manager.spawn_default_fleet()
        else:
            self.agent_manager = None


runtime = RuntimeSession()
