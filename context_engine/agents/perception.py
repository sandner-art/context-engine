# context_engine/agents/perception.py

import logging
from typing import Dict, Any, Optional, List

from context_engine.kg.base import BaseKnowledgeGraph, NodeID
# Import the memory retrieval function
from context_engine.modules.memory.memory_manager import retrieve_recent_memories

logger = logging.getLogger(__name__)

# ... (get_agent_location_data, get_agent_self_data remain the same) ...
async def get_agent_location_data(kg: BaseKnowledgeGraph, agent_id: NodeID) -> Optional[Dict[str, Any]]:
    # ... implementation ...
    try:
        location_edges = await kg.find_edges({"u": agent_id, "relation_type": "LOCATED_IN"})
        if location_edges:
            location_id = location_edges[0][1]; location_data = await kg.get_node(location_id)
            if location_data: location_data['node_id'] = location_id; return location_data
            else: logger.warning(f"Agent '{agent_id}' loc node '{location_id}' missing.")
        else: logger.debug(f"Agent '{agent_id}' has no LOCATED_IN edge.")
    except Exception as e: logger.exception(f"Error getting location for agent '{agent_id}': {e}")
    return None

async def get_agent_self_data(kg: BaseKnowledgeGraph, agent_id: NodeID) -> Optional[Dict[str, Any]]:
    # ... implementation ...
    try:
        data = await kg.get_node(agent_id)
        if data: data['node_id'] = agent_id
        return data
    except Exception as e: logger.exception(f"Error getting self data for agent '{agent_id}': {e}")
    return None


async def perceive_simple_context(
    kg: BaseKnowledgeGraph,
    agent_id: NodeID,
    memory_limit: int = 3, # How many memories to fetch
    player_id: Optional[NodeID] = "player" # Assume player is common entity of interest
) -> Dict[str, Any]:
    """
    Gathers basic context: self, location, items/chars nearby (TODO),
    and recent memories (especially involving the player).
    """
    logger.debug(f"Perceiving context for agent '{agent_id}'...")
    context = {}
    # --- Get Core Data ---
    agent_data = await get_agent_self_data(kg, agent_id)
    location_data = await get_agent_location_data(kg, agent_id)
    if agent_data: context["agent"] = agent_data
    if location_data: context["location"] = location_data

    # --- TODO: Perceive other entities in location ---
    # Example: find nodes with LOCATED_IN edge to same location_id
    # context["nearby_characters"] = [...]
    # context["nearby_items"] = [...]

    # --- ADD Memory Retrieval ---
    try:
        # Get recent memories involving the player (if player exists)
        memories_with_player = []
        if player_id and await kg.has_node(player_id):
             memories_with_player = await retrieve_recent_memories(
                 kg, agent_id, limit=memory_limit, involving=player_id
             )
        context["memories_with_player"] = memories_with_player

        # Get most recent general memories (up to limit)
        recent_general_memories = await retrieve_recent_memories(
             kg, agent_id, limit=memory_limit, involving=None # No specific entity filter
         )
        context["recent_memories"] = recent_general_memories
        logger.debug(f"Retrieved {len(memories_with_player)} memories involving player, {len(recent_general_memories)} recent general memories for {agent_id}.")

    except Exception as e:
         logger.exception(f"Error retrieving memories during perception for {agent_id}: {e}")
         context["memories_with_player"] = []
         context["recent_memories"] = []
    # --- End Memory Retrieval ---


    logger.debug(f"Perceived context keys for '{agent_id}': {list(context.keys())}")
    return context