# context_engine/modules/memory/memory_manager.py

import logging
import time
import uuid # For generating unique memory IDs
from typing import List, Optional, Dict, Any

from context_engine.kg.base import BaseKnowledgeGraph, NodeID, NodeData
from .memory_models import MemoryNode # Import the schema

logger = logging.getLogger(__name__)

async def add_memory(
    kg: BaseKnowledgeGraph,
    agent_id: NodeID, # The agent whose memory this is
    event_type: str,
    content: Dict[str, Any],
    involved_entities: Optional[List[NodeID]] = None,
    **kwargs # Allow passing extra MemoryNode fields like emotional_valence
) -> Optional[NodeID]:
    """
    Creates a memory node in the KG and links it to the agent and involved entities.
    """
    logger.info(f"add_memory received kg client of type: {type(kg)}")
    memory_id = f"mem_{uuid.uuid4()}" # Generate unique ID
    timestamp = time.time()

    # Prepare memory data using the Pydantic model
    memory_data_dict: Dict[str, Any] = {
        "node_id": memory_id,
        "event_type": event_type.upper(),
        "timestamp": timestamp,
        "content": content,
        **kwargs # Add any extra fields passed
    }
    # Validate with Pydantic (optional but good practice)
    try:
        memory_node = MemoryNode(**memory_data_dict)
        # Use model_dump for KG storage if KG requires plain dicts
        kg_memory_data = memory_node.model_dump(exclude_unset=True)
        logger.info(f"Calling kg.add_node for memory. ID: {memory_id}, Data: {kg_memory_data}, KwargsType: Memory")
        await kg.add_node(memory_id, data=kg_memory_data, type="Memory")
    except Exception as e:
         logger.error(f"Memory data validation failed for agent {agent_id}: {e}. Data: {memory_data_dict}")
         # Fallback to raw dict if validation fails? Or skip memory?
         kg_memory_data = memory_data_dict # Use raw dict as fallback

    try:
        # ... (prepare kg_memory_data) ...
        logger.info(f"Calling kg.add_node for memory. ID: {memory_id}, Data: {kg_memory_data}, KwargsType: Memory") # <--- ADD TEMP LOG
        await kg.add_node(memory_id, data=kg_memory_data, type="Memory")

        # 2. Add REMEMBERS edge from agent to memory
        await kg.add_edge(agent_id, memory_id, data={"relation_type": "REMEMBERS", "timestamp": timestamp})

        # 3. Add INVOLVES edges from memory to other entities
        if involved_entities:
            for entity_id in involved_entities:
                if await kg.has_node(entity_id): # Check if entity exists
                    await kg.add_edge(memory_id, entity_id, data={"relation_type": "INVOLVES"})
                else:
                     logger.warning(f"Cannot link memory '{memory_id}' to non-existent entity '{entity_id}'.")

        # TODO: Add PRECEDES edges to link memories chronologically (more complex)

        logger.debug(f"Added memory '{memory_id}' for agent '{agent_id}'. Type: {event_type}")
        return memory_id

    except Exception as e:
        logger.exception(f"Failed to add memory for agent {agent_id}: {e}")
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
    Returns the data of the memory nodes.
    """
    logger.debug(f"Retrieving max {limit} recent memories for agent '{agent_id}' (involving: {involving})...")
    memories = []
    try:
        # 1. Find REMEMBERS edges originating from the agent
        remember_edges = await kg.find_edges({"u": agent_id, "relation_type": "REMEMBERS"})
        if not remember_edges:
            return []

        memory_ids = [edge[1] for edge in remember_edges] # Get the target node (memory ID)

        # 2. Get data for all memory nodes found
        memory_nodes_data = []
        for mem_id in memory_ids:
             data = await kg.get_node(mem_id)
             if data:
                 # Ensure node_id is present for sorting/reference
                 if 'node_id' not in data: data['node_id'] = mem_id
                 memory_nodes_data.append(data)

        # 3. Filter by 'involving' if specified
        if involving:
             filtered_memory_data = []
             for mem_data in memory_nodes_data:
                 mem_id = mem_data.get('node_id')
                 if not mem_id: continue
                 # Check if an INVOLVES edge exists from this memory to the target entity
                 involves_edges = await kg.find_edges({"u": mem_id, "v": involving, "relation_type": "INVOLVES"})
                 if involves_edges:
                     filtered_memory_data.append(mem_data)
             memory_nodes_data = filtered_memory_data # Replace with filtered list


        # 4. Sort by timestamp (descending) and take limit
        memory_nodes_data.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
        memories = memory_nodes_data[:limit]

        logger.debug(f"Retrieved {len(memories)} memories for agent '{agent_id}' (involving: {involving}).")

    except Exception as e:
        logger.exception(f"Error retrieving memories for agent {agent_id}: {e}")

    return memories