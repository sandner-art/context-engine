# context_engine/agents/planning.py

import logging
import json
import re # Import regular expressions
import time # Import time for passing to template
from typing import Dict, Any, Optional

from context_engine.llm.base import BaseLLMClient, LLMResponse
from context_engine.llm.prompt_manager import PromptManager
from context_engine.config_loader import EngineSettings
# Import action keys for validation
from context_engine.simulation.actions import ACTION_DISPATCHER

logger = logging.getLogger(__name__)

class PlannedAction:
    def __init__(self, action_type: str, parameters: Optional[Dict] = None, reasoning: Optional[str] = None):
        self.action_type = action_type.upper()
        self.parameters = parameters or {}
        self.reasoning = reasoning
    def __repr__(self):
        return f"PlannedAction(type='{self.action_type}', params={self.parameters}, reasoning='{self.reasoning or ''}')"

FALLBACK_ACTION = PlannedAction(action_type="WAIT", reasoning="Default fallback action.")

# Regex to find JSON block enclosed in ```json ... ```
# Handles potential variations in spacing and newlines
JSON_REGEX = re.compile(r"```json\s*(\{.*?\})\s*```", re.DOTALL | re.MULTILINE)

async def plan_action_simple(
    settings: EngineSettings,
    llm_client: BaseLLMClient,
    prompt_manager: PromptManager,
    agent_id: str,
    perceived_context: Dict[str, Any]
) -> PlannedAction:
    """
    Uses LLM to decide next action, with improved prompt and parsing.
    """
    logger.debug(f"Planning action for agent '{agent_id}'...")
    if not perceived_context.get("agent"):
        logger.warning(f"Agent '{agent_id}' has no self data. Cannot plan.")
        return FALLBACK_ACTION

    # --- Prepare Prompt Context ---
    prompt_context = perceived_context.copy()
    # Define available actions for the prompt
    available_actions = list(ACTION_DISPATCHER.keys()) # Get keys from dispatcher
    prompt_context["available_actions"] = available_actions
    # Add time module for template
    prompt_context["time"] = time

    template_name = "agent_reasoning_simple.j2"

    try:
        prompt = prompt_manager.render(template_name, prompt_context)
        # Log less verbosely by default, maybe only prompt keys or truncated version
        # logger.debug(f"Rendered planning prompt for {agent_id}:\n---PROMPT START---\n{prompt}\n---PROMPT END---")
        logger.debug(f"Rendered planning prompt for {agent_id} using template {template_name}.")
    except Exception as e:
        logger.exception(f"Failed to render planning prompt for agent {agent_id}: {e}")
        return FALLBACK_ACTION

    # --- Call LLM ---
    try:
        llm_response: LLMResponse = await llm_client.generate(
            prompt=prompt,
            model_name=settings.llm.default_model_name,
            temperature=settings.llm.default_temperature, # Reset temp? Needs tuning.
            max_tokens=200 # Increase slightly for JSON + reasoning
            # Add relevant stop sequences if needed, e.g., "```"
            # stop_sequences=["```"] # Example
        )
        raw_text = llm_response.text.strip()
        logger.debug(f"LLM Raw Response for {agent_id}: {raw_text}")

        # --- Parse LLM Response (Improved) ---
        parsed_action = None
        match = JSON_REGEX.search(raw_text) # Try to find JSON block using regex

        if match:
            json_str = match.group(1) # Extract the content within {}
            try:
                parsed_data = json.loads(json_str)
                action_type = parsed_data.get("action", "").upper() # Standardize
                parameters = parsed_data.get("parameters", {})
                reasoning = parsed_data.get("reasoning")

                # --- Validate Action ---
                if action_type in ACTION_DISPATCHER:
                    # Parsed successfully and action is valid
                    parsed_action = PlannedAction(action_type, parameters, reasoning)
                    logger.info(f"Agent '{agent_id}' planned VALID action: {action_type} with params {parameters}. Reasoning: {reasoning}")
                else:
                    # JSON parsed, but action type is unknown/invalid
                    logger.warning(f"Agent '{agent_id}' planned UNKNOWN action type '{action_type}'. Falling back to WAIT.")
                    parsed_action = FALLBACK_ACTION # Fallback if action invalid
            except json.JSONDecodeError:
                 logger.warning(f"Failed to parse JSON from extracted block for {agent_id}. JSON String: '{json_str}'. Falling back to WAIT.")
                 parsed_action = FALLBACK_ACTION
            except Exception as parse_e:
                 logger.exception(f"Error processing parsed JSON structure for {agent_id}: {parse_e}. Falling back to WAIT.")
                 parsed_action = FALLBACK_ACTION
        else:
             # Regex did not find the ```json ... ``` block
             logger.warning(f"Could not find valid JSON block (```json ... ```) in LLM response for {agent_id}. Falling back to WAIT. Response: {raw_text}")
             parsed_action = FALLBACK_ACTION

        return parsed_action

    except Exception as llm_e:
         logger.exception(f"LLM generation failed for agent {agent_id} planning: {llm_e}")
         return FALLBACK_ACTION