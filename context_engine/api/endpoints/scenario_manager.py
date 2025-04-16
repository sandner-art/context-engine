# context_engine/api/endpoints/scenario_manager.py

import logging
from fastapi import APIRouter, Depends, HTTPException, Path as FastApiPath # Use FastApiPath alias
from pathlib import Path # For checking scenario existence if needed

# Import Engine and dependency
from ...core.engine import Engine
from ..dependencies import get_engine_dependency

# Import Schemas
from ..schemas import ScenarioLoadResponse, CurrentScenarioResponse # Import response models

logger = logging.getLogger(__name__)
router = APIRouter() # Define the router for this module

# --- POST /scenarios/load/{scenario_name} ---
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

    # Optional: Check if scenario directory/file exists before attempting load
    scenario_dir_path = engine.settings.scenario_dir / scenario_name
    if not scenario_dir_path.is_dir():
         logger.error(f"Scenario directory not found at path: {scenario_dir_path}")
         raise HTTPException(status_code=404, detail=f"Scenario directory '{scenario_name}' not found.")
    scenario_file_path = scenario_dir_path / "scenario.yaml"
    if not scenario_file_path.is_file():
         logger.error(f"Scenario file 'scenario.yaml' not found in directory: {scenario_dir_path}")
         raise HTTPException(status_code=404, detail=f"Scenario file 'scenario.yaml' not found for scenario '{scenario_name}'.")

    try:
        # Engine.start handles stopping previous run, clearing KG, loading, and restarting
        logger.info(f"Calling engine.start to load scenario '{scenario_name}'...")
        start_success = await engine.start(scenario_name=scenario_name) # engine.start returns boolean

        if start_success:
             # Verify scenario data was populated in the engine state
             if engine.current_scenario_data and engine.current_scenario_data.get('scenario_id'):
                 loaded_id = engine.current_scenario_data.get('scenario_id', scenario_name) # Use ID or fallback to name
                 logger.info(f"Successfully started engine with scenario: {loaded_id}")
                 return ScenarioLoadResponse(
                     scenario_name=scenario_name, # Return the requested name
                     success=True,
                     message=f"Scenario '{scenario_name}' loaded and engine restarted successfully."
                 )
             else:
                 # This case indicates an internal issue if start reported success but data is missing
                 logger.error(f"Engine started after load request for '{scenario_name}', but scenario data seems missing in engine state.")
                 return ScenarioLoadResponse(
                     scenario_name=scenario_name,
                     success=False,
                     error="Scenario load seemed successful but internal data is missing. Check logs."
                 )
        else:
             # engine.start returned False, indicating load/start failure
             logger.error(f"engine.start reported failure for scenario '{scenario_name}'.")
             return ScenarioLoadResponse(
                scenario_name=scenario_name,
                success=False,
                error="Engine failed to start or load scenario correctly after load request. Check server logs."
            )

    except Exception as e:
        logger.exception(f"API Error during scenario load process for '{scenario_name}': {e}")
        # Return a generic error response
        return ScenarioLoadResponse(
             scenario_name=scenario_name,
             success=False,
             error=f"An unexpected server error occurred during scenario load: {e}"
        )


# --- GET /scenarios/current ---
@router.get("/scenarios/current", response_model=CurrentScenarioResponse, tags=["Scenarios"])
async def get_current_scenario(
    engine: Engine = Depends(get_engine_dependency)
):
    """Get details about the currently loaded scenario."""
    logger.debug("API Request: Get current scenario")
    if engine.current_scenario_data:
        # Extract details from the raw scenario data dictionary stored in the engine
        # Use .get() with defaults for safety
        scenario_id = engine.current_scenario_data.get("scenario_id", "Unknown")
        description = engine.current_scenario_data.get("description", "No description available.")
        return CurrentScenarioResponse(
            scenario_name=scenario_id, # Use the ID from the file
            description=description
        )
    else:
        # Handle case where no scenario is loaded (e.g., initial startup failed)
        logger.info("Request for current scenario, but none is loaded.")
        return CurrentScenarioResponse(scenario_name=None, description="No scenario currently loaded.")