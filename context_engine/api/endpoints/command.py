# context_engine/api/endpoints/command.py

import logging
import re # For potential future parsing
from fastapi import APIRouter, Depends, HTTPException, Body, Request
from typing import Dict, Any, Optional, List

# Import API schemas
from ..schemas import CommandRequest, CommandResponse, AgentInventoryItem # Added AgentInventoryItem

# Import necessary components and dependencies
from ...agents.agent_manager import AgentManager
from ...kg.base import BaseKnowledgeGraph, NodeID
from ..dependencies import (
    get_agent_manager_dependency,
    get_kg_client_dependency # Need KG client for look/inventory/linking
)
from ...agents.planning import PlannedAction # Need PlannedAction structure
# Import helper functions (consider moving helpers to a shared util module later)
from ...simulation.actions import _get_agent_location_id # Need location helper
from ...agents.perception import get_agent_inventory # Need inventory helper

logger = logging.getLogger(__name__)
router = APIRouter()
use_pattern = re.compile(r"^use\s+(.+?)\s+(?:on|with)\s+(.+)$", re.IGNORECASE)

# --- Define Player ID (Temporary Hardcoding) ---
# TODO: Replace with actual player ID from session/token/context later
DEFAULT_PLAYER_ID = "player" # Make sure this matches the player ID in your scenarios
# ---

# --- Basic Strict Parser ---
# TODO: Enhance this significantly, add entity linking based on context
def parse_strict_command(text: str) -> Optional[PlannedAction]:
    """Parses simple commands. Uses regex for 'use X on/with Y'."""
    text_original = text
    text_lower = text.strip().lower()
    parts = text_lower.split(maxsplit=1) # Split only verb and the rest
    verb = parts[0] if parts else None
    rest = parts[1] if len(parts) > 1 else ""

    if not verb: return None

    # --- State Query Actions ---
    if verb == "look":
        target = rest.strip()
        if target:
             logger.warning(f"Strict Parser: Treating 'look {target}' as EXAMINE. Assuming '{target}' is node_id.")
             # TODO: Entity linking for target
             return PlannedAction(action_type="EXAMINE", parameters={"target_id": target})
        else:
            return PlannedAction(action_type="LOOK_API", parameters={})
    elif verb == "inventory" or verb == "i":
        return PlannedAction(action_type="INVENTORY_API", parameters={})

    # --- World Interaction Actions ---
    elif verb in ["go", "move", "walk", "n", "s", "e", "w", "north", "south", "east", "west", "up", "down"]:
        direction = rest.strip()
        if verb in ["n", "north"]: direction = "north"
        # ... (rest of direction mapping) ...
        if verb in ["w", "west"]: direction = "west"
        if verb == "up": direction = "up" # Add if relevant
        if verb == "down": direction = "down" # Add if relevant
        if not direction: return None
        return PlannedAction(action_type="MOVE", parameters={"direction": direction})

    elif verb in ["get", "take", "pickup"] and rest:
        target_id_text = rest.strip()
        # TODO: Entity linking for target_id_text
        logger.warning(f"Strict Parser: Assuming target '{target_id_text}' for PICKUP is node_id.")
        return PlannedAction(action_type="PICKUP", parameters={"target_id": target_id_text})

    elif verb == "drop" and rest:
        target_id_text = rest.strip()
        # TODO: Entity linking for target_id_text
        logger.warning(f"Strict Parser: Assuming target '{target_id_text}' for DROP is node_id.")
        return PlannedAction(action_type="DROP", parameters={"target_id": target_id_text})

    elif verb in ["examine", "x", "l"] and rest:
         target_id_text = rest.strip()
         # TODO: Entity linking for target_id_text
         logger.warning(f"Strict Parser: Assuming target '{target_id_text}' for EXAMINE is node_id.")
         return PlannedAction(action_type="EXAMINE", parameters={"target_id": target_id_text})

    elif verb == "use":
        match = use_pattern.match(text) # Match against original text for structure
        if match:
            item_id_text = match.group(1).strip()
            on_target_id_text = match.group(2).strip()
            # TODO: Entity linking for both item_id_text and on_target_id_text
            logger.warning(f"Strict Parser: Assuming '{item_id_text}' and '{on_target_id_text}' for USE are node_ids.")
            return PlannedAction(action_type="USE", parameters={"target_id": item_id_text, "on_target_id": on_target_id_text})
        else:
            logger.warning(f"Strict Parser: Could not parse 'use' command. Expected 'use ITEM on TARGET' or 'use ITEM with TARGET'. Input: {text_original}")
            return None # Failed to parse complex 'use' command

    elif verb in ["say", "speak", "tell", "ask"] and rest:
         message = rest.strip() # Use the rest of the original case string
         return PlannedAction(action_type="SPEAK", parameters={"message": message})

    return None # Verb not recognized


# --- Refactored Endpoint ---
@router.post("/command", response_model=CommandResponse)
async def process_command_refactored(
    cmd_request: CommandRequest = Body(...),
    agent_manager: AgentManager = Depends(get_agent_manager_dependency),
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency) # Keep KG client for direct look/inv
):
    """
    Receives player text input.
    1. Tries to parse with a strict parser.
    2. (Future) If strict fails, could try LLM intent recognition.
    3. If parsed/recognized, executes the corresponding action or handles directly.
    4. Returns a response (currently basic, needs better feedback).
    """
    player_id = DEFAULT_PLAYER_ID
    raw_text = cmd_request.text
    logger.info(f"API: Processing command text from '{player_id}': '{raw_text}'")

    planned_action: Optional[PlannedAction] = None
    response_msg = f"Sorry, I didn't understand '{raw_text}'." # Default error
    response_status = "error_parsing"
    response_details = None

    # --- Attempt 1: Strict Parser ---
    planned_action = parse_strict_command(raw_text)

    # --- Attempt 2: LLM Intent Recognition (Placeholder for Future) ---
    if planned_action is None:
        logger.info(f"Strict parser failed for '{raw_text}'. Attempting LLM Intent Recognition (Not Implemented).")
        # TODO: Implement LLM Intent Recognition
        # try:
        #    planned_action = await recognize_intent_llm(raw_text, agent_manager.settings, agent_manager.llm_client, ...)
        # except Exception as llm_e:
        #    logger.error(f"LLM Intent Recognition failed: {llm_e}")
        # For now, fail if strict parser fails
        logger.warning(f"Command '{raw_text}' not recognized by strict parser. No LLM fallback yet.")
        # Keep planned_action as None, will result in default error message


    # --- Handle or Execute Action ---
    if planned_action:
        action_type = planned_action.action_type # Get type for handling

        # --- Handle Special API-Direct Actions ---
        if action_type == "LOOK_API":
            try:
                 logger.debug("Handling LOOK_API directly...")
                 location_id = await _get_agent_location_id(kg_client, player_id)
                 if location_id:
                     node_data = await kg_client.get_node(location_id)
                     if node_data:
                          loc_name = node_data.get('name', location_id)
                          loc_desc = node_data.get('description', "It's a place.")
                          # TODO: Enhance description with nearby items/characters/exits from KG?
                          response_msg = f"[{loc_name}]\n{loc_desc}"
                          response_status = "processed_look_success"
                     else:
                          response_msg = "You are somewhere, but the details are blurry..."
                          response_status = "error_kg_look"
                 else:
                     response_msg = "You seem to be floating in the void (location unknown)."
                     response_status = "error_kg_look"
            except Exception as e:
                 logger.exception(f"Error during LOOK_API handling: {e}")
                 response_msg = "An error occurred while looking around."
                 response_status = "error_kg_look"

        elif action_type == "INVENTORY_API":
            try:
                logger.debug("Handling INVENTORY_API directly...")
                inventory_nodes = await get_agent_inventory(kg_client, player_id)
                if not inventory_nodes:
                    response_msg = "You are not carrying anything."
                else:
                    item_names = [item.get('name', item.get('node_id', 'unknown item')) for item in inventory_nodes]
                    response_msg = f"You are carrying: {', '.join(item_names)}."
                response_status = "processed_inventory_success"
            except Exception as e:
                 logger.exception(f"Error during INVENTORY_API handling: {e}")
                 response_msg = "An error occurred while checking your inventory."
                 response_status = "error_kg_inventory"

        # --- Execute Standard Agent Actions ---
        else:
            try:
                 logger.info(f"Executing parsed action for {player_id}: {planned_action}")
                 # Execute the action via the agent manager
                 # This runs the action logic (KG updates, memory) asynchronously
                 await agent_manager.execute_action(player_id, planned_action)

                 # TODO: Implement better feedback mechanism.
                 # For now, just acknowledge the command was sent.
                 # Ideally, wait for AGENT_ACTION_EXECUTED event or query state.
                 response_msg = f"Okay. (Action: {planned_action.action_type})" # Simple ack
                 response_status = "processed_action_sent"

            except Exception as e:
                 logger.exception(f"Error executing action {planned_action} for {player_id}: {e}")
                 response_msg = f"An error occurred while trying to {planned_action.action_type}: {e}"
                 response_status = "error_execution"

    # Return final response
    return CommandResponse(
        status=response_status,
        message=response_msg,
        details=response_details # Currently always None, could add action results later
    )

# --- LLM Intent Recognition Placeholder ---
# async def recognize_intent_llm(...) -> Optional[PlannedAction]:
#      logger.info("LLM Intent Recognition called (Not Implemented)")
#      # 1. Construct prompt for intent recognition (include available actions, context?)
#      # 2. Call LLM
#      # 3. Parse response (expecting PlannedAction JSON structure)
#      # 4. Validate action type and parameters
#      # 5. Return PlannedAction or None
#      return None