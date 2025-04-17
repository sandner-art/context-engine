# Context-Engine API Documentation

## Overview

This document describes the RESTful API and WebSocket interface for interacting with the Context-Engine. The API allows for controlling the simulation, inspecting the state of the knowledge graph and agents, loading scenarios, and sending commands.

**Base URL:** `http://127.0.0.1:8000` (Default local development)

**Authentication:** None currently implemented.

**Interactive Docs:** For detailed schema definitions, interactive testing, and the latest specification, please refer to the auto-generated OpenAPI documentation available at `/docs` when the server is running (e.g., `http://127.0.0.1:8000/docs`).

---

## Status Endpoints

### Health Check

*   **Endpoint:** `GET /health`
*   **Method:** `GET`
*   **Tags:** `Status`
*   **Summary:** Checks the basic health and operational status of the Context-Engine application, including the core engine, simulation loop, and WebSocket event listener task.
*   **Response (200 OK):**
    *   `application/json`
    *   Schema: `HealthResponse`
    *   Example:
        ```json
        {
          "status": "OK: Engine Initialized and Running (SimLoop Running: True, Listener: running)"
        }
        ```
*   **Response (503 Service Unavailable):**
    *   Returned if the core Engine component is not initialized in the application state.

---

## Scenario Management Endpoints

### Load Scenario

*   **Endpoint:** `POST /api/v1/scenarios/load/{scenario_name}`
*   **Method:** `POST`
*   **Tags:** `Scenarios`
*   **Summary:** Loads a specified scenario into the engine. This involves stopping any current simulation, clearing the knowledge graph, loading data from the scenario's `scenario.yaml` file, and restarting the simulation components.
*   **Path Parameters:**
    *   `scenario_name` (string, required): The name of the scenario directory located under the configured `examples` path (e.g., `simple_adventure`).
*   **Response (200 OK):**
    *   `application/json`
    *   Schema: `ScenarioLoadResponse`
    *   Indicates whether the load and restart process was successful or encountered an error.
    *   Example (Success):
        ```json
        {
          "scenario_name": "simple_adventure",
          "success": true,
          "message": "Scenario 'simple_adventure' loaded and engine restarted successfully.",
          "error": null
        }
        ```
    *   Example (Failure):
        ```json
        {
          "scenario_name": "non_existent_scenario",
          "success": false,
          "message": null,
          "error": "Engine failed to start or load scenario correctly after load request. Check server logs."
        }
        ```
*   **Response (404 Not Found):**
    *   Returned if the specified `scenario_name` directory or its `scenario.yaml` file cannot be found.
*   **Response (500 Internal Server Error):**
    *   Returned for unexpected errors during the loading process.

### Get Current Scenario

*   **Endpoint:** `GET /api/v1/scenarios/current`
*   **Method:** `GET`
*   **Tags:** `Scenarios`
*   **Summary:** Retrieves basic information about the currently loaded scenario, if any.
*   **Response (200 OK):**
    *   `application/json`
    *   Schema: `CurrentScenarioResponse`
    *   Example (Scenario Loaded):
        ```json
        {
          "scenario_name": "simple_adventure",
          "description": "A basic text adventure scenario."
        }
        ```
    *   Example (No Scenario Loaded):
        ```json
        {
          "scenario_name": null,
          "description": "No scenario currently loaded."
        }
        ```

---

## Simulation State Endpoints

### Get Simulation Status

*   **Endpoint:** `GET /api/v1/simulation/status`
*   **Method:** `GET`
*   **Tags:** `Simulation`
*   **Summary:** Returns the current state of the main simulation loop.
*   **Response (200 OK):**
    *   `application/json`
    *   Schema: `SimulationStatusResponse`
    *   Example:
        ```json
        {
          "is_running": true,
          "current_turn": 42,
          "time_step": 1.0
        }
        ```

<!-- TODO: Add Simulation Control endpoints (Pause, Resume, Tick) once implemented -->

---

## Agent Endpoints

### List Active Agents

*   **Endpoint:** `GET /api/v1/agents`
*   **Method:** `GET`
*   **Tags:** `Agents`
*   **Summary:** Provides a list of basic information (node ID and name, if available) for all agents currently registered and managed by the `AgentManager`.
*   **Response (200 OK):**
    *   `application/json`
    *   Schema: `List[AgentBasicInfo]`
    *   Example:
        ```json
        [
          { "node_id": "player", "name": "Hero" },
          { "node_id": "npc_goblin", "name": "Gruk" }
        ]
        ```

### Get Agent Status

*   **Endpoint:** `GET /api/v1/agents/{agent_id}`
*   **Method:** `GET`
*   **Tags:** `Agents`
*   **Summary:** Retrieves detailed status information for a specific agent, including its registration status, current data from the knowledge graph, and its inventory (items held via `HAS_ITEM` relationships).
*   **Path Parameters:**
    *   `agent_id` (string/int, required): The unique node ID of the agent.
*   **Response (200 OK):**
    *   `application/json`
    *   Schema: `AgentStatusResponse`
    *   Example:
        ```json
        {
          "node_id": "player",
          "is_registered": true,
          "kg_data": {
            "name": "Hero",
            "hp": 95,
            "type": "Character",
            "goals": ["Explore", "Find the key"],
            "current_state": "idle",
            "mood": "curious"
          },
          "inventory": [
            {
              "node_id": "key_01",
              "name": "Rusty Key",
              "description": "An old iron key, covered in rust."
            }
          ],
          "error": null
        }
        ```
*   **Response (404 Not Found):**
    *   Returned if no agent with the specified `agent_id` exists in the knowledge graph or is registered.

---

## Command Endpoint

### Process Player Command

*   **Endpoint:** `POST /api/v1/command`
*   **Method:** `POST`
*   **Tags:** `Commands`
*   **Summary:** Accepts natural language text input (intended as player commands), attempts to parse it into a recognized action, and either executes the action within the simulation or handles it directly (e.g., `look`, `inventory`).
*   **Request Body:**
    *   `application/json`
    *   Schema: `CommandRequest`
    *   Example:
        ```json
        {
          "command_type": "text_input",
          "text": "go north",
          "context": null
        }
        ```
*   **Response (200 OK):**
    *   `application/json`
    *   Schema: `CommandResponse`
    *   Provides feedback on whether the command was parsed and processed, along with status messages or error details. The exact message depends on the command and its outcome.
    *   Example (Action Sent):
        ```json
        {
          "status": "processed_action_sent",
          "message": "Okay. (Action: MOVE)",
          "details": null
        }
        ```
    *   Example (Look Handled):
        ```json
        {
          "status": "processed_look_success",
          "message": "[Start Room]\nA dusty room with a wooden chest.",
          "details": null
        }
        ```
    *   Example (Parse Error):
        ```json
        {
          "status": "error_parsing",
          "message": "Sorry, I didn't understand 'fly to the moon'.",
          "details": null
        }
        ```

---

## Knowledge Graph Inspection Endpoints

These endpoints allow direct querying of the underlying knowledge graph state.

### Get Node by ID

*   **Endpoint:** `GET /api/v1/kg/nodes/{node_id}`
*   **Method:** `GET`
*   **Tags:** `Knowledge Graph`
*   **Summary:** Retrieves all properties stored for a specific node in the KG.
*   **Path Parameters:**
    *   `node_id` (string/int, required): The unique ID of the node.
*   **Response (200 OK):**
    *   `application/json`
    *   Schema: `NodeResponse`
    *   Example:
        ```json
        {
          "node_id": "start_room",
          "data": {
            "name": "Start Room",
            "description": "A dusty room with a wooden chest.",
            "type": "Location",
            "exits": { "north": "corridor_1" }
          },
          "error": null
        }
        ```
*   **Response (404 Not Found):** If the node ID does not exist.

### Get Node Neighbors

*   **Endpoint:** `GET /api/v1/kg/nodes/{node_id}/neighbors`
*   **Method:** `GET`
*   **Tags:** `Knowledge Graph`
*   **Summary:** Retrieves the node IDs of immediate neighbors connected by *outgoing* relationships from the specified node.
*   **Path Parameters:**
    *   `node_id` (string/int, required): The unique ID of the node.
*   **Response (200 OK):**
    *   `application/json`
    *   Schema: `NeighborResponse`
    *   Example:
        ```json
        {
          "node_id": "start_room",
          "neighbors": [ "corridor_1" ],
          "error": null
        }
        ```
        *(Note: Example assumes only outgoing `CONNECTS_TO` edge)*
*   **Response (404 Not Found):** If the node ID does not exist.

### Find Nodes by Properties

*   **Endpoint:** `POST /api/v1/kg/nodes/find`
*   **Method:** `POST`
*   **Tags:** `Knowledge Graph`
*   **Summary:** Finds node IDs matching a set of key-value property conditions. All conditions must match (logical AND).
*   **Request Body:**
    *   `application/json`
    *   Schema: `NodeFindRequest`
    *   Example (Find all Characters):
        ```json
        {
          "conditions": { "type": "Character" }
        }
        ```
*   **Response (200 OK):**
    *   `application/json`
    *   Schema: `NodeFindResponse`
    *   Example:
        ```json
        {
          "matching_node_ids": ["player", "npc_goblin"]
        }
        ```
*   **Response (400 Bad Request):** If `conditions` object is empty.

### Find Edges by Conditions

*   **Endpoint:** `POST /api/v1/kg/edges/find`
*   **Method:** `POST`
*   **Tags:** `Knowledge Graph`
*   **Summary:** Finds edges matching conditions on the source node (`u`), target node (`v`), relationship type (`relation_type`), and/or edge properties.
*   **Request Body:**
    *   `application/json`
    *   Schema: `EdgeFindRequest`
    *   Example (Find all `LOCATED_IN` edges):
        ```json
        {
          "conditions": { "relation_type": "LOCATED_IN" }
        }
        ```
    *   Example (Find edges originating from `player`):
        ```json
        {
          "conditions": { "u": "player" }
        }
        ```
*   **Response (200 OK):**
    *   `application/json`
    *   Schema: `EdgeFindResponse`
    *   Example:
        ```json
        {
          "matching_edges": [
            {
              "u": "player",
              "v": "start_room",
              "relation_type": "LOCATED_IN",
              "properties": {}
            },
            {
              "u": "npc_goblin",
              "v": "start_room",
              "relation_type": "LOCATED_IN",
              "properties": {}
            }
            // ... other LOCATED_IN edges ...
          ]
        }
        ```
*   **Response (400 Bad Request):** If `conditions` object is empty.

---

## Real-time Events (WebSocket)

*   **Endpoint:** `/ws/events`
*   **Protocol:** WebSocket (`ws://` or `wss://`)
*   **Summary:** Provides a persistent connection for streaming real-time events occurring within the Context-Engine simulation. Clients connect to this endpoint to receive updates without constant polling.
*   **Messages Sent (Server -> Client):**
    *   **Format:** JSON objects
    *   **Structure:**
        ```json
        {
          "event_type": "EVENT_NAME_STRING",
          "payload": { ... event specific data ... }
        }
        ```
    *   **Key `event_type` Values Broadcast:**
        *   `TURN_START`: Simulation turn begins. `payload`: `{"turn": number}`
        *   `TURN_END`: Simulation turn ends. `payload`: `{"turn": number}`
        *   `SCENARIO_LOADED`: Scenario loading finished. `payload`: `{"scenario_name": string, "success": bool, "error": string|null}`
        *   `AGENTS_REGISTERED`: Agent Manager finished finding agents after load. `payload`: `{"count": number, "type": string}`
        *   `AGENT_ACTION_EXECUTED`: An agent action completed. `payload`: `{"agent_id": string, "action_type": string, "parameters": dict, "success": bool, "error": string|null, "details": dict|null}` (Details might contain outcome, memory status etc.)
        *   `AGENT_SAID`: An agent used the SPEAK action. `payload`: `{"agent_id": string, "message": string, "location_id": string|null}`
        *   `ENTITY_EXAMINED`: An agent examined something. `payload`: `{"agent_id": string, "target_id": string, "description": string, "location_id": string|null, "is_holding": bool}`
        *   `ITEM_PICKED_UP`: Agent picked up an item. `payload`: `{"agent_id": string, "item_id": string, "location_id": string}`
        *   `ITEM_DROPPED`: Agent dropped an item. `payload`: `{"agent_id": string, "item_id": string, "location_id": string}`
        *   `CHEST_UNLOCKED`: A specific interaction outcome (example). `payload`: `{"agent_id": string, "item_id": string (key), "target_id": string (chest)}`
        *   *(Other custom events might be added)*
*   **Messages Received (Client -> Server):**
    *   Currently, the server does not process messages sent from the client on this endpoint. Clients primarily listen for events.

---

<!--
## Common Schemas

Briefly mention key request/response schemas here if needed, or rely on the /docs endpoint.

*   **CommandRequest:** Used for sending player text commands.
*   **CommandResponse:** Feedback after processing a command.
*   **NodeResponse:** Standard response for GET node details.
*   ... etc ...
-->

---
**Note:** This documentation is based on the current state of the API. Please refer to the interactive `/docs` endpoint for the most precise schema definitions and parameter details. This file should be manually updated to reflect API changes and add context.
