# context_engine/api/main.py

import logging
from typing import Optional
from fastapi import FastAPI, HTTPException, Request # Ensure Request is imported if needed by dependencies later
from contextlib import asynccontextmanager

# Import API schemas and routers
from .schemas import HealthResponse
from .endpoints import command # Import the command router

# Import engine components needed for initialization and state management
from ..config_loader import load_config, EngineSettings # EngineSettings might be needed if passed explicitly
from ..llm.base import BaseLLMClient # Needed for type hinting in shutdown
# Note: Specific clients (OllamaClient etc.) are typically only needed inside Engine's init logic now
# from ..llm.clients.ollama import OllamaClient
# Import the main Engine class - This is the central piece now
from ..core.engine import Engine

# Get a logger for this module
logger = logging.getLogger(__name__)

# --- Shared Application State will be stored directly in app.state ---
# No global app_state dictionary needed here anymore. FastAPI's app.state is used.


# --- Lifespan Management for Shared Resources ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manages lifecycle events for the FastAPI application using async context manager.
    Initializes the Core Engine instance on startup, stores it in app.state.engine,
    and calls the engine's stop method on shutdown.
    """
    print("INFO:     Starting Context-Engine API lifespan...") # Initial print before logging might be fully configured by load_config
    logger.info("Loading configuration and initializing Engine...")

    # Initialize the state attribute on the app object if it doesn't exist
    # FastAPI creates app.state automatically, but being explicit can help clarity
    # setattr(app.state, 'engine', None) # Or just rely on setting it below

    engine_instance: Optional[Engine] = None # Define variable scope
    try:
        # Initialize the *single* Engine instance for the application lifetime
        # The Engine's __init__ handles loading config, KG, LLM initialization
        engine_instance = Engine() # Engine() calls load_config() internally now

        # Start essential background tasks managed by the engine, like the event bus
        # Assuming engine.start() primarily starts background processing now, not the main simulation loop
        await engine_instance.start() # Start event bus etc. (Scenario loading is separate)

        # Store the initialized engine instance in FastAPI's state
        app.state.engine = engine_instance
        logger.info("Core Engine initialized and ready.")

        # --- Optional: Load a default scenario on startup ---
        # default_scenario = engine_instance.settings.default_scenario # Requires adding default_scenario to EngineSettings
        # if default_scenario:
        #     logger.info(f"Loading default scenario '{default_scenario}' on startup...")
        #     load_success = await engine_instance.load_scenario(default_scenario)
        #     if not load_success:
        #         logger.error(f"Failed to load default scenario '{default_scenario}'.")
        #         # Decide if this is fatal - perhaps raise an error or just warn
        # --- End Optional Default Scenario ---

    except Exception as e:
         # Log extensively if engine initialization fails, as the app is likely unusable
         logger.exception(f"FATAL: Failed to initialize Engine during startup: {e}")
         # Raise the error to prevent FastAPI from proceeding with a broken state
         raise RuntimeError("Failed to initialize Core Engine.") from e

    # --- Lifespan yield ---
    # Control is yielded back to FastAPI here; the application runs and serves requests
    yield
    # --- End Lifespan yield ---

    # --- Code to run on shutdown ---
    # This code executes after FastAPI receives a shutdown signal (e.g., Ctrl+C)
    logger.info("Shutting down Engine and resources...")
    print("INFO:     Closing Context-Engine API lifespan...")

    # Retrieve the engine instance from app.state
    engine_to_stop: Optional[Engine] = getattr(app.state, 'engine', None)
    if engine_to_stop:
        try:
            # Call the engine's stop method, which should handle shutting down
            # its components (LLM client, KG client, EventBus, etc.)
            await engine_to_stop.stop()
            logger.info("Engine stop() method completed.")
        except Exception as e:
            logger.exception(f"Error during Engine stop(): {e}")
    else:
        logger.warning("Engine instance not found in app state during shutdown.")

    logger.info("Context-Engine API lifespan finished.")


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
    Check if the API server is running and the core Engine is initialized.
    Returns 503 Service Unavailable if the engine is not ready.
    """
    engine = getattr(request.app.state, 'engine', None)
    # Check if engine exists and potentially if it's considered "running"
    if engine and engine._is_running: # Check internal flag set by engine.start()
        return HealthResponse(status="OK: Engine Initialized and Running")
    elif engine:
        return HealthResponse(status="OK: Engine Initialized but Not Running") # Or potentially an error state
    else:
        # Use 503 Service Unavailable if engine isn't initialized during startup
        raise HTTPException(status_code=503, detail="Engine not available or not initialized")


# Include routers from endpoint modules
# This imports the router defined in context_engine/api/endpoints/command.py
app.include_router(command.router, prefix="/api/v1", tags=["Commands"])
# Add other routers here later (e.g., for state inspection, scenario management)


# --- Dependency Function Definitions are now in dependencies.py ---
# Ensure dependencies.py imports Engine and uses request.app.state.engine


# --- Main Execution Block (for running directly with uvicorn) ---
# This allows running the API server directly using `python context_engine/api/main.py`
if __name__ == "__main__":
    import uvicorn

    # Load configuration primarily to get settings needed by uvicorn itself (like log level)
    # The Engine instance will load its own config when created in the lifespan
    # Logging setup should be handled by the first call to load_config() inside Engine init
    try:
        settings = load_config() # Ensures logging is configured before uvicorn starts potentially logging
        log_level = settings.log_level.lower()
    except Exception:
        log_level = "info" # Fallback log level if config fails early
        logging.basicConfig(level=log_level.upper()) # Basic fallback logging
        logger.error("Failed to load settings for Uvicorn config, using default log level 'info'.")


    # Run uvicorn programmatically
    uvicorn.run(
        "context_engine.api.main:app", # The import string for the FastAPI app object
        host="127.0.0.1",              # Listen only on localhost
        port=8000,                     # Standard development port
        reload=True,                   # Enable auto-reload on code changes (requires 'watchfiles')
        log_level=log_level            # Set uvicorn's logging level from config
    )