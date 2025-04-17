# context_engine/api/dependencies.py

import logging
from fastapi import Depends, HTTPException, Request, WebSocket

# Import base classes and Engine components
from ..llm.base import BaseLLMClient
from ..kg.base import BaseKnowledgeGraph
from ..core.engine import Engine
from ..core.simulation_loop import SimulationLoop
from ..agents.agent_manager import AgentManager

logger = logging.getLogger(__name__)

# --- Engine Dependency (Split for HTTP and WS) ---

# Dependency for HTTP Routes
def get_engine_dependency_http(request: Request) -> Engine:
    """FastAPI dependency to provide the Engine instance for HTTP requests."""
    engine = getattr(request.app.state, 'engine', None)
    if not engine:
        logger.error("Engine not initialized in app state (HTTP context)!")
        raise HTTPException(status_code=503, detail="Engine service not available")
    return engine

# Dependency for WebSocket Routes
def get_engine_dependency_ws(websocket: WebSocket) -> Engine:
    """FastAPI dependency to provide the Engine instance for WebSocket connections."""
    engine = getattr(websocket.app.state, 'engine', None)
    if not engine:
        logger.error("Engine not initialized in app state (WebSocket context)!")
        # WebSocket connections don't typically return HTTP status codes directly
        # upon dependency failure, but raising HTTPException might trigger
        # the server to close the connection or return an error during handshake.
        # Using 503 is consistent.
        raise HTTPException(status_code=503, detail="Engine service not available")
    return engine


# --- Component Dependencies (derived from Engine for HTTP Routes) ---
# These now depend on the HTTP-specific engine dependency

async def get_llm_client_dependency(
    engine: Engine = Depends(get_engine_dependency_http) # Use HTTP version
) -> BaseLLMClient:
    """FastAPI dependency to provide the LLM client from the Engine."""
    if not engine.llm_client:
        logger.error("LLM Client not found within initialized Engine!")
        raise HTTPException(status_code=500, detail="LLM Client not configured in Engine")
    return engine.llm_client

async def get_kg_client_dependency(
    engine: Engine = Depends(get_engine_dependency_http) # Use HTTP version
) -> BaseKnowledgeGraph:
     """FastAPI dependency to provide the KG client from the Engine."""
     if not engine.kg:
          logger.error("KG Client not found within initialized Engine!")
          raise HTTPException(status_code=500, detail="KG Client not configured in Engine")
     return engine.kg

async def get_agent_manager_dependency(
    engine: Engine = Depends(get_engine_dependency_http) # Use HTTP version
) -> AgentManager:
     """FastAPI dependency to provide the AgentManager from the Engine."""
     if not engine.agent_manager:
          logger.error("AgentManager not found within initialized Engine!")
          raise HTTPException(status_code=500, detail="AgentManager not configured in Engine")
     return engine.agent_manager

async def get_simulation_loop_dependency(
    engine: Engine = Depends(get_engine_dependency_http) # Use HTTP version
) -> SimulationLoop:
     """FastAPI dependency to provide the SimulationLoop from the Engine."""
     if not engine.simulation_loop:
          logger.error("SimulationLoop not found within initialized Engine!")
          raise HTTPException(status_code=500, detail="SimulationLoop not configured in Engine")
     return engine.simulation_loop