# context_engine/api/endpoints/kg_inspector.py

import logging
from fastapi import APIRouter, Depends, HTTPException, Query, Body, Request
from typing import List, Dict, Any, Optional

# Import KG base class and ID types
from ...kg.base import BaseKnowledgeGraph, NodeID # Import specific types if needed later
# Import API Schemas
from ..schemas import (
    NodeResponse, NeighborResponse, NodeFindRequest, NodeFindResponse,
    EdgeFindRequest, EdgeFindResponse, EdgeDetail, NodeIDType
)
# Import KG dependency provider
from ..dependencies import get_kg_client_dependency

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/kg/nodes/{node_id}", response_model=NodeResponse, tags=["Knowledge Graph"])
async def get_node_by_id(
    node_id: NodeIDType,
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency)
):
    """Retrieve properties for a specific node by its node_id."""
    logger.debug(f"API Request: Get node details for ID: {node_id}")
    try:
        node_data = await kg_client.get_node(node_id)
        if node_data:
            return NodeResponse(node_id=node_id, data=node_data)
        else:
            raise HTTPException(status_code=404, detail=f"Node with ID '{node_id}' not found.")
    except Exception as e:
        logger.exception(f"Error getting node {node_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve node {node_id}: {e}")

@router.get("/kg/nodes/{node_id}/neighbors", response_model=NeighborResponse, tags=["Knowledge Graph"])
async def get_node_neighbors(
    node_id: NodeIDType,
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency)
):
    """Retrieve the node_ids of immediate neighbors (outgoing relationships)."""
    logger.debug(f"API Request: Get neighbors for node ID: {node_id}")
    try:
        # First check if node exists
        if not await kg_client.has_node(node_id):
             raise HTTPException(status_code=404, detail=f"Node with ID '{node_id}' not found.")
        neighbors = await kg_client.get_neighbors(node_id)
        return NeighborResponse(node_id=node_id, neighbors=neighbors)
    except HTTPException:
        raise # Re-raise HTTP exceptions
    except Exception as e:
        logger.exception(f"Error getting neighbors for node {node_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve neighbors for node {node_id}: {e}")


@router.post("/kg/nodes/find", response_model=NodeFindResponse, tags=["Knowledge Graph"])
async def find_nodes_by_properties(
    request_body: NodeFindRequest = Body(...),
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency)
):
    """Find nodes matching specific property conditions provided in the request body."""
    logger.debug(f"API Request: Find nodes with conditions: {request_body.conditions}")
    if not request_body.conditions:
         raise HTTPException(status_code=400, detail="Conditions cannot be empty for find_nodes.")
    try:
        matching_ids = await kg_client.find_nodes(request_body.conditions)
        return NodeFindResponse(matching_node_ids=matching_ids)
    except Exception as e:
        logger.exception(f"Error finding nodes with conditions {request_body.conditions}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to find nodes: {e}")

@router.post("/kg/edges/find", response_model=EdgeFindResponse, tags=["Knowledge Graph"])
async def find_edges_by_conditions(
    request_body: EdgeFindRequest = Body(...),
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency)
):
    """
    Find edges matching conditions: 'u', 'v', 'relation_type', and/or properties.
    """
    logger.debug(f"API Request: Find edges with conditions: {request_body.conditions}")
    if not request_body.conditions:
         raise HTTPException(status_code=400, detail="Conditions cannot be empty for find_edges.")
    try:
        # Assuming find_edges returns List[Tuple[u, v, type, props]] for Neo4j
        # or List[Tuple[u, v, key]] for MemoryKG -> needs adapter or check
        raw_edges = await kg_client.find_edges(request_body.conditions)

        # Adapt the result to the EdgeDetail schema
        detailed_edges: List[EdgeDetail] = []
        if raw_edges:
            # Check the type of the first element to guess the format
            first_edge = raw_edges[0]
            if isinstance(first_edge, tuple) and len(first_edge) == 4 and isinstance(first_edge[3], dict):
                 # Assume Neo4j format: (u_id, v_id, rel_type, props_dict)
                 detailed_edges = [
                     EdgeDetail(u=u, v=v, relation_type=rtype, properties=props)
                     for u, v, rtype, props in raw_edges
                 ]
            elif isinstance(first_edge, tuple) and len(first_edge) == 3:
                 # Assume MemoryKG format: (u_id, v_id, key) - Need to get edge data
                 logger.warning("Adapting MemoryKG edge format for find_edges API - fetching edge data individually.")
                 for u, v, key in raw_edges:
                     edge_data = await kg_client.get_edge(u, v, key)
                     if edge_data:
                          # Base relation_type from data or default
                          rtype = edge_data.get("relation_type", "UNKNOWN")
                          detailed_edges.append(EdgeDetail(u=u, v=v, relation_type=rtype, properties=edge_data))
            else:
                 logger.error(f"Unrecognized edge format from kg_client.find_edges: {first_edge}")

        return EdgeFindResponse(matching_edges=detailed_edges)

    except Exception as e:
        logger.exception(f"Error finding edges with conditions {request_body.conditions}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to find edges: {e}")