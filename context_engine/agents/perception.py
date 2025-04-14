# context_engine/agents/perception.py

import logging
from typing import Dict, Any, Optional, List

from context_engine.kg.base import BaseKnowledgeGraph, NodeID

logger = logging.getLogger(__name__)

async def get_agent_location_data(kg: BaseKnowledgeGraph, agent_id: NodeID) -> Optional[Dict[str, Any]]:
    """Finds the agent's location node ID and returns its data."""
    try:
        location_edges = await kg.find_edges({"u": agent_id, "relation_type": "LOCATED_IN"})
        if location_edges:
            location_id = location_edges[0][1] # Get the 'v' node (location)
            location_data = await kg.get_node(location_id)
            if location_data:
                # Add the ID to the data for context
                location_data['node_id'] = location_id
                return location_data
            else:
                logger.warning(f"Agent '{agent_id}' location node '{location_id}' not found despite edge.")
        else:
            logger.debug(f"Agent '{agent_id}' has no LOCATED_IN edge.")
    except Exception as e:
        logger.exception(f"Error getting location data for agent '{agent_id}': {e}")
    return None

async def get_agent_self_data(kg: BaseKnowledgeGraph, agent_id: NodeID) -> Optional[Dict[str, Any]]:
    """Retrieves the agent's own node data."""
    try:
        data = await kg.get_node(agent_id)
        if data:
             data['node_id'] = agent_id # Ensure ID is included
        return data
    except Exception as e:
        logger.exception(f"Error getting self data for agent '{agent_id}': {e}")
    return None

async def perceive_simple_context(kg: BaseKnowledgeGraph, agent_id: NodeID) -> Dict[str, Any]:
    """
    Gathers basic context for an agent: self data and location data.
    Returns a dictionary suitable for adding to an LLM prompt context.
    """
    logger.debug(f"Perceiving simple context for agent '{agent_id}'...")
    context = {}
    agent_data = await get_agent_self_data(kg, agent_id)
    location_data = await get_agent_location_data(kg, agent_id)

    if agent_data:
        context["agent"] = agent_data
    if location_data:
        context["location"] = location_data
        # TODO: Later, add perception of nearby entities (other characters, items) in the location

    logger.debug(f"Perceived context for '{agent_id}': {list(context.keys())}")
    return context