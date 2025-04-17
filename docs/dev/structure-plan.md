**Phase 1: Core Foundation & Basic Loop**

1.  **Setup & Dependency Management (`pyproject.toml`):**
    *   Finalize author/repo info, choose license.
    *   Add essential core dependencies using `poetry add`: `fastapi`, `uvicorn`, `pydantic`, `pydantic-settings`, `python-dotenv`, `jinja2`, `PyYAML`, `aiofiles`, `httpx`.
    *   Add development dependencies: `poetry add --group dev pytest pytest-asyncio ruff ipykernel`.
    *   Run `poetry install --with dev`.
    *   Configure basic linting/formatting rules in `pyproject.toml` (`[tool.ruff]`).

2.  **Configuration Loading (`context_engine/config_loader.py`, `config/`):**
    *   Implement basic configuration loading using Pydantic Settings. Define a base `EngineConfig` model in Pydantic.
    *   Populate `config/default_engine.yaml` with initial settings (e.g., log level, placeholder API keys, default paths).
    *   Ensure `.env` loading works for secrets like API keys (add `.env` to `.gitignore`!).

3.  **Logging Setup (`config/logging.yaml`):**
    *   Configure basic logging (e.g., using `logging.config.dictConfig`) to output to console and potentially a file. Load this config via the `EngineConfig`.

4.  **Core Engine & Simulation Loop (`context_engine/core/`):**
    *   Define the main `Engine` class (`engine.py`). Initially, it might just load config and initialize basic components.
    *   Implement a very simple simulation loop (`simulation_loop.py`) - maybe just a turn counter for now.
    *   Implement a basic Event Bus (`event_bus.py`) using `asyncio.Queue` or similar.

5.  **Basic KG Abstraction & In-Memory Implementation (`context_engine/kg/`):**
    *   Define the abstract base class (`base.py`) for the KG interface (e.g., `add_node`, `add_edge`, `get_node`, `query`).
    *   Implement the in-memory version using `networkx` (`kg/memory/implementation.py`). Make it loadable via configuration.
    *   Define basic Pydantic models for nodes/edges (`graph_schemas.py`).

6.  **Basic LLM Abstraction & API Client (`context_engine/llm/`):**
    *   Define the abstract base class (`base.py`) for LLM clients (e.g., `generate_text(prompt)`).
    *   Implement a client for one external API (e.g., OpenAI using `openai`, or Ollama using `httpx`) (`llm/clients/`). Make it loadable via configuration.
    *   Implement basic prompt loading/formatting using Jinja2 (`prompt_manager.py`).

7.  **Basic API Layer (`context_engine/api/`):**
    *   Set up the basic FastAPI app (`main.py`).
    *   Create a simple health check endpoint (`/health`).
    *   Create a basic command endpoint (e.g., `/command`) that takes text input (`schemas.py`) and perhaps just logs it or sends it to the placeholder LLM client (`endpoints/command.py`).

8.  **Initial Tests (`tests/`):**
    *   Write basic unit tests for configuration loading, KG in-memory implementation (add/get node), and the basic API endpoint. Use `pytest`.

**Phase 2: Simple Interaction & Scenario Loading**

9.  **Scenario Loading (`examples/`, `core/state_manager.py`):**
    *   Define a simple YAML structure for scenarios (`config/schemas/scenario_schema.json`).
    *   Implement logic in `core/state_manager.py` (or within the `Engine` class) to load a scenario file and populate the initial KG state (using the chosen KG backend).
    *   Create the `examples/simple_adventure/scenario.yaml` with a basic room and maybe one object.

10. **Basic "Look Around" Command:**
    *   Enhance the API command endpoint to handle a "look" command.
    *   Add logic to query the KG (via the abstraction layer) for the player's current location and contained entities.
    *   Implement a basic narrative prompt (`config/prompts/narrative_base.j2`).
    *   Use the LLM client to generate a description based on the KG query results and the prompt template.
    *   Return the description via the API. Update the example runner script (`examples/simple_adventure/main.py`) to demonstrate this.

11. **Event Handling & Streaming (API):**
    *   Implement basic WebSocket support in FastAPI (`endpoints/streaming.py`).
    *   Have the engine push the generated description (from step 10) out via the WebSocket using the event bus.
    *   Update the example runner to connect via WebSocket and receive updates.

**Phase 3: Introducing Agents & Modules**

12. **Basic Agent Structure (`context_engine/agents/`):**
    *   Define a `BaseAgent` structure/Pydantic model.
    *   Implement the `AgentManager` to track agents loaded from the scenario KG.
    *   Implement a simple perception function (`perception.py`) to query the KG for an agent's immediate surroundings.

13. **Agent Reasoning Placeholder (`agents/planning.py`):**
    *   Create a function that takes perceived context, fetches agent goals/personality from KG, formats it using `agent_reasoning.j2` prompt, and calls the LLM. For now, just log the intended action or have the agent speak a fixed phrase.

14. **Action Execution (`simulation/actions.py`, `agents/execution.py`):**
    *   Define basic action functions (like `speak`, `move_placeholder`).
    *   Implement the execution part to parse the LLM's (placeholder) output and call the corresponding action function, which updates the KG (e.g., adding dialogue to a log).

15. **First Experimental Module (`context_engine/modules/`):**
    *   Choose *one* relatively simple concept (e.g., a basic version of Mnemosyne Manifold storing simple memories as KG relationships).
    *   Implement the `module.py`, defining how it hooks into engine events (e.g., listens for `SpeakAction` events to store memories).
    *   Define any necessary KG structures (`kg_patch.py` - or just document them initially).
    *   Implement prompts used by the module (`prompts.py`).
    *   Add configuration to activate the module.
    *   Write tests for the module.

**Phase 4: Iteration & Expansion**

16. **Refine & Expand:** Iterate on the core loop, agent behavior, API, KG/LLM backends (add Neo4j, Hugging Face local models, PEFT support).
17. **Implement More Modules:** Tackle the more complex research concepts one by one, building on the established foundation.
18. **Develop Evaluation:** Implement the planned evaluation metrics and interfaces.
19. **Enhance Examples/Scenarios:** Create more complex scenarios to test interactions between modules.
20. **Documentation:** Continuously update the documentation in `docs/`.

**Key Principles During Development:**

*   **Test Frequently:** Write tests as you go.
*   **Keep it Modular:** Strictly enforce separation between components (Core, KG, LLM, API, Modules).
*   **Iterate:** Start simple and build complexity gradually. Don't try to implement everything at once.
*   **Configure, Don't Hardcode:** Use the configuration system extensively.
*   **Document:** Write docstrings and update the main documentation.

This phased approach builds a working foundation before tackling the most complex research aspects, ensuring a more manageable and robust development process.