# context_engine/api/endpoints/command.py

import logging
import re
from fastapi import APIRouter, Depends, HTTPException, Body, Request
from typing import Dict, Any, Optional, List
from pydantic import ValidationError # <<< IMPORT ValidationError

# Import API schemas
from ..schemas import CommandRequest, CommandResponse, AgentInventoryItem # Added AgentInventoryItem

# Import necessary components and dependencies
from ...core.engine import Engine # Import Engine for type hints if needed indirectly (safer)
from ...agents.agent_manager import AgentManager
from ...kg.base import BaseKnowledgeGraph, NodeID
from ..dependencies import (
    get_agent_manager_dependency,
    get_kg_client_dependency # Need KG client for direct look/inventory/linking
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
            # Use LOOK_API type to signal direct handling by the endpoint
            return PlannedAction(action_type="LOOK_API", parameters={})
    elif verb == "inventory" or verb == "i":
        # Use INVENTORY_API type to signal direct handling
        return PlannedAction(action_type="INVENTORY_API", parameters={})

    # --- World Interaction Actions ---
    elif verb in ["go", "move", "walk", "n", "s", "e", "w", "north", "south", "east", "west", "up", "down"]:
        # Allow using direction directly as verb or as argument
        direction = rest.strip() or verb # Default to verb if rest is empty
        # Standardize direction aliases
        if direction in ["n", "north"]: direction = "north"
        elif direction in ["s", "south"]: direction = "south"
        elif direction in ["e", "east"]: direction = "east"
        elif direction in ["w", "west"]: direction = "west"
        elif direction == "up": direction = "up"
        elif direction == "down": direction = "down"
        # Check if the result is a valid direction keyword
        if direction not in ["north", "south", "east", "west", "up", "down"]:
             logger.warning(f"Strict Parser: Invalid direction '{direction}' for MOVE.")
             return None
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
        match = use_pattern.match(text_original) # Match against original text for structure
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

    logger.warning(f"Strict Parser: Unrecognized verb '{verb}'.")
    return None # Verb not recognized


# --- Refactored Endpoint ---
@router.post("/command", response_model=CommandResponse)
async def process_command_refactored(
    # Use request object to manually get body for debugging
    request: Request,
    # Keep dependencies, they might be okay
    agent_manager: AgentManager = Depends(get_agent_manager_dependency),
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency)
):
    """
    Receives player text input. Explicitly validates body first.
    1. Tries to parse with a strict parser.
    2. (Future) If strict fails, could try LLM intent recognition.
    3. If parsed/recognized, executes the corresponding action or handles directly.
    4. Returns a response (currently basic, needs better feedback).
    """
    player_id = DEFAULT_PLAYER_ID
    cmd_request: Optional[CommandRequest] = None # To store validated request
    raw_text: str = "" # To store text after validation

    # --- Explicit Validation Step ---
    try:
        raw_body_bytes = await request.body() # Get raw bytes first
        raw_text_body = raw_body_bytes.decode('utf-8') # Decode using utf-8
        logger.info(f"API: /command received raw body: {raw_text_body}") # Log raw body string

        # Ensure body is not empty before trying to parse JSON
        if not raw_text_body:
            logger.error("API: /command received empty request body.")
            raise HTTPException(status_code=400, detail="Request body cannot be empty.")

        body_json = await request.json() # Try parsing JSON from raw bytes (FastAPI handles this)
        logger.info(f"API: /command parsed JSON: {body_json}")

        # Manually validate using Pydantic model
        cmd_request = CommandRequest(**body_json) # <<< Manual validation
        raw_text = cmd_request.text # Get text after successful validation
        logger.info(f"API: Pydantic validation successful for CommandRequest. Text: '{raw_text}'")

    except ValidationError as e:
        # Log the detailed Pydantic validation error with traceback
        logger.exception("Pydantic Validation Failed for CommandRequest body!")
        # Manually raise HTTPException to mimic FastAPI's behavior, returning detailed errors
        raise HTTPException(status_code=422, detail=e.errors())
    except Exception as e:
        # Catch other errors like JSON decoding errors or unexpected issues
        logger.exception(f"Failed to process request body or validate: {e}")
        # Use a more specific error code if possible, otherwise 400 or 500
        status_code = 400 if isinstance(e, ValueError) else 500 # Example: 400 for JSON errors
        detail_msg = f"Invalid request body: {e}" if status_code==400 else "Internal server error processing request."
        raise HTTPException(status_code=status_code, detail=detail_msg)
    # --- End Explicit Validation ---

    # If validation failed somehow without exception (shouldn't happen with raise)
    if cmd_request is None or not raw_text:
         logger.error("API: /command validation seemed to pass but cmd_request or raw_text is missing.")
         raise HTTPException(status_code=500, detail="Internal error after request validation.")

    # --- Proceed with original logic using validated cmd_request ---
    planned_action: Optional[PlannedAction] = None
    response_msg = f"Sorry, I didn't understand '{raw_text}'."
    response_status = "error_parsing"
    response_details = None

    logger.debug(f"Command endpoint dependencies resolved: agent_manager={type(agent_manager)}, kg_client={type(kg_client)}")

    try:
        logger.debug(f"Attempting strict parse for '{raw_text}'...")
        planned_action = parse_strict_command(raw_text)
        logger.debug(f"Strict parse result: {planned_action}")

        if planned_action is None:
            logger.info(f"Strict parser failed for '{raw_text}'. LLM Intent Recognition NYI.")

        if planned_action:
            action_type = planned_action.action_type
            logger.info(f"Parsed action: {action_type}, Params: {planned_action.parameters}")

            # --- Handle Special API-Direct Actions ---
            if action_type == "LOOK_API":
                try:
                    logger.debug("Handling LOOK_API directly...")
                    logger.debug(f"Attempting to get location for player: {player_id} using KG: {type(kg_client)}")
                    location_id = await _get_agent_location_id(kg_client, player_id)
                    logger.debug(f"Location ID found for {player_id}: {location_id}")
                    if location_id:
                        logger.debug(f"Attempting to get node data for location: {location_id}")
                        node_data = await kg_client.get_node(location_id)
                        logger.debug(f"Node data for {location_id}: {node_data}")
                        if node_data:
                             loc_name = node_data.get('name', location_id)
                             loc_desc = node_data.get('description', "It's a place.")
                             response_msg = f"[{loc_name}]\n{loc_desc}"
                             response_status = "processed_look_success"
                             logger.info(f"LOOK_API success for {player_id} at {location_id}.")
                        else:
                             response_msg = "You are somewhere, but the location details are missing..."
                             response_status = "error_kg_look_data"
                             logger.error(f"LOOK_API failed: KG node data not found for location {location_id}")
                    else:
                        response_msg = "You seem to be floating in the void (location unknown)."
                        response_status = "error_kg_look_location"
                        logger.error(f"LOOK_API failed: Could not find location ID for player {player_id}")
                except Exception as look_e:
                    logger.exception(f"Exception during LOOK_API handling: {look_e}")
                    response_msg = "An error occurred while looking around."
                    response_status = "error_kg_look_exception"

            elif action_type == "INVENTORY_API":
                try:
                    logger.debug("Handling INVENTORY_API directly...")
                    inventory_nodes = await get_agent_inventory(kg_client, player_id)
                    logger.debug(f"Inventory nodes found for {player_id}: {len(inventory_nodes)}")
                    if not inventory_nodes: response_msg = "You are not carrying anything."
                    else: item_names = [item.get('name', item.get('node_id', '?')) for item in inventory_nodes]; response_msg = f"You are carrying: {', '.join(item_names)}."
                    response_status = "processed_inventory_success"
                except Exception as inv_e:
                    logger.exception(f"Exception during INVENTORY_API handling: {inv_e}")
                    response_msg = "An error occurred while checking your inventory."
                    response_status = "error_kg_inventory_exception"

            # --- Execute Standard Agent Actions ---
            else:
                try:
                     logger.info(f"Executing parsed action via AgentManager for {player_id}: {planned_action}")
                     # Execute the action via the agent manager
                     await agent_manager.execute_action(player_id, planned_action)
                     # Simple ack - wait for WS event for real outcome
                     response_msg = f"Okay. (Action: {planned_action.action_type})"
                     response_status = "processed_action_sent"
                except Exception as exec_e:
                     logger.exception(f"Exception during action execution via AgentManager: {exec_e}")
                     response_msg = f"An error occurred executing {planned_action.action_type}."
                     response_status = "error_execution_exception"
        else:
             # No action parsed (and no LLM fallback yet)
             logger.warning(f"Command '{raw_text}' resulted in no planned action.")
             # Keep default error message/status

    except Exception as outer_e:
        # Catch unexpected errors during parsing or initial handling if explicit checks missed something
        logger.exception(f"Outer exception in command processing for '{raw_text}': {outer_e}")
        response_msg = "A critical error occurred processing the command."
        response_status = "error_critical"

    # Return final response
    logger.info(f"Command response for '{raw_text}': Status={response_status}, Msg='{response_msg[:100]}...'")
    return CommandResponse(
        status=response_status,
        message=response_msg,
        details=response_details
    )