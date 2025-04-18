# context_engine/api/main.py

import logging
import os
from typing import Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.routing import APIRouter
from contextlib import asynccontextmanager
from pathlib import Path
import asyncio # Import asyncio for sleep

# Import API schemas and routers
from .schemas import HealthResponse
from .endpoints import command
from .endpoints import kg_inspector
from .endpoints import simulation_state
from .endpoints import scenario_manager
from .endpoints import streaming # Import streaming endpoint router
from .endpoints import scenario_manager # .endpoints.scenario_manager

# Import engine components, logger, Engine class as before...
from ..config_loader import load_config, EngineSettings
from ..core.engine import Engine
# Import WebSocket listener start/stop functions and status check
from .endpoints.streaming import start_event_listener, stop_event_listener, get_listener_task_status # <--- Updated import

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# --- Lifespan ---
@asynccontextmanager
async def lifespan(app: FastAPI):
     """ Manages engine startup (incl. initial scenario) and shutdown. """
     print(f"INFO:     Starting Context-Engine API lifespan... (PID: {os.getpid()})")
     logger.info("Loading configuration and initializing Engine...")
     engine_instance: Optional[Engine] = None
     listener_started_successfully = False # Flag to track listener start
     try:
         # --- Engine Init ---
         engine_instance = Engine()
         app.state.engine = engine_instance
         initial_scenario_to_load = "simple_adventure"
         logger.info(f"Starting engine and loading initial scenario '{initial_scenario_to_load}' for API...")
         start_success = await engine_instance.start(scenario_name=initial_scenario_to_load)

         if not start_success:
              logger.error("Engine.start() failed during lifespan startup. Aborting.")
              # Clean up partially initialized engine if necessary
              if engine_instance: await engine_instance.stop() # Attempt stop even if start failed partially
              raise RuntimeError("Engine failed to start during lifespan setup.")

         # --- Start EventBus Processing Loop THEN WebSocket Listener ---
         if engine_instance.event_bus:
             # --- Start EventBus main processing loop ---
             logger.info("Attempting to start EventBus processing loop...")
             if hasattr(engine_instance.event_bus, 'start') and callable(engine_instance.event_bus.start):
                 await engine_instance.event_bus.start()
                 logger.info("EventBus processing loop started.")
             else:
                 logger.error("Engine's event_bus object missing 'start' method.")
                 raise RuntimeError("EventBus processing loop cannot be started.")

             # --- Start WebSocket Event Listener Task ---
             logger.info("Attempting to start WebSocket event listener task...")
             try:
                 await start_event_listener(engine_instance.event_bus)
                 # <<< ADDED: Check task status immediately after start attempt >>>
                 logger.info("Waiting briefly after listener start attempt...")
                 await asyncio.sleep(0.1) # Give a slightly longer moment for task to potentially fail
                 listener_status = get_listener_task_status() # Use helper function
                 logger.info(f"Checked listener task status after start attempt: {listener_status}")
                 if listener_status == "running":
                      listener_started_successfully = True
                      logger.info("WebSocket event listener task appears to be running after start.")
                 else:
                      logger.error(f"WebSocket event listener task FAILED to start or stay running. Status: {listener_status}")
                      # Raise an error here to halt startup clearly
                      raise RuntimeError(f"WebSocket listener task failed to start (Status: {listener_status}).")

             except Exception as listener_start_e:
                 logger.exception("FATAL: Exception occurred during start_event_listener call or status check.")
                 # Raise error to halt startup
                 raise RuntimeError("Failed to initiate or verify WebSocket listener task.") from listener_start_e
             # --- End Listener Start block ---

         else:
             logger.error("Event bus not available, cannot start EventBus loop or WebSocket listener.")
             raise RuntimeError("EventBus not available during lifespan setup.")
         # --- End EventBus Start ---

         # --- Final Checks ---
         if not engine_instance._is_running: logger.error("Engine failed to set running flag after start.") # Changed to Error
         if not engine_instance.simulation_loop._is_running: logger.warning("Sim Loop did not report as running after start.")
         logger.info("Core Engine initialized, initial scenario loaded, simulation loop should be running.")

     except Exception as e:
         # Catch all exceptions during setup
         if not logger.handlers: logging.basicConfig(level=logging.ERROR) # Fallback logging if setup failed early
         logger.exception(f"FATAL: Failed during API startup lifespan: {e}")
         # Attempt cleanup even on startup failure
         if engine_instance and hasattr(engine_instance, 'stop'):
              try:
                  logger.info("Attempting engine cleanup after startup failure...")
                  await engine_instance.stop()
              except Exception as stop_e: logger.error(f"Error during engine cleanup after startup failure: {stop_e}")
         try:
              logger.info("Attempting listener cleanup after startup failure...")
              await stop_event_listener() # Attempt listener cleanup too
         except Exception as listener_stop_e: logger.error(f"Error during listener cleanup after startup failure: {listener_stop_e}")
         # Re-raise the original error to prevent FastAPI from starting normally
         raise RuntimeError(f"Failed to initialize application during lifespan: {e}") from e

     # --- Yield Control to Application ---
     # Yield only if everything succeeded, especially the listener
     if not listener_started_successfully:
          # This case should ideally be caught by exceptions above, but as a safeguard:
          logger.error("Lifespan: WebSocket listener did not start successfully. Aborting yield.")
          # Attempt cleanup even if yield doesn't happen
          if engine_instance: await engine_instance.stop()
          await stop_event_listener()
          raise RuntimeError("WebSocket listener failed during startup (Post-check).")

     logger.info("Lifespan setup complete, yielding control to application.")
     yield # <<< Application runs here >>>

     # --- Shutdown ---
     logger.info("Shutting down Engine and resources...")
     print("INFO:     Closing Context-Engine API lifespan...")
     # Stop listener before stopping the engine/eventbus
     await stop_event_listener()
     engine_to_stop: Optional[Engine] = getattr(app.state, 'engine', None)
     if engine_to_stop:
         try:
             await engine_to_stop.stop()
             logger.info("Engine stop() method completed successfully.")
         except Exception as e:
             logger.exception(f"Error during Engine stop() from API lifespan: {e}")
     else:
         logger.warning("Engine instance not found in app state during API shutdown.")
     logger.info("Context-Engine API lifespan finished.")


# --- FastAPI App Instantiation ---
app = FastAPI(
     title="Context-Engine API",
     description="API for interacting with the Context-Engine.",
     version="0.1.0",
     lifespan=lifespan # Register the lifespan context manager
)

# --- Configure Templates and Static Files ---
# Ensure paths are correct
ui_base_path = PROJECT_ROOT / "interfaces" / "web_basic"
templates_path = ui_base_path / "templates"
static_path = ui_base_path / "static"

# Add checks and logging for paths
if not templates_path.is_dir():
     logger.error(f"Templates directory not found: {templates_path}")
     # Consider raising an error or exiting if UI is critical
if not static_path.is_dir():
     logger.error(f"Static files directory not found: {static_path}")
     # Consider raising an error or exiting

templates = Jinja2Templates(directory=str(templates_path))
try:
    app.mount("/static", StaticFiles(directory=str(static_path)), name="static")
    logger.info(f"Mounted static files from: {static_path}")
except RuntimeError as mount_err:
     logger.error(f"Failed to mount static directory '{static_path}'. Ensure it exists. Error: {mount_err}")
     # Decide how to handle this - exit? proceed without UI?

# --- API Endpoints ---
@app.get("/", include_in_schema=False)
async def read_root(request: Request): # Root UI endpoint
    template_file = templates_path / "index.html";
    if not template_file.is_file():
        logger.error(f"UI template 'index.html' not found at {template_file}")
        raise HTTPException(status_code=500, detail="UI template not found.")
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/health", response_model=HealthResponse, tags=["Status"])
async def health_check(request: Request): # Health check
     engine: Optional[Engine] = getattr(request.app.state, 'engine', None)
     status_detail = "Engine not initialized"
     status_code = 503 # Service Unavailable

     if engine:
         engine_running = getattr(engine, '_is_running', False)
         sim_loop_running = getattr(engine.simulation_loop, '_is_running', False) if engine.simulation_loop else False
         listener_status = get_listener_task_status() # Check listener status

         if engine_running and sim_loop_running and listener_status == "running":
              status_detail = f"OK: Engine Initialized and Running (SimLoop Running: {sim_loop_running}, Listener: {listener_status})"
              status_code = 200 # OK
         elif engine_running: # Engine started but maybe sim or listener isn't fully up
              status_detail = f"WARN: Engine Initialized. Running: {engine_running}, SimLoop: {sim_loop_running}, Listener: {listener_status}"
              status_code = 200 # Still OK, but with warning details
         else: # Engine exists but isn't running
              status_detail = f"OK: Engine Initialized but Not Running (Listener: {listener_status})"
              status_code = 200 # OK, just not started

     # Raise HTTPException only for critical failures (engine not initialized)
     if status_code == 503:
          raise HTTPException(status_code=status_code, detail=status_detail)
     else:
          return HealthResponse(status=status_detail)


# --- Include API Routers ---
api_router = APIRouter(prefix="/api/v1")
api_router.include_router(command.router, tags=["Commands"])
api_router.include_router(kg_inspector.router, tags=["Knowledge Graph"])
api_router.include_router(simulation_state.router) # Tags defined in sim router
api_router.include_router(scenario_manager.router) # Tags defined in scenario router

app.include_router(api_router)
app.include_router(streaming.router) # WebSocket Router


# --- Main Execution Block ---
if __name__ == "__main__":
    import uvicorn
    log_level = "info" # Default log level for uvicorn itself
    try:
        # Load config primarily to get the log level for uvicorn
        settings = load_config(force_reload=False) # Use cached if available
        log_level = settings.log_level.lower()
        print(f"INFO:     Uvicorn log level set to: {log_level}")
    except Exception as e:
        # Use basic logging if config load fails during this check
        logging.basicConfig(level=log_level.upper())
        logging.error(f"Failed load settings for Uvicorn config: {e}")

    # Run Uvicorn
    uvicorn.run(
        "context_engine.api.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True, # Keep reload for development
        log_level=log_level # Pass the determined log level
        # Consider adding reload_dirs=['context_engine'] if reload isn't picking up all changes
    )