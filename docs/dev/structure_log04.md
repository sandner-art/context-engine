Okay, let's consolidate the progress, update the status, and integrate the refined future plans into a new log file.

--- START OF FILE `structure_log04.md` ---

**Project:** Context-Engine
**Date:** 2025-04-17 (Simulated Date from Logs)
**Objective:** Develop an experimental engine leveraging KG+LLM synergy for interactive narrative. POC focus: Text RPG.

**Development Log & Status:**

**Phase 1: Core Foundation & Basic Loop (COMPLETED)**

*   *(Steps 1-7 - Setup, Config, Logging, Core Stubs, MemoryKG, OllamaClient, Basic API) - Status: COMPLETED)*

**Phase 2: Simple Interaction & Scenario Loading (COMPLETED)**

*   *(Steps 8-11 - Implicit setup, Scenario Loading, 'Look' Command, Event Bus Usage) - Status: COMPLETED)*

**Phase 3: Introducing Agents & Basic Modules (COMPLETED)**

*   *(Steps 12-14 - Agent Structure, Basic P->P->E Loop, Basic Actions) - Status: COMPLETED)*
*   *(Step 15: Memory Module & LLM Integration Test) - Status: COMPLETED)*
*   *(Step 16: Integrate Simulation Loop) - Status: COMPLETED)*
*   *(Step 17: Implement More Actions & Inventory) - Status: COMPLETED)*

**Phase 4: Backend & API Integration (COMPLETED)**

*   *(Step 18: Implement Neo4j Backend) - Status: COMPLETED)*
*   *(Step 19: API Expansion (State & Scenario)) - Status: COMPLETED)*

**Phase 5: UI & Real-time Feedback (COMPLETED)**

*   **Step 20: Basic Web UI & WebSocket Integration**
    *   **Status:** **COMPLETED**.
    *   **Details:**
        *   Created basic UI structure (`interfaces/web_basic/`) with HTML/CSS/JS.
        *   Configured FastAPI (`main.py`) to serve UI files.
        *   Implemented JS API calls and basic UI updates.
        *   Implemented WebSocket endpoint (`/ws/events`), `WebSocketManager`, and background `event_bus_listener` task.
        *   Implemented `subscribe_all`/`unsubscribe_all` in `EventBus`.
        *   Successfully debugged and established WebSocket connection between UI and backend. Events are now streamed and displayed in the UI log.
    *   **Solved:** WebSocket connection failure (HTTP 500 / Code 1006) resolved by splitting HTTP/WebSocket dependencies (`dependencies.py`), fixing related import errors (`scenario_manager.py`, `streaming.py`), and ensuring proper listener task startup verification (`main.py`, `streaming.py`). **(Milestone: Real-time event feedback to UI functional)**.

**Planned Steps Ahead (Revised Plan as of 2025-04-17):**

**Phase 6: UI Refinement, Core Mechanics Verification & Scalability Foundations**

*   **Step 21: Refine UI & Command Feedback.**
    *   **Goal:** Improve UI usability and clarity.
    *   **Actions:** Enhance `script.js` event display (parsing payloads), improve API command response details/error propagation, implement basic entity linking placeholders in `command.py`.
*   **Step 22: Verify Core Mechanics (Speech/Memory, Inventory).**
    *   **Goal:** Confirm fundamental interactions work as intended.
    *   **Actions:** Test `SPEECH_HEARD` memory creation/linking via API/KG inspection. Test item interaction (`PICKUP`/`DROP`/`USE`) thoroughly via API/UI, verifying KG state.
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

---

**Current File & Folder Structure (Reflecting Placeholders from Discussion):**

```plaintext
context-engine/
├── .env
├── .git/
├── .github/
│   └── workflows/
│       ├── linting.yml        # Updated with placeholder
│       └── tests.yml          # Updated with placeholder
├── .gitignore
├── LICENSE
├── README.md                  # Should be kept up-to-date
├── config/
│   ├── schemas/
│   │   ├── engine_config.json # Placeholder
│   │   └── scenario_schema.json # Placeholder
│   ├── prompts/
│   │   └── agent_reasoning_simple.j2
│   ├── default_engine.yaml # Placeholder
│   └── logging.yaml
├── context_engine/          # <<< CORE ENGINE PYTHON PACKAGE >>>
│   ├── __init__.py
│   ├── api/                 # FastAPI application BACKEND
│   │   ├── __init__.py
│   │   ├── dependencies.py  # Updated (Split HTTP/WS deps)
│   │   ├── main.py          # Updated (Lifespan, Listener check)
│   │   ├── schemas.py
│   │   ├── websocket_manager.py
│   │   └── endpoints/       # API route definitions
│   │       ├── __init__.py
│   │       ├── command.py
│   │       ├── kg_inspector.py
│   │       ├── scenario_manager.py # Updated (Uses HTTP dep)
│   │       ├── simulation_state.py
│   │       └── streaming.py        # Updated (Uses WS dep, Listener logic)
│   ├── agents/              # Agent simulation logic
│   │   ├── __init__.py
│   │   ├── agent_manager.py
│   │   ├── base_agent.py
│   │   ├── perception.py
│   │   └── planning.py
│   ├── core/                # Core engine orchestration, simulation loop
│   │   ├── __init__.py
│   │   ├── engine.py
│   │   ├── event_bus.py
│   │   └── simulation_loop.py
│   ├── kg/                  # Knowledge Graph abstraction and implementations
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── graph_schemas.py
│   │   ├── memory/
│   │   │   ├── __init__.py
│   │   │   └── implementation.py
│   │   └── neo4j/
│   │       ├── __init__.py
│   │       └── implementation.py
│   ├── llm/                 # LLM interaction abstraction and clients
│   │   ├── __init__.py
│   │   ├── adapters.py      # Placeholder
│   │   ├── base.py
│   │   ├── clients/
│   │   │   ├── __init__.py
│   │   │   ├── huggingface.py # Placeholder
│   │   │   ├── llama_cpp.py   # Placeholder
│   │   │   ├── ollama.py
│   │   │   └── openai_api.py  # Placeholder
│   │   └── prompt_manager.py
│   ├── modules/             # Pluggable modules for novel concepts
│   │   ├── __init__.py
│   │   ├── base_module.py   # Placeholder
│   │   └── memory/
│   │       ├── __init__.py
│   │       ├── memory_manager.py
│   │       ├── memory_models.py
│   │       └── module.py         # Placeholder
│   ├── persistence/         # Handles saving/loading non-KG state (Placeholders)
│   │   ├── __init__.py
│   │   └── placeholder.txt
│   ├── simulation/          # Core game rules and action definitions
│   │   ├── __init__.py
│   │   ├── actions.py
│   │   └── rules.py         # Placeholder (Rule Engine logic will go here/nearby)
│   ├── utils/               # General utility functions, shared constants (Placeholders)
│   │   ├── __init__.py
│   │   └── placeholder.txt
│   └── config_loader.py
├── docs/                    # Project documentation
│   ├── index.md             # <ADDED> Placeholder/Draft
│   ├── architecture.md      # <ADDED> Placeholder/Draft
│   ├── api.md               # <ADDED> Placeholder/Draft (To be generated+edited)
│   ├── configuration.md     # <ADDED> Placeholder/Draft
│   ├── developer_guide.md   # <ADDED> Placeholder
│   └── modules/             # <ADDED> Placeholder dir
│       └── README.md        # <ADDED> Placeholder
├── examples/                # Runnable examples & PoC text adventures
│   ├── simple_adventure/
│   │   ├── scenario.yaml
│   │   └── README.md        # (Optional) Scenario-specific notes
│   └── minimal_test/
│       └── scenario.yaml
├── interfaces/              # User Interfaces / Interaction Layers
│   └── web_basic/           # Simple Vanilla JS Web UI
│       ├── static/
│       │   ├── script.js    # Updated (Working WS connection)
│       │   └── style.css
│       └── templates/
│           └── index.html
├── notebooks/               # Jupyter notebooks (Placeholders)
│   └── README.md            # Placeholder
├── scripts/                 # Helper scripts
│   ├── README.md
│   ├── docker-compose.yml   # Neo4j service
│   ├── run_scenario.py      # <ADDED> Placeholder (For Step 30.5)
│   └── parse_logs.py        # <ADDED> Placeholder (For Step 30.5)
├── tests/                   # Automated tests
│   ├── __init__.py          # Placeholder
│   ├── conftest.py          # Placeholder (Pytest fixtures)
│   └── test_example.py      # Placeholder (Example test file)
├── poetry.lock
└── pyproject.toml
```

--- END OF FILE `structure_log04.md` ---