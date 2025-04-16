# context_engine/api/endpoints/simulation_state.py

import logging
from fastapi import APIRouter, Depends, HTTPException, Request
from typing import List

# Import components and dependency functions
from ...core.simulation_loop import SimulationLoop
from ...agents.agent_manager import AgentManager
from ...kg.base import BaseKnowledgeGraph # Needed to fetch agent/item data
from ..dependencies import (
    get_simulation_loop_dependency,
    get_agent_manager_dependency,
    get_kg_client_dependency # Add KG client dependency
)
# Import API Schemas
from ..schemas import (
    SimulationStatusResponse, AgentBasicInfo, AgentStatusResponse, AgentInventoryItem, NodeIDType
)
# Import helper function from perception (or duplicate/move it)
# Let's reuse the one from perception for now
from ...agents.perception import get_agent_inventory

logger = logging.getLogger(__name__)
router = APIRouter()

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

# We might add POST /simulation/tick later if needed

@router.get("/agents", response_model=List[AgentBasicInfo], tags=["Agents"])
async def list_active_agents(
    agent_manager: AgentManager = Depends(get_agent_manager_dependency),
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency) # Inject KG
):
    """List the node_ids and names of all currently registered agents."""
    logger.debug("API Request: List active agents")
    agent_list = []
    if not agent_manager.agents:
        logger.debug("No agents currently registered.")
        return []

    for agent_id in agent_manager.agents.keys():
        # Attempt to get agent name from KG for better display
        agent_name = None
        try:
             agent_data = await kg_client.get_node(agent_id)
             if agent_data:
                 agent_name = agent_data.get("name")
        except Exception as e:
             logger.warning(f"Could not fetch KG data for agent {agent_id} during list: {e}")
        agent_list.append(AgentBasicInfo(node_id=agent_id, name=agent_name or str(agent_id))) # Fallback to ID if name missing
    return agent_list


@router.get("/agents/{agent_id}", response_model=AgentStatusResponse, tags=["Agents"])
async def get_agent_status(
    agent_id: NodeIDType,
    agent_manager: AgentManager = Depends(get_agent_manager_dependency),
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency)
):
    """Get the detailed status and inventory for a specific agent."""
    logger.debug(f"API Request: Get status for agent {agent_id}")

    is_registered = agent_id in agent_manager.agents
    kg_data = None
    inventory_details: List[AgentInventoryItem] = []
    error_msg = None

    try:
        # Fetch current KG data for the agent
        kg_data = await kg_client.get_node(agent_id)
        if not kg_data and is_registered:
             # Agent is registered but node data missing in KG - potential inconsistency
             logger.warning(f"Agent {agent_id} is registered but KG node data not found.")
             error_msg = "Agent registered but KG node data missing."
        elif not kg_data and not is_registered:
             raise HTTPException(status_code=404, detail=f"Agent with ID '{agent_id}' not found.")

        # Fetch inventory using the helper from perception
        # Note: This uses the same get_agent_inventory as perception
        inventory_nodes = await get_agent_inventory(kg_client, agent_id)
        for item_node in inventory_nodes:
             inventory_details.append(AgentInventoryItem(
                 node_id=item_node.get("node_id", "UNKNOWN"),
                 name=item_node.get("name"),
                 description=item_node.get("description")
             ))

    except HTTPException:
        raise # Re-raise HTTP 404
    except Exception as e:
        logger.exception(f"Error fetching status for agent {agent_id}: {e}")
        error_msg = f"Failed to retrieve full agent status: {e}"
        # Return partial data if possible, or raise 500? Let's return partial.

    return AgentStatusResponse(
        node_id=agent_id,
        is_registered=is_registered,
        kg_data=kg_data,
        inventory=inventory_details,
        error=error_msg
    )