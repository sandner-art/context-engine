# context_engine/kg/base.py

from abc import ABC, abstractmethod
from typing import Any, Optional, List, Dict, Union
from pydantic import BaseModel # Can be used for node/edge data validation

# Define common type hints for clarity
NodeID = Union[str, int]
EdgeID = Any # Could be tuple (u, v, key), or custom object
NodeData = Dict[str, Any] # Or a Pydantic model
EdgeData = Dict[str, Any] # Or a Pydantic model


class BaseKnowledgeGraph(ABC):
    """Abstract base class defining the interface for Knowledge Graph interactions."""

    @abstractmethod
    async def add_node(self, node_id: NodeID, data: Optional[NodeData] = None, **kwargs) -> None:
        """Add a node to the graph."""
        pass

    @abstractmethod
    async def get_node(self, node_id: NodeID) -> Optional[NodeData]:
        """Retrieve data for a specific node."""
        pass

    @abstractmethod
    async def update_node(self, node_id: NodeID, data: NodeData, **kwargs) -> None:
        """Update data for an existing node."""
        pass

    @abstractmethod
    async def remove_node(self, node_id: NodeID) -> None:
        """Remove a node and its incident edges."""
        pass

    @abstractmethod
    async def has_node(self, node_id: NodeID) -> bool:
        """Check if a node exists."""
        pass

    @abstractmethod
    async def add_edge(self, u: NodeID, v: NodeID, data: Optional[EdgeData] = None, **kwargs) -> Optional[EdgeID]:
        """Add an edge between two nodes."""
        pass

    @abstractmethod
    async def get_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> Optional[EdgeData]:
        """Retrieve data for a specific edge (use key for multi-edges)."""
        pass

    @abstractmethod
    async def update_edge(self, u: NodeID, v: NodeID, data: EdgeData, key: Optional[Any] = None, **kwargs) -> None:
        """Update data for an existing edge."""
        pass

    @abstractmethod
    async def remove_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> None:
        """Remove a specific edge."""
        pass

    @abstractmethod
    async def has_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> bool:
        """Check if an edge exists."""
        pass

    @abstractmethod
    async def get_neighbors(self, node_id: NodeID) -> List[NodeID]:
        """Get immediate neighbors of a node."""
        pass

    @abstractmethod
    async def find_nodes(self, conditions: Dict[str, Any]) -> List[NodeID]:
        """Find nodes matching specific data conditions (simple query)."""
        pass

    @abstractmethod
    async def find_edges(self, conditions: Dict[str, Any]) -> List[EdgeID]:
        """Find edges matching specific data conditions (simple query)."""
        pass

    # Optional: Add methods for more complex graph queries if needed later
    # @abstractmethod
    # async def query(self, query_string: str, parameters: Optional[Dict] = None) -> List[Any]:
    #     """Execute a complex graph query (e.g., Cypher for Neo4j)."""
    #     pass

    @abstractmethod
    async def clear(self) -> None:
        """Remove all nodes and edges from the graph."""
        pass

    # Optional: Add methods for persistence if not handled by the backend
    # @abstractmethod
    # async def save(self, path: str) -> None:
    #     pass
    # @abstractmethod
    # async def load(self, path: str) -> None:
    #     pass