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

