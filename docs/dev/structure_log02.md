--- START OF FILE structure_log01.md ---

**Project:** Context-Engine
**Date:** 2025-04-16 (Simulated Date from Logs)
**Objective:** Develop an experimental engine leveraging KG+LLM synergy for interactive narrative. POC focus: Text RPG.

**Development Log & Status:**

**Phase 1: Core Foundation & Basic Loop (COMPLETED)**

*   *(Steps 1-7 remain COMPLETED as before - Setup, Config, Logging, Core Engine Stubs, Basic MemoryKG, Basic OllamaClient, Basic API)*
    *   _Key Solved Issues:_ Poetry config, Pydantic path validation, `.env` parsing, logging level override, basic async/await errors, circular API imports, NetworkX usage.

**Phase 2: Simple Interaction & Scenario Loading (COMPLETED)**

*   *(Steps 9-11 remain COMPLETED as before - Scenario YAML Loading, Basic 'Look' command via KG, Event Bus usage)*
    *   _Key Solved Issues:_ Scenario YAML parsing, KG query logic for location, PowerShell display quirks.

**Phase 3: Introducing Agents & Basic Modules (COMPLETED)**

*   **Step 12: Basic Agent Structure (`agents/base_agent.py`, `agents/agent_manager.py`)**
    *   **Status:** COMPLETED.
    *   **Details:** Defined `BaseAgent`, `AgentManager`. Integrated agent registration via `SCENARIO_LOADED` event.
    *   **Solved:** Type imports in test block.

*   **Step 13: Agent Perception & Planning (`agents/perception.py`, `agents/planning.py`, `config/prompts/`)**
    *   **Status:** COMPLETED.
    *   **Details:** Implemented `perceive_simple_context` (initially basic, later enhanced). Implemented `plan_action_simple` with Jinja2 prompt rendering, LLM call structure, and initial JSON parsing attempt. Basic P->P->E loop established in `AgentManager`.
    *   **Solved:** Initial structure created.

*   **Step 14: Basic Action Execution (`simulation/actions.py`, `agents/agent_manager.py`)**
    *   **Status:** COMPLETED.
    *   **Details:** Implemented basic `action_wait`, `action_speak`, `action_move`. Created `ACTION_DISPATCHER`. Integrated `AgentManager.execute_action`.
    *   **Solved:** Agent plans translated to basic KG state changes and events.

*   **Step 15: Memory Module & LLM Integration Test (Milestone)**
    *   **Status:** COMPLETED.
    *   **Details:**
        *   Implemented Memory Module (`modules/memory/`): `MemoryNode` schema, `add_memory`, `retrieve_recent_memories`. Integrated memory creation into actions (SPEAK, MOVE etc.) and retrieval into `perception.py`. Prompt updated. **(Milestone: First experimental module integrated)**.
        *   Tested with Real LLM (`OllamaClient` - `mistral`).
        *   Refined Prompt/Parsing: Improved prompt structure (`agent_reasoning_simple.j2`) with examples, clear JSON instructions. Implemented flexible JSON parsing (direct load attempt then regex) in `planning.py` to handle LLM variations.
    *   **Solved:** Initial LLM JSON output failures (Stuck Point) resolved by using a more capable model (`mistral`) and implementing flexible parsing. Jinja2 `TypeError` fixed with bracket notation. Confirmed core P->P->E loop works with real LLM and memory module.

*   **Step 16: Integrate Simulation Loop (`core/simulation_loop.py`, `core/engine.py`)**
    *   **Status:** COMPLETED.
    *   **Details:** Updated `SimulationLoop` to accept `AgentManager` and `EventBus`. Integrated `agent_manager.update_agents` call into the loop tick. Modified `Engine.start` to automatically run the simulation loop. Modified `Engine.stop` to gracefully stop the loop.
    *   **Solved:** Simulation now runs autonomously, driving agent turns.

*   **Step 17: Implement More Actions & Inventory (`simulation/actions.py`, `agents/perception.py`, `config/prompts/`)**
    *   **Status:** COMPLETED.
    *   **Details:** Implemented `EXAMINE`, `PICKUP`, `DROP`, `USE` actions. Defined `HAS_ITEM` relationship logic. Updated `perception.py` to fetch and include agent inventory in context. Updated prompt template to display inventory and include rules/examples for new actions.
    *   **Solved:** Agents can now perceive and interact with items (examine, pickup, drop, use - tested basic key/chest). **(Milestone: Core text RPG interaction mechanics functional)**.

**Phase 4: Backend & API Integration (COMPLETED)**

*   **Step 18: Implement Neo4j Backend (`kg/neo4j/`) (Milestone)**
    *   **Status:** COMPLETED.
    *   **Details:** Implemented `Neo4jKnowledgeGraph` class inheriting from `BaseKnowledgeGraph`. Implemented all required methods (nodes, edges, queries) using `neo4j` async driver and Cypher queries. Handled Neo4j specifics like label creation from `type` property and serialization of complex properties (e.g., memory `content` dict to JSON string). Integrated selection via `KG_TYPE` in config.
    *   **Solved:** `ImportError` via `__init__.py`. Instantiation errors (`TypeError`) by providing concrete implementations for abstract methods. Neo4j `TypeError` for Map properties by implementing relationship modeling (for `exits`) and JSON serialization (for `content`). Corrected `find_nodes` logic for label/property matching. Confirmed memory node creation/retrieval works with Neo4j. **(Milestone: Persistent graph backend available and tested)**.

*   **Step 19: API Expansion (`api/`)**
    *   **Status:** COMPLETED (Initial Expansion).
    *   **Details:** Added API endpoints and schemas (`schemas.py`) for:
        *   KG Inspection (`kg_inspector.py`): Get node, get neighbors, find nodes, find edges.
        *   Simulation State (`simulation_state.py`): Get simulation status (turn, running state), list agents, get agent status (including KG data and inventory).
        *   Scenario Management (`scenario_manager.py`): Load scenario via POST request, triggering engine restart/reload.
    *   Added necessary dependency providers (`dependencies.py`). Tested endpoints via PowerShell.
    *   **Solved:** Corrected `get_neighbors` Cypher query to exclude memory nodes. Fixed `NameError: os not defined` in `main.py`. Confirmed API reflects state changes after scenario load. **(Milestone: Engine state observable and controllable via API)**.

**Phase 5: Current Focus & Next Steps**

*   **Current Status:** Core engine loop, agent simulation (P->P->E), memory module, basic item interactions, MemoryKG, Neo4jKG, and a functional API for inspection and scenario loading are complete. The system runs end-to-end. Memory nodes are being created but listener logic needs verification. LLM output parsing is functional but could be more robust. Loop timing exceeds desired step.
*   **Immediate Focus:** Verify `SPEECH_HEARD` memory creation, potentially refine listener logic in `action_speak`.

**Planned Steps Ahead (as of 2025-04-16):**

1.  **Verify `SPEECH_HEARD` Memory:** Confirm listener logic in `action_speak` is correct and `SPEECH_HEARD` memories are created in Neo4j during agent interactions. Run longer simulations if needed.
2.  **Implement LLM Backends (Flexibility & Comparison):** (Log Step 6)
    *   Implement clients for OpenAI API (`llm/clients/openai_api.py`).
    *   Implement clients for Anthropic API (`llm/clients/anthropic.py`).
    *   Implement client for local Hugging Face models (`transformers` library in `llm/clients/huggingface.py`).
    *   Add configuration in `EngineSettings`/`LLMSettings` to select the active client.
3.  **Refine Agent Reasoning & Robustness (Experimentation Prep):**
    *   Improve LLM JSON parsing in `planning.py` (e.g., handle surrounding text).
    *   Experiment with prompt engineering techniques (e.g., few-shot, CoT, specific instructions for weaker models) aiming for better compatibility with less capable local LLMs.
    *   Refine goal representation and how agents prioritize/pursue goals.
    *   Add more sophisticated parameter validation after LLM plan generation.
4.  **Implement Core Experimental Modules (Research Goal):** (Log Step 7)
    *   Design and implement the first complex module (e.g., Belief Diffusion, basic Rhetoric system). Define its KG representation, hook points (events/P-P-E cycle), and prompts.
5.  **Testing & Evaluation Framework (Validation):** (Log Steps 9 & 10)
    *   Add comprehensive unit tests for KG implementations, actions, modules using `pytest`.
    *   Develop integration tests for the full simulation loop and API endpoints.
    *   Design and implement basic evaluation metrics (e.g., action success rate, goal completion, narrative coherence checks, KG state validation). Build simple tools or scripts for running experiments and collecting metrics.
6.  **Scenario & Action Expansion:**
    *   Create more complex scenarios with varied environments and agent interactions.
    *   Implement more nuanced `USE` actions and environmental interactions (e.g., `OPEN`, `CLOSE`, `PUSH`, interact with non-item world features).
7.  **API Enhancements:**
    *   Add endpoint to get current scenario details.
    *   Add endpoints for manual simulation control (tick, pause, resume - requires modifying `Engine.start`/`SimulationLoop`).
    *   Consider WebSocket endpoint for streaming real-time events (agent actions, state changes) to a UI.
8.  **Optimization:**
    *   Address the `Loop execution exceeded time step` warnings (e.g., increase time step, optimize KG queries, parallelize parts of P-P-E if feasible).

