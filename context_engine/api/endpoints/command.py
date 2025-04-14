# context_engine/api/endpoints/command.py

import logging
from fastapi import APIRouter, Depends, HTTPException, Body, Request

# Import API schemas
from ..schemas import CommandRequest, CommandResponse

# Import base classes for type hinting dependencies
from ...llm.base import BaseLLMClient, LLMResponse
from ...kg.base import BaseKnowledgeGraph # Import KG base class

# Import dependency provider functions
from ..dependencies import get_llm_client_dependency, get_kg_client_dependency # Add KG dependency

# Import config loader if settings are needed directly
from ...config_loader import load_config, EngineSettings

logger = logging.getLogger(__name__)
router = APIRouter()

# --- Define Player ID (Temporary Hardcoding) ---
# TODO: Replace with actual player ID from session/token/context later
DEFAULT_PLAYER_ID = "player"
# ---

@router.post("/command", response_model=CommandResponse)
async def process_command(
    # The request body
    cmd_request: CommandRequest = Body(...),
    # Injected dependencies
    llm_client: BaseLLMClient = Depends(get_llm_client_dependency),
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency) # Inject KG Client
):
    """
    Receives and processes a command for the engine.
    Handles 'text_input' using LLM and 'look' using KG queries.
    """
    logger.info(f"Processing command: Type='{cmd_request.command_type}', Text='{cmd_request.text}'")
    logger.debug(f"Command Context: {cmd_request.context}")

    response_message = f"Command '{cmd_request.command_type}' received but not fully handled yet."
    status = "received_placeholder"
    details = None
    player_id = DEFAULT_PLAYER_ID # Use hardcoded player ID for now

    # --- Handle text_input (Existing Logic) ---
    if cmd_request.command_type == "text_input":
        status = "processing_llm"
        logger.debug(f"Processing 'text_input' using injected LLM client: {type(llm_client)}")
        try:
            settings: EngineSettings = load_config()
            prompt = f"User input: {cmd_request.text}\nRespond briefly and concisely:"
            llm_response: LLMResponse = await llm_client.generate(
                prompt=prompt,
                model_name=settings.llm.default_model_name,
                max_tokens=100,
                temperature=settings.llm.default_temperature
            )
            response_message = llm_response.text
            status = "processed_llm_success"
            details = {
                "llm_model": llm_response.model_name,
                "finish_reason": llm_response.finish_reason,
                "usage": llm_response.usage
            }
            logger.info(f"LLM generated response (model: {llm_response.model_name}, finish: {llm_response.finish_reason})")
            logger.debug(f"Full LLM text response: {response_message}")
        except HTTPException:
             raise
        except Exception as e:
             logger.exception(f"Error processing 'text_input' command with LLM: {e}")
             status = "error_llm"
             response_message = "An error occurred while interacting with the language model."

    # --- Handle 'look' Command ---
    elif cmd_request.command_type == "look":
        status = "processing_kg_look"
        logger.debug(f"Processing 'look' command for player '{player_id}' using KG client: {type(kg_client)}")
        try:
            # 1. Find the player's current location edge
            # Assumes only one LOCATED_IN edge per player for now
            # Note: find_edges signature might need adjustment based on BaseKnowledgeGraph
            location_edges = await kg_client.find_edges({"u": player_id, "relation_type": "LOCATED_IN"})

            if not location_edges:
                logger.warning(f"Player '{player_id}' has no LOCATED_IN edge.")
                status = "error_kg_look"
                response_message = "You seem to be floating in the void (location unknown)."
            else:
                # Assume the first edge found is correct. EdgeID might be (u, v, key) tuple
                current_location_edge = location_edges[0]
                location_id = current_location_edge[1] # 'v' node is the location ID
                logger.debug(f"Player '{player_id}' found in location '{location_id}'.")

                # 2. Get the location node data
                location_data = await kg_client.get_node(location_id)

                if not location_data:
                     logger.error(f"Location node '{location_id}' found via edge, but node data is missing!")
                     status = "error_kg_look"
                     response_message = "You are somewhere, but the details are blurry..."
                else:
                     # 3. Format the description
                     loc_name = location_data.get('name', location_id)
                     loc_desc = location_data.get('description', "It's a place.")
                     # TODO: Add details about items and characters also in this location
                     # TODO: Add details about exits

                     response_message = f"[{loc_name}]\n{loc_desc}" # Basic description
                     status = "processed_kg_look_success"
                     details = {"location_id": location_id, "location_name": loc_name}
                     logger.info(f"Generated 'look' description for location '{location_id}'.")

        except Exception as e:
             logger.exception(f"Error processing 'look' command with KG: {e}")
             status = "error_kg_look"
             response_message = "An error occurred while looking around."

    # --- Handle other command types later ---
    # elif cmd_request.command_type == "move":
    #     pass

    # Return the final response object
    return CommandResponse(
        status=status,
        message=response_message,
        details=details
    )