# context_engine/api/main.py

import logging
from typing import Optional
from fastapi import FastAPI, HTTPException, Request # Added Request
from contextlib import asynccontextmanager

# Import schemas and routers
from .schemas import HealthResponse
from .endpoints import command # Import the command router

# Import engine components
from ..config_loader import load_config, EngineSettings
from ..llm.base import BaseLLMClient
# Import specific clients based on config
from ..llm.clients.ollama import OllamaClient
# from ..llm.clients.openai_api import OpenAIClient # Example
# ... potentially KG client setup ...

# Import the dependency provider (needed if called directly, though usually just used by FastAPI)
# from .dependencies import get_llm_client_dependency # Usually not needed directly in main

logger = logging.getLogger(__name__)

# --- Shared Application State will be stored in app.state ---
# No global app_state dictionary needed here anymore

# --- Lifespan Management for Shared Resources ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manages lifecycle events for the FastAPI application.
    Initializes resources on startup and cleans them up on shutdown.
    Resources are stored in app.state for access via dependencies.
    """
    print("INFO:     Starting Context-Engine API lifespan...") # Use print as logging might not be fully ready
    logger.info("Loading configuration and initializing resources...")

    # Ensure app.state exists (FastAPI creates it, but good practice)
    # Using a simple object provides attribute access if preferred over dict keys later
    app.state.app_state = {} # Initialize our specific state dictionary within app.state

    settings = load_config() # Logging should be configured now by load_config

    # Initialize LLM Client based on config (Example: Ollama)
    # Store it in app.state.app_state to be shared across requests
    try:
        # Example logic: Prioritize OpenAI if key exists, otherwise use Ollama
        # if settings.llm.openai_api_key:
        #     from ..llm.clients.openai_api import OpenAIClient
        #     app.state.app_state["llm_client"] = OpenAIClient(settings)
        #     logger.info("Initialized OpenAIClient.")
        # else:
        #     # Fallback or default to Ollama
        app.state.app_state["llm_client"] = OllamaClient(settings) # OllamaClient uses settings internally
        logger.info("Initialized OllamaClient.")

        # --- Placeholder for KG Client Initialization ---
        # try:
        #     if settings.kg.type == "neo4j":
        #          from ..kg.neo4j import Neo4jKnowledgeGraph
        #          app.state.app_state["kg_client"] = Neo4jKnowledgeGraph(settings.kg) # Pass KG settings
        #          logger.info("Initialized Neo4jKnowledgeGraph Client.")
        #     else: # Default to memory
        #          from ..kg.memory import MemoryKnowledgeGraph
        #          app.state.app_state["kg_client"] = MemoryKnowledgeGraph()
        #          logger.info("Initialized MemoryKnowledgeGraph Client.")
        # except Exception as kg_e:
        #      logger.exception(f"Failed to initialize Knowledge Graph: {kg_e}")
        #      raise RuntimeError("Failed to initialize Knowledge Graph.") from kg_e
        # --- End KG Placeholder ---


        # --- Placeholder for Full Engine Initialization ---
        # You might initialize the full Engine here if it orchestrates everything
        # from ..core.engine import Engine
        # Create engine, passing initialized clients if needed, or let Engine init them
        # app.state.app_state["engine"] = Engine(settings=settings,
        #                                       llm_client=app.state.app_state.get("llm_client"),
        #                                       kg_client=app.state.app_state.get("kg_client"))
        # logger.info("Initialized Core Engine.")
        # --- End Engine Placeholder ---


    except Exception as e:
         logger.exception(f"FATAL: Failed to initialize resources during startup: {e}")
         # Raise error to prevent FastAPI from starting with incomplete resources
         raise RuntimeError("Failed to initialize resources.") from e

    yield # API is ready to serve requests after this point

    # --- Code to run on shutdown ---
    logger.info("Shutting down resources...")
    print("INFO:     Closing Context-Engine API lifespan...")

    # Close LLM Client
    llm_client: Optional[BaseLLMClient] = app.state.app_state.get("llm_client")
    if llm_client:
        try:
            await llm_client.close()
            logger.info("LLM Client closed.")
        except Exception as llm_e:
             logger.exception(f"Error closing LLM Client: {llm_e}")

    # Close KG Client (Example)
    # kg_client = app.state.app_state.get("kg_client")
    # if kg_client and hasattr(kg_client, 'close'): # Check if close method exists
    #      try:
    #          await kg_client.close() # Assuming an async close method
    #          logger.info("KG Client closed.")
    #      except Exception as kg_e:
    #           logger.exception(f"Error closing KG Client: {kg_e}")

    # Stop Engine (Example)
    # engine = app.state.app_state.get("engine")
    # if engine:
    #      try:
    #          await engine.stop()
    #          logger.info("Core Engine stopped.")
    #      except Exception as engine_e:
    #           logger.exception(f"Error stopping Core Engine: {engine_e}")


    logger.info("Resources shut down.")
    # Clear the state holder
    if hasattr(app, "state") and hasattr(app.state, "app_state"):
        app.state.app_state.clear()


# Create FastAPI app instance with lifespan manager
app = FastAPI(
    title="Context-Engine API",
    description="API for interacting with the Context-Engine for KG+LLM experiments.",
    version="0.1.0", # Should match pyproject.toml
    lifespan=lifespan # Use the lifespan context manager
)

# --- API Endpoints ---

@app.get("/health", response_model=HealthResponse, tags=["Status"])
async def health_check():
    """Check if the API server is running."""
    return HealthResponse(status="OK")

# Include routers from endpoint modules
# This import should now work without circular dependency issues
app.include_router(command.router, prefix="/api/v1", tags=["Commands"])

# --- Dependency Function MOVED to dependencies.py ---


# --- Main Execution Block (for running directly with uvicorn) ---
if __name__ == "__main__":
    import uvicorn
    # load_config also sets up logging
    settings = load_config()

    # Run uvicorn programmatically
    uvicorn.run(
        "context_engine.api.main:app", # Path to the FastAPI app object
        host="127.0.0.1", # Listen on localhost
        port=8000,        # Standard port
        reload=True,      # Enable auto-reload for development
        log_level=settings.log_level.lower() # Pass log level to uvicorn
    )