"""Multi-agent firefighting units, task allocation, and fleet coordination."""

from agents.base_agent import AGENT_PROFILES, FirefightingAgent
from agents.allocator import TaskAllocator
from agents.agent_manager import AgentManager

__all__ = [
    "AGENT_PROFILES",
    "FirefightingAgent",
    "TaskAllocator",
    "AgentManager",
]
