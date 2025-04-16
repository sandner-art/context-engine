# context_engine/modules/memory/memory_manager.py

import logging
import time
import uuid
import json # <<< Import json module
from typing import List, Optional, Dict, Any

# Import base classes/types needed
from context_engine.kg.base import BaseKnowledgeGraph, NodeID, NodeData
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
    """
    logger.info(f"add_memory received kg client of type: {type(kg)}") # Keep this log
    memory_id = f"mem_{uuid.uuid4()}"
    timestamp = time.time()

    # Prepare memory data dictionary for validation
    # Note: Pydantic model might not have content_json, we add it later
    memory_data_dict_for_validation: Dict[str, Any] = {
        "node_id": memory_id,
        "event_type": event_type.upper(),
        "timestamp": timestamp,
        "content": content, # Keep content as dict initially for Pydantic model
        **kwargs
    }
    # Dictionary to actually store in KG
    kg_memory_data: Dict[str, Any] = {}

    try:
        # Validate with Pydantic first (using the original dict for content)
        memory_node = MemoryNode(**memory_data_dict_for_validation)
        # Dump model to dict, still has content as dict here
        kg_memory_data = memory_node.model_dump(exclude_unset=True)
        # Ensure 'type' property is present (used by Neo4j add_node for label)
        if 'type' not in kg_memory_data:
            kg_memory_data['type'] = "Memory" # Default if not in model

        # --- SERIALIZE 'content' TO JSON STRING for storage ---
        if 'content' in kg_memory_data and isinstance(kg_memory_data['content'], dict):
            try:
                # Store serialized string under 'content_json'
                kg_memory_data['content_json'] = json.dumps(kg_memory_data['content'])
                # --- >>> REMOVE THE ORIGINAL DICT before saving to KG <<< ---
                del kg_memory_data['content']
                # --- >>> END REMOVAL <<< ---
                logger.debug(f"Serialized memory content and removed original dict for {memory_id}")
            except TypeError as json_e:
                 logger.error(f"Failed to serialize memory content dict to JSON for {memory_id}: {json_e}. Content: {memory_data_dict_for_validation.get('content')}", exc_info=True)
                 return None # Skip memory if content can't be serialized
        elif 'content' in kg_memory_data:
             # Handle case where content exists but isn't a dict (e.g., simple string)
             logger.warning(f"Memory content for {memory_id} is not a dict ({type(kg_memory_data['content'])}), attempting str conversion for content_json.")
             try:
                  kg_memory_data['content_json'] = str(kg_memory_data['content'])
                  del kg_memory_data['content'] # Still remove original
             except Exception as str_e:
                  logger.error(f"Could not convert non-dict content to string for {memory_id}: {str_e}")
                  # Decide: keep original? remove? store error? Let's remove and store error msg.
                  if 'content' in kg_memory_data: del kg_memory_data['content']
                  kg_memory_data['content_json'] = f"Error: Content not serializable (type: {type(memory_data_dict_for_validation.get('content'))})"
        else:
             # Case where content was not present initially
             logger.debug(f"No 'content' field found in memory data for {memory_id}. 'content_json' will not be added.")
             # No need to add content_json if content never existed

    except Exception as e:
         # Catch Pydantic validation errors or model_dump errors
         logger.error(f"Memory data validation/dump FAILED for agent {agent_id}: {e}. Input Data: {memory_data_dict_for_validation}", exc_info=True)
         return None # Don't proceed if validation fails

    # Final check if data structure is usable
    if not kg_memory_data or 'node_id' not in kg_memory_data:
         logger.error(f"Memory data is empty or missing node_id after validation/serialization for agent {agent_id}.")
         return None

    # --- Create Node and Edges ---
    try:
        # kg_memory_data now contains 'content_json' (if applicable) but not 'content' dict
        logger.info(f"Calling kg.add_node for memory. ID: {memory_id}, Data: {kg_memory_data}")
        # Pass data only, Neo4j impl extracts 'type' for label
        await kg.add_node(memory_id, data=kg_memory_data)

        # Add REMEMBERS edge (check memory node was actually created first)
        if await kg.has_node(memory_id):
             if await kg.has_node(agent_id):
                 await kg.add_edge(agent_id, memory_id, data={"relation_type": "REMEMBERS", "timestamp": timestamp})
             else: logger.warning(f"Cannot add REMEMBERS edge: Agent node {agent_id} not found.")

             # Add INVOLVES edges
             if involved_entities:
                 for entity_id in involved_entities:
                     if await kg.has_node(entity_id):
                         await kg.add_edge(memory_id, entity_id, data={"relation_type": "INVOLVES"})
                     else: logger.warning(f"Cannot link memory '{memory_id}' to non-existent entity '{entity_id}'.")

             logger.debug(f"Added memory node/edges for '{memory_id}' agent '{agent_id}'.")
             return memory_id # Return ID only if node and edges were likely added successfully
        else:
             # This case indicates add_node failed despite no exception being caught here
             # (though add_node logs errors internally now)
             logger.error(f"Memory node {memory_id} not found after add attempt. Edges not added.")
             return None

    except Exception as e:
        # Catch errors during kg.add_node or kg.add_edge if they somehow weren't caught lower down
        logger.exception(f"Failed to add memory node/edges transactionally for agent {agent_id} to KG: {e}")
        # Optional: Attempt to clean up partially created memory node if needed?
        # try: await kg.remove_node(memory_id) except: pass
        return None

async def retrieve_recent_memories(
    kg: BaseKnowledgeGraph,
    agent_id: NodeID,
    limit: int = 5,
    involving: Optional[NodeID] = None # Optional: Filter memories involving a specific entity
) -> List[NodeData]:
    """
    Retrieves the 'limit' most recent memory nodes for a given agent,
    optionally filtering for memories involving another specific entity.
    Deserializes the 'content_json' property back into a dictionary 'content'.
    Returns the data of the memory nodes.
    """
    logger.debug(f"Retrieving max {limit} recent memories for agent '{agent_id}' (involving: {involving})...")
    memories: List[NodeData] = []
    try:
        # 1. Find REMEMBERS edges originating from the agent
        # Adapt based on expected find_edges return format from current KG impl
        remember_edges = await kg.find_edges({"u": agent_id, "relation_type": "REMEMBERS"})
        if not remember_edges: return []

        memory_ids = []
        if remember_edges and isinstance(remember_edges[0], tuple):
            # Check length for safety, assume v (index 1) is the memory node ID
            if len(remember_edges[0]) >= 2:
                memory_ids = [edge[1] for edge in remember_edges]

        if not memory_ids:
             logger.debug(f"No REMEMBERS edges found for agent {agent_id} leading to memory nodes.")
             return []

        # 2. Get data for all memory nodes found
        memory_nodes_data: List[NodeData] = []
        for mem_id in memory_ids:
             data = await kg.get_node(mem_id)
             if data:
                 # Ensure node_id is present for reference
                 if 'node_id' not in data: data['node_id'] = mem_id

                 # --- DESERIALIZE 'content_json' back to 'content' dict ---
                 if 'content_json' in data and isinstance(data['content_json'], str):
                     try:
                         data['content'] = json.loads(data['content_json']) # Parse string back to dict
                         # Optionally remove content_json if not needed downstream
                         # del data['content_json']
                     except json.JSONDecodeError as json_e:
                         logger.warning(f"Failed to deserialize content_json for memory {mem_id}: {json_e}. Raw: '{data['content_json']}'")
                         # Provide fallback structure for 'content'
                         data['content'] = {"error": "Deserialization failed", "raw_content": data['content_json']}
                 elif 'content' not in data:
                      # Ensure content key exists even if json was missing/invalid
                      logger.warning(f"Memory node {mem_id} missing 'content_json'. Setting empty 'content'.")
                      data['content'] = {}
                 # --- END DESERIALIZATION ---

                 memory_nodes_data.append(data)
             else:
                  logger.warning(f"Could not retrieve node data for memory ID: {mem_id}")


        # 3. Filter by 'involving' if specified
        if involving:
             filtered_memory_data = []
             for mem_data in memory_nodes_data:
                 mem_id = mem_data.get('node_id')
                 if not mem_id: continue
                 # Check if an INVOLVES edge exists from this memory to the target entity
                 # Adapt based on find_edges return format
                 involves_edges = await kg.find_edges({"u": mem_id, "v": involving, "relation_type": "INVOLVES"})
                 if involves_edges:
                     filtered_memory_data.append(mem_data)
             memory_nodes_data = filtered_memory_data # Replace with filtered list


        # 4. Sort by timestamp (descending) and take limit
        # Ensure timestamp exists and is numeric for sorting
        memory_nodes_data.sort(
             key=lambda x: x.get("timestamp", 0) if isinstance(x.get("timestamp"), (int, float)) else 0,
             reverse=True
        )
        memories = memory_nodes_data[:limit]

        logger.debug(f"Retrieved {len(memories)} deserialized memories for agent '{agent_id}' (involving: {involving}).")

    except Exception as e:
        logger.exception(f"Error retrieving memories for agent {agent_id}: {e}")

    return memories