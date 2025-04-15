# context_engine/api/main.py

import logging
import os
from typing import Optional
from fastapi import FastAPI, HTTPException, Request # Ensure Request is imported
from contextlib import asynccontextmanager

# Import API schemas and routers
from .schemas import HealthResponse # Base schemas
# Import endpoint routers
from .endpoints import command # Existing command router
from .endpoints import kg_inspector # --- Import the new KG router ---

# Import engine components needed for initialization and state management
from ..config_loader import load_config, EngineSettings # EngineSettings might be needed explicitly later
# Import the main Engine class - This is the central piece now
from ..core.engine import Engine

# Get a logger for this module
# Logging setup is handled by the first call to load_config() inside Engine init or lifespan
logger = logging.getLogger(__name__)


# --- Lifespan Management for Shared Resources ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manages lifecycle events for the FastAPI application. Initializes the
    Core Engine (which now starts the SimLoop) and stops it on shutdown.
    """
    # Use print for initial message as logging might not be fully configured yet
    print(f"INFO:     Starting Context-Engine API lifespan... (PID: {os.getpid()})") # Added PID for clarity if multiple workers run
    logger.info("Loading configuration and initializing Engine...")
    engine_instance: Optional[Engine] = None

    try:
        # Engine() init creates components and loads config (incl. logging setup)
        engine_instance = Engine()
        app.state.engine = engine_instance # Store engine instance in app state

        # Engine.start() now loads scenario, starts EventBus, AgentManager, AND SimulationLoop
        # Make scenario name potentially configurable later
        scenario_to_load = "simple_adventure"
        logger.info(f"Starting engine and loading scenario '{scenario_to_load}' for API...")
        await engine_instance.start(scenario_name=scenario_to_load) # This now starts the loop too

        # Check if started correctly (optional but recommended)
        if not engine_instance._is_running:
            logger.error("Engine failed to set its running flag during API lifespan setup.")
            # Decide how to handle - maybe raise error to stop API startup?
            # raise RuntimeError("Engine failed to start required components")
        if not engine_instance.simulation_loop._is_running:
             logger.warning("Simulation Loop did not start automatically during API lifespan setup.")
             # Depending on requirements, this might be an error or just a warning

        logger.info("Core Engine initialized, scenario loaded, simulation loop should be running.")

    except Exception as e:
         # Ensure logging is available for this critical error
         if not logger.handlers: logging.basicConfig(level=logging.ERROR)
         logger.exception(f"FATAL: Failed to initialize Engine during API startup: {e}")
         # Attempt cleanup if partial init happened
         if engine_instance and hasattr(engine_instance, 'stop'): # Check if stop method exists
              try:
                  await engine_instance.stop()
              except Exception as stop_e:
                   logger.error(f"Error during cleanup after startup failure: {stop_e}")
         # Raise error to prevent FastAPI starting with broken state
         raise RuntimeError(f"Failed to initialize Core Engine for API: {e}") from e

    # --- Lifespan yield ---
    # Application runs here
    yield
    # --- End Lifespan yield ---

    # --- Code to run on shutdown ---
    logger.info("Shutting down Engine and resources...")
    print("INFO:     Closing Context-Engine API lifespan...")
    engine_to_stop: Optional[Engine] = getattr(app.state, 'engine', None)
    if engine_to_stop:
        try:
            # Engine.stop() now stops SimLoop, AgentManager, EventBus, etc.
            await engine_to_stop.stop()
            logger.info("Engine stop() method completed successfully.")
        except Exception as e:
            logger.exception(f"Error during Engine stop() from API lifespan: {e}")
    else:
        logger.warning("Engine instance not found in app state during API shutdown.")
    logger.info("Context-Engine API lifespan finished.")


# --- FastAPI App Instantiation ---
# Create FastAPI app instance, passing the lifespan manager
app = FastAPI(
    title="Context-Engine API",
    description="API for interacting with the Context-Engine for KG+LLM experiments.",
    version="0.1.0", # Should ideally match pyproject.toml version
    lifespan=lifespan # Register the lifespan context manager
)

# --- API Endpoints ---

@app.get("/health", response_model=HealthResponse, tags=["Status"])
async def health_check(request: Request):
    """
    Check API server status and core Engine initialization & running state.
    """
    engine: Optional[Engine] = getattr(request.app.state, 'engine', None)
    status_detail = "Engine not initialized"
    status_code = 503 # Service Unavailable

    if engine:
        if engine._is_running:
            sim_running = getattr(engine.simulation_loop, '_is_running', False)
            status_detail = f"OK: Engine Initialized and Running (SimLoop Running: {sim_running})"
            status_code = 200 # OK
        else:
             status_detail = "OK: Engine Initialized but Not Running"
             # Status code could be 200 or maybe 503 depending on whether this state is expected
             status_code = 200 # Let's treat initialized but not running as OK for now

    if status_code == 503:
         raise HTTPException(status_code=status_code, detail=status_detail)
    else:
         return HealthResponse(status=status_detail)


# --- Include Routers ---
# Add routers from endpoint modules with prefixes
app.include_router(command.router, prefix="/api/v1", tags=["Commands"])
app.include_router(kg_inspector.router, prefix="/api/v1", tags=["Knowledge Graph"]) # Added KG router
# Add other routers here later (e.g., simulation, agents, scenarios)
# app.include_router(simulation_state.router, prefix="/api/v1", tags=["Simulation"])
# app.include_router(scenario_manager.router, prefix="/api/v1", tags=["Scenarios"])


# --- Main Execution Block (for running directly with uvicorn) ---
# This allows running the API server using `python -m context_engine.api.main`
if __name__ == "__main__":
    import uvicorn
    import os # Import os for PID logging in lifespan

    # Load configuration primarily to get settings needed by uvicorn itself (like log level)
    # The Engine instance will load its own config when created in the lifespan
    # Logging setup should be handled by the first call to load_config() inside Engine init
    log_level = "info" # Default uvicorn log level
    try:
        # Use force_reload=False here, don't need to bypass cache just for uvicorn config
        settings = load_config()
        log_level = settings.log_level.lower()
        print(f"Uvicorn log level set to: {log_level}")
    except Exception as e:
        # Use basic logging if config fails before engine init
        logging.basicConfig(level=log_level.upper())
        logging.error(f"Failed to load settings for Uvicorn config, using default log level '{log_level}'. Error: {e}")

    # Run uvicorn programmatically
    uvicorn.run(
        "context_engine.api.main:app", # The import string for the FastAPI app object
        host="127.0.0.1",              # Listen only on localhost
        port=8000,                     # Standard development port
        reload=True,                   # Enable auto-reload on code changes (requires 'watchfiles')
        log_level=log_level            # Set uvicorn's logging level from config
    )