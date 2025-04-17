--- START OF FILE `structure_log02.md` ---

**Project:** Context-Engine
**Date:** 2025-04-17 (Simulated Date from Logs)
**Objective:** Develop an experimental engine leveraging KG+LLM synergy for interactive narrative. POC focus: Text RPG.

**Development Log & Status:**

**Phase 1: Core Foundation & Basic Loop (COMPLETED)**

*   *(Steps 1-7 - Setup, Config, Logging, Core Stubs, MemoryKG, OllamaClient, Basic API) - Status: COMPLETED)*
    *   _Key Solved Issues:_ Dependency conflicts, path validation, `.env` reading, logging setup, basic async errors, circular API imports.

**Phase 2: Simple Interaction & Scenario Loading (COMPLETED)**

*   *(Steps 8-11 - Implicit setup, Scenario Loading, 'Look' Command, Event Bus Usage) - Status: COMPLETED)*
    *   _Key Solved Issues:_ Scenario YAML parsing, basic KG query for location.

**Phase 3: Introducing Agents & Basic Modules (COMPLETED)**

*   *(Steps 12-14 - Agent Structure, Basic P->P->E Loop, Basic Actions) - Status: COMPLETED)*
    *   _Key Solved Issues:_ Initial agent management and action dispatching.

*   **Step 15: Memory Module & LLM Integration Test (Milestone)**
    *   **Status:** COMPLETED.
    *   **Details:** Implemented Memory Module (`modules/memory/`), integrated into perception/actions. Tested P->P->E loop with `OllamaClient` (`mistral`). Implemented flexible JSON parsing in `planning.py`.
    *   **Solved:** Initial LLM JSON output failures resolved via flexible parsing and testing with a more capable model (`mistral`). **(Milestone: First experimental module integrated & working with LLM)**.

*   **Step 16: Integrate Simulation Loop**
    *   **Status:** COMPLETED.
    *   **Details:** `SimulationLoop` now drives `AgentManager.update_agents` each turn. `Engine.start` automatically runs the loop.
    *   **Solved:** Autonomous simulation progression established.

*   **Step 17: Implement More Actions & Inventory**
    *   **Status:** COMPLETED.
    *   **Details:** Added `EXAMINE`, `PICKUP`, `DROP`, `USE` actions. Implemented `HAS_ITEM` logic via KG edges. Updated perception to include inventory. Updated prompt with inventory/new actions.
    *   **Solved:** Core item interaction mechanics implemented. **(Milestone: Basic Text RPG Mechanics Functional)**.

**Phase 4: Backend & API Integration (COMPLETED)**

*   **Step 18: Implement Neo4j Backend (Milestone)**
    *   **Status:** COMPLETED.
    *   **Details:** Implemented `Neo4jKnowledgeGraph`. Handled node labels, relationship creation, property type limitations (via JSON serialization for complex types like memory content), and dynamic queries. Integrated selection via config.
    *   **Solved:** Complex property `TypeError` in Neo4j. Scenario loading issues related to property types (`exits` dictionary). Agent registration failure due to incorrect `find_nodes` query. Memory nodes not being created due to property type error during `add_node`. **(Milestone: Persistent graph backend (Neo4j) functional)**.

*   **Step 19: API Expansion (State & Scenario)**
    *   **Status:** COMPLETED.
    *   **Details:** Expanded FastAPI (`api/`) with endpoints for KG inspection (`/kg/...`), simulation status (`/simulation/status`), agent listing and status (`/agents`, `/agents/{agent_id}` including inventory), and scenario management (`/scenarios/load/{scenario_name}`, `/scenarios/current`). Tested via PowerShell.
    *   **Solved:** Initial API interaction issues, dependency setup. Corrected `get_neighbors` filtering. Ensured API reflects scenario reloads. **(Milestone: Engine observable and controllable via API)**.

**Phase 5: UI & Real-time Feedback (IN PROGRESS)**

*   **Step 20: Basic Web UI & WebSocket Integration**
    *   **Status:** IN PROGRESS / BLOCKED.
    *   **Details:**
        *   Created basic UI structure (`interfaces/web_basic/`) with HTML (`index.html`), CSS (`style.css`), and JS (`script.js`).
        *   Configured FastAPI (`main.py`) to serve static UI files and the root HTML template.
        *   Implemented basic JS functions (`script.js`) to call API endpoints (status, agents, scenario load, command) and update the UI display on page load and after commands.
        *   Implemented WebSocket endpoint (`/ws/events` in `streaming.py`) on the backend.
        *   Implemented `WebSocketManager` (`websocket_manager.py`) to track connections.
        *   Implemented background task (`event_bus_listener` in `streaming.py`) intended to listen to the `EventBus` (using `subscribe_all`) and broadcast engine events via the `WebSocketManager`.
        *   Updated `EventBus` (`event_bus.py`) to support `subscribe_all` and `unsubscribe_all`.
        *   Implemented JS logic (`script.js`) to connect to the WebSocket endpoint (`connectWebSocket`) and handle incoming messages (`handleWebSocketMessage`).
    *   **Solved:** Basic UI structure served. API calls from JS work. `subscribe_all` added to EventBus. Fixed various `ImportError` and `NameError` issues during setup.
    *   **Stuck Point / Current Issue:** The **WebSocket connection from the browser UI to the FastAPI backend fails immediately** upon attempt (JavaScript console shows `onerror` event followed by `onclose` event with code 1006). This occurs even after simplifying the endpoint handler and verifying the underlying libraries/protocols should work (minimal WS test was successful). The failure seems related to the setup or execution of the background `event_bus_listener` task or its interaction with the WebSocket connection lifecycle managed by FastAPI/Starlette/Uvicorn, despite extensive debugging and error logging additions. **Real-time event pushing to the UI is non-functional.**

**Planned Steps Ahead (as of 2025-04-17):**

*(High Priority)*
1.  **Resolve WebSocket Connection Issue (Step 20 Continued):** Debug the persistent 1006 error. Investigate potential causes:
    *   Unhandled exceptions or blocking calls within the `event_bus_listener` async task startup or main loop (despite added logging).
    *   Concurrency issues between the listener task, event bus, and FastAPI's WebSocket handling.
    *   Underlying library interactions/versions (FastAPI, Starlette, Uvicorn, websockets).
    *   **Action:** Systematically isolate components again, potentially test different ASGI servers (e.g., Hypercorn), check library versions.
2.  **Verify `SPEECH_HEARD` Memory & Listener Logic:** Once WebSockets work (or via direct DB inspection), confirm the `action_speak` listener logic correctly identifies agents in the same location and creates `SPEECH_HEARD` memories with `:INVOLVES` edges. Run longer simulations.
3.  **Refine Agent Reasoning & Robustness (Prompting/Parsing):**
    *   Improve LLM JSON parsing in `planning.py` (handle surrounding text, potentially use Pydantic parsing with validation).
    *   Experiment with prompt engineering for robustness, especially with weaker models.
    *   Refine goal handling.
4.  **API Enhancements & UI Development (Continue):**
    *   **API:** Add endpoints for manual simulation control (tick/pause/etc.), potentially list available scenarios.
    *   **UI:** Implement display of detailed agent status (on click), improve output log formatting, display inventory dynamically based on events/API calls, make command parsing more robust (entity linking placeholder).

*(Medium Priority)*
5.  **Implement LLM Backends:** Add OpenAI, Anthropic, HF clients. Configure selection.
6.  **Testing & Evaluation Framework:** Add unit/integration tests (`pytest`). Design evaluation metrics & tools.

*(Lower Priority / Future)*
7.  **Implement Core Experimental Modules:** Belief Diffusion, Rhetoric, etc.
8.  **Scenario & Action Expansion:** More complex scenarios, more nuanced `USE` cases, environmental interactions.
9.  **Optimization:** Address `Loop execution exceeded time step` warnings.
10. **Persistence Strategy:** Evaluate adding KG Save/Load functionality for experiment state persistence beyond scenario init.

--- END OF FILE `structure_log02.md` ---

--- START OF FILE `structure-folders02.md` ---

```plaintext
context-engine/
├── .env
├── .git/
├── .github/
│   └── workflows/
│       ├── linting.yml
│       └── tests.yml
├── .gitignore
├── LICENSE
├── README.md
├── config/
│   ├── schemas/
│   │   ├── engine_config.json # Placeholder
│   │   └── scenario_schema.json # Placeholder
│   ├── prompts/
│   │   └── agent_reasoning_simple.j2 # Updated
│   ├── default_engine.yaml # Placeholder
│   └── logging.yaml         # Populated
├── context_engine/          # <<< CORE ENGINE PYTHON PACKAGE >>>
│   ├── __init__.py
│   ├── api/                 # FastAPI application BACKEND
│   │   ├── __init__.py
│   │   ├── dependencies.py  # Updated (AgentMgr, SimLoop deps)
│   │   ├── main.py          # Updated (Serve UI, Mount Routers, WS Listener Mgmt)
│   │   ├── schemas.py       # Updated (KG, Sim, Agent, Scenario schemas)
│   │   ├── websocket_manager.py # <ADDED> Manages WS connections
│   │   └── endpoints/       # API route definitions
│   │       ├── __init__.py
│   │       ├── command.py   # Refactored
│   │       ├── kg_inspector.py      # <ADDED> KG state inspection routes
│   │       ├── scenario_manager.py  # <ADDED> Scenario loading/info routes
│   │       ├── simulation_state.py  # <ADDED> Sim/Agent status routes
│   │       └── streaming.py         # <ADDED> WebSocket event streaming endpoint
│   ├── agents/              # Agent simulation logic
│   │   ├── __init__.py
│   │   ├── agent_manager.py # Updated (Logging)
│   │   ├── base_agent.py
│   │   ├── perception.py    # Updated (Inventory)
│   │   └── planning.py      # Updated (Flexible Parsing)
│   ├── core/                # Core engine orchestration, simulation loop
│   │   ├── __init__.py
│   │   ├── engine.py        # Updated (Neo4j Init, SimLoop Start/Stop, Load Scenario Refined)
│   │   ├── event_bus.py     # Updated (subscribe_all/unsubscribe_all added)
│   │   └── simulation_loop.py # Updated (Integrates AgentManager)
│   ├── kg/                  # Knowledge Graph abstraction and implementations
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── graph_schemas.py # Populated examples
│   │   ├── memory/          # In-memory KG implementation
│   │   │   ├── __init__.py
│   │   │   └── implementation.py # Populated
│   │   └── neo4j/           # Neo4j graph database implementation
│   │       ├── __init__.py  # <ADDED> Imports Neo4jKnowledgeGraph
│   │       └── implementation.py # <ADDED> Populated Neo4j client
│   ├── llm/                 # LLM interaction abstraction and clients
│   │   ├── __init__.py
│   │   ├── adapters.py      # Placeholder
│   │   ├── base.py
│   │   ├── clients/
│   │   │   ├── __init__.py
│   │   │   ├── huggingface.py # Placeholder
│   │   │   ├── llama_cpp.py   # Placeholder
│   │   │   ├── ollama.py      # Updated (Logging)
│   │   │   └── openai_api.py  # Placeholder
│   │   └── prompt_manager.py
│   ├── modules/             # Pluggable modules for novel concepts
│   │   ├── __init__.py
│   │   ├── base_module.py   # Placeholder
│   │   └── memory/
│   │       ├── __init__.py
│   │       ├── memory_manager.py # Updated (Serialize content for Neo4j)
│   │       ├── memory_models.py
│   │       └── module.py         # Placeholder
│   ├── persistence/         # Handles saving/loading non-KG state (Placeholders)
│   │   ├── __init__.py
│   │   └── placeholder.txt
│   ├── simulation/          # Core game rules and action definitions
│   │   ├── __init__.py
│   │   ├── actions.py       # Updated (Examine, Pickup, Drop, Use actions; Inventory logic; Logging)
│   │   └── rules.py         # Placeholder
│   ├── utils/               # General utility functions, shared constants (Placeholders)
│   │   ├── __init__.py
│   │   └── placeholder.txt
│   └── config_loader.py     # Updated (force_reload option, logging)
├── docs/                    # Project documentation
│   └── ... (placeholders) ...
├── examples/                # Runnable examples & PoC text adventures
│   ├── simple_adventure/
│   │   ├── scenario.yaml    # Updated (CONNECTS_TO edges)
│   │   └── ...
│   └── minimal_test/        # <ADDED> Sci-fi test scenario
│       └── scenario.yaml    # <ADDED> Populated
├── interfaces/              # <ADDED> User Interfaces / Interaction Layers
│   └── web_basic/           # <ADDED> Simple Vanilla JS Web UI
│       ├── static/          # <ADDED>
│       │   ├── script.js    # <ADDED> Populated (API calls, WS connection attempt)
│       │   └── style.css    # <ADDED> Populated (Basic dark theme)
│       └── templates/       # <ADDED>
│           └── index.html   # <ADDED> Populated (Basic structure)
├── notebooks/               # Jupyter notebooks (Placeholders)
│   └── ...
├── scripts/                 # Helper scripts
│   ├── README.md
│   └── docker-compose.yml   # Populated Neo4j service
├── tests/                   # Automated tests (Placeholders)
│   └── ...
├── poetry.lock
└── pyproject.toml           # Updated (neo4j added via extras)
```

--- END OF FILE `structure-folders02.md` ---