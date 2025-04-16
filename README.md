# Context-Engine

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python Version](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
<!-- TODO: Add badges for tests, coverage, etc. once CI is set up -->

**Context-Engine is an experimental research platform designed to explore the deep synergy between Knowledge Graphs (KGs) and Large Language Models (LLMs) for creating next-generation interactive narrative experiences, primarily focusing on text-based RPGs.**

This engine moves beyond incremental uses of AI in games, aiming to enable fundamentally new gameplay mechanics, narrative structures, world simulation depths, and player interaction models by using the KG as a dynamic, structured representation of the game world's state, rules, and history, which deeply grounds and constraints LLM reasoning and generation.

## Core Concepts & Goals

*   **Deep State Representation:** Utilize KGs to model nuanced game states including NPC psychology, social networks, environmental dynamics, narrative potential, and causal relationships.
*   **KG+LLM Synergy:** Leverage LLMs for complex reasoning, planning, natural language understanding/generation, and simulating agent behavior *within the constraints* defined by the KG.
*   **Emergent Dynamics:** Facilitate emergent narrative, social interactions, and world behaviors arising from the interplay of KG rules and LLM-driven agents.
*   **Novel Mechanics:** Serve as a testbed for radical gameplay ideas based on this synergy (e.g., simulated memory, belief propagation, rhetorical combat, reality negotiation - see `docs/` for explored concepts).
*   **Modularity & Extensibility:** Designed as a modular framework to allow researchers to easily implement, test, and evaluate new KG structures, LLM interaction patterns, and simulation modules.

## Current Status (As of 2025-04-17)

The engine is currently in **active development (pre-alpha)**. Key functional components include:

*   Core asynchronous simulation loop and event bus.
*   Agent framework with Perception-Planning-Execution (P->P->E) cycle driven by LLM reasoning (tested with Ollama/Mistral).
*   Basic memory module allowing agents to remember actions and observations.
*   Knowledge Graph abstraction with working implementations for:
    *   In-memory graphs (`networkx`).
    *   Persistent graphs (`neo4j` driver connecting to a Neo4j database).
*   Configurable scenario loading from YAML files.
*   Functional API layer (FastAPI) for:
    *   Inspecting KG state (nodes, edges, neighbors).
    *   Querying simulation and agent status (turn, inventory).
    *   Loading different scenarios.
    *   Receiving basic player commands.
*   A *very basic* web UI for observation and interaction (under development).

**Current Blocker:** Real-time event streaming via WebSockets to the UI is encountering connection issues (Error 1006), preventing immediate UI updates based on engine events.

## Features (Implemented & Planned)

*   **Modular Architecture:** Core engine separated from pluggable experimental modules. *(Implemented)*
*   **Knowledge Graph Backend Abstraction:** *(Implemented)*
    *   In-Memory (`networkx`) *(Working)*
    *   Neo4j (`neo4j` driver) *(Working)*
*   **LLM Backend Abstraction:** *(Implemented)*
    *   Ollama Client *(Working)*
    *   OpenAI API Client *(Planned)*
    *   Anthropic API Client *(Planned)*
    *   Hugging Face Transformers Client *(Planned)*
*   **Agent Simulation Framework:** Event-driven agents using KG state and LLM reasoning (P->P->E loop). *(Implemented)*
*   **Basic Agent Memory:** Simple module for storing/retrieving recent events in KG. *(Implemented)*
*   **API Layer (FastAPI):** Headless engine with endpoints for state inspection, simulation status, agent status, scenario loading, basic commands. *(Implemented)*
*   **Basic Web UI:** Simple interface for observation and interaction via API. *(In Development)*
*   **Configuration Management:** Using Pydantic Settings, `.env` files. *(Implemented)*
*   **Scenario Definition:** Loading initial world state from YAML. *(Implemented)*
*   **WebSocket Event Streaming:** *(Blocked / In Debugging)*
*   **PEFT/LoRA Integration:** *(Planned)*
*   **Advanced Experimental Modules:** (Memory, Belief Diffusion, Rhetoric, etc.) *(Memory Module Basic Implemented, others Planned)*
*   **Evaluation Framework:** *(Planned)*
*   **Comprehensive Testing:** *(Planned)*

## Player Control & Interaction Models

A key area of experimentation is how the player interacts with the engine and controls their character. Context-Engine aims to support multiple paradigms:

1.  **Classic Text Adventure Parser (Strict Mode):**
    *   **Concept:** The player inputs commands using a relatively fixed verb-noun syntax (e.g., `go north`, `get rusty key`, `examine chest`, `use key on chest`, `ask goblin about key`).
    *   **Implementation:** A Python parser (within the `/api/v1/command` endpoint or a dedicated module) identifies keywords and maps the input directly to engine actions (`MOVE`, `PICKUP`, `EXAMINE`, `USE`, `SPEAK` with specific parameters).
    *   **Status:** A **basic version** is implemented in `api/endpoints/command.py` (`parse_strict_command`). It currently handles simple verbs and assumes targets are node IDs (needs entity linking).
    *   **Pros:** Fast, predictable, reliable for known commands.
    *   **Cons:** Limited natural language understanding, requires player to learn syntax.
    *   **Future Development:** Enhance the parser for more complex syntax (prepositions, indirect objects), implement robust entity linking (mapping "rusty key" text to `key_01` ID based on context/scope), provide clearer error messages for invalid syntax.

2.  **LLM-Powered Intent Recognition (LLM Mode):**
    *   **Concept:** The player inputs commands using natural language (e.g., "I want to see what's in that chest", "Tell the bot to move aside", "Where can I find coffee?").
    *   **Implementation:** The raw player text is sent to an LLM. A specific prompt instructs the LLM to analyze the text, determine the player's *intent*, and translate it into the engine's structured action format (`{ "action": "ACTION_TYPE", "parameters": {...} }`). The engine then validates and executes this structured action.
    *   **Status:** **Planned, Not Implemented.** The `/command` endpoint has a placeholder for this logic. Requires significant prompt engineering and robust parsing/validation of the LLM's JSON output.
    *   **Pros:** Highly flexible natural language input, potential for understanding complex or nuanced requests. Directly leverages LLM capabilities for NLU.
    *   **Cons:** Slower (requires LLM call per command), potentially less reliable (LLM might misinterpret or generate invalid format), requires careful prompt design and output validation.

3.  **Hybrid Mode (Strict Parser + LLM Fallback):**
    *   **Concept:** Combine the speed/reliability of the strict parser with the flexibility of the LLM.
    *   **Implementation:** The engine first attempts to parse the input using the strict parser. If it succeeds, the action is executed directly. If the strict parser fails to understand the input, the raw text is *then* sent to the LLM intent recognizer as a fallback.
    *   **Status:** **Planned.** Requires both the strict parser and LLM intent recognizer to be implemented within the `/command` endpoint logic.
    *   **Pros:** Balances speed/reliability for common commands with natural language flexibility for complex ones. Reduces load on the LLM.
    *   **Cons:** Most complex to implement, requires managing both parsing paths.

4.  **Direct Agent Control (Future):**
    *   **Concept:** Instead of controlling a single "player" character via text commands, the user might act more like a director or observer, setting high-level goals for *multiple* agents or directly manipulating the KG state to influence the simulation.
    *   **Status:** **Conceptual.** Requires significant changes to the interaction model and potentially new API endpoints for goal setting or direct KG manipulation.

**Current Implementation & Future Plans:**

*   The engine currently uses a **basic strict parser** for a limited set of commands within the `/api/v1/command` endpoint. State-querying commands like `look` and `inventory` are handled directly by the API. World-interaction commands are parsed and sent to the `AgentManager` for execution by the default player agent (`player` or `player_dave`).
*   **Near-term plans:**
    *   Implement **LLM Intent Recognition** (Option 2) as an alternative processing path.
    *   Implement the **Hybrid Mode** (Option 3) allowing selection between Strict, LLM, or Hybrid parsing via configuration or API.
    *   Implement **Entity Linking** for both strict parsing and LLM intent recognition to map player text ("rusty key") to KG node IDs (`key_01`) based on context (player location, inventory).
    *   Implement a robust **feedback mechanism** (likely via WebSockets) to inform the UI/player about the *results* of executed actions.

This multi-modal approach allows testing and comparing different player interaction methods, aligning with the experimental goals of the Context-Engine.

## Getting Started

1.  **Prerequisites:**
    *   Python 3.9+
    *   [Poetry](https://python-poetry.org/docs/#installation) (Recommended for dependency management).
    *   Git LFS (if large model files are stored directly later, not currently required).
    *   Access to an LLM:
        *   Local: [Ollama](https://ollama.ai/) running with desired models (e.g., `ollama pull mistral`).
        *   API: Set API keys for OpenAI/Anthropic if planning to use those backends later.
    *   *(Optional)* Docker Desktop or a direct Neo4j Community Edition installation if using the Neo4j backend.

2.  **Installation:**
    ```bash
    git clone https://github.com/sandner-art/context-engine.git 
    
    cd context-engine
    # Install core dependencies + development tools
    poetry install --with dev
    # Install optional backends as needed (examples):
    poetry install --extras "kg-neo4j" # For Neo4j
    # poetry install --extras "llm-openai" # For OpenAI (when implemented)
    ```

3.  **Configuration:**
    *   **Create `.env` file:** Copy `.env.example` (if provided) or create `.env` in the project root.
    *   **KG Backend:** Set `KG_TYPE` (`memory` or `neo4j`). If `neo4j`, provide `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`.
    *   **LLM Backend:** Set `ENGINE__LLM__DEFAULT_MODEL_NAME` to your desired Ollama model (e.g., `mistral`). Add API keys (`OPENAI_API_KEY`, etc.) if/when using those backends.
    *   **Logging:** Adjust `LOG_LEVEL` (e.g., `DEBUG`, `INFO`).

4.  **Running the Engine (API + UI):**
    *   **(If using Neo4j):** Start your Neo4j database (e.g., `cd scripts && docker-compose up -d`).
    *   **Start the API Server:** From the project root directory:
        ```bash
        python -m context_engine.api.main
        ```
        *(This uses Uvicorn with reload enabled)*
    *   **Access the UI:** Open your web browser to `http://127.0.0.1:8000/`.
    *   **Access API Docs:** Open `http://127.0.0.1:8000/docs`.

## Documentation

Detailed documentation can be found in the `docs/` directory, covering:

*   Architecture Overview *(TODO)*
*   Configuration Guide *(TODO)*
*   API Reference *(Auto-generated at `/docs`)*
*   Module Development Guide *(TODO)*
*   Explored Concepts *(TODO)*

## Contributing

We welcome contributions! Please see `docs/contributing.md` for guidelines on reporting issues, proposing features, and submitting pull requests.

*(TODO: Expand contribution guidelines)*

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Citation

*(TODO: Add citation information here once you have a publication or preprint)*





