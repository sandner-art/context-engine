# Context-Engine Architecture Overview

This document provides a high-level overview of the Context-Engine's architecture, detailing its major components and how they interact.

## Core Philosophy

The Context-Engine aims to create dynamic and interactive narratives by combining the strengths of:

1.  **Knowledge Graphs (KG):** To represent the relatively stable state of the world, characters, items, locations, relationships, and memories. Provides structured querying and persistence.
2.  **Large Language Models (LLM):** To handle natural language understanding (future command parsing), generation (agent speech, descriptions), and complex reasoning/planning for agent behavior.
3.  **Simulation Loop & Event Bus:** To manage the progression of time, orchestrate agent actions, and decouple components through asynchronous events.

## Major Components

The system is primarily composed of the following Python packages and key classes:

```mermaid
graph TD
    subgraph UserInterface [Web UI (Browser)]
        UI_HTML[index.html]
        UI_JS[script.js]
        UI_CSS[style.css]
    end

    subgraph FastAPI_App [Backend API & Server (FastAPI/Uvicorn)]
        API_Main[main.py<br/>(Lifespan, Static Files)]
        API_Endpoints[endpoints/<br/>(HTTP Routes, WebSocket)]
        API_Deps[dependencies.py]
        API_Schemas[schemas.py]
        API_WSManager[websocket_manager.py]
        Listener[streaming.py:event_bus_listener Task]

        API_Main --- API_Endpoints
        API_Endpoints -- Depends --> API_Deps
        API_Endpoints -- Uses --> API_Schemas
        API_Endpoints -- Uses --> API_WSManager
        API_Main -- Starts/Stops --> Listener
        Listener -- Reads --> EventBus_Core
        Listener -- Uses --> API_WSManager
    end

    subgraph CoreEngine [Context-Engine Core]
        Engine_Core[core/engine.py<br/>(Orchestrator)]
        EventBus_Core[core/event_bus.py]
        SimLoop_Core[core/simulation_loop.py]
        Config_Core[config_loader.py]

        Engine_Core -- Creates/Manages --> EventBus_Core
        Engine_Core -- Creates/Manages --> SimLoop_Core
        Engine_Core -- Reads --> Config_Core
        SimLoop_Core -- Uses --> AgentMgr_Agents
        SimLoop_Core -- Publishes --> EventBus_Core
        API_Main -- Creates/Manages --> Engine_Core
    end

    subgraph Agents [Agent Simulation]
        AgentMgr_Agents[agents/agent_manager.py]
        BaseAgent_Agents[agents/base_agent.py]
        Perception_Agents[agents/perception.py]
        Planning_Agents[agents/planning.py]

        Engine_Core -- Creates/Manages --> AgentMgr_Agents
        AgentMgr_Agents -- Uses --> Perception_Agents
        AgentMgr_Agents -- Uses --> Planning_Agents
        AgentMgr_Agents -- Uses --> ActionDispatcher_Sim
        AgentMgr_Agents -- Subscribes --> EventBus_Core
        Perception_Agents -- Reads --> KG_Client
        Perception_Agents -- Reads --> MemoryMgr_Modules
        Planning_Agents -- Uses --> LLM_Client
        Planning_Agents -- Uses --> PromptMgr_LLM
    end

    subgraph Simulation [World Rules & Actions]
        ActionDispatcher_Sim[simulation/actions.py<br/>(Action Logic)]

        ActionDispatcher_Sim -- Modifies --> KG_Client
        ActionDispatcher_Sim -- Publishes --> EventBus_Core
        ActionDispatcher_Sim -- Uses --> MemoryMgr_Modules
    end

    subgraph KnowledgeGraph [Knowledge Graph Interface]
        KG_Base[kg/base.py]
        KG_Memory[kg/memory/implementation.py<br/>(NetworkX)]
        KG_Neo4j[kg/neo4j/implementation.py<br/>(Neo4j Driver)]
        KG_Client -- Implements --> KG_Base
        Engine_Core -- Selects/Uses --> KG_Client(KG_Memory or KG_Neo4j)

    end

    subgraph LLM_Interface [LLM Interface]
        LLM_Base[llm/base.py]
        LLM_Ollama[llm/clients/ollama.py]
        PromptMgr_LLM[llm/prompt_manager.py]
        LLM_Client -- Implements --> LLM_Base
        Engine_Core -- Creates/Uses --> LLM_Client(LLM_Ollama)

    end

    subgraph Modules [Experimental Modules]
        MemoryMgr_Modules[modules/memory/memory_manager.py]
        MemoryModels_Modules[modules/memory/memory_models.py]
        BaseModule_Modules[modules/base_module.py]
        OtherModules[...]
    end

    subgraph ExternalServices [External Services]
        Ollama_Service[Ollama Server]
        Neo4j_DB[Neo4j Database (Docker)]
    end

    UI_JS -- HTTP Requests --> API_Endpoints
    UI_JS -- WebSocket Connection --> API_Endpoints[/ws/events]

    API_Deps -- Provides --> Engine_Core
    API_Deps -- Provides --> AgentMgr_Agents
    API_Deps -- Provides --> SimLoop_Core
    API_Deps -- Provides --> KG_Client
    API_Deps -- Provides --> LLM_Client

    Engine_Core -- Uses --> LLM_Client
    Engine_Core -- Uses --> KG_Client

    AgentMgr_Agents -- Uses --> LLM_Client
    AgentMgr_Agents -- Reads/Writes --> KG_Client

    Planning_Agents -- Calls --> LLM_Ollama --> Ollama_Service

    KG_Neo4j -- Connects --> Neo4j_DB

    API_WSManager -- Sends to --> UI_JS

    style UserInterface fill:#f9f,stroke:#333,stroke-width:2px
    style FastAPI_App fill:#ccf,stroke:#333,stroke-width:2px
    style CoreEngine fill:#cdf,stroke:#333,stroke-width:2px
    style Agents fill:#lightgreen,stroke:#333,stroke-width:2px
    style Simulation fill:#yellow,stroke:#333,stroke-width:2px
    style KnowledgeGraph fill:#orange,stroke:#333,stroke-width:2px
    style LLM_Interface fill:#tan,stroke:#333,stroke-width:2px
    style Modules fill:#cyan,stroke:#333,stroke-width:2px
    style ExternalServices fill:#ddd,stroke:#333,stroke-width:2px

```

*(Note: You can copy-paste the text between ```mermaid and ``` into a GitHub Markdown file or online Mermaid editors to render the diagram).*

## Key Component Interaction Flow

1.  **Initialization (`main.py` Lifespan):**
    *   Loads configuration (`config_loader.py`).
    *   Initializes the `Engine` (`core/engine.py`).
    *   The Engine initializes core components: `EventBus`, KG Client (`MemoryKnowledgeGraph` or `Neo4jKnowledgeGraph`), LLM Client (`OllamaClient`), `AgentManager`, `SimulationLoop`.
    *   The Engine loads the initial scenario (`scenario.yaml`) into the KG.
    *   The Engine starts the `AgentManager` (subscribes to events like `SCENARIO_LOADED`).
    *   The Engine starts the `SimulationLoop` task.
    *   The FastAPI lifespan starts the `EventBus` processing task.
    *   The FastAPI lifespan starts the `event_bus_listener` task (`streaming.py`) which subscribes to the `EventBus`.

2.  **Simulation Turn (`simulation_loop.py`):**
    *   Advances turn counter.
    *   Publishes `TURN_START` event.
    *   Calls `AgentManager.update_agents()`.
    *   Publishes `TURN_END` event.
    *   Waits for the configured time step.

3.  **Agent Update (`agent_manager.py`):**
    *   For each registered agent:
        *   **Perception (`perception.py`):** Queries the KG for the agent's state, location, nearby entities, inventory (`HAS_ITEM` edges), and recent memories (`REMEMBERS` edges, handled by `memory_manager.py`).
        *   **Planning (`planning.py`):** Formats the perceived context using a Jinja2 template (`prompt_manager.py`), sends it to the configured LLM Client (`ollama.py`), parses the response (expecting JSON action/parameters), and validates the action.
        *   **Execution (`actions.py` via Dispatcher):** Looks up the planned action type and calls the corresponding function (e.g., `action_move`, `action_speak`).

4.  **Action Execution (`actions.py`):**
    *   Action functions take the KG client and EventBus as arguments.
    *   They perform necessary checks (e.g., Can the agent move that way? Do they have the item?).
    *   They modify the KG state (e.g., update agent location via `LOCATED_IN` edge, change item ownership via `HAS_ITEM` edge, update node properties like `state`).
    *   They create memories by calling `memory_manager.add_memory()`.
    *   They publish specific events (e.g., `AGENT_MOVED`, `ITEM_PICKED_UP`) and a generic `AGENT_ACTION_EXECUTED` event to the `EventBus`.

5.  **Event Handling & Real-time Updates:**
    *   The `EventBus` (`core/event_bus.py`) asynchronously processes events published by various components.
    *   The `event_bus_listener` task (`streaming.py`) receives relevant events from the `EventBus`.
    *   The listener task pushes these events to the `WebSocketManager`.
    *   The `WebSocketManager` broadcasts the event JSON to all connected WebSocket clients (e.g., the Web UI).
    *   The Web UI (`script.js`) receives the event and updates the display log.

6.  **User Interaction:**
    *   User types command in the Web UI (`index.html`).
    *   `script.js` sends the command via HTTP POST to `/api/v1/command`.
    *   `command.py` endpoint receives the request.
    *   `parse_strict_command` attempts to understand the command.
    *   If parsed as a standard action (MOVE, PICKUP, etc.), `AgentManager.execute_action()` is called for the `player` agent.
    *   If parsed as a special command (LOOK, INVENTORY), the endpoint handles it directly by querying the KG.
    *   A `CommandResponse` is sent back to the UI.
    *   If an action was executed, subsequent events related to that action (e.g., `AGENT_ACTION_EXECUTED`, `ITEM_PICKED_UP`) will be streamed back via WebSocket.

## Data Representation

*   **Configuration:** Managed via `EngineSettings` (Pydantic model) loaded from `.env` and defaults (`config_loader.py`). Logging configured via `logging.yaml`. Prompts via `config/prompts`.
*   **World State:** Primarily stored in the Knowledge Graph (Memory or Neo4j).
    *   Nodes represent entities (Characters, Locations, Items, Memories).
    *   Edges represent relationships (LOCATED_IN, CONNECTS_TO, HAS_ITEM, KNOWS, REMEMBERS, INVOLVES).
    *   Node/Edge properties store attributes (name, description, hp, state, goals, timestamp, etc.). Complex properties (like memory `content` dicts or location `exits` dicts) are often serialized to JSON strings when stored in Neo4j.
*   **Transient State:** Some state might exist only in component memory (e.g., the currently active WebSocket connections in `WebSocketManager`).

## Key Design Choices

*   **Decoupling via Event Bus:** Components publish events rather than calling each other directly, promoting modularity.
*   **KG as Source of Truth:** Agent state, world structure, and memories are primarily stored and queried from the KG.
*   **LLM for Reasoning:** The LLM is used for the complex task of deciding agent actions based on context, not for storing state.
*   **API-Driven:** Core interactions and observations are exposed via a FastAPI interface.
*   **Pluggable Backends:** Abstract base classes (`BaseKnowledgeGraph`, `BaseLLMClient`) allow swapping implementations (Memory/Neo4j, Ollama/OpenAI).

---
