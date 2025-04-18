# context_engine/api/endpoints/kg_inspector.py

import logging
from fastapi import APIRouter, Depends, HTTPException, Query, Body, Request
from typing import List, Dict, Any, Optional

# Import KG base class and ID types
from ...kg.base import BaseKnowledgeGraph, NodeID, EdgeData # <<< Added EdgeData
# Import API Schemas
from ..schemas import (
    NodeResponse, NeighborResponse, NodeFindRequest, NodeFindResponse,
    EdgeFindRequest, EdgeFindResponse, EdgeDetail, NodeIDType,
    RelationshipCheckRequest, RelationshipCheckResponse # <<< Added new schemas
)
# Import KG dependency provider (HTTP version)
from ..dependencies import get_kg_client_dependency

logger = logging.getLogger(__name__)
router = APIRouter() # Assuming tags=['Knowledge Graph'] applied when included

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
            # Ensure node_id is part of the response if not already in data
            if 'node_id' not in node_data:
                 node_data['node_id'] = node_id # Add it if missing
            return NodeResponse(node_id=node_id, data=node_data)
        else:
            raise HTTPException(status_code=404, detail=f"Node with ID '{node_id}' not found.")
    except HTTPException:
        raise # Re-raise explicit HTTP exceptions
    except Exception as e:
        logger.exception(f"Error getting node {node_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve node {node_id}: {e}")

@router.get("/kg/nodes/{node_id}/neighbors", response_model=NeighborResponse, tags=["Knowledge Graph"])
async def get_node_neighbors(
    node_id: NodeIDType,
    # Example query param: ?direction=outgoing / incoming / both (needs KG impl support)
    # direction: str = Query("outgoing", description="Direction of neighbors (outgoing, incoming, both)"),
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency)
):
    """Retrieve the node_ids of immediate neighbors (default: outgoing relationships)."""
    logger.debug(f"API Request: Get neighbors for node ID: {node_id}")
    try:
        if not await kg_client.has_node(node_id):
             raise HTTPException(status_code=404, detail=f"Node with ID '{node_id}' not found.")
        # TODO: Extend BaseKnowledgeGraph and implementations to support direction parameter
        neighbors = await kg_client.get_neighbors(node_id) # Currently gets successors (outgoing)
        return NeighborResponse(node_id=node_id, neighbors=neighbors)
    except HTTPException:
        raise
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
    # Use the updated EdgeFindRequest schema
    request_body: EdgeFindRequest = Body(...),
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency)
):
    """
    Find edges matching conditions: 'u', 'v', 'relation_type', and/or properties.
    """
    logger.debug(f"API Request: Find edges with conditions: {request_body.model_dump(exclude_none=True)}")
    # Construct conditions dict for the backend method, handling optional fields
    conditions: Dict[str, Any] = {}
    if request_body.u is not None: conditions['u'] = request_body.u
    if request_body.v is not None: conditions['v'] = request_body.v
    if request_body.relation_type is not None: conditions['relation_type'] = request_body.relation_type
    if request_body.properties: conditions.update(request_body.properties) # Add properties if provided

    if not conditions: # Ensure at least one condition is present
         raise HTTPException(status_code=400, detail="At least one condition (u, v, relation_type, or properties) must be provided.")

    try:
        # Assuming find_edges returns List[Tuple[u, v, key or type, props_dict]]
        # This part needs careful adaptation based on EXACTLY what your specific
        # MemoryKG and Neo4jKG find_edges methods return.
        raw_edges = await kg_client.find_edges(conditions)
        logger.debug(f"Raw edges found: {len(raw_edges)}")

        detailed_edges: List[EdgeDetail] = []
        if raw_edges:
            # Check the type/structure of the first element to adapt
            first_edge = raw_edges[0]
            logger.debug(f"First raw edge structure: {first_edge} (type: {type(first_edge)})")

            # --- Adaptation Logic (Needs Verification) ---
            # Example: Neo4j often returns node objects or property dicts
            if isinstance(first_edge, dict) and 'u' in first_edge and 'v' in first_edge and 'r' in first_edge:
                 # Assume format like {'u':{props}, 'v':{props}, 'r':{props}}
                 logger.debug("Adapting dict format (u, v, r keys)")
                 for edge_dict in raw_edges:
                     u_node = edge_dict.get('u', {})
                     v_node = edge_dict.get('v', {})
                     r_props = edge_dict.get('r', {})
                     u_id = u_node.get('node_id', 'unknown_u')
                     v_id = v_node.get('node_id', 'unknown_v')
                     # Neo4j rel type usually isn't in props, but relation_type might be
                     rel_type = r_props.get('relation_type') # Check if explicitly stored
                     # If not, maybe get the actual Neo4j type? Requires driver access.
                     detailed_edges.append(EdgeDetail(u=u_id, v=v_id, relation_type=rel_type, properties=r_props))

            # Example: Tuple format (u_id, v_id, key/type, props_dict)
            elif isinstance(first_edge, tuple) and len(first_edge) >= 3:
                 logger.debug("Adapting tuple format (u, v, key/type, [props])")
                 for edge_tuple in raw_edges:
                     u, v = edge_tuple[0], edge_tuple[1]
                     edge_data = {}
                     rel_type = None
                     # Try to get properties dict if it exists (index 3)
                     if len(edge_tuple) > 3 and isinstance(edge_tuple[3], dict):
                         edge_data = edge_tuple[3]
                         rel_type = edge_data.get('relation_type') # Check props first
                     # If no props dict, maybe index 2 is the type string?
                     if not rel_type and isinstance(edge_tuple[2], str):
                          rel_type = edge_tuple[2]
                     # If rel_type still None, maybe it's in the edge_data from props?
                     if not rel_type: rel_type = edge_data.get('relation_type')

                     detailed_edges.append(EdgeDetail(u=u, v=v, relation_type=rel_type, properties=edge_data))
            else:
                 logger.error(f"Unrecognized raw edge format from kg_client.find_edges: {first_edge}")
            # --- End Adaptation ---

        return EdgeFindResponse(matching_edges=detailed_edges)

    except Exception as e:
        logger.exception(f"Error finding edges with conditions {conditions}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to find edges: {e}")


# <<< NEW ENDPOINT for Relationship Check >>>
@router.post("/kg/find_relationship", response_model=RelationshipCheckResponse, tags=["Knowledge Graph"])
async def find_relationship_between_nodes(
    request_body: RelationshipCheckRequest = Body(...),
    kg_client: BaseKnowledgeGraph = Depends(get_kg_client_dependency)
):
    """Check if a relationship exists between two nodes, optionally filtering by type."""
    u_id = request_body.u_node_id
    v_id = request_body.v_node_id
    rel_type = request_body.relation_type
    logger.debug(f"API Request: Check relationship ({u_id})-[{rel_type or 'ANY'}]->({v_id})")

    try:
        # Basic node existence check (optional but recommended)
        if not await kg_client.has_node(u_id):
            raise HTTPException(status_code=404, detail=f"Source node '{u_id}' not found.")
        if not await kg_client.has_node(v_id):
             raise HTTPException(status_code=404, detail=f"Target node '{v_id}' not found.")

        # Use find_edges with specific conditions
        conditions: Dict[str, Any] = {"u": u_id, "v": v_id}
        if rel_type:
            # Ensure case matches Neo4j expectations if needed, or handle in KG impl
            conditions["relation_type"] = rel_type

        logger.debug(f"Calling kg_client.find_edges with conditions: {conditions}")
        found_edges = await kg_client.find_edges(conditions)
        logger.debug(f"kg_client.find_edges returned {len(found_edges)} edges.")

        exists = bool(found_edges)
        count = len(found_edges)

        # Details currently omitted for simplicity
        details = None

        return RelationshipCheckResponse(exists=exists, count=count, details=details)

    except HTTPException:
        raise # Re-raise known HTTP errors
    except Exception as e:
        logger.exception(f"Error checking relationship ({u_id})->({v_id}): {e}")
        raise HTTPException(status_code=500, detail=f"Failed to check relationship: {e}")