"""Physics-based wildfire spread, intensity, suppression, and simulation engine."""

from simulation.ignition import IgnitionManager
from simulation.spread_model import FireSpreadModel
from simulation.intensity import FireIntensityModel
from simulation.suppression import SuppressionHandler
from simulation.engine import WildfireSimulationEngine

__all__ = [
    "IgnitionManager",
    "FireSpreadModel",
    "FireIntensityModel",
    "SuppressionHandler",
    "WildfireSimulationEngine",
]
