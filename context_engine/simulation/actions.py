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
            # EdgeID format might vary depending on KG implementation
            # For Neo4j find_edges: (u, v, type, props) -> v is index 1
            # For MemoryKG find_edges: (u, v, key) -> v is index 1
            if len(edges[0]) >= 2:
                 return edges[0][1]
            else:
                 logger.error(f"Found edge for location of {agent_id} but format is unexpected: {edges[0]}")
                 return None
    except Exception as e:
        logger.exception(f"Error finding location for agent {agent_id}: {e}")
    return None

async def _find_specific_edge(kg: BaseKnowledgeGraph, u: NodeID, v: NodeID, relation_type: str) -> Optional[tuple]:
     """Helper to find the first edge matching u, v, and relation_type."""
     try:
         # Adapt based on expected find_edges return format
         edges = await kg.find_edges({"u": u, "v": v, "relation_type": relation_type})
         if edges:
             # Assume format is usable as a tuple (u, v, key/type, [props])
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
    if not message: message = "..." # Ensure message is not empty/None
    logger.info(f"Agent '{agent_id}' performs action: SPEAK (Message: '{message}')")
    memory_added = False; agent_location_id = await _get_agent_location_id(kg, agent_id)
    listeners = []

    # --- Try block for Memory Creation ---
    try:
        # Basic listener finding (player and other agents in same location)
        if agent_location_id:
             entities_in_loc_edges = await kg.find_edges({"v": agent_location_id, "relation_type": "LOCATED_IN"})
             logger.debug(f"ACTION_SPEAK: Found {len(entities_in_loc_edges)} entities potentially in location {agent_location_id}")
             for entity_u, _, *rest in entities_in_loc_edges: # u is the entity in the location
                 if entity_u == agent_id: continue # Skip self

                 node_data = await kg.get_node(entity_u)
                 entity_type = node_data.get("type") if node_data else None
                 logger.debug(f"ACTION_SPEAK: Checking potential listener {entity_u} with type {entity_type}")

                 # --- CORRECTED CHECK (Case-insensitive type check) ---
                 if entity_type and entity_type.lower() == "character":
                     listeners.append(entity_u)
                     logger.debug(f"ACTION_SPEAK: Found listener {entity_u} (type: {entity_type}) for speaker {agent_id}")
                 # --- END CORRECTION ---

        # Log if no listeners were identified
        if not listeners and agent_location_id:
             logger.debug(f"ACTION_SPEAK: No listeners found for speaker {agent_id} in location {agent_location_id}")
        elif listeners:
             logger.info(f"ACTION_SPEAK: Speaker {agent_id} has listeners: {listeners}")


        # Create memory for the speaker
        logger.debug(f"ACTION_SPEAK: About to call add_memory (self) for agent {agent_id}")
        await add_memory(
            kg=kg, agent_id=agent_id, event_type="SPEECH_SELF",
            content={"message": message}, involved_entities=listeners # Link self-memory to listeners
        )
        # Create memories for listeners
        for listener_id in listeners:
            logger.debug(f"ACTION_SPEAK: About to call add_memory (heard) for listener {listener_id}")
            await add_memory(
                kg=kg, agent_id=listener_id, event_type="SPEECH_HEARD",
                content={"speaker": agent_id, "message": message}, involved_entities=[agent_id] # Link heard-memory to speaker
            )
        # Mark memory_added true only if the process didn't throw an exception above
        memory_added = True
    except Exception as mem_e:
        logger.exception(f"Memory Error SPEAK {agent_id}: {mem_e}")
        memory_added = False # Ensure flag is false if memory creation failed

    # --- Try block for Action Effects (Events, State Update) ---
    success = False; error_msg = None
    try:
        await event_bus.publish("AGENT_SAID", {
            "agent_id": agent_id, "message": message, "location_id": agent_location_id
        })
        await kg.update_node(agent_id, {"current_state": "speaking"})
        success = True # Action considered successful if event published and state updated
    except Exception as e:
        logger.exception(f"KG/Event Error SPEAK {agent_id}: {e}"); error_msg = str(e)
        success = False # Mark as failed if KG/event publish fails
    finally:
        # Publish final execution status, including whether memory was added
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

        logger.debug(f"Searching for exit '{direction}' from '{current_location_id}' via CONNECTS_TO edge...")
        possible_exits = await kg.find_edges({
            "u": current_location_id,
            "relation_type": "CONNECTS_TO",
            "direction": direction
        })

        if not possible_exits:
            error_msg = f"No exit '{direction}' found from {current_location_id}"
            logger.info(f"Agent '{agent_id}' cannot move: {error_msg}.")
        else:
            first_exit = possible_exits[0]
            target_location_id = None
            if isinstance(first_exit, tuple) and len(first_exit) >= 2:
                 target_location_id = first_exit[1]
            if not target_location_id: raise ValueError(f"Invalid exit edge format: {first_exit}")

            details["to"] = target_location_id
            if not await kg.has_node(target_location_id):
                 raise ValueError(f"Exit '{direction}' leads to non-existent location '{target_location_id}'")

            logger.debug(f"Agent '{agent_id}' moving from '{current_location_id}' to '{target_location_id}'.")
            old_edge = await _find_specific_edge(kg, agent_id, current_location_id, "LOCATED_IN")
            if old_edge:
                # Handle potential different key types returned by find_specific_edge
                edge_key = old_edge[2] if len(old_edge) > 2 else None
                await kg.remove_edge(old_edge[0], old_edge[1], key=edge_key)
                logger.debug(f"Removed loc edge: {old_edge}")
            else: logger.warning(f"Could not find loc edge for {agent_id} at {current_location_id}.")

            await kg.add_edge(agent_id, target_location_id, data={"relation_type": "LOCATED_IN"})
            logger.debug(f"Added loc edge: {agent_id} -> {target_location_id}")
            await kg.update_node(agent_id, {"current_state": "idle"})
            logger.info(f"Agent '{agent_id}' moved successfully."); success = True

            # Publish events only on successful move
            await event_bus.publish("AGENT_LEFT_LOCATION", {"agent_id": agent_id, "location_id": current_location_id})
            await event_bus.publish("AGENT_ENTERED_LOCATION", {"agent_id": agent_id, "location_id": target_location_id})

            # Add memory only on successful move
            try:
                logger.debug(f"ACTION_MOVE: About to call add_memory for agent {agent_id}") # <<< ADDED LOG
                await add_memory(
                    kg=kg, agent_id=agent_id, event_type="ACTION_MOVE",
                    content={"from": current_location_id, "to": target_location_id, "direction": direction},
                    involved_entities=[current_location_id, target_location_id]
                )
                details["memory_added"] = True
            except Exception as mem_e:
                logger.exception(f"Memory Error MOVE {agent_id}: {mem_e}")
                details["memory_added"] = False

    except Exception as e:
         logger.exception(f"Error MOVE {agent_id}: {e}")
         if not error_msg: error_msg = str(e)
         success = False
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

        is_nearby = await _is_entity_in_location(kg, target_id, agent_location_id)
        is_holding = False
        if target_data.get("type") == "Item":
             is_holding = await _agent_has_item(kg, agent_id, target_id)
        if not is_nearby and not is_holding: raise ValueError(f"Target '{target_id}' not nearby or held.")

        description = target_data.get("description", f"{target_data.get('name', target_id)} is nondescript.")
        details["description"] = description
        logger.info(f"Agent '{agent_id}' examines '{target_id}': {description}")

        await kg.update_node(agent_id, {"current_state": "observing"})
        success = True

        await event_bus.publish("ENTITY_EXAMINED", {
            "agent_id": agent_id, "target_id": target_id, "description": description,
            "location_id": agent_location_id if is_nearby else None, "is_holding": is_holding
        })

        try:
             logger.debug(f"ACTION_EXAMINE: About to call add_memory for agent {agent_id}") # <<< ADDED LOG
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

        # --- CORRECTED Case-Insensitive Check ---
        target_type = target_data.get("type", "") # Get type, default to empty string
        if not isinstance(target_type, str) or target_type.lower() != "item":
             logger.error(f"PICKUP Check Failed: Node {target_id} type is '{target_type}', not 'Item'. Data: {target_data}")
             raise ValueError(f"Target '{target_id}' is not an Item (Type found: '{target_type}').")
        # --- END CORRECTION ---

        item_location_edge = await _find_specific_edge(kg, target_id, agent_location_id, "LOCATED_IN")
        # ... rest of the function remains the same ...
        if not item_location_edge:
             holders = await kg.find_edges({"relation_type": "HAS_ITEM", "v": target_id})
             if holders: holder_id = holders[0][0]; raise ValueError(f"Already held by '{holder_id}'.") if holder_id == agent_id else ValueError(f"Item held by '{holder_id}'.")
             else: raise ValueError(f"Item not in location '{agent_location_id}'.")
        loc_edge_key = item_location_edge[2] if len(item_location_edge) > 2 else None # Adapt key extraction if needed
        await kg.remove_edge(item_location_edge[0], item_location_edge[1], key=loc_edge_key)
        logger.debug(f"Removed LOCATED_IN edge for item {target_id}")
        await kg.add_edge(agent_id, target_id, data={"relation_type": "HAS_ITEM", "pickup_time": time.time()})
        logger.debug(f"Added HAS_ITEM edge: {agent_id} -> {target_id}")
        await kg.update_node(agent_id, {"current_state": "interacting"})
        logger.info(f"Agent '{agent_id}' picked up '{target_id}'."); success = True
        await event_bus.publish("ITEM_PICKED_UP", {"agent_id": agent_id, "item_id": target_id, "location_id": agent_location_id})
        try:
            await add_memory( kg=kg, agent_id=agent_id, event_type="ACTION_PICKUP", content={"item_id": target_id, "location_id": agent_location_id}, involved_entities=[target_id, agent_location_id] )
            details["memory_added"] = True
        except Exception as mem_e: logger.exception(f"Memory Error PICKUP {agent_id}: {mem_e}"); details["memory_added"] = False

    except Exception as e:
         logger.exception(f"Error PICKUP {agent_id}: {e}"); error_msg = str(e); success = False
    finally:
        await event_bus.publish("AGENT_ACTION_EXECUTED", { "agent_id": agent_id, "action_type": "PICKUP", "parameters": parameters, "success": success, "error": error_msg, "details": details })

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

        has_item_edge = await _find_specific_edge(kg, agent_id, target_id, "HAS_ITEM")
        if not has_item_edge: raise ValueError(f"Agent '{agent_id}' not holding item '{target_id}'.")

        # --- Perform drop ---
        if not await kg.has_node(target_id): raise ValueError(f"Item node '{target_id}' is missing.")

        has_item_key = has_item_edge[2] if len(has_item_edge) > 2 else None
        await kg.remove_edge(has_item_edge[0], has_item_edge[1], key=has_item_key)
        logger.debug(f"Removed HAS_ITEM edge: {has_item_edge}")

        await kg.add_edge(target_id, agent_location_id, data={"relation_type": "LOCATED_IN"})
        logger.debug(f"Added LOCATED_IN edge: {target_id} -> {agent_location_id}")

        await kg.update_node(agent_id, {"current_state": "interacting"})
        logger.info(f"Agent '{agent_id}' dropped '{target_id}' in '{agent_location_id}'."); success = True

        await event_bus.publish("ITEM_DROPPED", {
            "agent_id": agent_id, "item_id": target_id, "location_id": agent_location_id
        })

        try:
            logger.debug(f"ACTION_DROP: About to call add_memory for agent {agent_id}") # <<< ADDED LOG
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
        if not await _agent_has_item(kg, agent_id, item_id): raise ValueError(f"Agent '{agent_id}' does not have item '{item_id}'.")
        on_target_data = await kg.get_node(on_target_id);
        if not on_target_data: raise ValueError(f"Target '{on_target_id}' does not exist.")
        if not await _is_entity_in_location(kg, on_target_id, agent_location_id):
             if on_target_id != agent_id: raise ValueError(f"Target '{on_target_id}' is not in location '{agent_location_id}'.")

        # --- Specific USE logic ---
        if item_id == "key_01" and on_target_id == "chest_01":
            if on_target_data.get("state") == "unlocked":
                 outcome_description = f"tried using {item_id} on {on_target_id}, but it was already unlocked."; event_type = "ITEM_USED_ALREADY_UNLOCKED"; success = True
            elif on_target_data.get("state") == "locked":
                 new_desc = "A sturdy wooden chest. It is unlocked."
                 await kg.update_node(on_target_id, {"state": "unlocked", "description": new_desc})
                 outcome_description = f"used {item_id} on {on_target_id} and successfully unlocked it!"; event_type = "CHEST_UNLOCKED"; logger.info(f"Agent '{agent_id}' unlocked '{on_target_id}' with '{item_id}'."); success = True
            else:
                 outcome_description = f"tried using {item_id} on {on_target_id}, but couldn't determine if it was locked."; event_type = "ITEM_USED_UNKNOWN_STATE"; success = True
        else:
             logger.info(f"Agent '{agent_id}' {outcome_description}"); success = True # Default use is successful attempt

        details["outcome"] = outcome_description
        await kg.update_node(agent_id, {"current_state": "interacting"})

        await event_bus.publish("ITEM_USED", { "agent_id": agent_id, "item_id": item_id, "on_target_id": on_target_id, "location_id": agent_location_id, "outcome": outcome_description })
        if event_type != "ITEM_USED_NO_EFFECT": await event_bus.publish(event_type, { "agent_id": agent_id, "item_id": item_id, "target_id": on_target_id })

        try:
            logger.debug(f"ACTION_USE: About to call add_memory for agent {agent_id}") # <<< ADDED LOG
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