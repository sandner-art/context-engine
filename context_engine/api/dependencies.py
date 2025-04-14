# context_engine/api/dependencies.py

import logging
# Import Request from FastAPI
from fastapi import Depends, HTTPException, Request

from ..llm.base import BaseLLMClient
# REMOVE direct import from main:
# from .main import app_state

logger = logging.getLogger(__name__)

# Modify the function to accept the request object
async def get_llm_client_dependency(request: Request) -> BaseLLMClient:
    """FastAPI dependency to provide the initialized LLM client via request state."""
    # Access app_state through the request object
    client = request.app.state.app_state.get("llm_client")
    if not client:
        logger.error("LLM Client not initialized in app state!")
        raise HTTPException(status_code=500, detail="LLM Client not available")
    return client