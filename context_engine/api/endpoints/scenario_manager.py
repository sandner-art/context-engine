# context_engine/api/endpoints/scenario_manager.py

import logging
from fastapi import APIRouter, Depends, HTTPException, Path as FastApiPath
from pathlib import Path
from typing import List # <<< Ensure List is imported >>>

# Import Engine and the CORRECT dependency for HTTP requests
from ...core.engine import Engine
from ..dependencies import get_engine_dependency_http

# Import Schemas
from ..schemas import ScenarioLoadResponse, CurrentScenarioResponse

logger = logging.getLogger(__name__)
router = APIRouter()

# <<< FUNCTION ADDED BACK >>>
@router.get("/scenarios/available", response_model=List[str], tags=["Scenarios"])
async def get_available_scenarios(
    engine: Engine = Depends(get_engine_dependency_http)
):
    """Lists the names of available scenario directories."""
    logger.debug("API Request: Get available scenarios")
    available_scenarios = []
    scenario_dir = engine.settings.scenario_dir
    if not scenario_dir.is_dir():
        logger.error(f"Configured scenario directory not found: {scenario_dir}")
        # Return empty list or raise error? Let's return empty for robustness.
        return [] # Or raise HTTPException(500, "Scenario directory not configured correctly.")

    try:
        for item in scenario_dir.iterdir():
            # Check if it's a directory AND contains a scenario.yaml file
            if item.is_dir() and (item / "scenario.yaml").is_file():
                available_scenarios.append(item.name)
        logger.info(f"Found available scenarios: {available_scenarios}")
        return sorted(available_scenarios) # Return sorted list
    except Exception as e:
        logger.exception(f"Error scanning scenario directory {scenario_dir}: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve available scenarios.")
# <<< END FUNCTION ADDED BACK >>>

# --- POST /scenarios/load/{scenario_name} ---
@router.post("/scenarios/load/{scenario_name}", response_model=ScenarioLoadResponse, tags=["Scenarios"])
async def load_scenario_endpoint(
    scenario_name: str = FastApiPath(..., description="The name of the scenario directory under configured 'examples' path."),
    engine: Engine = Depends(get_engine_dependency_http)
):
    # ... (rest of the function is unchanged) ...
    logger.info(f"API Request: Load scenario '{scenario_name}'")
    scenario_dir_path = engine.settings.scenario_dir / scenario_name
    if not scenario_dir_path.is_dir():
         logger.error(f"Scenario directory not found at path: {scenario_dir_path}")
         raise HTTPException(status_code=404, detail=f"Scenario directory '{scenario_name}' not found.")
    scenario_file_path = scenario_dir_path / "scenario.yaml"
    if not scenario_file_path.is_file():
         logger.error(f"Scenario file 'scenario.yaml' not found in directory: {scenario_dir_path}")
         raise HTTPException(status_code=404, detail=f"Scenario file 'scenario.yaml' not found for scenario '{scenario_name}'.")
    try:
        logger.info(f"Calling engine.start to load scenario '{scenario_name}'...")
        start_success = await engine.start(scenario_name=scenario_name)
        if start_success:
             if engine.current_scenario_data and engine.current_scenario_data.get('scenario_id'):
                 loaded_id = engine.current_scenario_data.get('scenario_id', scenario_name)
                 logger.info(f"Successfully started engine with scenario: {loaded_id}")
                 return ScenarioLoadResponse(
                     scenario_name=scenario_name, success=True,
                     message=f"Scenario '{scenario_name}' loaded and engine restarted successfully."
                 )
             else:
                 logger.error(f"Engine started after load request for '{scenario_name}', but scenario data seems missing.")
                 return ScenarioLoadResponse(
                     scenario_name=scenario_name, success=False,
                     error="Scenario load seemed successful but internal data is missing."
                 )
        else:
             logger.error(f"engine.start reported failure for scenario '{scenario_name}'.")
             return ScenarioLoadResponse(
                scenario_name=scenario_name, success=False,
                error="Engine failed to start or load scenario correctly."
            )
    except Exception as e:
        logger.exception(f"API Error during scenario load process for '{scenario_name}': {e}")
        return ScenarioLoadResponse(
             scenario_name=scenario_name, success=False,
             error=f"An unexpected server error occurred: {e}"
        )

# --- GET /scenarios/current ---
@router.get("/scenarios/current", response_model=CurrentScenarioResponse, tags=["Scenarios"])
async def get_current_scenario(
    engine: Engine = Depends(get_engine_dependency_http)
):
    # ... (rest of the function is unchanged) ...
    logger.debug("API Request: Get current scenario")
    if engine.current_scenario_data:
        scenario_id = engine.current_scenario_data.get("scenario_id", "Unknown")
        description = engine.current_scenario_data.get("description", "No description available.")
        return CurrentScenarioResponse(
            scenario_name=scenario_id, description=description
        )
    else:
        logger.info("Request for current scenario, but none is loaded.")
        return CurrentScenarioResponse(scenario_name=None, description="No scenario currently loaded.")