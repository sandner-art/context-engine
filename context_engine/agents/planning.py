# context_engine/agents/planning.py

import logging
import json # For parsing structured LLM output
import re # Import regular expressions
import time # Import time for passing to template context
from typing import Dict, Any, Optional
import httpx # <--- ADDED THIS IMPORT

# Import necessary components from the project
from context_engine.llm.base import BaseLLMClient, LLMResponse
from context_engine.llm.prompt_manager import PromptManager
from context_engine.config_loader import EngineSettings
# Import action keys for validation
from context_engine.simulation.actions import ACTION_DISPATCHER

# Get a logger for this module
logger = logging.getLogger(__name__)

# Define the structure for a planned action
class PlannedAction:
    """Represents an action planned by an agent."""
    def __init__(self, action_type: str, parameters: Optional[Dict] = None, reasoning: Optional[str] = None):
        # Standardize action type to uppercase for consistent lookup
        self.action_type = action_type.upper()
        self.parameters = parameters or {} # Ensure parameters is always a dict
        self.reasoning = reasoning

    def __repr__(self):
        # Provide a clear string representation for logging
        return (f"PlannedAction(type='{self.action_type}', "
                f"params={self.parameters}, "
                f"reasoning='{self.reasoning or 'N/A'}')")

# Define a default fallback action if planning fails
FALLBACK_ACTION = PlannedAction(action_type="WAIT", reasoning="Default fallback action due to planning failure.")

# Regex to find JSON block enclosed in ```json ... ```
# Handles potential variations in spacing and newlines before/after/within the block
# Captures the content inside the outermost curly braces {}
JSON_REGEX = re.compile(r"```json\s*(\{.*?\})\s*```", re.DOTALL | re.MULTILINE)

async def plan_action_simple(
    settings: EngineSettings,
    llm_client: BaseLLMClient,
    prompt_manager: PromptManager,
    agent_id: str, # Changed type hint to str for consistency if NodeID causes issues
    perceived_context: Dict[str, Any]
) -> PlannedAction:
    """
    Uses the LLM to decide on the agent's next action based on context.

    1. Retrieves agent and location data from the perceived context.
    2. Prepares context for the Jinja2 prompt template, including available actions and time.
    3. Renders the planning prompt using PromptManager.
    4. Calls the LLM (via llm_client) with the rendered prompt.
    5. Attempts to parse JSON from the LLM response:
        a. Tries direct json.loads() on the raw response.
        b. If (a) fails, tries regex to find a ```json ... ``` block and parse its content.
    6. Validates the parsed action type against available actions (ACTION_DISPATCHER).
    7. Returns a PlannedAction object or FALLBACK_ACTION if any step fails.

    Args:
        settings: The engine configuration settings.
        llm_client: The initialized LLM client instance.
        prompt_manager: The initialized PromptManager instance.
        agent_id: The ID of the agent for whom the plan is being made.
        perceived_context: The dictionary containing perceived information (agent data, location, memories, etc.).

    Returns:
        A PlannedAction object representing the decided action, or FALLBACK_ACTION on failure.
    """
    logger.debug(f"Planning action for agent '{agent_id}'...")

    # --- Pre-computation Checks ---
    if not perceived_context.get("agent"):
        logger.warning(f"Agent '{agent_id}' perception context missing 'agent' data. Cannot plan.")
        return FALLBACK_ACTION
    if not prompt_manager:
        logger.error(f"PromptManager not available for agent '{agent_id}' planning.")
        return FALLBACK_ACTION

    # --- Prepare Prompt Context ---
    prompt_context = perceived_context.copy()
    available_actions = list(ACTION_DISPATCHER.keys())
    prompt_context["available_actions"] = available_actions
    prompt_context["time"] = time
    template_name = "agent_reasoning_simple.j2"

    # --- Render Prompt ---
    try:
        prompt = prompt_manager.render(template_name, prompt_context)
        logger.debug(f"Rendered planning prompt for {agent_id} using template {template_name}.")
        # logger.debug(f"Full Prompt for {agent_id}:\n{prompt}") # Uncomment for intense debugging
    except Exception as e:
        logger.exception(f"Failed to render planning prompt '{template_name}' for agent {agent_id}: {e}")
        return FALLBACK_ACTION

    # --- Call LLM ---
    try:
        llm_response: LLMResponse = await llm_client.generate(
            prompt=prompt,
            model_name=settings.llm.default_model_name,
            temperature=settings.llm.default_temperature,
            max_tokens=250,
            stop_sequences=["```"] # Still useful to potentially stop runaway generation
        )
        raw_text = llm_response.text.strip()
        logger.debug(f"LLM Raw Response for {agent_id}: {raw_text}")

        # --- Parse LLM Response (Flexible Approach) ---
        parsed_action: PlannedAction = FALLBACK_ACTION # Default to fallback
        parsed_data: Optional[Dict] = None # Variable to hold successfully parsed JSON dict

        # --- Attempt 1: Direct JSON loading ---
        try:
            direct_parsed_data = json.loads(raw_text)
            if isinstance(direct_parsed_data, dict):
                parsed_data = direct_parsed_data # Success!
                logger.debug(f"Successfully parsed JSON directly from raw LLM response for {agent_id}.")
            else:
                logger.debug(f"Raw response for {agent_id} loaded as JSON but wasn't a dict ({type(direct_parsed_data)}). Trying regex.")

        except json.JSONDecodeError:
            logger.debug(f"Raw response for {agent_id} is not valid JSON. Trying regex for code block.")
            # --- Attempt 2: Regex for ```json block ---
            match = JSON_REGEX.search(raw_text)
            if match:
                json_str = match.group(1)
                logger.debug(f"Extracted JSON string via regex for {agent_id}: {json_str}")
                try:
                    regex_parsed_data = json.loads(json_str)
                    if isinstance(regex_parsed_data, dict):
                        parsed_data = regex_parsed_data # Success via regex!
                        logger.debug(f"Successfully parsed JSON via regex for {agent_id}.")
                    else:
                        logger.warning(f"Parsed JSON via regex for {agent_id} is not a dictionary: {type(regex_parsed_data)}. Falling back to WAIT.")
                except json.JSONDecodeError:
                    logger.warning(f"Failed to parse JSON from extracted regex block for {agent_id}. JSON String: '{json_str}'. Falling back to WAIT.")
                except Exception as parse_e:
                    # Catch other errors during processing of the parsed data from regex
                    logger.exception(f"Error processing parsed JSON structure (from regex) for {agent_id}: {parse_e}. Falling back to WAIT.")
            else:
                # Regex didn't find the block either
                logger.warning(f"Could not find JSON block via direct parse or regex in LLM response for {agent_id}. Falling back to WAIT. Raw Response: {raw_text}")

        # --- Process the parsed_data if it was successfully populated ---
        if parsed_data:
            action_type = parsed_data.get("action", "").upper() # Get action, uppercase
            parameters = parsed_data.get("parameters", {}) or {} # Get params, ensure dict
            reasoning = parsed_data.get("reasoning")

            # --- Validate Action Type ---
            if action_type in ACTION_DISPATCHER:
                # Action type is valid and known
                # TODO: Add more specific parameter validation here based on action_type
                # e.g., check if 'direction' exists and is valid for MOVE
                # e.g., if action_type == "MOVE":
                #           if "direction" not in parameters: ... log warning, potentially fallback ...
                #           elif parameters["direction"] not in perceived_context.get("location", {}).get("exits", {}): ... log warning ...
                parsed_action = PlannedAction(action_type, parameters, reasoning)
                logger.info(f"Agent '{agent_id}' planned VALID action: {action_type} with params {parameters}.")
            else:
                # Action type parsed but not found in our dispatcher
                logger.warning(f"Agent '{agent_id}' planned UNKNOWN/INVALID action type '{action_type}'. Falling back to WAIT.")
                # Keep parsed_action as FALLBACK_ACTION (already default)
        else:
            # No valid JSON data found by either method
            # Keep parsed_action as FALLBACK_ACTION (already default)
            logger.debug(f"No valid JSON dictionary found for agent {agent_id}, falling back to WAIT.")
            # Previous warnings about parsing failures were already logged

        # Return the successfully parsed/validated action or the fallback
        return parsed_action

    except httpx.RequestError as http_e:
        # Catch HTTP errors specifically if llm_client uses httpx
        logger.error(f"HTTP request failed during LLM call for {agent_id}: {http_e}")
        return FALLBACK_ACTION
    except Exception as llm_e:
        # Catch any other errors during the LLM generate call itself or subsequent processing
        logger.exception(f"LLM generation call or initial processing failed for agent {agent_id} planning: {llm_e}")
        return FALLBACK_ACTION # Return fallback if LLM call or initial handling fails