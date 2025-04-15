# context_engine/api/schemas.py

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List, Union # Added List, Union

# --- Existing Schemas ---
class HealthResponse(BaseModel):
    status: str = "OK"

class CommandRequest(BaseModel):
    command_type: str = "text_input"
    text: str
    context: Optional[Dict[str, Any]] = None

class CommandResponse(BaseModel):
    status: str = "processed"
    message: Optional[str] = None
    details: Optional[Dict[str, Any]] = None

# --- NEW KG Inspection Schemas ---

NodeIDType = Union[str, int] # Alias for node IDs

class NodeResponse(BaseModel):
    node_id: NodeIDType
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None # Populate if node not found

class NeighborResponse(BaseModel):
    node_id: NodeIDType
    neighbors: List[NodeIDType] = []
    error: Optional[str] = None

class NodeFindRequest(BaseModel):
    conditions: Dict[str, Any] = Field(..., description="Key-value pairs for node properties to match.")
    # Optional: Add label/type filter later if needed
    # label: Optional[str] = None

class NodeFindResponse(BaseModel):
    matching_node_ids: List[NodeIDType] = []

class EdgeFindRequest(BaseModel):
    conditions: Dict[str, Any] = Field(..., description="Conditions for edges: 'u', 'v', 'relation_type', and/or properties.")

class EdgeDetail(BaseModel):
     u: NodeIDType
     v: NodeIDType
     relation_type: str
     properties: Dict[str, Any]

class EdgeFindResponse(BaseModel):
    matching_edges: List[EdgeDetail] = []

# --- Simulation/Agent Schemas (Add later) ---
# class AgentStatusResponse(...)
# class SimulationStatusResponse(...)

# --- Scenario Schemas (Add later) ---
# class ScenarioLoadResponse(...)
# class CurrentScenarioResponse(...)