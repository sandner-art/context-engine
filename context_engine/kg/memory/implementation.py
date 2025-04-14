# context_engine/kg/memory/implementation.py

import networkx as nx
import logging
import asyncio # Only needed if simulating async behavior
from typing import Any, Optional, List, Dict, Union
from ..base import BaseKnowledgeGraph, NodeID, EdgeID, NodeData, EdgeData

logger = logging.getLogger(__name__)

class MemoryKnowledgeGraph(BaseKnowledgeGraph):
    """In-memory Knowledge Graph implementation using NetworkX."""

    def __init__(self):
        # Using MultiDiGraph to allow parallel edges with different data/types
        # and directed edges which are common for relationships.
        self._graph = nx.MultiDiGraph()
        logger.info("MemoryKnowledgeGraph initialized.")

    async def add_node(self, node_id: NodeID, data: Optional[NodeData] = None, **kwargs) -> None:
        # NetworkX automatically handles kwargs as attributes
        node_data = data or {}
        node_data.update(kwargs)
        if not self._graph.has_node(node_id):
             self._graph.add_node(node_id, **node_data)
             logger.debug(f"Added node '{node_id}' with data: {node_data}")
        else:
             logger.warning(f"Node '{node_id}' already exists. Use update_node to modify.")
             await self.update_node(node_id, node_data) # Update if exists

    async def get_node(self, node_id: NodeID) -> Optional[NodeData]:
        if self._graph.has_node(node_id):
            return self._graph.nodes[node_id]
        logger.debug(f"Node '{node_id}' not found.")
        return None

    async def update_node(self, node_id: NodeID, data: NodeData, **kwargs) -> None:
        if self._graph.has_node(node_id):
            update_data = data.copy() # Avoid modifying original dict
            update_data.update(kwargs)
            # NetworkX node attributes are a dict-like object
            self._graph.nodes[node_id].update(update_data)
            logger.debug(f"Updated node '{node_id}' with data: {update_data}")
        else:
            logger.warning(f"Node '{node_id}' not found. Cannot update.")

    async def remove_node(self, node_id: NodeID) -> None:
        if self._graph.has_node(node_id):
            self._graph.remove_node(node_id)
            logger.debug(f"Removed node '{node_id}'.")
        else:
            logger.warning(f"Node '{node_id}' not found. Cannot remove.")

    async def has_node(self, node_id: NodeID) -> bool:
        return self._graph.has_node(node_id)

    async def add_edge(self, u: NodeID, v: NodeID, data: Optional[EdgeData] = None, **kwargs) -> Optional[EdgeID]:
        # Check if nodes exist first? Optional, networkx might add them.
        if not await self.has_node(u) or not await self.has_node(v):
             logger.warning(f"Cannot add edge ({u}, {v}): one or both nodes do not exist.")
             # Or decide to add nodes implicitly:
             # if not self.has_node(u): await self.add_node(u)
             # if not self.has_node(v): await self.add_node(v)
             return None # Indicate failure or return None

        edge_data = data or {}
        edge_data.update(kwargs)
        # add_edge returns the key for MultiDiGraph, useful as an EdgeID
        key = self._graph.add_edge(u, v, **edge_data)
        logger.debug(f"Added edge ('{u}', '{v}', key={key}) with data: {edge_data}")
        return (u, v, key) # Return a tuple as the EdgeID

    async def get_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> Optional[EdgeData]:
        # For MultiDiGraph, key is needed to specify which edge if multiple exist
        if self._graph.has_edge(u, v, key=key):
            if key is not None:
                return self._graph.get_edge_data(u, v, key=key)
            else:
                 # If no key provided, networkx might return data for an arbitrary edge
                 # or require a default key (like 0). Let's return the first edge found.
                 # Warning: This might be ambiguous if multiple edges exist without keys.
                 try:
                     # Get data for the first edge (key=0 is common default if unspecified)
                     return self._graph.get_edge_data(u, v, key=0)
                 except KeyError:
                     # Handle cases where key=0 doesn't exist or graph is empty
                     logger.debug(f"Edge ('{u}', '{v}') found, but key=0 doesn't exist or no specific key provided.")
                     # Try iterating if needed, but simple return None might be safer
                     return None # Ambiguous without a key if multiple edges exist.
        logger.debug(f"Edge ('{u}', '{v}', key={key}) not found.")
        return None

    async def update_edge(self, u: NodeID, v: NodeID, data: EdgeData, key: Optional[Any] = None, **kwargs) -> None:
        # Similar ambiguity without key for MultiDiGraph
        if key is None:
             # Assume update applies to the first edge (key=0) or raise error
             key = 0 # Or raise ValueError("Key must be provided for update_edge in MultiDiGraph")
             logger.warning(f"Updating edge ({u}, {v}) without specific key. Assuming key=0.")

        if self._graph.has_edge(u, v, key=key):
            update_data = data.copy()
            update_data.update(kwargs)
            self._graph[u][v][key].update(update_data)
            logger.debug(f"Updated edge ('{u}', '{v}', key={key}) with data: {update_data}")
        else:
            logger.warning(f"Edge ('{u}', '{v}', key={key}) not found. Cannot update.")

    async def remove_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> None:
        if key is None:
             # Need a key for MultiDiGraph. Can't remove ambiguously.
             logger.error(f"Cannot remove edge ({u}, {v}): key must be provided for MultiDiGraph.")
             # Or iterate and remove all edges? Depends on desired behavior.
             # raise ValueError("Key must be provided for remove_edge in MultiDiGraph")
             return
        if self._graph.has_edge(u, v, key=key):
             self._graph.remove_edge(u, v, key=key)
             logger.debug(f"Removed edge ('{u}', '{v}', key={key}).")
        else:
             logger.warning(f"Edge ('{u}', '{v}', key={key}) not found. Cannot remove.")

    async def has_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> bool:
        # `key=None` in networkx checks if *any* edge exists between u and v
        return self._graph.has_edge(u, v, key=key)

    async def get_neighbors(self, node_id: NodeID) -> List[NodeID]:
        if self._graph.has_node(node_id):
            # `neighbors` in DiGraph includes successors. Use G.predecessors or G.successors if needed.
            # Or combine both for undirected sense: list(nx.all_neighbors(self._graph, node_id))
            return list(self._graph.successors(node_id)) # Example: Only outgoing relationships
        return []

    async def find_nodes(self, conditions: Dict[str, Any]) -> List[NodeID]:
        """Find nodes matching all key-value pairs in conditions."""
        results = []
        for node, data in self._graph.nodes(data=True):
            match = True
            for key, value in conditions.items():
                if data.get(key) != value:
                    match = False
                    break
            if match:
                results.append(node)
        return results

    async def find_edges(self, conditions: Dict[str, Any]) -> List[EdgeID]:
        """
        Find edges matching specific conditions.
        Conditions can include 'u', 'v' for source/target nodes,
        and key-value pairs for edge data attributes.
        """
        results = []
        u_match = conditions.get("u")
        v_match = conditions.get("v")
        # Separate data conditions from u/v specifiers
        data_conditions = {k: v for k, v in conditions.items() if k not in ["u", "v"]}

        for u, v, key, data in self._graph.edges(data=True, keys=True):
            # Check node conditions first
            if u_match is not None and u != u_match:
                continue
            if v_match is not None and v != v_match:
                continue

            # Check data conditions
            match = True
            if data_conditions: # Only check data if conditions were provided
                if data is None: # Edge might have no data
                     match = False
                else:
                    for c_key, c_value in data_conditions.items():
                        if data.get(c_key) != c_value:
                            match = False
                            break
            # If all conditions match, add the edge identifier to results
            if match:
                results.append((u, v, key)) # EdgeID is tuple (u, v, key)

        logger.debug(f"find_edges with conditions {conditions} found {len(results)} results.")
        return results

    async def clear(self) -> None:
        self._graph.clear()
        logger.info("MemoryKnowledgeGraph cleared.")

# Example Usage (for testing this file directly)
async def main():
    logging.basicConfig(level=logging.DEBUG)
    kg = MemoryKnowledgeGraph()

    # Test node operations
    await kg.add_node("player", {"name": "Hero", "hp": 100})
    await kg.add_node("goblin", name="Gruk", hp=20, type="monster") # Using kwargs
    print("Has player:", await kg.has_node("player"))
    print("Goblin data:", await kg.get_node("goblin"))
    await kg.update_node("player", {"hp": 95, "status": "slightly wounded"})
    print("Player updated data:", await kg.get_node("player"))

    # Test edge operations
    edge_id = await kg.add_edge("player", "goblin", data={"relation": "sees"})
    print("Edge ID:", edge_id)
    await kg.add_edge("goblin", "player", relation="hates", intensity=10) # Kwargs for edge data
    print("Has edge player->goblin:", await kg.has_edge("player", "goblin", key=edge_id[2])) # Use key
    print("Has any edge goblin->player:", await kg.has_edge("goblin", "player")) # Check without key
    edge_data = await kg.get_edge("goblin", "player", key=0) # Assuming key 0 for second edge
    print("Goblin->Player edge data:", edge_data)
    await kg.update_edge("goblin", "player", {"intensity": 11}, key=0)
    print("Goblin->Player updated data:", await kg.get_edge("goblin", "player", key=0))

    # Test find operations
    monsters = await kg.find_nodes({"type": "monster"})
    print("Monsters found:", monsters)
    hates_edges = await kg.find_edges({"relation": "hates"})
    print("Edges with relation 'hates':", hates_edges)

    # Test removal
    await kg.remove_edge("goblin", "player", key=0)
    print("Has edge goblin->player (key=0) after remove:", await kg.has_edge("goblin", "player", key=0))
    await kg.remove_node("goblin")
    print("Has goblin node after remove:", await kg.has_node("goblin"))
    print("Has edge player->goblin after node remove:", await kg.has_edge("player", "goblin", key=edge_id[2])) # Edge should be gone

    await kg.clear()
    print("Has player after clear:", await kg.has_node("player"))


if __name__ == "__main__":
    asyncio.run(main())