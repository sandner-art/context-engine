# context_engine/simulation/actions.py

import logging
from typing import Dict, Any

# Import base classes/types needed
from context_engine.kg.base import BaseKnowledgeGraph, NodeID
from context_engine.core.event_bus import EventBus
# Import Engine or specific components if actions need broader access
# from context_engine.core.engine import Engine # Careful with circular imports

logger = logging.getLogger(__name__)

# --- Action Implementations ---

async def action_wait(
    kg: BaseKnowledgeGraph,
    event_bus: EventBus,
    agent_id: NodeID,
    parameters: Dict[str, Any]
):
    """Action: Agent does nothing for this turn."""
    logger.info(f"Agent '{agent_id}' performs action: WAIT")
    # Optionally update agent's state in KG
    try:
        await kg.update_node(agent_id, {"current_state": "waiting"})
        # Publish an event (optional)
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id,
            "action_type": "WAIT",
            "parameters": parameters,
            "success": True
        })
    except Exception as e:
        logger.exception(f"Error updating KG during WAIT action for {agent_id}: {e}")
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "WAIT", "success": False, "error": str(e)
        })

async def action_speak(
    kg: BaseKnowledgeGraph,
    event_bus: EventBus,
    agent_id: NodeID,
    parameters: Dict[str, Any]
):
    """Action: Agent says something."""
    message = parameters.get("message", "...") # Get message from parameters
    logger.info(f"Agent '{agent_id}' performs action: SPEAK (Message: '{message}')")

    # 1. Log the speech event (could be added to KG, but event bus is simpler first)
    # TODO: Implement better logging/history mechanism later

    # 2. Publish event so other systems (API, other agents) know speech occurred
    #    Payload includes who spoke, what they said, maybe location?
    #    Get agent location for context
    location_id = None
    try:
        location_edges = await kg.find_edges({"u": agent_id, "relation_type": "LOCATED_IN"})
        if location_edges: location_id = location_edges[0][1]
    except Exception: pass # Ignore errors getting location for event

    await event_bus.publish("AGENT_SAID", {
        "agent_id": agent_id,
        "message": message,
        "location_id": location_id # Add context
    })

    # 3. Optionally update agent state
    try:
        await kg.update_node(agent_id, {"current_state": "speaking"})
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id,
            "action_type": "SPEAK",
            "parameters": parameters,
            "success": True
        })
    except Exception as e:
        logger.exception(f"Error updating KG during SPEAK action for {agent_id}: {e}")
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "SPEAK", "success": False, "error": str(e)
        })

async def action_move(
     kg: BaseKnowledgeGraph,
     event_bus: EventBus,
     agent_id: NodeID,
     parameters: Dict[str, Any]
):
    """Action: Agent attempts to move in a specified direction."""
    direction = parameters.get("direction")
    if not direction:
        logger.warning(f"Agent '{agent_id}' tried MOVE action without 'direction' parameter.")
        await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "MOVE", "success": False, "error": "Missing direction"})
        return

    logger.info(f"Agent '{agent_id}' performs action: MOVE (Direction: {direction})")

    try:
        # 1. Get current location
        current_location_id = None
        location_edges = await kg.find_edges({"u": agent_id, "relation_type": "LOCATED_IN"})
        if location_edges: current_location_id = location_edges[0][1]

        if not current_location_id:
            logger.warning(f"Agent '{agent_id}' cannot move, current location unknown.")
            await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "MOVE", "success": False, "error": "Location unknown"})
            return

        # 2. Get current location exits
        location_data = await kg.get_node(current_location_id)
        if not location_data:
            logger.error(f"Agent '{agent_id}' location node '{current_location_id}' missing!")
            await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "MOVE", "success": False, "error": "Current location node missing"})
            return

        exits = location_data.get("exits", {})
        target_location_id = exits.get(direction.lower()) # Use lowercase direction

        if not target_location_id:
            logger.info(f"Agent '{agent_id}' cannot move {direction} from {current_location_id}. No exit.")
            # Optional: Agent could "say" they can't move that way via event bus
            await event_bus.publish("ACTION_FAILED", {"agent_id": agent_id, "action_type": "MOVE", "reason": "No Exit"})
            await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "MOVE", "success": False, "error": "No Exit"})
            # Optionally update agent state to 'confused' or similar
            await kg.update_node(agent_id, {"current_state": "idle"}) # Reset state maybe
            return

        # 3. Check if target location exists (optional but good practice)
        if not await kg.has_node(target_location_id):
             logger.error(f"Exit leads to non-existent location node '{target_location_id}'.")
             await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "MOVE", "success": False, "error": "Target location missing"})
             return

        # 4. Update KG: Remove old LOCATED_IN edge, add new one
        #    Need edge ID (u, v, key) to remove specific edge. Assuming only one location edge.
        #    Find_edges returns list of (u,v,k) tuples.
        if location_edges:
             u, v, k = location_edges[0] # Get U, V, Key from the first edge found
             await kg.remove_edge(u, v, key=k)

        await kg.add_edge(agent_id, target_location_id, data={"relation_type": "LOCATED_IN"})

        # 5. Update agent state
        await kg.update_node(agent_id, {"current_state": "moving"}) # Or idle after move?

        logger.info(f"Agent '{agent_id}' moved from '{current_location_id}' to '{target_location_id}'.")
        # 6. Publish events
        await event_bus.publish("AGENT_LEFT_LOCATION", {"agent_id": agent_id, "location_id": current_location_id})
        await event_bus.publish("AGENT_ENTERED_LOCATION", {"agent_id": agent_id, "location_id": target_location_id})
        await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "MOVE", "success": True, "details": {"from": current_location_id, "to": target_location_id}})

    except Exception as e:
        logger.exception(f"Error during MOVE action for {agent_id}: {e}")
        await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "MOVE", "success": False, "error": str(e)})

# --- Action Dispatcher ---
# A dictionary mapping action type strings to the corresponding function
ACTION_DISPATCHER = {
    "WAIT": action_wait,
    "SPEAK": action_speak,
    "MOVE": action_move,
    # Add other actions here as they are implemented
    # "PICKUP": action_pickup,
    # "USE": action_use,
}