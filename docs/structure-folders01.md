```plaintext
context-engine/
├── .env                     # <ADDED> Stores environment variables (API keys, overrides). In .gitignore.
├── .git/                    # Standard Git directory
├── .github/                 # CI/CD workflows (Placeholders)
│   └── workflows/
│       ├── linting.yml      # Placeholder for linter workflow
│       └── tests.yml        # Placeholder for test workflow
├── .gitignore               # Standard Git ignore file (ensure .venv, .env, __pycache__ etc. are listed)
├── LICENSE                  # License file (e.g., MIT) - Needs content
├── README.md                # Project overview, setup, usage (Populated)
├── config/                  # Default configurations, schemas
│   ├── schemas/             # Pydantic or JSON schemas (Populated placeholders)
│   │   ├── engine_config.json # Placeholder schema
│   │   └── scenario_schema.json # Placeholder schema
│   ├── prompts/             # Default/base prompt templates (Populated)
│   │   └── agent_reasoning_simple.j2 # Populated and refined
│   ├── default_engine.yaml  # Placeholder for potential future YAML defaults
│   └── logging.yaml         # Populated with logging configuration
├── context_engine/          # <<< CORE ENGINE PYTHON PACKAGE >>>
│   ├── __init__.py          # Makes 'context_engine' a package
│   ├── api/                 # FastAPI application
│   │   ├── __init__.py      # Makes 'api' a sub-package
│   │   ├── dependencies.py  # <ADDED> Holds FastAPI dependency providers (Moved from main.py)
│   │   ├── main.py          # Populated: FastAPI app instance, lifespan, basic endpoints
│   │   ├── schemas.py       # Populated: Pydantic models for API requests/responses
│   │   └── endpoints/       # API route definitions
│   │       ├── __init__.py  # Makes 'endpoints' a sub-package
│   │       └── command.py   # Populated: Handles /command endpoint logic
│   ├── agents/              # Agent simulation logic
│   │   ├── __init__.py      # Makes 'agents' a sub-package
│   │   ├── agent_manager.py # Populated: Manages agent lifecycle, P->P->E orchestration
│   │   ├── base_agent.py    # Populated: Conceptual base class for agents
│   │   ├── perception.py    # <ADDED> Logic for agents perceiving KG state (Populated)
│   │   └── planning.py      # <ADDED> Logic for LLM planning, parsing (Populated)
│   ├── core/                # Core engine orchestration, simulation loop
│   │   ├── __init__.py      # Makes 'core' a sub-package
│   │   ├── engine.py        # Populated: Main engine class, initializes components, loads scenarios
│   │   ├── event_bus.py     # Populated: Simple async event bus implementation
│   │   └── simulation_loop.py # Populated: Basic structure, not fully integrated yet
│   ├── kg/                  # Knowledge Graph abstraction and implementations
│   │   ├── __init__.py      # Makes 'kg' a sub-package
│   │   ├── base.py          # Populated: Abstract Base Class for KG interface
│   │   ├── graph_schemas.py # Populated: Example Pydantic schemas for graph nodes/edges
│   │   ├── memory/          # In-memory KG implementation
│   │   │   ├── __init__.py  # <ADDED> Makes 'memory' a sub-package, imports MemoryKnowledgeGraph
│   │   │   └── implementation.py # Populated: MemoryKnowledgeGraph using NetworkX
│   │   └── neo4j/           # Neo4j graph database implementation (Placeholder)
│   │       ├── __init__.py  # Placeholder
│   │       └── implementation.py # Placeholder
│   │   └── state_versioning.py # Placeholder for potential future feature
│   ├── llm/                 # LLM interaction abstraction and clients
│   │   ├── __init__.py      # Makes 'llm' a sub-package
│   │   ├── adapters.py      # Placeholder for PEFT/LoRA logic
│   │   ├── base.py          # Populated: Abstract Base Class for LLM clients, LLMResponse model
│   │   ├── clients/         # Specific LLM backend implementations
│   │   │   ├── __init__.py  # Makes 'clients' a sub-package
│   │   │   ├── huggingface.py # Placeholder
│   │   │   ├── llama_cpp.py   # Placeholder
│   │   │   ├── ollama.py      # Populated: Client for Ollama API
│   │   │   └── openai_api.py  # Placeholder
│   │   └── prompt_manager.py  # Populated: Jinja2 template loading/rendering
│   ├── modules/             # Pluggable modules for novel concepts
│   │   ├── __init__.py      # Makes 'modules' a sub-package
│   │   ├── base_module.py   # Placeholder base class for modules
│   │   └── memory/          # <ADDED> First experimental module: Mnemosyne Manifold
│   │       ├── __init__.py  # Makes 'memory' a sub-package
│   │       ├── memory_manager.py # <ADDED> Populated: Logic to add/retrieve memories from KG
│   │       ├── memory_models.py  # <ADDED> Populated: Pydantic models for memory nodes/edges
│   │       └── module.py         # Placeholder for potential module class structure
│   │   # --- Other module directories would be added here ---
│   │   # ├── belief_diffusion/
│   │   # └── rhetoric/
│   ├── persistence/         # Handles saving/loading non-KG state (Placeholders)
│   │   ├── __init__.py      # Placeholder
│   │   └── placeholder.txt  # Placeholder
│   ├── simulation/          # Core game rules and action definitions
│   │   ├── __init__.py      # Makes 'simulation' a sub-package
│   │   ├── actions.py       # <ADDED> Populated: Action functions (WAIT, SPEAK, MOVE), ACTION_DISPATCHER
│   │   └── rules.py         # Placeholder for future game rules
│   ├── utils/               # General utility functions, shared constants (Placeholders)
│   │   ├── __init__.py      # Placeholder
│   │   └── placeholder.txt  # Placeholder
│   └── config_loader.py     # Populated: Pydantic settings loading, includes logging setup
├── docs/                    # Project documentation (Populated placeholders)
│   ├── index.md
│   ├── architecture.md
│   ├── getting_started.md
│   ├── configuration.md
│   ├── api.md
│   ├── modules/
│   │   ├── __init__.py # Not strictly needed unless importing between docs
│   │   ├── memory.md   # Placeholder doc for memory module
│   │   └── belief_diffusion.md # Placeholder
│   └── contributing.md
├── examples/                # Runnable examples & PoC text adventures
│   └── simple_adventure/    # Populated example
│       ├── main.py          # Placeholder runner script for this example
│       ├── scenario.yaml    # Populated: Defines initial KG state for this example
│       └── config.yaml      # Placeholder config override for this example
│   # --- Other example directories would be added here ---
│   # └── belief_diffusion_demo/
├── notebooks/               # Jupyter notebooks (Populated placeholders)
│   ├── kg_analysis.ipynb
│   └── experiment_results_viz.ipynb
├── scripts/                 # Helper scripts (Populated placeholders/examples)
│   ├── run_experiment_sweep.py # Placeholder
│   ├── analyze_logs.py         # Placeholder
│   ├── README.md               # <ADDED> Explains setup options (replaced .sh)
│   └── docker-compose.yml      # <ADDED> Example for Neo4j/other services via Docker
├── tests/                   # Automated tests (Placeholders, needs populating)
│   ├── __init__.py
│   ├── conftest.py
│   ├── core/
│   ├── kg/
│   ├── llm/
│   ├── modules/
│   └── test_integration.py
├── poetry.lock              # <ADDED> Poetry lock file - DO commit this
└── pyproject.toml           # Populated: Poetry config, dependencies defined
```

**Summary of Key Additions/Changes from Initial Plan:**

*   **`.env` file:** Added for environment-specific configuration and secrets.
*   **`poetry.lock` file:** Generated by Poetry, crucial for reproducible builds.
*   **`context_engine/api/dependencies.py`:** Created to resolve circular imports in the API layer.
*   **`context_engine/agents/perception.py`:** Added to encapsulate agent perception logic.
*   **`context_engine/agents/planning.py`:** Added to encapsulate agent planning logic (LLM interaction).
*   **`context_engine/simulation/actions.py`:** Added to define and dispatch agent actions.
*   **`context_engine/modules/memory/` directory & contents:** Added the first experimental module.
*   **Populated Files:** Many placeholder files (`.py`, `.yaml`, `.md`, `.j2`) have been populated with initial code or configuration.
*   **`scripts/README.md` & `docker-compose.yml`:** Added to provide clearer, cross-platform setup instructions/examples, replacing the Linux-specific `.sh` file.
*   **`__init__.py` files:** Added where necessary to define Python packages and sub-packages correctly (e.g., `kg/memory/__init__.py`).

The structure has evolved organically based on the implementation steps, maintaining the planned modularity while addressing practical needs like dependency injection and specific feature logic.