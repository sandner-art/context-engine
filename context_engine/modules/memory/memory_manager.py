# context_engine/modules/memory/memory_manager.py
import logging
import time
import uuid
import json
from typing import List, Optional, Dict, Any

from context_engine.kg.base import BaseKnowledgeGraph, NodeID, NodeData
# Import specific KG types for isinstance checks
from context_engine.kg.memory import MemoryKnowledgeGraph
try:
    from context_engine.kg.neo4j import Neo4jKnowledgeGraph
    NEO4J_AVAILABLE = True
except ImportError:
    Neo4jKnowledgeGraph = None # Define as None if import fails
    NEO4J_AVAILABLE = False

# Import the Pydantic model for validation
from .memory_models import MemoryNode

logger = logging.getLogger(__name__)

async def add_memory(
    kg: BaseKnowledgeGraph,
    agent_id: NodeID, # The agent whose memory this is
    event_type: str,
    content: Dict[str, Any], # Content is initially a dictionary
    involved_entities: Optional[List[NodeID]] = None,
    **kwargs # Allow passing extra MemoryNode fields like emotional_valence
) -> Optional[NodeID]:
    """
    Creates a memory node in the KG and links it to the agent and involved entities.
    Serializes the 'content' dictionary to a JSON string 'content_json' for Neo4j compatibility
    and removes the original 'content' dict before saving.
    Ensures node type/label is 'memory' (lowercase).
    """
    logger.debug(f"add_memory called for agent {agent_id}, event {event_type} using KG {type(kg)}") # Debug entry
    memory_id = f"mem_{uuid.uuid4()}"
    timestamp = time.time()

    # Prepare memory data dictionary for validation
    memory_data_dict_for_validation: Dict[str, Any] = {
        "node_id": memory_id,
        "event_type": event_type.upper(),
        "timestamp": timestamp,
        "content": content, # Keep content as dict initially for Pydantic model
        "type": "memory", # Explicitly set type/label here
        **kwargs
    }
    # Dictionary to actually store in KG
    kg_memory_data: Dict[str, Any] = {}

    try:
        # Validate with Pydantic first
        memory_node = MemoryNode(**memory_data_dict_for_validation)
        # Dump model to dict, potentially excluding unset optional fields
        kg_memory_data = memory_node.model_dump(exclude_unset=True)
        # Ensure 'type' property is lowercase 'memory'
        kg_memory_data['type'] = "memory"

        # --- SERIALIZE 'content' TO JSON STRING for storage ---
        if 'content' in kg_memory_data and isinstance(kg_memory_data['content'], dict):
            try:
                kg_memory_data['content_json'] = json.dumps(kg_memory_data['content'])
                del kg_memory_data['content'] # Remove original dict
                logger.debug(f"Serialized memory content for {memory_id}")
            except TypeError as json_e:
                 logger.error(f"Failed to serialize content dict for {memory_id}: {json_e}", exc_info=True)
                 return None # Skip memory if content can't be serialized
        elif 'content' in kg_memory_data: # Handle non-dict content if needed
             logger.warning(f"Memory content for {memory_id} is not dict ({type(kg_memory_data['content'])}), converting to string for content_json.")
             try:
                  kg_memory_data['content_json'] = str(kg_memory_data['content'])
                  del kg_memory_data['content']
             except Exception as str_e:
                  logger.error(f"Could not convert non-dict content to string for {memory_id}: {str_e}")
                  if 'content' in kg_memory_data: del kg_memory_data['content']
                  kg_memory_data['content_json'] = f"Error: Content not serializable (type: {type(memory_data_dict_for_validation.get('content'))})"
        else:
             logger.debug(f"No 'content' field for {memory_id}, 'content_json' not added.")


    except Exception as e: # Catch Pydantic validation errors or model_dump errors
         logger.error(f"Memory data validation/dump FAILED for agent {agent_id}: {e}. Input: {memory_data_dict_for_validation}", exc_info=True)
         return None

    # Final check if data structure is usable
    if not kg_memory_data or 'node_id' not in kg_memory_data:
         logger.error(f"Memory data empty/missing node_id after validation/serialization for agent {agent_id}.")
         return None

    # --- Create Node and Edges ---
    try:
        logger.info(f"Calling kg.add_node for memory. ID: {memory_id}, Data Type: {kg_memory_data.get('type')}, Keys: {list(kg_memory_data.keys())}")
        # Pass data only, Neo4j impl uses 'type' key for label if present
        await kg.add_node(memory_id, data=kg_memory_data)

        # Check if node was created before adding edges
        if await kg.has_node(memory_id):
             logger.debug(f"Memory node {memory_id} confirmed created.")
             # Add REMEMBERS edge
             if await kg.has_node(agent_id):
                 rel_data_rem = {"relation_type": "REMEMBERS", "timestamp": timestamp}
                 logger.debug(f"Attempting REMEMBERS edge: ({agent_id})-[{rel_data_rem}]->({memory_id})")
                 edge_id_rem = await kg.add_edge(agent_id, memory_id, data=rel_data_rem)
                 logger.info(f"Created REMEMBERS edge result for {agent_id} -> {memory_id}: {edge_id_rem}")
             else: logger.warning(f"Cannot add REMEMBERS edge: Agent node {agent_id} not found.")

             # Add INVOLVES edges
             if involved_entities:
                 for entity_id in involved_entities:
                     if await kg.has_node(entity_id):
                         rel_data_inv = {"relation_type": "INVOLVES"}
                         logger.debug(f"Attempting INVOLVES edge: ({memory_id})-[{rel_data_inv}]->({entity_id})")
                         edge_id_inv = await kg.add_edge(memory_id, entity_id, data=rel_data_inv)
                         logger.info(f"Created INVOLVES edge result {memory_id} -> {entity_id}: {edge_id_inv}")
                     else: logger.warning(f"Cannot link memory '{memory_id}' to non-existent entity '{entity_id}'.")

             logger.debug(f"Finished adding memory node/edges for '{memory_id}' agent '{agent_id}'.")
             return memory_id
        else:
             logger.error(f"Memory node {memory_id} not found after add attempt. Edges not added.")
             return None

    except Exception as e:
        logger.exception(f"Failed to add memory node/edges transactionally for agent {agent_id} to KG: {e}")
        # Optional: Attempt cleanup? try: await kg.remove_node(memory_id) except: pass
        return None


# <<< MODIFIED FUNCTION to handle Neo4j >>>
async def retrieve_recent_memories(
    kg: BaseKnowledgeGraph,
    agent_id: NodeID,
    limit: int = 5,
    involving: Optional[NodeID] = None
) -> List[NodeData]:
    """
    Retrieves the 'limit' most recent memory nodes for a given agent,
    optionally filtering for memories involving another specific entity.
    Handles both MemoryKG and Neo4jKG backends.
    Deserializes 'content_json' back to 'content'. Returns list of node data dicts.
    """
    logger.debug(f"Retrieving max {limit} memories for agent '{agent_id}' (involving: {involving}) using KG type: {type(kg)}")
    # Initialize memories_data here to ensure it's always defined before post-processing
    memories_data: List[NodeData] = []

    try:
        # --- Backend Specific Logic ---
        if Neo4jKnowledgeGraph and isinstance(kg, Neo4jKnowledgeGraph):
            # --- Neo4j Cypher Query ---
            # Match agent (assuming label Character), follow REMEMBERS to memory (label memory),
            # optionally filter by INVOLVES, order by timestamp, limit results.
            # Return node properties.
            cypher = f"""
                MATCH (agent:Character {{node_id: $agent_id}})-[r:REMEMBERS]->(mem:memory)
                """
            params = {"agent_id": agent_id, "limit": limit}

            # Add WHERE clause for INVOLVES filter if provided
            if involving:
                # Check existence of an outgoing INVOLVES relationship to the target node_id
                cypher += f"""
                WHERE EXISTS {{ (mem)-[:INVOLVES]->({{node_id: $involving_id}}) }}
                """
                params["involving_id"] = involving

            # Add RETURN clause with sorting and limit
            cypher += f"""
                WITH mem
                ORDER BY mem.timestamp DESC
                LIMIT $limit
                RETURN properties(mem) AS mem_data, elementId(mem) as internal_id
                """

            logger.debug(f"Executing Neo4j memory query: {cypher} with params: {params}")
            # --- FIX: Call the correct internal method name ---
            logger.debug(f"Attempting kg._execute_query for agent {agent_id}...")
            results = await kg._execute_query(cypher, params) # Use _execute_query
            # --- END FIX ---
            logger.debug(f"kg._execute_query completed for agent {agent_id}. Result type: {type(results)}, Length: {len(results) if results is not None else 'N/A'}")

            # Process Neo4j results
            if results:
                # Extract the properties dictionary from each record
                raw_mems = [record["mem_data"] for record in results if record and "mem_data" in record]
                logger.debug(f"Neo4j query returned {len(raw_mems)} raw memory nodes.")
                # Ensure node_id is present in the properties dict
                for i, mem_props in enumerate(raw_mems):
                    if 'node_id' not in mem_props:
                        # Fallback using internal ID if node_id property was missing
                        if "internal_id" in results[i]:
                             internal_neo4j_id = results[i]['internal_id']
                             logger.warning(f"Memory node missing 'node_id' property, using internal ID {internal_neo4j_id} as placeholder.")
                             mem_props['node_id'] = internal_neo4j_id # Not ideal, but helps identify
                        else:
                             logger.error(f"Memory node missing 'node_id' property AND internal_id not returned!")
                             mem_props['node_id'] = f"missing_id_{i}" # Placeholder

                memories_data = raw_mems # Assign results to the list to be processed
            else:
                 logger.debug(f"Neo4j memory query returned no results for agent {agent_id}.")


        elif isinstance(kg, MemoryKnowledgeGraph):
            # --- MemoryKG Logic ---
            logger.debug("Using MemoryKG logic for memory retrieval.")
            remember_edges = await kg.find_edges({"u": agent_id, "relation_type": "REMEMBERS"})
            if not remember_edges: return []

            memory_ids = [edge[1] for edge in remember_edges if len(edge) >= 2]
            if not memory_ids: return []

            # Get data for all potential memory nodes
            all_memory_nodes_data = []
            for mem_id in memory_ids:
                data = await kg.get_node(mem_id)
                # Ensure it's actually a memory node based on type property
                if data and data.get("type", "").lower() == "memory":
                    if 'node_id' not in data: data['node_id'] = mem_id # Ensure ID is present
                    all_memory_nodes_data.append(data)

            # Filter by 'involving' if specified
            if involving:
                filtered_memory_data = []
                for mem_data in all_memory_nodes_data:
                    mem_id = mem_data.get('node_id')
                    if not mem_id: continue
                    # Check outgoing INVOLVES edge from memory to the entity
                    involves_edges = await kg.find_edges({"u": mem_id, "v": involving, "relation_type": "INVOLVES"})
                    if involves_edges: filtered_memory_data.append(mem_data)
                all_memory_nodes_data = filtered_memory_data

            # Sort by timestamp and limit
            all_memory_nodes_data.sort(
                key=lambda x: x.get("timestamp", 0) if isinstance(x.get("timestamp"), (int, float)) else 0,
                reverse=True
            )
            memories_data = all_memory_nodes_data[:limit] # Assign results
            logger.debug(f"MemoryKG logic retrieved {len(memories_data)} memory nodes.")

        else:
            logger.error(f"Unsupported KG type for memory retrieval: {type(kg)}")
            return [] # Return empty list for unsupported types

        # --- Post-processing: Deserialize content_json ---
        logger.debug(f"Starting post-processing for {len(memories_data)} retrieved memories...")
        processed_memories = []
        for mem_data in memories_data:
            mem_id = mem_data.get('node_id', 'unknown_id') # Get ID for logging
            # Deserialize content_json if present
            if 'content_json' in mem_data and isinstance(mem_data['content_json'], str):
                try:
                    mem_data['content'] = json.loads(mem_data['content_json'])
                    # Decide whether to keep content_json: del mem_data['content_json']
                except json.JSONDecodeError as json_e:
                    logger.warning(f"Failed deserialize content_json for mem {mem_id}: {json_e}")
                    # Provide fallback content structure
                    mem_data['content'] = {"error": "Deserialization failed", "raw_content": mem_data['content_json']}
            elif 'content' not in mem_data: # Ensure 'content' key exists
                 logger.debug(f"Memory node {mem_id} missing 'content_json'. Setting empty 'content'.")
                 mem_data['content'] = {}

            # Ensure standard fields expected by MemoryNode schema are present (set to None if missing)
            # This helps the API response validation List[MemoryNodeSchema]
            for field in MemoryNode.model_fields:
                 if field not in mem_data:
                     mem_data[field] = None # Set missing optional fields to None

            processed_memories.append(mem_data)

        logger.debug(f"Returning {len(processed_memories)} processed memories for agent '{agent_id}'.")
        return processed_memories

    except Exception as e:
        # Log the full traceback for any unexpected error during retrieval
        logger.exception(f"Error DURING memory retrieval for agent {agent_id}: {e}")
        return [] # Return empty list on error