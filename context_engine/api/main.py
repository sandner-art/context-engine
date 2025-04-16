# context_engine/api/main.py

import logging
import os # Import os for PID logging in lifespan
from typing import Optional
from fastapi import FastAPI, HTTPException, Request # Ensure Request is imported
# --- NEW IMPORTS ---
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.routing import APIRouter # Import APIRouter
# --- END NEW IMPORTS ---
from contextlib import asynccontextmanager
from pathlib import Path # Import Path

# Import API schemas and routers
from .schemas import HealthResponse # Base schemas
# Import endpoint routers
from .endpoints import command
from .endpoints import kg_inspector
from .endpoints import simulation_state
from .endpoints import scenario_manager
from .endpoints import streaming # <<< Import streaming endpoint

# Import engine components needed for initialization and state management
from ..config_loader import load_config, EngineSettings
# Import the main Engine class
from ..core.engine import Engine
# Import WebSocket listener start/stop
from .endpoints.streaming import start_event_listener, stop_event_listener

# Get logger
logger = logging.getLogger(__name__)

# --- Define Project Root Relative to this file ---
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# --- Lifespan ---
@asynccontextmanager
async def lifespan(app: FastAPI):
     """ Manages engine startup (incl. initial scenario) and shutdown. """
     print(f"INFO:     Starting Context-Engine API lifespan... (PID: {os.getpid()})")
     logger.info("Loading configuration and initializing Engine...")
     engine_instance: Optional[Engine] = None
     try:
         engine_instance = Engine()
         app.state.engine = engine_instance
         initial_scenario_to_load = "simple_adventure" # Make configurable later if needed
         logger.info(f"Starting engine and loading initial scenario '{initial_scenario_to_load}' for API...")
         await engine_instance.start(scenario_name=initial_scenario_to_load)
         # --- Start the WebSocket Event Listener Task ---
         if engine_instance.event_bus: # Ensure event bus exists
             await start_event_listener(engine_instance.event_bus)
         else:
             logger.error("Event bus not available, cannot start WebSocket listener.")
         # --- End Start Listener ---
         if not engine_instance._is_running: logger.error("Engine failed to set running flag.")
         if not engine_instance.simulation_loop._is_running: logger.warning("Sim Loop not auto-started.")
         logger.info("Core Engine initialized, initial scenario loaded, simulation loop should be running.")
     except Exception as e:
         if not logger.handlers: logging.basicConfig(level=logging.ERROR)
         logger.exception(f"FATAL: Failed to initialize Engine during API startup: {e}")
         if engine_instance and hasattr(engine_instance, 'stop'):
              try: await engine_instance.stop()
              except Exception as stop_e: logger.error(f"Error during cleanup: {stop_e}")
         raise RuntimeError(f"Failed to initialize Core Engine for API: {e}") from e
     yield
     logger.info("Shutting down Engine and resources...")
     print("INFO:     Closing Context-Engine API lifespan...")
     # --- Stop the WebSocket Event Listener Task ---
     await stop_event_listener()
     # --- End Stop Listener ---
     engine_to_stop: Optional[Engine] = getattr(app.state, 'engine', None)
     if engine_to_stop:
         try: await engine_to_stop.stop(); logger.info("Engine stop() method completed successfully.")
         except Exception as e: logger.exception(f"Error during Engine stop() from API lifespan: {e}")
     else: logger.warning("Engine instance not found in app state during API shutdown.")
     logger.info("Context-Engine API lifespan finished.")


# --- FastAPI App Instantiation ---
app = FastAPI(
    title="Context-Engine API",
    description="API for interacting with the Context-Engine for KG+LLM experiments.",
    version="0.1.0",
    lifespan=lifespan
)

# --- Configure Templates and Static Files (Using 'interfaces' structure) ---
ui_base_path = PROJECT_ROOT / "interfaces" / "web_basic"
templates_path = ui_base_path / "templates"
static_path = ui_base_path / "static"
if not templates_path.is_dir(): logger.error(f"Templates directory not found: {templates_path}")
if not static_path.is_dir(): logger.error(f"Static files directory not found: {static_path}")
templates = Jinja2Templates(directory=str(templates_path))
app.mount("/static", StaticFiles(directory=str(static_path)), name="static")


# --- API Endpoints ---

# --- Root Endpoint to Serve HTML UI ---
@app.get("/", include_in_schema=False)
async def read_root(request: Request):
    """Serves the main HTML UI."""
    template_file = templates_path / "index.html"
    if not template_file.is_file(): raise HTTPException(status_code=500, detail="UI template not found.")
    return templates.TemplateResponse("index.html", {"request": request})

# Health check
@app.get("/health", response_model=HealthResponse, tags=["Status"])
async def health_check(request: Request):
     engine: Optional[Engine] = getattr(request.app.state, 'engine', None)
     status_detail = "Engine not initialized"; status_code = 503
     if engine:
         if engine._is_running:
             sim_running = getattr(engine.simulation_loop, '_is_running', False)
             status_detail = f"OK: Engine Initialized and Running (SimLoop Running: {sim_running})"; status_code = 200
         else: status_detail = "OK: Engine Initialized but Not Running"; status_code = 200
     if status_code == 503: raise HTTPException(status_code=status_code, detail=status_detail)
     else: return HealthResponse(status=status_detail)


# --- Include API Routers ---
# Mount API routes under /api/v1 prefix
api_router = APIRouter(prefix="/api/v1")
api_router.include_router(command.router, tags=["Commands"])
api_router.include_router(kg_inspector.router, tags=["Knowledge Graph"])
api_router.include_router(simulation_state.router) # Tags defined in sim router
api_router.include_router(scenario_manager.router) # Tags defined in scenario router
app.include_router(api_router) # Include the main /api/v1 router

# --- Add the WebSocket Router ---
app.include_router(streaming.router) # Mount directly under root


# --- Main Execution Block ---
if __name__ == "__main__":
    import uvicorn
    log_level = "info"
    try:
        settings = load_config(force_reload=False)
        log_level = settings.log_level.lower()
        print(f"Uvicorn log level set to: {log_level}")
    except Exception as e:
        logging.basicConfig(level=log_level.upper())
        logging.error(f"Failed load settings for Uvicorn config: {e}")
    uvicorn.run(
        "context_engine.api.main:app",
        host="127.0.0.1", port=8000, reload=True, log_level=log_level
    )