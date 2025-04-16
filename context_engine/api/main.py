# context_engine/api/main.py

import logging
import os
from typing import Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.routing import APIRouter # Import APIRouter
from contextlib import asynccontextmanager
from pathlib import Path # Import Path

# Import API schemas and routers
from .schemas import HealthResponse
from .endpoints import command
from .endpoints import kg_inspector
from .endpoints import simulation_state
from .endpoints import scenario_manager

# Import engine components, logger, Engine class as before...
from ..config_loader import load_config, EngineSettings
from ..core.engine import Engine
logger = logging.getLogger(__name__)

# --- Define Project Root Relative to this file ---
# If main.py is in context_engine/api/, root is two levels up
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# --- Lifespan as before ---
@asynccontextmanager
async def lifespan(app: FastAPI):
     # ... (lifespan logic as before) ...
     print(f"INFO:     Starting Context-Engine API lifespan... (PID: {os.getpid()})")
     logger.info("Loading configuration and initializing Engine...")
     engine_instance: Optional[Engine] = None
     try:
         engine_instance = Engine()
         app.state.engine = engine_instance
         initial_scenario_to_load = "simple_adventure"
         logger.info(f"Starting engine and loading initial scenario '{initial_scenario_to_load}' for API...")
         await engine_instance.start(scenario_name=initial_scenario_to_load)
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
# Calculate paths relative to project root
ui_base_path = PROJECT_ROOT / "interfaces" / "web_basic"
templates_path = ui_base_path / "templates"
static_path = ui_base_path / "static"

# Check if directories exist
if not templates_path.is_dir():
    logger.error(f"Templates directory not found at: {templates_path}")
    # Handle error appropriately - maybe raise an exception?
if not static_path.is_dir():
     logger.error(f"Static files directory not found at: {static_path}")

templates = Jinja2Templates(directory=str(templates_path)) # Pass string path
app.mount("/static", StaticFiles(directory=str(static_path)), name="static") # Pass string path
# --- END Configuration ---


# --- API Endpoints ---

# --- Root Endpoint to Serve HTML UI ---
@app.get("/", include_in_schema=False) # Hide from OpenAPI docs
async def read_root(request: Request):
    """Serves the main HTML UI."""
    # Check if template exists before trying to render
    template_file = templates_path / "index.html"
    if not template_file.is_file():
         logger.error(f"UI template 'index.html' not found in {templates_path}")
         raise HTTPException(status_code=500, detail="UI template not found.")
    return templates.TemplateResponse("index.html", {"request": request})
# --- END Root Endpoint ---

# Health check remains the same
@app.get("/health", response_model=HealthResponse, tags=["Status"])
async def health_check(request: Request):
     # ... (health check logic as before) ...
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

app.include_router(api_router) # Include the main API router


# --- Main Execution Block ---
if __name__ == "__main__":
    import uvicorn
    log_level = "info"
    try:
        # Load config without forcing reload for uvicorn settings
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