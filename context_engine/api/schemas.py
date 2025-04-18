# context_engine/api/schemas.py

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List, Union, Literal # Added Literal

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
NodeIDType = Union[str, int] # Allow string or int IDs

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
    # Allow specific keys for source/target/type, plus general properties
    u: Optional[NodeIDType] = Field(None, description="Filter by source node ID.")
    v: Optional[NodeIDType] = Field(None, description="Filter by target node ID.")
    relation_type: Optional[str] = Field(None, description="Filter by relationship type (label).")
    properties: Optional[Dict[str, Any]] = Field(None, description="Key-value pairs for edge properties to match.")

class EdgeDetail(BaseModel):
     u: NodeIDType
     v: NodeIDType
     relation_type: Optional[str] = None # Type might be in properties for some KGs
     properties: Dict[str, Any]

class EdgeFindResponse(BaseModel):
    matching_edges: List[EdgeDetail] = []


# <<< NEW SCHEMAS for Relationship Check >>>

class RelationshipCheckRequest(BaseModel):
    u_node_id: NodeIDType = Field(..., description="Node ID of the source node.")
    v_node_id: NodeIDType = Field(..., description="Node ID of the target node.")
    relation_type: Optional[str] = Field(None, description="Specific relationship type (label) to check for (case-sensitive for Neo4j). If None, checks for any relationship between the nodes.")
    # Add directionality later? e.g., direction: Literal['outgoing', 'incoming', 'both'] = 'outgoing'

class RelationshipCheckResponse(BaseModel):
    exists: bool = Field(..., description="True if at least one matching relationship exists, False otherwise.")
    count: int = Field(0, description="Number of matching relationships found (relevant for multi-graphs).")
    # Details removed for now for simplicity in the endpoint implementation
    # details: Optional[List[Dict[str, Any]]] = Field(None, description="Properties of the found relationship(s), if requested and available.")


# --- Simulation/Agent Schemas ---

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

# --- Scenario Schemas ---
class ScenarioLoadResponse(BaseModel):
    scenario_name: str
    success: bool
    message: Optional[str] = None
    error: Optional[str] = None

class CurrentScenarioResponse(BaseModel):
    scenario_name: Optional[str] = None
    description: Optional[str] = None

# --- Memory Schema (Matches model, for API response validation) ---
class MemoryNode(BaseModel):
    """Pydantic model for representing a memory node in API responses."""
    # Match fields from modules/memory/memory_models.py
    node_id: str
    node_type: str = Field("memory", Literal="memory") # Ensure type is memory
    event_type: str
    timestamp: float # Use float for timestamp
    content: Optional[Dict[str, Any]] = None # Deserialized content
    content_json: Optional[str] = None # Raw JSON string (optional to include)
    # Optional fields from model
    emotional_valence: Optional[float] = None
    sensory_details: Optional[List[str]] = None
    reliability: Optional[float] = None

    class Config:
         extra = 'allow' # Allow extra fields from KG if needed


# Ensure NodeIDType is used consistently where applicable