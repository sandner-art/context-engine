# context_engine/api/endpoints/scenario_manager.py

import logging
from fastapi import APIRouter, Depends, HTTPException, Path as FastApiPath # Use FastApiPath alias
from pathlib import Path # For checking scenario existence if needed

# Import Engine and dependency
from ...core.engine import Engine
from ..dependencies import get_engine_dependency

# Import Schemas
from ..schemas import ScenarioLoadResponse # Add CurrentScenarioResponse later if needed

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/scenarios/load/{scenario_name}", response_model=ScenarioLoadResponse, tags=["Scenarios"])
async def load_scenario_endpoint(
    scenario_name: str = FastApiPath(..., description="The name of the scenario directory under configured 'examples' path."),
    engine: Engine = Depends(get_engine_dependency)
):
    """
    Loads a new scenario into the engine. This currently clears the existing
    KG state and restarts the simulation components for the new scenario.
    Returns success status based on the engine's start/load operation.
    """
    logger.info(f"API Request: Load scenario '{scenario_name}'")

    # --- Optional: Check if scenario directory exists before attempting load ---
    scenario_dir_path = engine.settings.scenario_dir / scenario_name
    if not scenario_dir_path.is_dir():
         logger.error(f"Scenario directory not found at path: {scenario_dir_path}")
         raise HTTPException(status_code=404, detail=f"Scenario directory '{scenario_name}' not found.")
    scenario_file_path = scenario_dir_path / "scenario.yaml"
    if not scenario_file_path.is_file():
         logger.error(f"Scenario file 'scenario.yaml' not found in directory: {scenario_dir_path}")
         raise HTTPException(status_code=404, detail=f"Scenario file 'scenario.yaml' not found for scenario '{scenario_name}'.")
    # --- End Optional Check ---

    try:
        # Engine.start now returns boolean indicating success
        logger.info(f"Calling engine.start to load scenario '{scenario_name}'...")
        start_success = await engine.start(scenario_name=scenario_name)

        if start_success:
             # Check if scenario data was actually loaded into the engine state
             if engine.current_scenario_data and engine.current_scenario_data.get('scenario_id'):
                 loaded_id = engine.current_scenario_data.get('scenario_id', 'Unknown ID')
                 logger.info(f"Successfully started engine with scenario: {loaded_id}")
                 return ScenarioLoadResponse(
                     scenario_name=scenario_name,
                     success=True,
                     message=f"Scenario '{scenario_name}' loaded and engine restarted successfully."
                 )
             else:
                 logger.error(f"Engine started after load request for '{scenario_name}', but scenario data seems missing in engine state.")
                 return ScenarioLoadResponse(
                     scenario_name=scenario_name,
                     success=False, # Report failure if data isn't populated
                     error="Scenario load completed but internal data seems missing. Check logs."
                 )
        else:
             # If start failed (e.g., scenario file invalid), engine might not be running
             logger.error(f"engine.start reported failure for scenario '{scenario_name}'.")
             return ScenarioLoadResponse(
                scenario_name=scenario_name,
                success=False,
                error="Engine failed to start or load scenario correctly after load request. Check server logs."
            )

    except Exception as e:
        logger.exception(f"API Error loading scenario '{scenario_name}': {e}")
        # Return error response instead of raising HTTPException 500 directly
        return ScenarioLoadResponse(
             scenario_name=scenario_name,
             success=False,
             error=f"An unexpected error occurred during scenario load: {e}"
        )

# --- Add GET /scenarios/current later ---
# @router.get("/scenarios/current", ...)
# async def get_current_scenario(...) -> CurrentScenarioResponse: ...