# context_engine/api/schemas.py

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List, Union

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

# --- KG Inspection Schemas ---
NodeIDType = Union[str, int]

class NodeResponse(BaseModel):
    node_id: NodeIDType
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

class NeighborResponse(BaseModel):
    node_id: NodeIDType
    neighbors: List[NodeIDType] = []
    error: Optional[str] = None

class NodeFindRequest(BaseModel):
    conditions: Dict[str, Any] = Field(..., description="Key-value pairs for node properties to match.")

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

# --- NEW Simulation/Agent Schemas ---

class SimulationStatusResponse(BaseModel):
    is_running: bool
    current_turn: int
    time_step: float

class AgentBasicInfo(BaseModel):
    node_id: NodeIDType
    name: Optional[str] = None # Attempt to get name from KG data

class AgentInventoryItem(BaseModel):
    node_id: NodeIDType
    name: Optional[str] = None
    description: Optional[str] = None
    # Add other relevant item properties if needed

class AgentStatusResponse(BaseModel):
    node_id: NodeIDType
    is_registered: bool
    kg_data: Optional[Dict[str, Any]] = Field(None, description="Current properties from the KG.")
    inventory: List[AgentInventoryItem] = Field([], description="Items currently held by the agent.")
    error: Optional[str] = None

# --- NEW Scenario Schemas ---
class ScenarioLoadResponse(BaseModel):
    scenario_name: str
    success: bool
    message: Optional[str] = None
    error: Optional[str] = None

class CurrentScenarioResponse(BaseModel):
    scenario_name: Optional[str] = None
    description: Optional[str] = None
    # Could add more details later if needed