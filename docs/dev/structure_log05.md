**Project Summary: Context-Engine**

The goal is to build an engine using Knowledge Graphs (KG) and Large Language Models (LLM) for interactive narratives, with a text RPG and working TTRPG as the initial proof-of-concept.

**Completed Phases & Milestones:**

1.  **Core Foundation (Phases 1-3):**
    *   Setup project structure, configuration (`.env`, `logging.yaml`), and basic logging.
    *   Implemented core engine components (`Engine`, `EventBus`, `SimulationLoop`).
    *   Created KG abstraction (`BaseKnowledgeGraph`) and initial implementations (`MemoryKnowledgeGraph`, `Neo4jKnowledgeGraph`).
    *   Created LLM abstraction (`BaseLLMClient`) and initial client (`OllamaClient`).
    *   Established basic Agent structure (`BaseAgent`, `AgentManager`) and the Perception->Planning->Execution (P->P->E) loop.
    *   Implemented basic actions (`WAIT`, initial `SPEAK`, initial `MOVE`) and memory module (`add_memory`, `memory_models`).
    *   Integrated simulation loop to drive agent updates autonomously.
    *   **Milestone:** Basic simulation loop with rudimentary agent behaviour running.

2.  **Backend & API Integration (Phase 4):**
    *   Successfully integrated `Neo4jKnowledgeGraph`, handling property serialization (`content_json`) and configuration switching.
    *   Built a FastAPI backend (`api/`) with initial endpoints for health checks and basic commands.
    *   Expanded API significantly with endpoints for:
        *   KG Inspection (`/kg/...` - get node, neighbors, find nodes/edges).
        *   Simulation State (`/simulation/...` - status).
        *   Agent Management (`/agents/...` - list agents, get status/inventory).
        *   Scenario Management (`/scenarios/...` - load scenario, get current, list available).
    *   **Milestone:** Engine observable and controllable via a functional API.

3.  **UI & Real-time Feedback (Phase 5):**
    *   Created a basic web UI (`interfaces/web_basic/`) using vanilla HTML/CSS/JS.
    *   Implemented `WebSocketManager` and a streaming endpoint (`/ws/events`) on the backend.
    *   Created a background listener task to subscribe to the `EventBus` and broadcast relevant events over WebSocket.
    *   **Major Debugging Effort:** Resolved persistent WebSocket connection failures (HTTP 500/Code 1006) traced back to FastAPI dependency injection issues between HTTP and WebSocket endpoints. Fixed by splitting dependency getters (`get_engine_dependency_http/ws`).
    *   Refactored frontend JavaScript into ES modules (`main.js`, `api.js`, `ui.js`, `websocket.js`, etc.) for better organization.
    *   Implemented UI features: command history (arrow keys + dropdown on focus), scenario selection dropdown (populated via API), debug log toggle, improved log formatting, separate location name/description display.
    *   **Milestone:** Real-time event feedback from engine to UI is functional.

**Current Status & Recent Debugging (Step 21/22):**

We shifted focus from UI polish to verifying core backend mechanics using the now-functional UI and API.

1.  **Initial Location Display:** "Current Location: Initializing..." issue. The initial location not correctly displayed after a scenario load. It can be triggerred by a 'look' command (player moves correctly, it is just not displayed in UI Current Location when his change location happens).
3.  **Location Update on Move:** The `AGENT_ENTERED_LOCATION` event should probably trigger fetching data for the *new* location ID via the `/kg/nodes/{id}` API, which updates the UI display.
4.  **Location Update after Drop/Use:** Fixed an issue where the location refresh after these actions was using the location *name* instead of the correct *ID* stored in the state (`State.currentLocationId`).
5.  **Speech/Memory Test:**
    *   Confirmed `SPEECH_SELF` and `SPEECH_HEARD` memory *nodes* are created correctly in Neo4j with the appropriate `content_json`.
    *   Implemented API endpoint `GET /agents/{agent_id}/memories`.
    *   Debugged the API endpoint: Fixed `AttributeError` (`_execute_query` method name) and a case-sensitive label mismatch (`Character` vs `character`) in the Cypher query within `retrieve_recent_memories`.
    *   **Current Issue:** The `/memories` API call Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:8000/api/v1/agents/player/memories?limit=5' still rdo not return summary.
6.  **Inventory/Use Test:**
    *   Maybe fixed a case-sensitivity bug (`Item` vs `item`) in the `action_pickup` code.
    *   Confirmed `PICKUP` and `DROP` actions execute successfully based on logs and inventory checks.
    *   (Testing for `USE key_01 on chest_01` outcome and KG state change is pending confirmation).
7.  **Relationship Check API:** Implemented `POST /kg/find_relationship` endpoint. Confirmed it works but currently shows the `:REMEMBERS` relationship doesn't exist for newly created memories (consistent with the `/memories` endpoint issue).

**Current Main Blocker:**

The primary remaining issue from Step 22 is determining **why the `:REMEMBERS` relationship is not being found** by the Cypher query in `retrieve_recent_memories`, even though the corresponding memory *nodes* appear to be created by `add_memory`. This points directly to needing verification of the `Neo4jKnowledgeGraph.add_edge` implementation.

**Next Step:**

Proceed to **examine the code for the `add_edge` method** within `context_engine/kg/neo4j/implementation.py` to understand how it creates relationships and handles the `relation_type` specified in the data dictionary.

**Planned Steps Ahead (Revised Plan as of 2025-04-18):**

**Phase 6: UI Refinement, Core Mechanics Verification & Scalability Foundations**

*   **Step 23: Stabilize Agent Planning (Parsing & Basic Validation).**
    *   **Goal:** Make agent decision-making more robust.
    *   **Actions:** Improve JSON parsing (`planning.py`), add basic parameter validation post-parsing, refine `agent_reasoning_simple.j2` prompt.
*   **Step 24: Introduce Basic Agent LOD & Selective Simulation.**
    *   **Goal:** Address performance scaling by reducing simulation scope.
    *   **Actions:** Implement simulation "focus" concept, modify `AgentManager` for selective P->P->E cycles based on focus, optimize perception queries.
*   **Step 25: KG Optimization (Indexing & Query Tuning).**
    *   **Goal:** Improve KG performance, especially for Neo4j.
    *   **Actions:** Review/optimize queries in perception/actions, define/create necessary DB indexes.
*   **Step 25.5: Implement Basic Metrics Logging.**
    *   **Goal:** Lay groundwork for evaluation.
    *   **Actions:** Add consistent logging for performance metrics (turn time, LLM usage, KG queries) across relevant components.
*   **Step 26: LLM Resource Management & Client Flexibility.**
    *   **Goal:** Prepare for diverse LLMs and manage costs/limits.
    *   **Actions:** Implement other LLM clients (OpenAI/Anthropic placeholders), add config selection, allow per-agent model usage, implement basic rate limiting/concurrency control.
*   **Step 27: Basic World Narrator / GM Structure.**
    *   **Goal:** Introduce mechanism for non-agent events/narration.
    *   **Actions:** Create `Narrator/GMService` component, subscribe to EventBus, implement simple narration rules (e.g., time passing), add `NARRATION` event type, add basic `/narrate` API endpoint.
*   *(Parallel R&D): Investigate algorithmic KB/memory summarization techniques.*

**Phase 7: Advanced Simulation Mechanics & Multiplayer Prep**

*   **Step 28: Implement Basic Rule Engine & Adjudication.**
    *   **Goal:** Handle success/failure based on simple rules.
    *   **Actions:** Define rule structure, modify actions to call adjudication function, implement basic adjudication logic (e.g., fixed chance, attribute checks), update event payloads.
*   **Step 29: Scenario-Defined Rules & Agent Capabilities.**
    *   **Goal:** Allow scenarios to customize behavior.
    *   **Actions:** Extend scenario format for rules, add agent capability properties (KG), modify relevant components (Perception, Planning, Actions, Rules) to check rules/capabilities, update prompts.
*   **Step 30: Multiplayer Foundation.**
    *   **Goal:** Prepare architecture for multiple human players.
    *   **Actions:** Define multi-player auth/session concept (API awareness), update API context (pass `player_id`), consider targeted WebSocket messages, adapt UI.
*   **Step 30.5: Develop Scenario Runner & Log Parser.**
    *   **Goal:** Enable automated testing and evaluation runs.
    *   **Actions:** Create scripts to run scenarios with specific configs and parse logs/metrics into structured data.

**Phase 8: Advanced Experimentation, Adaptation & Evaluation**

*   **Step 31: Integrate KG Compression/Summarization.**
    *   **Goal:** Manage KG state complexity.
    *   **Actions:** Implement chosen algorithmic summarization/archival strategy. *(Neuro-symbolic approach remains advanced R&D).*
*   **Step 31.5: Research & Prototype Advanced CPE Techniques.**
    *   **Goal:** Explore richer LLM interactions.
    *   **Actions:** Prototype CPE for single-agent multi-action, multi-agent concurrent actions, and environmental updates. Modify planning/execution logic.
*   **Step 32: Implement AI GM Capabilities.**
    *   **Goal:** Enable LLM-driven game mastering.
    *   **Actions:** Enhance `Narrator/GMService` with LLM client, implement prompts for narration, rule application, and potentially NPC goal setting.
*   **Step 32.5: Implement LoRA/PEFT Loading & Scenario Adaptation.**
    *   **Goal:** Tailor LLM behavior to specific scenarios.
    *   **Actions:** Set up LoRA infrastructure, experiment with training/loading adapters for scenarios/agents, evaluate impact.
*   **Step 33: Implement Evaluation Framework.**
    *   **Goal:** Quantify and qualify simulation results.
    *   **Actions:** Implement metrics analysis scripts, define qualitative evaluation protocols (human/LLM judge), add KG analysis metrics, design specific test scenarios.

**Phase 9: Further Development & Refinement**

*   Implement other LLM Backends (complete Step 26).
*   Implement Core Experimental Modules (Belief Diffusion, Rhetoric, etc.).
*   Scenario & Action Expansion (more complexity).
*   Performance Optimization (address warnings, profiling).
*   Refine KG Persistence Strategy (Save/Load beyond init).

```
context-engine/
├── .env                       # Environment variables (API keys, DB creds, LOG_LEVEL)
├── .git/                      # Git repository data
├── .github/
│   └── workflows/
│       ├── linting.yml        # Placeholder for CI linting
│       └── tests.yml          # Placeholder for CI testing
├── .gitignore                 # Files ignored by Git
├── LICENSE                    # Project License
├── README.md                  # Project overview, setup, usage
├── config/
│   ├── schemas/               # JSON Schema definitions (placeholders)
│   │   ├── engine_config.json
│   │   └── scenario_schema.json
│   ├── prompts/
│   │   └── agent_reasoning_simple.j2 # Prompt for agent planning
│   ├── default_engine.yaml    # Placeholder default config
│   └── logging.yaml           # Logging configuration *
├── context_engine/            # <<< CORE ENGINE PYTHON PACKAGE >>>
│   ├── __init__.py
│   ├── api/                   # FastAPI application BACKEND
│   │   ├── __init__.py
│   │   ├── dependencies.py    # Dependency injection functions *
│   │   ├── main.py            # FastAPI app setup, lifespan, static files *
│   │   ├── schemas.py         # Pydantic API models *
│   │   ├── websocket_manager.py # Manages WebSocket connections *
│   │   └── endpoints/         # API route definitions
│   │       ├── __init__.py
│   │       ├── command.py     # Handles player commands *
│   │       ├── kg_inspector.py # KG state inspection routes *
│   │       ├── scenario_manager.py # Scenario loading/info routes *
│   │       ├── simulation_state.py # Sim/Agent status & memory routes *
│   │       └── streaming.py        # WebSocket event streaming endpoint *
│   ├── agents/                # Agent simulation logic
│   │   ├── __init__.py
│   │   ├── agent_manager.py   # Manages agent lifecycle and updates
│   │   ├── base_agent.py      # Basic agent class (mostly conceptual)
│   │   ├── perception.py      # Agent context gathering
│   │   └── planning.py        # Agent action planning (LLM interaction)
│   ├── core/                  # Core engine orchestration, simulation loop
│   │   ├── __init__.py
│   │   ├── engine.py          # Main engine orchestrator
│   │   ├── event_bus.py       # Asynchronous event bus
│   │   └── simulation_loop.py # Drives simulation turns
│   ├── kg/                    # Knowledge Graph abstraction and implementations
│   │   ├── __init__.py
│   │   ├── base.py            # Abstract KG interface
│   │   ├── graph_schemas.py   # Pydantic schemas for graph elements
│   │   ├── memory/            # In-memory KG implementation
│   │   │   ├── __init__.py
│   │   │   └── implementation.py
│   │   └── neo4j/             # Neo4j graph database implementation
│   │       ├── __init__.py
│   │       └── implementation.py # Neo4j client logic *
│   ├── llm/                   # LLM interaction abstraction and clients
│   │   ├── __init__.py
│   │   ├── adapters.py        # Placeholder
│   │   ├── base.py            # Abstract LLM client interface
│   │   ├── clients/
│   │   │   ├── __init__.py
│   │   │   ├── huggingface.py # Placeholder
│   │   │   ├── llama_cpp.py   # Placeholder
│   │   │   ├── ollama.py      # Ollama client implementation
│   │   │   └── openai_api.py  # Placeholder
│   │   └── prompt_manager.py  # Loads/renders Jinja2 prompt templates
│   ├── modules/               # Pluggable modules for novel concepts
│   │   ├── __init__.py
│   │   ├── base_module.py     # Placeholder
│   │   └── memory/            # Memory module implementation
│   │       ├── __init__.py
│   │       ├── memory_manager.py # Adds/Retrieves memories, handles KG differences *
│   │       ├── memory_models.py  # Pydantic model for MemoryNode
│   │       └── module.py         # Placeholder
│   ├── persistence/           # Handles saving/loading non-KG state (Placeholders)
│   │   ├── __init__.py
│   │   └── placeholder.txt
│   ├── simulation/            # Core game rules and action definitions
│   │   ├── __init__.py
│   │   ├── actions.py         # Agent action implementations (MOVE, GET, USE etc.) *
│   │   └── rules.py           # Placeholder for rule engine
│   ├── utils/                 # General utility functions (Placeholders)
│   │   ├── __init__.py
│   │   └── placeholder.txt
│   └── config_loader.py       # Loads config, sets up logging *
├── docs/                      # Project documentation
│   ├── index.md               # Placeholder
│   ├── architecture.md        # Placeholder
│   ├── api.md                 # Placeholder
│   ├── configuration.md       # Placeholder
│   ├── developer_guide.md     # Placeholder
│   └── modules/
│       └── README.md          # Placeholder
├── examples/                  # Runnable examples & PoC text adventures
│   ├── simple_adventure/
│   │   ├── scenario.yaml      # Original example scenario
│   │   └── README.md
│   └── minimal_test/          # Sci-fi test scenario
│       └── scenario.yaml      # Added/Populated
├── interfaces/                # User Interfaces / Interaction Layers
│   └── web_basic/             # Simple Vanilla JS Web UI *
│       ├── static/
│       │   ├── modules/       # Refactored JS Modules *
│       │   │   ├── api.js
│       │   │   ├── commands.js
│       │   │   ├── config.js
│       │   │   ├── dom.js
│       │   │   ├── state.js
│       │   │   ├── ui.js
│       │   │   └── websocket.js
│       │   ├── main.js        # Main JS entry point for modules *
│       │   └── style.css      # UI Stylesheet *
│       └── templates/
│           └── index.html     # Main UI HTML file *
├── notebooks/                 # Jupyter notebooks (Placeholders)
│   └── README.md
├── scripts/                   # Helper scripts
│   ├── README.md
│   ├── docker-compose.yml     # Neo4j service definition
│   ├── run_scenario.py        # Placeholder
│   └── parse_logs.py          # Placeholder
├── tests/                     # Automated tests
│   ├── __init__.py            # Placeholder
│   ├── conftest.py            # Placeholder
│   └── test_example.py        # Placeholder
├── poetry.lock                # Poetry dependency lock file
└── pyproject.toml             # Project definition, dependencies (incl. neo4j extra)
```

