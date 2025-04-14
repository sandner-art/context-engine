# context_engine/kg/graph_schemas.py

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, Literal, List # Added List

class BaseNode(BaseModel):
    # Common fields all nodes might have
    node_id: str # Or int, depending on your ID strategy
    node_type: str = "Generic"
    name: Optional[str] = None

    class Config:
        extra = 'allow' # Allow arbitrary other fields

class CharacterNode(BaseNode):
    node_type: Literal["Character"] = "Character"
    hp: int = 10
    location: Optional[str] = None # Reference to a Location node ID

class LocationNode(BaseNode):
    node_type: Literal["Location"] = "Location"
    description: str = "An unremarkable place."
    exits: Dict[str, str] = {} # e.g., {"north": "room_02"}

class ItemNode(BaseNode):
    node_type: Literal["Item"] = "Item"
    description: Optional[str] = None
    weight: float = 0.0

class CharacterNode(BaseNode):
    node_type: Literal["Character"] = "Character"
    hp: int = 10
    location: Optional[str] = None # Reference to a Location node ID (Set via LOCATED_IN edge)
    # ADD Agent-specific fields
    current_state: str = "idle" # e.g., idle, wandering, talking, fighting
    mood: str = "neutral" # e.g., happy, angry, scared
    goals: List[str] = [] # List of active goal descriptions or IDs
    # inventory: List[str] = [] # Could be node property or edges to items

class BaseEdge(BaseModel):
    # Common fields all edges might have
    relation_type: str = "RELATED_TO"

    class Config:
        extra = 'allow' # Allow arbitrary other fields

class KnowsEdge(BaseEdge):
    relation_type: Literal["KNOWS"] = "KNOWS"
    strength: float = 0.5 # e.g., 0.0 to 1.0

class LocatedInEdge(BaseEdge):
     relation_type: Literal["LOCATED_IN"] = "LOCATED_IN"

# Add more specific node/edge types as needed