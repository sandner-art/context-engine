# context_engine/api/dependencies.py

import logging
from fastapi import Depends, HTTPException, Request

# Import base classes and Engine
from ..llm.base import BaseLLMClient
from ..kg.base import BaseKnowledgeGraph
from ..core.engine import Engine
# Import settings if needed for other dependencies
# from ..config_loader import EngineSettings

logger = logging.getLogger(__name__)

# Dependency to get the full engine instance from app state
def get_engine_dependency(request: Request) -> Engine:
    """FastAPI dependency to provide the initialized Engine instance."""
    engine = getattr(request.app.state, 'engine', None)
    if not engine:
        logger.error("Engine not initialized in app state!")
        raise HTTPException(status_code=503, detail="Engine not available") # 503 Service Unavailable
    return engine

# Dependency to get the LLM client *from* the engine instance
async def get_llm_client_dependency(
    engine: Engine = Depends(get_engine_dependency)
) -> BaseLLMClient:
    """FastAPI dependency to provide the LLM client from the Engine."""
    if not engine.llm_client:
        logger.error("LLM Client not found within initialized Engine!")
        raise HTTPException(status_code=500, detail="LLM Client not configured in Engine")
    return engine.llm_client

# --- ADD KG DEPENDENCY PROVIDER ---
async def get_kg_client_dependency(
    engine: Engine = Depends(get_engine_dependency)
) -> BaseKnowledgeGraph:
     """FastAPI dependency to provide the KG client from the Engine."""
     if not engine.kg:
          logger.error("KG Client not found within initialized Engine!")
          raise HTTPException(status_code=500, detail="KG Client not configured in Engine")
     return engine.kg
# --- END KG DEPENDENCY PROVIDER ---

# Optional: Dependency for settings
# def get_settings_dependency(engine: Engine = Depends(get_engine_dependency)) -> EngineSettings:
#     return engine.settings