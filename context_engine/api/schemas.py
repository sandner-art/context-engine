# context_engine/api/schemas.py

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any

class HealthResponse(BaseModel):
    status: str = "OK"

class CommandRequest(BaseModel):
    command_type: str = "text_input" # Example type, could be enum later
    text: str
    # Optional context or parameters for the command
    context: Optional[Dict[str, Any]] = None

class CommandResponse(BaseModel):
    status: str = "processed" # e.g., "processed", "queued", "error"
    message: Optional[str] = None # e.g., Description text, dialogue, error message
    details: Optional[Dict[str, Any]] = None # Any extra structured data