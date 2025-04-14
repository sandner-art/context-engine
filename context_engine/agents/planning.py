# context_engine/agents/planning.py

import logging
import json # For parsing structured LLM output
from typing import Dict, Any, Optional

from context_engine.llm.base import BaseLLMClient, LLMResponse
from context_engine.llm.prompt_manager import PromptManager
from context_engine.config_loader import EngineSettings # Maybe needed for default settings

logger = logging.getLogger(__name__)

# Define a simple structure for planned actions
class PlannedAction:
    def __init__(self, action_type: str, parameters: Optional[Dict] = None, reasoning: Optional[str] = None):
        self.action_type = action_type.upper() # Standardize action type
        self.parameters = parameters or {}
        self.reasoning = reasoning

    def __repr__(self):
        return f"PlannedAction(type='{self.action_type}', params={self.parameters}, reasoning='{self.reasoning or ''}')"

# Placeholder action if LLM fails or gives bad output
FALLBACK_ACTION = PlannedAction(action_type="WAIT", reasoning="Default fallback action.")

async def plan_action_simple(
    settings: EngineSettings, # Pass settings if needed for LLM defaults
    llm_client: BaseLLMClient,
    prompt_manager: PromptManager,
    agent_id: str,
    perceived_context: Dict[str, Any]
) -> PlannedAction:
    """
    Uses the LLM to decide on the agent's next action based on context.
    (Simple placeholder version).
    """
    logger.debug(f"Planning action for agent '{agent_id}'...")
    if not perceived_context.get("agent"):
        logger.warning(f"Agent '{agent_id}' has no self data in context. Cannot plan.")
        return FALLBACK_ACTION

    # --- Prepare Prompt Context ---
    # Combine perceived context with agent goals etc. from the context dict
    prompt_context = perceived_context.copy()
    # Add any other relevant info needed by the prompt template
    # prompt_context["current_turn"] = current_turn # Example
    prompt_context["available_actions"] = ["WAIT", "SPEAK", "MOVE"] # Example limited actions

    template_name = "agent_reasoning_simple.j2" # Need to create this template

    try:
        prompt = prompt_manager.render(template_name, prompt_context)
        logger.debug(f"Rendered planning prompt for {agent_id}:\n---PROMPT START---\n{prompt}\n---PROMPT END---")
    except Exception as e:
        logger.exception(f"Failed to render planning prompt for agent {agent_id}: {e}")
        return FALLBACK_ACTION

    # --- Call LLM ---
    try:
        llm_response: LLMResponse = await llm_client.generate(
            prompt=prompt,
            model_name=settings.llm.default_model_name, # Use configured default
            temperature=settings.llm.default_temperature + 0.1, # Slightly higher temp for creativity?
            max_tokens=150 # Limit response size
            # Add stop sequences if the template uses specific JSON format markers
        )
        logger.debug(f"LLM Raw Response for {agent_id}: {llm_response.text}")

        # --- Parse LLM Response (Placeholder) ---
        # Expecting JSON output like: {"action": "SPEAK", "parameters": {"message": "Hello!"}, "reasoning": "..."}
        action_type = "UNKNOWN"
        parameters = {}
        reasoning = None
        try:
            # Attempt to parse JSON - This is fragile! Needs robust handling.
            # Look for JSON block in response (might be surrounded by text)
            json_start = llm_response.text.find('{')
            json_end = llm_response.text.rfind('}')
            if json_start != -1 and json_end != -1:
                json_str = llm_response.text[json_start:json_end+1]
                parsed_response = json.loads(json_str)
                action_type = parsed_response.get("action", "UNKNOWN")
                parameters = parsed_response.get("parameters", {})
                reasoning = parsed_response.get("reasoning")
                logger.info(f"Agent '{agent_id}' planned action: {action_type} with params {parameters}. Reasoning: {reasoning}")
                return PlannedAction(action_type, parameters, reasoning)
            else:
                logger.warning(f"Could not find valid JSON block in LLM response for {agent_id}. Response: {llm_response.text}")
                # Fallback: Try to interpret simple text response? Or just WAIT.
                return FALLBACK_ACTION

        except json.JSONDecodeError:
             logger.warning(f"Failed to parse JSON from LLM response for {agent_id}. Response: {llm_response.text}")
             return FALLBACK_ACTION
        except Exception as parse_e:
             logger.exception(f"Error parsing LLM response structure for {agent_id}: {parse_e}")
             return FALLBACK_ACTION

    except Exception as llm_e:
         logger.exception(f"LLM generation failed for agent {agent_id} planning: {llm_e}")
         return FALLBACK_ACTION