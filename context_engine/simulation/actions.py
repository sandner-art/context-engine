# context_engine/simulation/actions.py

import logging
from typing import Dict, Any, Optional, List # Added Optional, List

# Import base classes/types needed
from context_engine.kg.base import BaseKnowledgeGraph, NodeID
from context_engine.core.event_bus import EventBus
# Import the add_memory function from the memory module
from context_engine.modules.memory.memory_manager import add_memory
# Import helper from perception (or move helper here/to utils)
# Let's duplicate the helper here for now to avoid circular dependency if actions were imported elsewhere
# TODO: Refactor helper location later

logger = logging.getLogger(__name__)

# --- Helper Function ---
async def _get_agent_location_id(kg: BaseKnowledgeGraph, agent_id: NodeID) -> Optional[NodeID]:
     """Finds the location node ID for a given agent."""
     try:
         # Assumes only one LOCATED_IN edge outgoing from agent
         edges = await kg.find_edges({"u": agent_id, "relation_type": "LOCATED_IN"})
         if edges:
             # EdgeID is tuple (u, v, key) - v is the target node
             return edges[0][1]
     except Exception as e:
         logger.exception(f"Error finding location for agent {agent_id}: {e}")
     return None

# --- Action Implementations ---

async def action_wait(
    kg: BaseKnowledgeGraph,
    event_bus: EventBus,
    agent_id: NodeID,
    parameters: Dict[str, Any]
):
    """Action: Agent does nothing for this turn."""
    logger.info(f"Agent '{agent_id}' performs action: WAIT")
    success = False
    error_msg = None
    try:
        # Optionally update agent's state in KG to 'waiting'
        await kg.update_node(agent_id, {"current_state": "waiting"})
        success = True
    except Exception as e:
        logger.exception(f"Error updating KG during WAIT action for {agent_id}: {e}")
        error_msg = str(e)
    finally:
        # Publish execution result event
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id,
            "action_type": "WAIT",
            "parameters": parameters,
            "success": success,
            "error": error_msg
        })


async def action_speak(
    kg: BaseKnowledgeGraph,
    event_bus: EventBus,
    agent_id: NodeID,
    parameters: Dict[str, Any]
):
    """Action: Agent says something, creates memories for self and listeners."""
    message = parameters.get("message", "...") # Get message from parameters
    if not message: message = "..." # Ensure message is not empty

    logger.info(f"Agent '{agent_id}' performs action: SPEAK (Message: '{message}')")

    # --- Memory Creation ---
    memory_added = False
    try:
        # Determine listeners (basic: player if in same location)
        player_id = "player" # Hardcoded - TODO: Improve listener finding
        listeners = []
        agent_location_id = await _get_agent_location_id(kg, agent_id)
        player_location_id = None
        if await kg.has_node(player_id): # Check if player exists
            player_location_id = await _get_agent_location_id(kg, player_id)

        if agent_location_id and player_location_id and agent_location_id == player_location_id:
             listeners.append(player_id)
             logger.debug(f"Player '{player_id}' is in the same location '{agent_location_id}' as speaker '{agent_id}'.")
             # TODO: Find other NPCs in agent_location_id and add them as listeners

        # Create memory for the speaker
        await add_memory(
            kg=kg,
            agent_id=agent_id,
            event_type="SPEECH_SELF",
            content={"message": message},
            involved_entities=listeners # Link to listeners if any found
        )
        # Create memories for listeners
        for listener_id in listeners:
             if listener_id != agent_id: # Don't duplicate self-memory
                 await add_memory(
                     kg=kg,
                     agent_id=listener_id,
                     event_type="SPEECH_HEARD",
                     content={"speaker": agent_id, "message": message},
                     involved_entities=[agent_id] # Memory involves the speaker
                 )
        memory_added = True # Assume success if no exception raised

    except Exception as mem_e:
         logger.exception(f"Error adding speech memory for agent {agent_id}: {mem_e}")
    # --- End Memory Creation ---

    # --- Event Publishing and State Update ---
    success = False
    error_msg = None
    try:
        # Publish AGENT_SAID event regardless of memory success
        await event_bus.publish("AGENT_SAID", {
            "agent_id": agent_id,
            "message": message,
            "location_id": agent_location_id # Include location if found
        })

        # Update agent state
        await kg.update_node(agent_id, {"current_state": "speaking"})
        success = True # Mark action as successful if state updated
    except Exception as e:
        logger.exception(f"Error updating KG or publishing during SPEAK action for {agent_id}: {e}")
        error_msg = str(e)
    finally:
        # Publish final execution status
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id,
            "action_type": "SPEAK",
            "parameters": parameters,
            "success": success,
            "error": error_msg,
            "details": {"memory_added": memory_added} # Optional extra detail
        })


async def action_move(
     kg: BaseKnowledgeGraph,
     event_bus: EventBus,
     agent_id: NodeID,
     parameters: Dict[str, Any]
):
    """Action: Agent attempts to move in a specified direction."""
    direction = parameters.get("direction")
    if not direction or not isinstance(direction, str): # Basic validation
        logger.warning(f"Agent '{agent_id}' MOVE action failed: Invalid or missing 'direction' parameter ({direction}).")
        await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "MOVE", "success": False, "error": "Invalid/Missing direction"})
        return

    direction = direction.lower().strip() # Normalize direction
    logger.info(f"Agent '{agent_id}' attempts action: MOVE (Direction: {direction})")

    success = False
    error_msg = None
    details = {}
    current_location_id: Optional[NodeID] = None
    target_location_id: Optional[NodeID] = None

    try:
        # 1. Get current location
        current_location_id = await _get_agent_location_id(kg, agent_id)
        if not current_location_id:
            error_msg = "Location unknown"
            logger.warning(f"Agent '{agent_id}' cannot move, {error_msg}.")
            raise ValueError(error_msg) # Raise exception to handle in main try-except

        details["from"] = current_location_id

        # 2. Get current location exits
        location_data = await kg.get_node(current_location_id)
        if not location_data:
            error_msg = f"Current location node '{current_location_id}' missing"
            logger.error(f"Agent '{agent_id}' cannot move, {error_msg}.")
            raise ValueError(error_msg)

        exits = location_data.get("exits", {})
        target_location_id = exits.get(direction) # Match normalized direction

        if not target_location_id:
            error_msg = f"No exit '{direction}' from {current_location_id}"
            logger.info(f"Agent '{agent_id}' cannot move: {error_msg}.")
            await event_bus.publish("ACTION_FAILED", {"agent_id": agent_id, "action_type": "MOVE", "reason": "No Exit", "direction": direction})
            # Don't raise, just report failure in final event
        else:
            details["to"] = target_location_id
            # 3. Check if target location exists
            if not await kg.has_node(target_location_id):
                 error_msg = f"Exit '{direction}' leads to non-existent location node '{target_location_id}'"
                 logger.error(error_msg)
                 raise ValueError(error_msg)

            # --- If exit exists and target exists, proceed with move ---
            logger.debug(f"Agent '{agent_id}' moving via exit '{direction}' from '{current_location_id}' to '{target_location_id}'.")

            # 4. Update KG: Remove old LOCATED_IN edge, add new one
            #    Find the specific edge to remove
            location_edges = await kg.find_edges({"u": agent_id, "relation_type": "LOCATED_IN", "v": current_location_id})
            if location_edges:
                 u, v, k = location_edges[0] # Get U, V, Key
                 await kg.remove_edge(u, v, key=k)
                 logger.debug(f"Removed old location edge for {agent_id}: {(u,v,k)}")
            else:
                 logger.warning(f"Could not find existing location edge for {agent_id} at {current_location_id} to remove.")

            # Add the new edge
            await kg.add_edge(agent_id, target_location_id, data={"relation_type": "LOCATED_IN"})
            logger.debug(f"Added new location edge for {agent_id} at {target_location_id}")

            # 5. Update agent state (e.g., set to idle after moving)
            await kg.update_node(agent_id, {"current_state": "idle"}) # Or "exploring"?

            logger.info(f"Agent '{agent_id}' moved successfully from '{current_location_id}' to '{target_location_id}'.")
            success = True # Mark move as successful

            # 6. Publish movement events
            await event_bus.publish("AGENT_LEFT_LOCATION", {"agent_id": agent_id, "location_id": current_location_id})
            await event_bus.publish("AGENT_ENTERED_LOCATION", {"agent_id": agent_id, "location_id": target_location_id})

            # 7. Add Memory
            try:
                await add_memory(
                    kg=kg, agent_id=agent_id, event_type="ACTION_MOVE",
                    content={"from": current_location_id, "to": target_location_id, "direction": direction},
                    involved_entities=[current_location_id, target_location_id]
                )
                details["memory_added"] = True
            except Exception as mem_e:
                 logger.exception(f"Error adding move memory for agent {agent_id}: {mem_e}")
                 details["memory_added"] = False

    except Exception as e:
        logger.exception(f"Error during MOVE action processing for {agent_id}: {e}")
        # Ensure error_msg is set if not already
        if not error_msg: error_msg = str(e)
        success = False # Ensure success is false on any exception

    finally:
        # Publish final execution status
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id,
            "action_type": "MOVE",
            "parameters": parameters,
            "success": success,
            "error": error_msg, # Will be None on success or if exit didn't exist
            "details": details  # Include from/to if available
        })


# --- Action Dispatcher ---
# Maps uppercase action type strings to the corresponding async function
ACTION_DISPATCHER = {
    "WAIT": action_wait,
    "SPEAK": action_speak,
    "MOVE": action_move,
    # "PICKUP": action_pickup, # Add later
    # "USE": action_use,       # Add later
}

# TODO: Add more actions like PICKUP, DROP, USE, ATTACK etc. following similar patterns:
# 1. Validate parameters.
# 2. Check preconditions in KG (e.g., item exists in location for PICKUP).
# 3. Update KG state (e.g., change item location edge, update agent inventory).
# 4. Add Memory node.
# 5. Publish relevant events (e.g., ITEM_PICKED_UP, AGENT_ACTION_EXECUTED).