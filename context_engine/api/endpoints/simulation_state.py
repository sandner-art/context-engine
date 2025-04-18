# context_engine/api/endpoints/simulation_state.py

import logging
from fastapi import APIRouter, Depends, HTTPException, Query # <<< Add Query
from typing import List, Optional # <<< Add Optional

# Import components and dependency functions
from ...core.simulation_loop import SimulationLoop
from ...agents.agent_manager import AgentManager
from ...kg.base import BaseKnowledgeGraph, NodeID, NodeData # <<< Add NodeData
# Use the HTTP specific dependency getter
from ..dependencies import (
    get_simulation_loop_dependency,
    get_agent_manager_dependency,
    get_kg_client_dependency,
    get_engine_dependency_http # Assuming engine might be needed elsewhere later
)
# Import API Schemas
from ..schemas import (
    SimulationStatusResponse, AgentBasicInfo, AgentStatusResponse,
    AgentInventoryItem, NodeIDType,
    MemoryNode as MemoryNodeSchema # <<< Import MemoryNode schema for response model
)
# Import memory retrieval function
from ...modules.memory.memory_manager import retrieve_recent_memories # <<< Import function

# Import helper for inventory (if still needed, or consolidate)
from ...agents.perception import get_agent_inventory


logger = logging.getLogger(__name__)
router = APIRouter() # Assuming tags=['Simulation', 'Agents'] applied when included in main.py

@router.get("/simulation/status", response_model=SimulationStatusResponse, tags=["Simulation"])
async def get_simulation_status(
    sim_loop: SimulationLoop = Depends(get_simulation_loop_dependency)
):
    """Get the current status of the simulation loop."""
    logger.debug("API Request: Get simulation status")
    return SimulationStatusResponse(
        is_running=sim_loop._is_running,
        current_turn=sim_loop._current_turn,
        time_step=sim_loop._time_step
    )


@router.get("/agents", response_model=List[AgentBasicInfo], tags=["Agents"])
async def list_active_agents(
    agent_manager: AgentManager = Depends(get_agent_manager_dependency),
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency)
):
    """List the node_ids and names of all currently registered agents."""
    logger.debug("API Request: List active agents")
    agent_list = []
    # Ensure agent_manager and agents exist before iterating
    if not agent_manager or not agent_manager.agents:
        logger.debug("No agents currently registered or agent manager unavailable.")
        return []

    # Use keys() for safe iteration if needed, direct iteration is fine for dicts
    for agent_id in agent_manager.agents.keys():
        agent_name = None
        try:
             agent_data = await kg_client.get_node(agent_id)
             if agent_data:
                 agent_name = agent_data.get("name")
        except Exception as e:
             logger.warning(f"Could not fetch KG data for agent {agent_id} during list: {e}")
        # Use ID as fallback if name is None or empty
        agent_list.append(AgentBasicInfo(node_id=agent_id, name=agent_name or str(agent_id)))
    return agent_list


@router.get("/agents/{agent_id}", response_model=AgentStatusResponse, tags=["Agents"])
async def get_agent_status(
    agent_id: NodeIDType,
    agent_manager: AgentManager = Depends(get_agent_manager_dependency),
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency)
):
    """Get the detailed status and inventory for a specific agent."""
    logger.debug(f"API Request: Get status for agent {agent_id}")

    # Check registration status safely
    is_registered = agent_manager and agent_id in agent_manager.agents
    kg_data = None
    inventory_details: List[AgentInventoryItem] = []
    error_msg = None

    try:
        # Fetch current KG data for the agent
        kg_data = await kg_client.get_node(agent_id)
        if not kg_data:
            # If not found in KG, it effectively doesn't exist for status purposes
             logger.warning(f"Agent node data for ID '{agent_id}' not found in KG.")
             # Raise 404 regardless of registration status if KG node missing
             raise HTTPException(status_code=404, detail=f"Agent node data for ID '{agent_id}' not found.")

        # Fetch inventory using the helper
        inventory_nodes = await get_agent_inventory(kg_client, agent_id)
        for item_node in inventory_nodes:
             inventory_details.append(AgentInventoryItem(
                 node_id=item_node.get("node_id", "UNKNOWN"), # Provide default if ID somehow missing
                 name=item_node.get("name"),
                 description=item_node.get("description")
             ))

    except HTTPException:
        raise # Re-raise HTTP 404
    except Exception as e:
        logger.exception(f"Error fetching status/inventory for agent {agent_id}: {e}")
        error_msg = f"Failed to retrieve full agent status/inventory: {e}"
        # Return partial data if possible, KG data might be missing now
        if not kg_data: kg_data = {"error": "Failed to fetch KG data"}

    return AgentStatusResponse(
        node_id=agent_id,
        is_registered=is_registered, # Report registration status from manager
        kg_data=kg_data,
        inventory=inventory_details,
        error=error_msg
    )

# <<< NEW ENDPOINT for Agent Memories >>>
@router.get("/agents/{agent_id}/memories", response_model=List[MemoryNodeSchema], tags=["Agents", "Memory"])
async def get_agent_memories(
    agent_id: NodeIDType,
    limit: int = Query(10, ge=1, le=100, description="Maximum number of memories to return."),
    involving: Optional[NodeIDType] = Query(None, description="Filter memories involving this specific entity ID."),
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency)
):
    """Retrieve the most recent memories for a specific agent."""
    logger.info(f"API Request: Get memories for agent '{agent_id}', limit={limit}, involving={involving}")
    try:
        # Check if agent exists (optional, but good practice)
        if not await kg_client.has_node(agent_id):
             raise HTTPException(status_code=404, detail=f"Agent with ID '{agent_id}' not found.")

        # Call the (now backend-aware) retrieval function
        memories: List[NodeData] = await retrieve_recent_memories(
            kg=kg_client,
            agent_id=agent_id,
            limit=limit,
            involving=involving
        )
        # FastAPI/Pydantic will validate if the structure of dicts in 'memories'
        # matches the MemoryNodeSchema. Our updated retrieve function adds missing fields as None.
        logger.info(f"API: Returning {len(memories)} memories for agent {agent_id}.")
        return memories
    except HTTPException:
        raise # Re-raise FastAPI exceptions (like 404)
    except Exception as e:
        logger.exception(f"Error retrieving memories for agent {agent_id} via API: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve memories: {e}")