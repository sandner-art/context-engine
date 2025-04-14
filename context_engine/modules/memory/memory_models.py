# context_engine/modules/memory/memory_models.py

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import time

# Using Unix timestamp for time
Timestamp = float

class MemoryNode(BaseModel):
    """Pydantic model for a memory node in the KG."""
    node_id: str # Unique ID for the memory, e.g., "mem_12345"
    node_type: str = "Memory"
    event_type: str # e.g., "SPEECH", "ACTION", "OBSERVATION"
    timestamp: Timestamp = Field(default_factory=time.time)
    content: Dict[str, Any] # Details of the memory (e.g., {"message": "Hello!"})
    # Optional fields for later enhancement (Concept #1 / Psycho-Temporal Resonance)
    emotional_valence: Optional[float] = None # e.g., -1.0 (neg) to 1.0 (pos)
    sensory_details: List[str] = [] # e.g., ["sound:loud", "smell:damp"]
    reliability: float = 1.0

    class Config:
         extra = 'allow'

# --- Potential Edge Types for Memories ---
# REMEMBERS edge: From Character node -> Memory node
# INVOLVES edge: From Memory node -> Character/Item/Location node
# PRECEDES edge: From Memory node -> Memory node (for sequencing)