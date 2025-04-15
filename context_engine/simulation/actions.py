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

# --- Helper Functions ---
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
     """Check if an entity (Item or Character) has LOCATED_IN edge to a location."""
     if not entity_id or not location_id: return False
     # Items/Chars are the source ('u') of the LOCATED_IN edge
     edges = await kg.find_edges({"u": entity_id, "relation_type": "LOCATED_IN", "v": location_id})
     return bool(edges)

async def _agent_has_item(kg: BaseKnowledgeGraph, agent_id: NodeID, item_id: NodeID) -> bool:
     """Check if an agent has a specific item via HAS_ITEM edge."""
     if not agent_id or not item_id: return False
     # Agent is the source ('u') of the HAS_ITEM edge
     edges = await kg.find_edges({"u": agent_id, "relation_type": "HAS_ITEM", "v": item_id})
     return bool(edges)

# --- Action Implementations ---

async def action_wait(
    kg: BaseKnowledgeGraph, event_bus: EventBus, agent_id: NodeID, parameters: Dict[str, Any]
):
    """Action: Agent does nothing for this turn."""
    logger.info(f"Agent '{agent_id}' performs action: WAIT")
    success = False; error_msg = None
    try:
        await kg.update_node(agent_id, {"current_state": "waiting"})
        success = True
    except Exception as e: logger.exception(f"KG Error WAIT {agent_id}: {e}"); error_msg = str(e)
    finally:
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "WAIT", "parameters": parameters,
            "success": success, "error": error_msg
        })

async def action_speak(
    kg: BaseKnowledgeGraph, event_bus: EventBus, agent_id: NodeID, parameters: Dict[str, Any]
):
    """Action: Agent says something, creates memories for self and listeners."""
    message = parameters.get("message", "...")
    if not message: message = "..."
    logger.info(f"Agent '{agent_id}' performs action: SPEAK (Message: '{message}')")
    memory_added = False; agent_location_id = await _get_agent_location_id(kg, agent_id)
    listeners = []
    try:
        # Basic listener finding (player and other agents in same location)
        if agent_location_id:
             entities_in_loc_edges = await kg.find_edges({"v": agent_location_id, "relation_type": "LOCATED_IN"})
             for entity_u, _, _ in entities_in_loc_edges: # u is the entity in the location
                 if entity_u != agent_id: # Don't add self as listener
                     node_data = await kg.get_node(entity_u)
                     # Only add characters/player as listeners for speech
                     if node_data and node_data.get("type") == "Character":
                         listeners.append(entity_u)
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
        logger.exception(f"Memory Error SPEAK {agent_id}: {mem_e}")
        # Don't mark action as failed just because memory failed
        memory_added = False

    success = False; error_msg = None
    try:
        await event_bus.publish("AGENT_SAID", {
            "agent_id": agent_id, "message": message, "location_id": agent_location_id
        })
        await kg.update_node(agent_id, {"current_state": "speaking"})
        success = True
    except Exception as e:
        logger.exception(f"KG/Event Error SPEAK {agent_id}: {e}"); error_msg = str(e)
        success = False # Mark as failed if KG/event publish fails
    finally:
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "SPEAK", "parameters": parameters,
            "success": success, "error": error_msg, "details": {"memory_added": memory_added}
        })

async def action_move(
     kg: BaseKnowledgeGraph, event_bus: EventBus, agent_id: NodeID, parameters: Dict[str, Any]
):
    """Action: Agent attempts to move in a specified direction by finding a CONNECTS_TO edge."""
    direction = parameters.get("direction")
    if not direction or not isinstance(direction, str):
        logger.warning(f"Agent '{agent_id}' MOVE failed: Invalid 'direction'.")
        await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "MOVE", "success": False, "error": "Invalid/Missing direction"})
        return
    direction = direction.lower().strip()
    logger.info(f"Agent '{agent_id}' attempts: MOVE (Direction: {direction})")
    success = False; error_msg = None; details = {}; current_location_id = None; target_location_id = None
    try:
        current_location_id = await _get_agent_location_id(kg, agent_id)
        if not current_location_id: raise ValueError("Agent location unknown")
        details["from"] = current_location_id

        # --- MODIFIED LOGIC: Query for CONNECTS_TO edge ---
        logger.debug(f"Searching for exit '{direction}' from '{current_location_id}' via CONNECTS_TO edge...")
        # Use find_edges, expecting (u, v, type, props) for Neo4j
        # or adapt if using MemoryKG format
        possible_exits = await kg.find_edges({
            "u": current_location_id,
            "relation_type": "CONNECTS_TO",
            "direction": direction # Match direction property on the edge
        })

        if not possible_exits:
            error_msg = f"No exit '{direction}' found from {current_location_id}"
            logger.info(f"Agent '{agent_id}' cannot move: {error_msg}.")
            # Fail gracefully, success remains False
        else:
            # Assume first matching edge is the one to take
            # Need to handle different return formats from find_edges
            first_exit = possible_exits[0]
            target_location_id = None
            if isinstance(first_exit, tuple):
                 if len(first_exit) >= 2: # Should have at least u, v
                      target_location_id = first_exit[1] # The 'v' node is the destination

            if not target_location_id:
                 # This shouldn't happen if find_edges returns valid tuples
                 raise ValueError(f"Found exit edge for direction '{direction}', but could not determine target location ID from result: {first_exit}")

            # --- End Modified Logic ---

            details["to"] = target_location_id
            if not await kg.has_node(target_location_id):
                 raise ValueError(f"Exit '{direction}' leads to non-existent location '{target_location_id}'")

            # --- Perform move (KG updates remain the same) ---
            logger.debug(f"Agent '{agent_id}' moving from '{current_location_id}' to '{target_location_id}'.")
            old_edge = await _find_specific_edge(kg, agent_id, current_location_id, "LOCATED_IN")
            if old_edge: await kg.remove_edge(old_edge[0], old_edge[1], key=old_edge[2]); logger.debug(f"Removed loc edge: {old_edge}")
            else: logger.warning(f"Could not find loc edge for {agent_id} at {current_location_id}.")

            await kg.add_edge(agent_id, target_location_id, data={"relation_type": "LOCATED_IN"}); logger.debug(f"Added loc edge: {agent_id} -> {target_location_id}")
            await kg.update_node(agent_id, {"current_state": "idle"}); logger.info(f"Agent '{agent_id}' moved successfully."); success = True

            # Publish events only on successful move
            await event_bus.publish("AGENT_LEFT_LOCATION", {"agent_id": agent_id, "location_id": current_location_id})
            await event_bus.publish("AGENT_ENTERED_LOCATION", {"agent_id": agent_id, "location_id": target_location_id})

            # Add memory only on successful move
            try:
                await add_memory(kg=kg, agent_id=agent_id, event_type="ACTION_MOVE", content={"from": current_location_id, "to": target_location_id, "direction": direction}, involved_entities=[current_location_id, target_location_id])
                details["memory_added"] = True
            except Exception as mem_e: logger.exception(f"Memory Error MOVE {agent_id}: {mem_e}"); details["memory_added"] = False

    except Exception as e: logger.exception(f"Error MOVE {agent_id}: {e}"); error_msg = str(e); success = False
    finally:
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "MOVE", "parameters": parameters,
            "success": success, "error": error_msg, "details": details
        })

async def action_examine(
    kg: BaseKnowledgeGraph, event_bus: EventBus, agent_id: NodeID, parameters: Dict[str, Any]
):
    """Action: Agent examines a target entity (Item or Character)."""
    target_id = parameters.get("target_id")
    if not target_id: logger.warning(f"Agent '{agent_id}' EXAMINE failed: Missing 'target_id'."); await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "EXAMINE", "success": False, "error": "Missing target_id"}); return
    logger.info(f"Agent '{agent_id}' attempts: EXAMINE (Target: {target_id})")
    success = False; error_msg = None; details = {}; agent_location_id = await _get_agent_location_id(kg, agent_id)
    try:
        if not agent_location_id: raise ValueError("Agent location unknown")
        target_data = await kg.get_node(target_id)
        if not target_data: raise ValueError(f"Target '{target_id}' does not exist.")

        # Check if target is nearby (in location) OR if agent is holding it
        is_nearby = await _is_entity_in_location(kg, target_id, agent_location_id)
        is_holding = False
        if target_data.get("type") == "Item": # Only check holding for items
             is_holding = await _agent_has_item(kg, agent_id, target_id)

        if not is_nearby and not is_holding:
             raise ValueError(f"Target '{target_id}' not nearby or held.")

        description = target_data.get("description", f"{target_data.get('name', target_id)} is nondescript.")
        details["description"] = description
        logger.info(f"Agent '{agent_id}' examines '{target_id}': {description}")

        await kg.update_node(agent_id, {"current_state": "observing"})
        success = True # Examining is always successful if target is accessible

        # Publish examination event
        await event_bus.publish("ENTITY_EXAMINED", {
            "agent_id": agent_id, "target_id": target_id,
            "description": description,
            "location_id": agent_location_id if is_nearby else None, # Note location only if nearby
            "is_holding": is_holding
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
             logger.exception(f"Memory Error EXAMINE {agent_id}: {mem_e}")
             details["memory_added"] = False

    except Exception as e:
         logger.exception(f"Error EXAMINE {agent_id}: {e}"); error_msg = str(e); success = False
    finally:
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "EXAMINE", "parameters": parameters,
            "success": success, "error": error_msg, "details": details
        })

async def action_pickup(
    kg: BaseKnowledgeGraph, event_bus: EventBus, agent_id: NodeID, parameters: Dict[str, Any]
):
    """Action: Agent attempts to pick up an item."""
    target_id = parameters.get("target_id")
    if not target_id: logger.warning(f"Agent '{agent_id}' PICKUP failed: Missing 'target_id'."); await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "PICKUP", "success": False, "error": "Missing target_id"}); return
    logger.info(f"Agent '{agent_id}' attempts: PICKUP (Target: {target_id})")
    success = False; error_msg = None; details = {"target_id": target_id}; agent_location_id = await _get_agent_location_id(kg, agent_id)
    try:
        if not agent_location_id: raise ValueError("Agent location unknown")
        target_data = await kg.get_node(target_id);
        if not target_data: raise ValueError(f"Item '{target_id}' does not exist.")
        if target_data.get("type") != "Item": raise ValueError(f"Target '{target_id}' is not an Item.")

        # Check if item is in the same location
        item_location_edge = await _find_specific_edge(kg, target_id, agent_location_id, "LOCATED_IN")
        if not item_location_edge:
             # Check if it's already held by someone (including self)
             holders = await kg.find_edges({"relation_type": "HAS_ITEM", "v": target_id})
             if holders:
                  holder_id = holders[0][0]
                  if holder_id == agent_id: raise ValueError(f"Already holding item '{target_id}'.")
                  else: raise ValueError(f"Item '{target_id}' already held by '{holder_id}'.")
             else:
                 # Item exists but is not in this location and not held -> error
                 raise ValueError(f"Item '{target_id}' not in location '{agent_location_id}'.")

        # --- Perform pickup ---
        await kg.remove_edge(item_location_edge[0], item_location_edge[1], key=item_location_edge[2])
        logger.debug(f"Removed LOCATED_IN edge for item {target_id}")

        await kg.add_edge(agent_id, target_id, data={"relation_type": "HAS_ITEM", "pickup_time": time.time()})
        logger.debug(f"Added HAS_ITEM edge: {agent_id} -> {target_id}")

        await kg.update_node(agent_id, {"current_state": "interacting"})
        logger.info(f"Agent '{agent_id}' picked up '{target_id}'."); success = True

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
            logger.exception(f"Memory Error PICKUP {agent_id}: {mem_e}")
            details["memory_added"] = False

    except Exception as e:
         logger.exception(f"Error PICKUP {agent_id}: {e}"); error_msg = str(e); success = False
    finally:
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "PICKUP", "parameters": parameters,
            "success": success, "error": error_msg, "details": details
        })

async def action_drop(
    kg: BaseKnowledgeGraph, event_bus: EventBus, agent_id: NodeID, parameters: Dict[str, Any]
):
    """Action: Agent attempts to drop an item they are holding."""
    target_id = parameters.get("target_id") # ID of the item to drop
    if not target_id: logger.warning(f"Agent '{agent_id}' DROP failed: Missing 'target_id'."); await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "DROP", "success": False, "error": "Missing target_id"}); return
    logger.info(f"Agent '{agent_id}' attempts: DROP (Target: {target_id})")
    success = False; error_msg = None; details = {"target_id": target_id}; agent_location_id = await _get_agent_location_id(kg, agent_id)
    try:
        if not agent_location_id: raise ValueError("Agent location unknown")

        # Check if agent is actually holding the item
        has_item_edge = await _find_specific_edge(kg, agent_id, target_id, "HAS_ITEM")
        if not has_item_edge:
             raise ValueError(f"Agent '{agent_id}' not holding item '{target_id}'.")

        # --- Perform drop ---
        # Check target node exists before adding edge back
        target_node_exists = await kg.has_node(target_id)
        if not target_node_exists:
             # This shouldn't happen if HAS_ITEM edge exists, but safety check
             raise ValueError(f"Cannot drop item '{target_id}' as the item node itself is missing.")

        await kg.remove_edge(has_item_edge[0], has_item_edge[1], key=has_item_edge[2])
        logger.debug(f"Removed HAS_ITEM edge: {has_item_edge}")

        # Add LOCATED_IN edge from Item -> Agent's Current Location
        await kg.add_edge(target_id, agent_location_id, data={"relation_type": "LOCATED_IN"})
        logger.debug(f"Added LOCATED_IN edge: {target_id} -> {agent_location_id}")

        await kg.update_node(agent_id, {"current_state": "interacting"})
        logger.info(f"Agent '{agent_id}' dropped '{target_id}' in '{agent_location_id}'."); success = True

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
            logger.exception(f"Memory Error DROP {agent_id}: {mem_e}")
            details["memory_added"] = False

    except Exception as e:
         logger.exception(f"Error DROP {agent_id}: {e}"); error_msg = str(e); success = False
    finally:
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "DROP", "parameters": parameters,
            "success": success, "error": error_msg, "details": details
        })

async def action_use(
    kg: BaseKnowledgeGraph, event_bus: EventBus, agent_id: NodeID, parameters: Dict[str, Any]
):
    """Action: Agent attempts to use an item (target_id) on another entity (on_target_id)."""
    item_id = parameters.get("target_id") # Item being used
    on_target_id = parameters.get("on_target_id") # Entity being used on

    if not item_id or not on_target_id:
        logger.warning(f"Agent '{agent_id}' USE failed: Missing 'target_id' or 'on_target_id'. Params: {parameters}")
        await event_bus.publish("AGENT_ACTION_EXECUTED", {"agent_id": agent_id, "action_type": "USE", "success": False, "error": "Missing target_id or on_target_id"})
        return

    logger.info(f"Agent '{agent_id}' attempts: USE (Item: {item_id} on Target: {on_target_id})")
    success = False; error_msg = None; details = parameters.copy(); agent_location_id = await _get_agent_location_id(kg, agent_id)
    outcome_description = "Nothing happens." # Default outcome description
    event_type = "ITEM_USED_NO_EFFECT" # Default event

    try:
        if not agent_location_id: raise ValueError("Agent location unknown")

        # Check agent has the item
        if not await _agent_has_item(kg, agent_id, item_id):
             raise ValueError(f"Agent '{agent_id}' does not have item '{item_id}'.")

        # Check on_target exists and is nearby
        on_target_data = await kg.get_node(on_target_id)
        if not on_target_data:
             raise ValueError(f"Target '{on_target_id}' does not exist.")
        if not await _is_entity_in_location(kg, on_target_id, agent_location_id):
             # Allow using item on self even if self isn't "in location" via edge
             if on_target_id != agent_id:
                 raise ValueError(f"Target '{on_target_id}' is not in location '{agent_location_id}'.")

        # --- Specific USE logic ---
        # Example: Use key on chest
        if item_id == "key_01" and on_target_id == "chest_01":
            if on_target_data.get("state") == "unlocked":
                 outcome_description = f"tried using {item_id} on {on_target_id}, but it was already unlocked."
                 event_type = "ITEM_USED_ALREADY_UNLOCKED"
                 success = True # Trying to use is a success here
            elif on_target_data.get("state") == "locked":
                 # Unlock the chest
                 new_desc = "A sturdy wooden chest. It is unlocked."
                 await kg.update_node(on_target_id, {"state": "unlocked", "description": new_desc})
                 outcome_description = f"used {item_id} on {on_target_id} and successfully unlocked it!"
                 event_type = "CHEST_UNLOCKED" # More specific event
                 logger.info(f"Agent '{agent_id}' unlocked '{on_target_id}' with '{item_id}'.")
                 success = True # Actual success
                 # Optional: Remove the key after use?
                 # key_edge = await _find_specific_edge(kg, agent_id, item_id, "HAS_ITEM")
                 # if key_edge: await kg.remove_edge(key_edge[0], key_edge[1], key=key_edge[2])
                 # logger.debug(f"Removed key {item_id} from agent {agent_id} after use.")
            else:
                 # Chest exists but has no 'state' or unexpected state
                 outcome_description = f"tried using {item_id} on {on_target_id}, but couldn't determine if it was locked."
                 event_type = "ITEM_USED_UNKNOWN_STATE"
                 success = True # Trying is still a success
        else:
             # Handle other USE combinations here later (e.g., use potion on self)
             # if target_data.get("type") == "Potion" and on_target_id == agent_id: ...
             logger.info(f"Agent '{agent_id}' {outcome_description}")
             # Default: USE action is considered successful even if nothing specific happens
             success = True

        details["outcome"] = outcome_description
        await kg.update_node(agent_id, {"current_state": "interacting"})

        # Publish generic USE event and specific outcome event
        await event_bus.publish("ITEM_USED", {
            "agent_id": agent_id, "item_id": item_id,
            "on_target_id": on_target_id, "location_id": agent_location_id,
            "outcome": outcome_description # Add outcome to generic event too
        })
        if event_type != "ITEM_USED_NO_EFFECT": # Publish specific outcome if any
             await event_bus.publish(event_type, {
                 "agent_id": agent_id, "item_id": item_id, "target_id": on_target_id
             })

        # Add Memory
        try:
            await add_memory(
                kg=kg, agent_id=agent_id, event_type="ACTION_USE",
                content={"item_id": item_id, "on_target_id": on_target_id, "outcome": outcome_description},
                involved_entities=[item_id, on_target_id]
            )
            details["memory_added"] = True
        except Exception as mem_e:
             logger.exception(f"Memory Error USE {agent_id}: {mem_e}")
             details["memory_added"] = False

    except Exception as e:
         logger.exception(f"Error USE {agent_id}: {e}"); error_msg = str(e); success = False
    finally:
        await event_bus.publish("AGENT_ACTION_EXECUTED", {
            "agent_id": agent_id, "action_type": "USE", "parameters": parameters,
            "success": success, "error": error_msg, "details": details
        })


# --- Action Dispatcher ---
ACTION_DISPATCHER = {
    "WAIT": action_wait,
    "SPEAK": action_speak,
    "MOVE": action_move,
    "EXAMINE": action_examine,
    "PICKUP": action_pickup,
    "DROP": action_drop,
    "USE": action_use, # Added USE
}