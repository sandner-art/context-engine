# context_engine/simulation/actions.py

import logging
import time # Import time for memory timestamps
from typing import Dict, Any, Optional, List

# Import base classes/types needed
from context_engine.kg.base import BaseKnowledgeGraph, NodeID, NodeData # Added NodeData
from context_engine.core.event_bus import EventBus
# Import the add_memory function from the memory module
from context_engine.modules.memory.memory_manager import add_memory

logger = logging.getLogger(__name__)

# --- Helper Function (Ensure it's up-to-date) ---
async def _get_agent_location_id(kg: BaseKnowledgeGraph, agent_id: NodeID) -> Optional[NodeID]:
    """Finds the location node ID for a given agent."""
    try:
        edges = await kg.find_edges({"u": agent_id, "relation_type": "LOCATED_IN"})
        if edges:
            return edges[0][1] # v node is location
    except Exception as e:
        logger.exception(f"Error finding location for agent {agent_id}: {e}")
    return None

async def _find_specific_edge(kg: BaseKnowledgeGraph, u: NodeID, v: NodeID, relation_type: str) -> Optional[tuple]:
     """Helper to find the first edge matching u, v, and relation_type."""
     try:
         edges = await kg.find_edges({"u": u, "v": v, "relation_type": relation_type})
         if edges:
             # Return the full edge identifier (u, v, key)
             return edges[0]
     except Exception as e:
         logger.exception(f"Error finding edge {u}-[{relation_type}]->{v}: {e}")
     return None

async def _is_entity_in_location(kg: BaseKnowledgeGraph, entity_id: NodeID, location_id: NodeID) -> bool:
     """Check if an entity (Item or Character) is in a specific location."""
     if not entity_id or not location_id: return False
     # Check for Character location edge
     edges_char = await kg.find_edges({"u": entity_id, "relation_type": "LOCATED_IN", "v": location_id})
     if edges_char: return True
     # Check for Item location edge
     edges_item = await kg.find_edges({"u": entity_id, "relation_type": "LOCATED_IN", "v": location_id})
     if edges_item: return True
     return False

async def _agent_has_item(kg: BaseKnowledgeGraph, agent_id: NodeID, item_id: NodeID) -> bool:
     """Check if an agent has a specific item via HAS_ITEM edge."""
     if not agent_id or not item_id: return False
     edges = await kg.find_edges({"u": agent_id, "relation_type": "HAS_ITEM", "v": item_id})
     return bool(edges)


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
        await kg.update_node(agent_id, {"current_state": "waiting"})
        success = True
    except Exception as e:
        logger.exception(f"Error updating KG during WAIT action for {agent_id}: {e}")
        error_msg = str(e)
    finally:
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "WAIT", "parameters": parameters,
            "success": success, "error": error_msg
        })


async def action_speak(
    kg: BaseKnowledgeGraph,
    event_bus: EventBus,
    agent_id: NodeID,
    parameters: Dict[str, Any]
):
    """Action: Agent says something, creates memories for self and listeners."""
    message = parameters.get("message", "...")
    if not message: message = "..."

    logger.info(f"Agent '{agent_id}' performs action: SPEAK (Message: '{message}')")
    memory_added = False
    agent_location_id = await _get_agent_location_id(kg, agent_id)
    listeners = []

    try:
        # Basic listener finding (player and other agents in same location)
        player_id = "player" # TODO: Decouple player assumption
        if agent_location_id:
             entities_in_loc_edges = await kg.find_edges({"v": agent_location_id, "relation_type": "LOCATED_IN"})
             entity_ids = [edge[0] for edge in entities_in_loc_edges]
             for entity_id in entity_ids:
                 if entity_id != agent_id: # Don't add self as listener
                     node_data = await kg.get_node(entity_id)
                     # Only add characters/player as listeners for speech
                     if node_data and node_data.get("type") == "Character":
                         listeners.append(entity_id)

        # Create memory for the speaker
        await add_memory(
            kg=kg, agent_id=agent_id, event_type="SPEECH_SELF",
            content={"message": message}, involved_entities=listeners
        )
        # Create memories for listeners
        for listener_id in listeners:
            await add_memory(
                kg=kg, agent_id=listener_id, event_type="SPEECH_HEARD",
                content={"speaker": agent_id, "message": message}, involved_entities=[agent_id]
            )
        memory_added = True
    except Exception as mem_e:
        logger.exception(f"Error adding speech memory for agent {agent_id}: {mem_e}")

    success = False
    error_msg = None
    try:
        await event_bus.publish("AGENT_SAID", {
            "agent_id": agent_id, "message": message, "location_id": agent_location_id
        })
        await kg.update_node(agent_id, {"current_state": "speaking"})
        success = True
    except Exception as e:
        logger.exception(f"Error updating KG or publishing during SPEAK action for {agent_id}: {e}")
        error_msg = str(e)
    finally:
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "SPEAK", "parameters": parameters,
            "success": success, "error": error_msg, "details": {"memory_added": memory_added}
        })


async def action_move(
     kg: BaseKnowledgeGraph,
     event_bus: EventBus,
     agent_id: NodeID,
     parameters: Dict[str, Any]
):
    """Action: Agent attempts to move in a specified direction."""
    direction = parameters.get("direction")
    if not direction or not isinstance(direction, str):
        logger.warning(f"Agent '{agent_id}' MOVE failed: Invalid 'direction' parameter ({direction}).")
        await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "MOVE", "success": False, "error": "Invalid/Missing direction"})
        return

    direction = direction.lower().strip()
    logger.info(f"Agent '{agent_id}' attempts action: MOVE (Direction: {direction})")
    success = False
    error_msg = None
    details = {}
    current_location_id: Optional[NodeID] = None
    target_location_id: Optional[NodeID] = None

    try:
        current_location_id = await _get_agent_location_id(kg, agent_id)
        if not current_location_id: raise ValueError("Location unknown")
        details["from"] = current_location_id

        location_data = await kg.get_node(current_location_id)
        if not location_data: raise ValueError(f"Current location node '{current_location_id}' missing")

        exits = location_data.get("exits", {})
        target_location_id = exits.get(direction)

        if not target_location_id:
            error_msg = f"No exit '{direction}' from {current_location_id}"
            logger.info(f"Agent '{agent_id}' cannot move: {error_msg}.")
            # Fail gracefully, don't raise exception here
        else:
            details["to"] = target_location_id
            if not await kg.has_node(target_location_id):
                raise ValueError(f"Exit '{direction}' leads to non-existent location '{target_location_id}'")

            logger.debug(f"Agent '{agent_id}' moving from '{current_location_id}' to '{target_location_id}'.")

            # Find and remove old LOCATED_IN edge
            old_edge = await _find_specific_edge(kg, agent_id, current_location_id, "LOCATED_IN")
            if old_edge:
                await kg.remove_edge(old_edge[0], old_edge[1], key=old_edge[2])
                logger.debug(f"Removed old location edge for {agent_id}: {old_edge}")
            else:
                logger.warning(f"Could not find existing location edge for {agent_id} at {current_location_id} to remove.")

            # Add new LOCATED_IN edge
            await kg.add_edge(agent_id, target_location_id, data={"relation_type": "LOCATED_IN"})
            logger.debug(f"Added new location edge for {agent_id} at {target_location_id}")

            await kg.update_node(agent_id, {"current_state": "idle"})
            logger.info(f"Agent '{agent_id}' moved successfully to '{target_location_id}'.")
            success = True

            await event_bus.publish("AGENT_LEFT_LOCATION", {"agent_id": agent_id, "location_id": current_location_id})
            await event_bus.publish("AGENT_ENTERED_LOCATION", {"agent_id": agent_id, "location_id": target_location_id})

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
        if not error_msg: error_msg = str(e)
        success = False
    finally:
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "MOVE", "parameters": parameters,
            "success": success, "error": error_msg, "details": details
        })


async def action_examine(
    kg: BaseKnowledgeGraph,
    event_bus: EventBus,
    agent_id: NodeID,
    parameters: Dict[str, Any]
):
    """Action: Agent examines a target entity (Item or Character)."""
    target_id = parameters.get("target_id")
    if not target_id:
        logger.warning(f"Agent '{agent_id}' EXAMINE failed: Missing 'target_id'.")
        await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "EXAMINE", "success": False, "error": "Missing target_id"})
        return

    logger.info(f"Agent '{agent_id}' attempts action: EXAMINE (Target: {target_id})")
    success = False
    error_msg = None
    details = {}
    agent_location_id = await _get_agent_location_id(kg, agent_id)

    try:
        if not agent_location_id: raise ValueError("Agent location unknown")

        # Check if target exists and is in the same location
        target_data = await kg.get_node(target_id)
        if not target_data: raise ValueError(f"Target entity '{target_id}' does not exist.")

        is_nearby = await _is_entity_in_location(kg, target_id, agent_location_id)
        # TODO: Also check if agent is holding the item (HAS_ITEM edge)
        # is_holding = await _agent_has_item(kg, agent_id, target_id)
        # if not is_nearby and not is_holding:

        if not is_nearby:
            raise ValueError(f"Target '{target_id}' is not in the same location '{agent_location_id}'.")

        # Get description
        description = target_data.get("description", f"{target_data.get('name', target_id)} is nondescript.")
        details["description"] = description
        logger.info(f"Agent '{agent_id}' examines '{target_id}': {description}")

        # Update agent state? Maybe 'observing'?
        await kg.update_node(agent_id, {"current_state": "observing"})
        success = True

        # Publish examination event
        await event_bus.publish("ENTITY_EXAMINED", {
            "agent_id": agent_id, "target_id": target_id,
            "description": description, "location_id": agent_location_id
        })

        # Add memory
        try:
             await add_memory(
                 kg=kg, agent_id=agent_id, event_type="ACTION_EXAMINE",
                 content={"target_id": target_id, "description_seen": description},
                 involved_entities=[target_id]
             )
             details["memory_added"] = True
        except Exception as mem_e:
             logger.exception(f"Error adding examine memory for agent {agent_id}: {mem_e}")
             details["memory_added"] = False

    except Exception as e:
        logger.exception(f"Error during EXAMINE action processing for {agent_id}: {e}")
        error_msg = str(e)
        success = False
    finally:
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "EXAMINE", "parameters": parameters,
            "success": success, "error": error_msg, "details": details
        })


async def action_pickup(
    kg: BaseKnowledgeGraph,
    event_bus: EventBus,
    agent_id: NodeID,
    parameters: Dict[str, Any]
):
    """Action: Agent attempts to pick up an item."""
    target_id = parameters.get("target_id")
    if not target_id:
        logger.warning(f"Agent '{agent_id}' PICKUP failed: Missing 'target_id'.")
        await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "PICKUP", "success": False, "error": "Missing target_id"})
        return

    logger.info(f"Agent '{agent_id}' attempts action: PICKUP (Target: {target_id})")
    success = False
    error_msg = None
    details = {"target_id": target_id}
    agent_location_id = await _get_agent_location_id(kg, agent_id)

    try:
        if not agent_location_id: raise ValueError("Agent location unknown")

        # Check if target exists and is an item
        target_data = await kg.get_node(target_id)
        if not target_data: raise ValueError(f"Target item '{target_id}' does not exist.")
        if target_data.get("type") != "Item": raise ValueError(f"Target '{target_id}' is not an Item.")

        # Check if item is in the same location AND not already held by someone else
        # (Requires checking HAS_ITEM edges pointing TO the item)
        item_location_edge = await _find_specific_edge(kg, target_id, agent_location_id, "LOCATED_IN")
        if not item_location_edge:
             holders = await kg.find_edges({"relation_type": "HAS_ITEM", "v": target_id})
             if holders:
                 raise ValueError(f"Item '{target_id}' is already held by '{holders[0][0]}'.")
             else:
                 raise ValueError(f"Item '{target_id}' is not in location '{agent_location_id}'.")

        # If checks pass, perform the pickup
        # 1. Remove LOCATED_IN edge from Item -> Location
        await kg.remove_edge(item_location_edge[0], item_location_edge[1], key=item_location_edge[2])
        logger.debug(f"Removed location edge for item {target_id}: {item_location_edge}")

        # 2. Add HAS_ITEM edge from Agent -> Item
        await kg.add_edge(agent_id, target_id, data={"relation_type": "HAS_ITEM", "pickup_time": time.time()})
        logger.debug(f"Added HAS_ITEM edge: {agent_id} -> {target_id}")

        await kg.update_node(agent_id, {"current_state": "interacting"}) # Or idle?
        logger.info(f"Agent '{agent_id}' successfully picked up item '{target_id}'.")
        success = True

        # Publish pickup event
        await event_bus.publish("ITEM_PICKED_UP", {
            "agent_id": agent_id, "item_id": target_id, "location_id": agent_location_id
        })

        # Add memory
        try:
            await add_memory(
                kg=kg, agent_id=agent_id, event_type="ACTION_PICKUP",
                content={"item_id": target_id, "location_id": agent_location_id},
                involved_entities=[target_id, agent_location_id]
            )
            details["memory_added"] = True
        except Exception as mem_e:
            logger.exception(f"Error adding pickup memory for agent {agent_id}: {mem_e}")
            details["memory_added"] = False

    except Exception as e:
        logger.exception(f"Error during PICKUP action processing for {agent_id}: {e}")
        error_msg = str(e)
        success = False
    finally:
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "PICKUP", "parameters": parameters,
            "success": success, "error": error_msg, "details": details
        })


async def action_drop(
    kg: BaseKnowledgeGraph,
    event_bus: EventBus,
    agent_id: NodeID,
    parameters: Dict[str, Any]
):
    """Action: Agent attempts to drop an item they are holding."""
    target_id = parameters.get("target_id")
    if not target_id:
        logger.warning(f"Agent '{agent_id}' DROP failed: Missing 'target_id'.")
        await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "DROP", "success": False, "error": "Missing target_id"})
        return

    logger.info(f"Agent '{agent_id}' attempts action: DROP (Target: {target_id})")
    success = False
    error_msg = None
    details = {"target_id": target_id}
    agent_location_id = await _get_agent_location_id(kg, agent_id)

    try:
        if not agent_location_id: raise ValueError("Agent location unknown")

        # Check if agent is actually holding the item
        has_item_edge = await _find_specific_edge(kg, agent_id, target_id, "HAS_ITEM")
        if not has_item_edge:
            raise ValueError(f"Agent '{agent_id}' is not holding item '{target_id}'.")

        # If checks pass, perform the drop
        # 1. Remove HAS_ITEM edge from Agent -> Item
        await kg.remove_edge(has_item_edge[0], has_item_edge[1], key=has_item_edge[2])
        logger.debug(f"Removed HAS_ITEM edge: {has_item_edge}")

        # 2. Add LOCATED_IN edge from Item -> Agent's Current Location
        await kg.add_edge(target_id, agent_location_id, data={"relation_type": "LOCATED_IN"})
        logger.debug(f"Added LOCATED_IN edge: {target_id} -> {agent_location_id}")

        await kg.update_node(agent_id, {"current_state": "interacting"}) # Or idle?
        logger.info(f"Agent '{agent_id}' successfully dropped item '{target_id}' in '{agent_location_id}'.")
        success = True

        # Publish drop event
        await event_bus.publish("ITEM_DROPPED", {
            "agent_id": agent_id, "item_id": target_id, "location_id": agent_location_id
        })

        # Add memory
        try:
            await add_memory(
                kg=kg, agent_id=agent_id, event_type="ACTION_DROP",
                content={"item_id": target_id, "location_id": agent_location_id},
                involved_entities=[target_id, agent_location_id]
            )
            details["memory_added"] = True
        except Exception as mem_e:
            logger.exception(f"Error adding drop memory for agent {agent_id}: {mem_e}")
            details["memory_added"] = False

    except Exception as e:
        logger.exception(f"Error during DROP action processing for {agent_id}: {e}")
        error_msg = str(e)
        success = False
    finally:
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "DROP", "parameters": parameters,
            "success": success, "error": error_msg, "details": details
        })


# --- Action Dispatcher ---
# Maps uppercase action type strings to the corresponding async function
ACTION_DISPATCHER = {
    "WAIT": action_wait,
    "SPEAK": action_speak,
    "MOVE": action_move,
    "EXAMINE": action_examine, # Added
    "PICKUP": action_pickup,   # Added
    "DROP": action_drop,       # Added
    # "USE": action_use,       # Add later
}

# TODO: Add action_use later
# async def action_use(...): ...