# context_engine/agents/base_agent.py

from typing import Union

NodeID = Union[str, int]

class BaseAgent:
    """
    Conceptual base class for agents in the simulation.
    Actual state and attributes are primarily stored in the Knowledge Graph.
    This class could hold transient state or common methods later.
    """
    def __init__(self, node_id: NodeID):
        self.node_id = node_id
        # Example transient state (not in KG)
        # self.action_queue = []
        pass

    def __repr__(self):
        return f"<{self.__class__.__name__}(node_id='{self.node_id}')>"