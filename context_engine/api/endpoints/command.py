# context_engine/api/endpoints/command.py

import logging
from fastapi import APIRouter, Depends, HTTPException, Body, Request # Request might be needed if passing explicitly

# Import API schemas
from ..schemas import CommandRequest, CommandResponse

# Import the base LLM class for type hinting the dependency
from ...llm.base import BaseLLMClient, LLMResponse

# Import the dependency function from the NEW dependencies.py file
from ..dependencies import get_llm_client_dependency

# Import config loader if settings are needed directly in the endpoint
from ...config_loader import load_config, EngineSettings # Added EngineSettings if needed

# Get a logger specific to this module
logger = logging.getLogger(__name__)

# Create an API router for command-related endpoints
router = APIRouter()

@router.post("/command", response_model=CommandResponse)
async def process_command(
    # The request body, validated against CommandRequest schema
    # Renamed to avoid conflict with the implicit 'request' object if needed
    cmd_request: CommandRequest = Body(...),
    # Use FastAPI's Depends mechanism to inject the shared LLM client instance
    # get_llm_client_dependency is imported from dependencies.py
    # FastAPI automatically handles passing the 'request: Request' argument
    # to get_llm_client_dependency if it's defined there.
    llm_client: BaseLLMClient = Depends(get_llm_client_dependency)
):
    """
    Receives and processes a command for the engine.

    This endpoint currently handles 'text_input' commands by passing the
    text to the configured LLM and returning the response.
    Other command types will receive a placeholder response.
    """
    logger.info(f"Received command: Type='{cmd_request.command_type}', Text='{cmd_request.text}'")
    logger.debug(f"Command Context: {cmd_request.context}")

    # Default response values
    response_message = f"Command '{cmd_request.command_type}' received but not fully handled yet."
    status = "received_placeholder"
    details = None

    # Handle specific command types
    if cmd_request.command_type == "text_input":
        status = "processing_llm"
        logger.debug(f"Processing 'text_input' using injected LLM client: {type(llm_client)}")
        try:
            # Load configuration to get default model name etc.
            # TODO: Consider making settings a dependency via dependencies.py for better testability
            settings: EngineSettings = load_config()

            # Use the injected llm_client directly
            prompt = f"User input: {cmd_request.text}\nRespond briefly and concisely:"

            llm_response: LLMResponse = await llm_client.generate(
                prompt=prompt,
                model_name=settings.llm.default_model_name, # Use configured default
                max_tokens=100, # Adjust as needed
                temperature=settings.llm.default_temperature # Use configured temperature
            )

            # Update response based on successful LLM call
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
             # Re-raise HTTPExceptions (like LLM client not available from dependency)
             logger.warning(f"HTTPException during LLM processing: Likely client unavailable.")
             raise
        except Exception as e:
            # Catch other potential errors during LLM interaction
            logger.exception(f"Error processing 'text_input' command with LLM: {e}")
            status = "error_llm"
            response_message = "An error occurred while interacting with the language model."
            # Consider raising HTTPException for internal errors too for consistent API error handling
            # raise HTTPException(status_code=500, detail=response_message)

    # --- Placeholder for other commands ---
    elif cmd_request.command_type == "look":
        status = "placeholder_kg_query"
        # TODO: Implement KG query based on context
        # Example: kg_client = Depends(get_kg_client_dependency)
        # description = await kg_client.describe_location(cmd_request.context.get('location_id'))
        response_message = "You look around the area. (Look command not fully implemented)"
        logger.info("Processed 'look' command (placeholder).")

    # --- End Placeholder ---


    # Return the final response object
    return CommandResponse(
        status=status,
        message=response_message,
        details=details
    )