**1. Testing Agent Memory Endpoint (`GET /api/v1/agents/{agent_id}/memories`)**

This endpoint retrieves recent memories for a specified agent.

*   **Prerequisites:**
    *   Know the `node_id` of an agent that should have memories (e.g., `player`, `player_dave`, `npc_goblin` after some interaction).
    *   The agent must have performed actions or heard speech that generate memories (`add_memory` must have been called successfully for them).
    *   The `retrieve_recent_memories` function in `memory_manager.py` must be correctly implemented for your KG backend (Neo4j in this case, including the `execute_query` method assumption).

*   **PowerShell Command (Basic - Get last 10 for 'player'):**

    ```powershell
    Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/api/v1/agents/player/memories
    ```
    *(Replace `player` with the correct agent ID like `player_dave` if needed)*

*   **PowerShell Command (With Parameters - Get last 5 involving 'npc_goblin'):**

    ```powershell
    Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/api/v1/agents/player/memories?limit=5&involving=npc_goblin
    ```
    *(Again, adjust `player` and `npc_goblin` IDs as needed)*

*   **Expected Output:**
    *   A JSON array `[]` if no memories are found.
    *   A JSON array of objects, where each object represents a memory and should match the structure defined by the `MemoryNode` schema in `schemas.py` (including fields like `node_id`, `event_type`, `timestamp`, and the deserialized `content` dictionary). Example:
        ```json
        [
          {
            "node_id": "mem_b1e8b320-b097-4fe6-a4d3-4b644b4fcfbe",
            "node_type": "memory",
            "event_type": "SPEECH_HEARD",
            "timestamp": 1744990573.190161,
            "content": {
              "speaker": "player",
              "message": "hello there"
            },
            "content_json": "{\"speaker\": \"player\", \"message\": \"hello there\"}", // May or may not be present depending on retrieve logic
            "emotional_valence": null,
            "sensory_details": null,
            "reliability": null
          },
          {
             "node_id": "mem_03c3f667-2f5c-4b0c-8e20-9819eddfb8e1",
             "node_type": "memory",
             "event_type": "ACTION_DROP",
             "timestamp": 1744992833.0030456,
             "content": {
                 "item_id": "key_01",
                 "location_id": "start_room"
             },
             "content_json": "{\"item_id\": \"key_01\", \"location_id\": \"start_room\"}",
             "emotional_valence": null,
             "sensory_details": null,
             "reliability": null
          }
        ]
        ```

*   **Troubleshooting:**
    *   **404 Not Found:** Agent ID doesn't exist in the KG, or the endpoint path is wrong.
    *   **500 Internal Server Error:** Likely an error in the `retrieve_recent_memories` function (e.g., bad Cypher query, issue connecting to DB, error processing results). Check backend logs for tracebacks.
    *   **Empty Array `[]`:** Agent exists but has no memories matching the criteria, or the query logic is incorrect.
    *   **Validation Error (less likely for GET):** The data returned from the KG doesn't match the `List[MemoryNodeSchema]` response model.

**2. Testing Relationship Check Endpoint (`POST /api/v1/kg/find_relationship`)**

This endpoint checks if relationships exist between two nodes.

*   **Prerequisites:**
    *   Know the `node_id` of the source (`u`) and target (`v`) nodes you want to check.
    *   Optionally know the exact relationship type (label) you're looking for (e.g., `REMEMBERS`, `INVOLVES`, `LOCATED_IN`, `HAS_ITEM`). Remember Neo4j types are often case-sensitive.

*   **PowerShell Command (Check if player REMEMBERS a specific memory):**

    ```powershell
    # Construct the request body as a PowerShell hashtable
    $body = @{
        u_node_id     = "player"
        v_node_id     = "mem_b25cebf3-4b32-47c8-ae2f-479e2e04e2e7" # Use an actual memory ID from previous test
        relation_type = "REMEMBERS"
    }

    # Convert the hashtable to JSON and send the POST request
    Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/kg/find_relationship -Body ($body | ConvertTo-Json) -ContentType "application/json"
    ```

*   **PowerShell Command (Check if player HAS_ITEM key_01):**

    ```powershell
    $body = @{
        u_node_id     = "player"
        v_node_id     = "key_01"
        relation_type = "HAS_ITEM"
    }
    Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/kg/find_relationship -Body ($body | ConvertTo-Json) -ContentType "application/json"
    ```

*   **PowerShell Command (Check if key_01 LOCATED_IN start_room):**

    ```powershell
    $body = @{
        u_node_id     = "key_01"
        v_node_id     = "start_room"
        relation_type = "LOCATED_IN"
    }
    Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/kg/find_relationship -Body ($body | ConvertTo-Json) -ContentType "application/json"
    ```

*   **PowerShell Command (Check ANY relationship between player and start_room):**

    ```powershell
    $body = @{
        u_node_id = "player"
        v_node_id = "start_room"
        # relation_type = null # Omit or set to null (JSON null)
    }
    # Note: Omitting relation_type might require the backend find_edges to handle 'None' correctly
    Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/kg/find_relationship -Body ($body | ConvertTo-Json) -ContentType "application/json"
    ```

*   **Expected Output:**
    *   A JSON object matching the `RelationshipCheckResponse` schema.
    *   Example (Relationship Found):
        ```json
        {
          "exists": true,
          "count": 1,
          "details": null
        }
        ```
    *   Example (Relationship Not Found):
        ```json
        {
          "exists": false,
          "count": 0,
          "details": null
        }
        ```

*   **Troubleshooting:**
    *   **404 Not Found:** Either the endpoint path `/api/v1/kg/find_relationship` is wrong, OR the `u_node_id` or `v_node_id` provided in the body does not exist in the KG (the endpoint checks this first).
    *   **422 Unprocessable Entity:** The JSON body sent is malformed or missing required fields (`u_node_id`, `v_node_id`). Ensure the `ConvertTo-Json` worked correctly.
    *   **500 Internal Server Error:** Likely an error in the `kg_client.find_edges` method or how the results are processed within the endpoint. Check backend logs.
    *   **Incorrect `exists`/`count`:** The `find_edges` implementation in your KG client might be interpreting the conditions incorrectly, or the relationship type might be case-sensitive and not matching.

Remember to replace placeholder IDs like `player`, `npc_goblin`, `mem_...`, `key_01`, `start_room` with the actual `node_id` values relevant to your current scenario and test state.