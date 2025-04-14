# context_engine/agents/perception.py

import logging
from typing import Dict, Any, Optional, List

from context_engine.kg.base import BaseKnowledgeGraph, NodeID, NodeData
# Import memory retrieval
from context_engine.modules.memory.memory_manager import retrieve_recent_memories

logger = logging.getLogger(__name__)

# --- Helper to get location ID ---
async def _get_agent_location_id(kg: BaseKnowledgeGraph, agent_id: NodeID) -> Optional[NodeID]:
    """Finds the location node ID for a given agent."""
    try:
        edges = await kg.find_edges({"u": agent_id, "relation_type": "LOCATED_IN"})
        if edges: return edges[0][1] # v node is location
    except Exception as e: logger.exception(f"Error finding location for agent {agent_id}: {e}")
    return None

async def get_agent_self_data(kg: BaseKnowledgeGraph, agent_id: NodeID) -> Optional[NodeData]:
    """Retrieves the agent's own node data, ensuring node_id is included."""
    try:
        data = await kg.get_node(agent_id)
        if data: data['node_id'] = agent_id
        return data
    except Exception as e: logger.exception(f"Error getting self data for agent '{agent_id}': {e}")
    return None

async def get_location_data_and_contents(
    kg: BaseKnowledgeGraph, location_id: NodeID, agent_id_to_exclude: Optional[NodeID] = None
) -> Dict[str, Any]:
    """
    Retrieves data for a location and finds characters/items within it.
    Excludes the perceiving agent from the list of characters.
    """
    location_context: Dict[str, Any] = {"node_id": location_id}
    characters_in_loc: List[NodeData] = []
    items_in_loc: List[NodeData] = []
    exits: Dict[str, str] = {}

    try:
        loc_data = await kg.get_node(location_id)
        if not loc_data:
            logger.warning(f"Location node data not found for ID: {location_id}")
            return location_context

        location_context.update(loc_data)
        exits = loc_data.get("exits", {})

        located_edges = await kg.find_edges({"v": location_id, "relation_type": "LOCATED_IN"})
        entity_ids = [edge[0] for edge in located_edges] # Get the 'u' nodes (entities in loc)

        for entity_id in entity_ids:
            if entity_id == agent_id_to_exclude: continue

            entity_data = await kg.get_node(entity_id)
            if entity_data:
                entity_type = entity_data.get("type")
                entity_data['node_id'] = entity_id # Ensure ID is in data
                if entity_type == "Character":
                    characters_in_loc.append(entity_data)
                elif entity_type == "Item":
                    items_in_loc.append(entity_data)

    except Exception as e:
        logger.exception(f"Error retrieving contents for location '{location_id}': {e}")

    location_context["characters"] = characters_in_loc
    location_context["items"] = items_in_loc
    location_context["exits"] = exits

    return location_context

# --- NEW: Function to get agent inventory ---
async def get_agent_inventory(kg: BaseKnowledgeGraph, agent_id: NodeID) -> List[NodeData]:
    """Retrieves items the agent is holding via HAS_ITEM edges."""
    inventory_items: List[NodeData] = []
    try:
        has_item_edges = await kg.find_edges({"u": agent_id, "relation_type": "HAS_ITEM"})
        item_ids = [edge[1] for edge in has_item_edges] # Get the 'v' nodes (item IDs)

        for item_id in item_ids:
            item_data = await kg.get_node(item_id)
            if item_data:
                if 'node_id' not in item_data: item_data['node_id'] = item_id # Ensure ID
                inventory_items.append(item_data)
            else:
                logger.warning(f"Agent '{agent_id}' has HAS_ITEM edge to non-existent item '{item_id}'.")
    except Exception as e:
        logger.exception(f"Error retrieving inventory for agent '{agent_id}': {e}")
    return inventory_items
# --- END NEW FUNCTION ---

async def perceive_simple_context(
    kg: BaseKnowledgeGraph,
    agent_id: NodeID,
    memory_limit: int = 3,
    player_id: Optional[NodeID] = "player" # Default player ID assumption
) -> Dict[str, Any]:
    """
    Gathers enhanced context: self, location (with contents/exits),
    inventory, and recent memories.
    """
    logger.debug(f"Perceiving context for agent '{agent_id}'...")
    context: Dict[str, Any] = {
         "agent": None,
         "location": None,
         "inventory": [], # Add inventory key
         "memories_with_player": [],
         "recent_memories": []
    }

    # --- Get Self Data ---
    agent_data = await get_agent_self_data(kg, agent_id)
    if agent_data: context["agent"] = agent_data
    else: logger.warning(f"Could not retrieve self data for agent {agent_id}"); return {}

    # --- Get Location Data and Contents ---
    current_location_id = await _get_agent_location_id(kg, agent_id)
    if current_location_id:
        location_context = await get_location_data_and_contents(kg, current_location_id, agent_id_to_exclude=agent_id)
        context["location"] = location_context
    else:
         logger.warning(f"Could not determine location for agent {agent_id}")

    # --- Get Inventory ---
    inventory_items = await get_agent_inventory(kg, agent_id)
    context["inventory"] = inventory_items
    logger.debug(f"Agent '{agent_id}' inventory count: {len(inventory_items)}")
    # --- End Get Inventory ---

    # --- Retrieve Memories ---
    try:
        has_player_node = await kg.has_node(player_id) if player_id else False
        if player_id and has_player_node:
             context["memories_with_player"] = await retrieve_recent_memories(
                 kg, agent_id, limit=memory_limit, involving=player_id
             )
        context["recent_memories"] = await retrieve_recent_memories(
             kg, agent_id, limit=memory_limit, involving=None
         )
        logger.debug(f"Retrieved {len(context['memories_with_player'])} player memories, {len(context['recent_memories'])} general memories for {agent_id}.")

    except Exception as e:
         logger.exception(f"Error retrieving memories during perception for {agent_id}: {e}")
         context["memories_with_player"] = []
         context["recent_memories"] = []

    logger.debug(f"Perceived context keys for '{agent_id}': {list(context.keys())}")
    return context