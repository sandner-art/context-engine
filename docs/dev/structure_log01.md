**Project:** Context-Engine
**Date:** 2025-04-14 (Simulated Date from Logs)
**Objective:** Develop an experimental engine leveraging KG+LLM synergy for interactive narrative. POC focus: Text RPG.

**Development Log & Status:**

**Phase 1: Core Foundation & Basic Loop (COMPLETED)**

*   **Step 1: Setup & Dependency Management (`pyproject.toml`)**
    *   **Status:** COMPLETED.
    *   **Details:** Project structure generated. Poetry initialized. `pyproject.toml` created and refined through several iterations to resolve dependency conflicts and parsing errors (specifically involving dev dependency groups and TOML syntax). Core dependencies (FastAPI, Pydantic, Uvicorn, YAML, httpx, etc.) and dev dependencies (pytest, ruff) successfully installed into a `.venv` using Poetry. `poetry.lock` file committed (as per best practice).
    *   **Solved:** Initial Poetry configuration errors (`name`/`version` missing, `pytest` definition conflict), TOML syntax errors. Confirmed virtual environment isolation.

*   **Step 2: Configuration Loading (`config_loader.py`)**
    *   **Status:** COMPLETED.
    *   **Details:** Implemented configuration loading using `pydantic-settings`. Defined `EngineSettings`, `LLMSettings`, `KGSettings` models. Successfully loads settings from defaults, `.env` file (including nested overrides like `ENGINE__LLM__DEFAULT_MODEL_NAME`), and handles `SecretStr` for API keys. Validated path calculations for config directories.
    *   **Solved:** Pydantic path validation errors (`Path does not point to a directory`) by correcting relative path calculations from `PROJECT_ROOT`. Resolved issues reading `.env` values containing comments by cleaning the `.env` file / ensuring environment variables were correct.

*   **Step 3: Logging Setup (`logging.yaml`, `config_loader.py`)**
    *   **Status:** COMPLETED.
    *   **Details:** Created `logging.yaml` with standard formatter/handler setup. Implemented `setup_logging` function in `config_loader.py` to load YAML config using `dictConfig` and successfully override the root logger level based on `EngineSettings.log_level` (loaded from `.env`/defaults).
    *   **Solved:** Error (`ValueError: Unknown level`) caused by reading comments as part of the `LOG_LEVEL` value from `.env` or environment variables.

*   **Step 4: Core Engine & Simulation Loop (`engine.py`, `event_bus.py`, `simulation_loop.py`)**
    *   **Status:** COMPLETED.
    *   **Details:** Basic `Engine` class structure created, responsible for initializing components. Basic asynchronous `EventBus` implemented and tested. Basic `SimulationLoop` structure created and tested in isolation (though not yet fully integrated to drive agent updates).
    *   **Solved:** Missing `Optional` imports in `event_bus.py` and `simulation_loop.py`.

*   **Step 5: Basic KG Abstraction & In-Memory Implementation (`kg/base.py`, `kg/memory/` )**
    *   **Status:** COMPLETED.
    *   **Details:** Defined `BaseKnowledgeGraph` abstract class. Implemented `MemoryKnowledgeGraph` using `networkx`. Added `networkx` dependency via Poetry extras. Tested basic graph operations (add/get/update/remove nodes/edges, find).
    *   **Solved:** `ImportError` when running implementation file directly (resolved by using `python -m`). Corrected `RuntimeWarning: coroutine never awaited` by adding `await` to `has_node` call within `add_edge`. Resolved Pylance import warnings by selecting the correct `.venv` interpreter in VS Code. Fixed `ImportError` for `MemoryKnowledgeGraph` by adding import to `kg/memory/__init__.py`. Corrected `NameError` in `MockKG.get_node` within test block.

*   **Step 6: Basic LLM Abstraction & API Client (`llm/base.py`, `llm/prompt_manager.py`, `llm/clients/ollama.py`)**
    *   **Status:** COMPLETED.
    *   **Details:** Defined `BaseLLMClient` abstract class and `LLMResponse` model. Implemented `PromptManager` using Jinja2. Implemented `OllamaClient` using `httpx` to communicate with local Ollama server. Tested successfully with `tinyllama` and `llava` models via direct script execution.
    *   **Solved:** Missing imports (`LLMSettings`, `httpx`) in test blocks. Resolved Ollama port binding errors by identifying and stopping the conflicting background service.

*   **Step 7: Basic API Layer (`api/`)**
    *   **Status:** COMPLETED.
    *   **Details:** Set up FastAPI application (`main.py`) with health check (`/health`) and command endpoint (`/api/v1/command`). Implemented API schemas (`schemas.py`). Implemented lifespan management to initialize/shutdown the `Engine` instance (including KG/LLM clients). Set up dependency injection (`dependencies.py`) to provide engine components (like LLM client) to endpoints. Tested endpoints using `curl`/`Invoke-RestMethod`.
    *   **Solved:** Multiple `ImportError` issues caused by circular dependencies between `main.py`, `command.py`, and `dependencies.py` (resolved by moving dependency functions and using `request.app.state`). Resolved `ImportError` when running API directly (resolved by using `uvicorn` command). Fixed Pylance "not defined" errors for `Optional` and `HTTPException`.

**Phase 2: Simple Interaction & Scenario Loading (COMPLETED)**

*   **Step 8:** (Implicitly covered by earlier steps)
*   **Step 9: Scenario Loading (`engine.py`, `examples/`)**
    *   **Status:** COMPLETED.
    *   **Details:** Defined YAML structure for scenarios. Implemented `Engine.load_scenario` method to parse YAML and populate the KG using `kg.add_node`/`add_edge`. Tested successfully via direct `engine.py` execution. Integrated scenario loading into API lifespan for testing.
    *   **Solved:** Initial `NameError` during `engine.py` direct test (resolved by careful code review, possibly subtle typo or scope issue).

*   **Step 10: Basic "Look Around" Command (`endpoints/command.py`, `kg/memory/implementation.py`)**
    *   **Status:** COMPLETED.
    *   **Details:** Added `look` command handling to API endpoint. Implemented KG query logic (using `find_edges` and `get_node`) to retrieve location description based on player ID. Modified `MemoryKnowledgeGraph.find_edges` to support querying by node ID (`u`, `v`). Tested successfully via API call (`curl`/`Invoke-RestMethod`).
    *   **Solved:** PowerShell display issues for multi-line responses (clarified it wasn't an error).

*   **Step 11:** (Implicitly covered - EventBus used, WebSocket tested via API response)

**Phase 3: Introducing Agents & Modules (IN PROGRESS)**

*   **Step 12: Basic Agent Structure (`agents/base_agent.py`, `agents/agent_manager.py`)**
    *   **Status:** COMPLETED.
    *   **Details:** Defined conceptual `BaseAgent`. Created `AgentManager` class responsible for finding/registering agents from KG (triggered by `SCENARIO_LOADED` event) and orchestrating updates. Integrated `AgentManager` initialization into `Engine`.
    *   **Solved:** Missing type imports (`Any`, `NodeData`, etc.) in `agent_manager.py` test block.

*   **Step 13: Agent Reasoning Placeholder (`agents/perception.py`, `agents/planning.py`, `config/prompts/`)**
    *   **Status:** COMPLETED.
    *   **Details:** Implemented `perceive_simple_context` to gather basic agent/location data. Implemented `plan_action_simple` to format context, render a Jinja2 prompt (`agent_reasoning_simple.j2`), call LLM (mock initially), parse response (basic JSON attempt), and return `PlannedAction` or fallback. Integrated calls into `AgentManager.update_agents`.
    *   **Solved:** Basic P->P->E loop structure established.

*   **Step 14: Agent Execution Logic (`simulation/actions.py`, `agents/agent_manager.py`)**
    *   **Status:** COMPLETED.
    *   **Details:** Implemented `action_wait`, `action_speak`, `action_move` functions in `actions.py`, including KG updates and event publishing. Created `ACTION_DISPATCHER`. Implemented `AgentManager.execute_action` to call dispatched functions based on `PlannedAction`. Integrated execution into the agent update loop.
    *   **Solved:** Agent plans are now translated into actions affecting mock KG state and publishing events.

*   **Step 15: Refinement & First *Real* Module Test (`agents/`, `modules/memory/`, `simulation/actions.py`)**
    *   **Status:** IN PROGRESS / PARTIALLY COMPLETED.
    *   **Details:**
        *   Implemented Memory Module (`modules/memory/`): Created `MemoryNode` schema, `memory_manager.py` with `add_memory` and `retrieve_recent_memories`.
        *   Integrated Memory: Updated `perception.py` to retrieve memories, updated `actions.py` to add memories for SPEAK/MOVE, updated prompt template to display memories.
        *   Tested with Real LLM: Swapped `MockLLM` for `OllamaClient` (`tinyllama`, then `llava`) in `agent_manager.py` test script.
        *   Refined Prompt/Parsing: Updated prompt for stricter JSON formatting (` ```json `) and clarity; updated parsing logic to use regex for the JSON block.
    *   **Solved:** Jinja2 `TypeError` ('builtin_function_or_method' object is not iterable) by using bracket notation `location['items']` in the template. Identified persistent LLM formatting issues.
    *   **Stuck Point / Current Issue:** Even with refined prompts and perception providing richer context (including nearby entities and exits), local models (`tinyllama`, `llava`) are **still failing to consistently provide the requested JSON output format** (specifically, omitting the ```json ... ``` wrapper). The parsing logic correctly identifies this failure and defaults to WAIT, but agent behavior is non-functional.

**Planned Steps Ahead:**

1.  **Resolve Planning Output Issue (Step 15 Continued):**
    *   **Option A (Implement Flexible Parsing):** Modify `planning.py` to try direct `json.loads` on the raw response *before* trying the regex for the ```json``` block. This might salvage responses where the LLM outputs valid JSON but omits the wrapper. (This was deferred).
    *   **Option B (Test More Capable Model):** Temporarily configure the engine/test to use a more powerful model known for better instruction following (e.g., Mistral-7B, Mixtral via Ollama, or an API like GPT-3.5/GPT-4) to confirm if the prompt/logic works correctly when the LLM *can* follow instructions.
    *   **Option C (Further Prompt Engineering):** Continue iterating on the prompt, perhaps drastically simplifying the request or using different phrasing techniques.

2.  **Refine Perception & Context:** Fully implement perception of nearby items/characters and ensure they are used effectively in the prompt.

3.  **Implement More Actions & Parameters:** Add `EXAMINE`, `PICKUP`, `DROP`, etc., actions and update planning/prompting to handle `target_id` parameters. Add parameter validation post-LLM plan.

4.  **Integrate Simulation Loop:** Update `SimulationLoop` to accept `AgentManager` and call `update_agents` each tick. Integrate `SimulationLoop.run()` into the `Engine`'s start/run logic or provide API endpoints to control it.

5.  **Implement KG Backends:** Flesh out `Neo4jKnowledgeGraph` implementation.

6.  **Implement LLM Backends:** Add clients for other APIs (OpenAI, Anthropic) and local Hugging Face models (`transformers`+`peft`).

7.  **Implement Core Experimental Modules:** Tackle other concepts (Belief Diffusion, Rhetorical Combat, etc.) as pluggable modules, integrating them into the Perception/Planning/Execution cycle or Event Bus as appropriate.

8.  **API Expansion:** Add API endpoints for state inspection, scenario management, potentially direct KG/LLM interaction for debugging.

9.  **Evaluation Framework:** Build tools for evaluating agent behavior, narrative coherence, KG state changes, etc. (metrics, human-in-the-loop).

10. **Testing:** Add comprehensive unit and integration tests.