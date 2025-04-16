# context_engine/api/dependencies.py

import logging
from fastapi import Depends, HTTPException, Request

# Import base classes and Engine components
from ..llm.base import BaseLLMClient
from ..kg.base import BaseKnowledgeGraph
from ..core.engine import Engine
from ..core.simulation_loop import SimulationLoop # Import SimulationLoop
from ..agents.agent_manager import AgentManager # Import AgentManager
# Import settings if needed for other dependencies
# from ..config_loader import EngineSettings

logger = logging.getLogger(__name__)

# --- Engine Dependency ---
def get_engine_dependency(request: Request) -> Engine:
    """FastAPI dependency to provide the initialized Engine instance."""
    engine = getattr(request.app.state, 'engine', None)
    if not engine:
        logger.error("Engine not initialized in app state!")
        raise HTTPException(status_code=503, detail="Engine not available")
    return engine

# --- Component Dependencies (derived from Engine) ---
async def get_llm_client_dependency(
    engine: Engine = Depends(get_engine_dependency)
) -> BaseLLMClient:
    """FastAPI dependency to provide the LLM client from the Engine."""
    if not engine.llm_client:
        logger.error("LLM Client not found within initialized Engine!")
        raise HTTPException(status_code=500, detail="LLM Client not configured in Engine")
    return engine.llm_client

async def get_kg_client_dependency(
    engine: Engine = Depends(get_engine_dependency)
) -> BaseKnowledgeGraph:
     """FastAPI dependency to provide the KG client from the Engine."""
     if not engine.kg:
          logger.error("KG Client not found within initialized Engine!")
          raise HTTPException(status_code=500, detail="KG Client not configured in Engine")
     return engine.kg

# --- NEW Dependency Providers ---
async def get_agent_manager_dependency(
    engine: Engine = Depends(get_engine_dependency)
) -> AgentManager:
     """FastAPI dependency to provide the AgentManager from the Engine."""
     if not engine.agent_manager:
          logger.error("AgentManager not found within initialized Engine!")
          raise HTTPException(status_code=500, detail="AgentManager not configured in Engine")
     return engine.agent_manager

async def get_simulation_loop_dependency(
    engine: Engine = Depends(get_engine_dependency)
) -> SimulationLoop:
     """FastAPI dependency to provide the SimulationLoop from the Engine."""
     if not engine.simulation_loop:
          logger.error("SimulationLoop not found within initialized Engine!")
          raise HTTPException(status_code=500, detail="SimulationLoop not configured in Engine")
     return engine.simulation_loop
# --- END NEW Dependency Providers ---