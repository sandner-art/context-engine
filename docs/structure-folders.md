context-engine/
├── .github/                 # CI/CD workflows (e.g., GitHub Actions)
│   └── workflows/
│       ├── linting.yml
│       └── tests.yml
├── config/                  # Default configurations, schemas
│   ├── schemas/             # Pydantic or JSON schemas for validation
│   │   ├── engine_config.json
│   │   └── scenario_schema.json
│   ├── default_engine.yaml  # Default engine settings
│   ├── logging.yaml         # Logging configuration
│   └── prompts/             # Default/base prompt templates (Jinja2)
│       ├── agent_reasoning.j2
│       ├── narrative_base.j2
│       └── module_xyz_prompt.j2
├── context_engine/          # <<< CORE ENGINE PYTHON PACKAGE >>>
│   ├── __init__.py
│   ├── api/                 # FastAPI application for external interfaces
│   │   ├── __init__.py
│   │   ├── main.py          # FastAPI app instance setup
│   │   ├── endpoints/       # API route definitions
│   │   │   ├── __init__.py
│   │   │   ├── command.py   # Handle incoming commands
│   │   │   ├── query.py     # Handle state queries
│   │   │   └── streaming.py # WebSocket endpoints for events/updates
│   │   └── schemas.py       # Pydantic models for API data validation
│   ├── agents/              # Agent simulation logic
│   │   ├── __init__.py
│   │   ├── agent_manager.py # Manages agent lifecycles and ticks/events
│   │   ├── base_agent.py    # Base class or definition for agents
│   │   ├── perception.py    # How agents perceive the KG state
│   │   ├── planning.py      # LLM interaction for decision making
│   │   ├── execution.py     # Translating plans into engine actions
│   │   └── meta_agents.py   # Logic for meta-level agents (directors, filters)
│   ├── core/                # Core engine orchestration, simulation loop
│   │   ├── __init__.py
│   │   ├── engine.py        # Main engine class orchestrating components
│   │   ├── event_bus.py     # System for inter-component communication
│   │   ├── simulation_loop.py # Manages game time, turns, event queue
│   │   └── state_manager.py # Handles overall game state saving/loading
│   ├── kg/                  # Knowledge Graph abstraction and implementations
│   │   ├── __init__.py
│   │   ├── base.py          # Abstract base class for KG interface
│   │   ├── graph_schemas.py # Pydantic models for KG node/edge structures
│   │   ├── memory/          # In-memory KG implementation (e.g., NetworkX)
│   │   │   └── implementation.py
│   │   ├── neo4j/           # Neo4j graph database implementation
│   │   │   └── implementation.py
│   │   └── state_versioning.py # Logic for KG snapshotting/diffing
│   ├── llm/                 # LLM interaction abstraction and clients
│   │   ├── __init__.py
│   │   ├── base.py          # Abstract base class for LLM clients
│   │   ├── adapters.py      # PEFT/LoRA loading, switching logic
│   │   ├── clients/         # Specific LLM backend implementations
│   │   │   ├── __init__.py
│   │   │   ├── huggingface.py # Using transformers + peft
│   │   │   ├── llama_cpp.py   # Using llama-cpp-python (GGUF)
│   │   │   ├── ollama.py      # Client for Ollama API
│   │   │   └── openai_api.py  # Client for OpenAI compatible APIs
│   │   └── prompt_manager.py  # Loading & formatting prompts (Jinja2)
│   ├── modules/             # Pluggable modules for novel concepts (MOST RESEARCH HERE)
│   │   ├── __init__.py
│   │   ├── base_module.py   # Abstract base class for all modules
│   │   ├── memory/          # Example: Mnemosyne Manifold module
│   │   │   ├── __init__.py
│   │   │   ├── module.py    # Module logic, hooks into engine events
│   │   │   ├── kg_patch.py  # Defines necessary KG structure additions
│   │   │   └── prompts.py   # Specific prompts used by this module
│   │   ├── belief_diffusion/ # Example: Belief Diffusion module
│   │   │   └── ... (similar structure)
│   │   └── rhetoric/        # Example: Rhetorical Combat module
│   │       └── ... (similar structure)
│   ├── persistence/         # Handles saving/loading non-KG state (logs, sessions)
│   │   └── ...
│   ├── simulation/          # Core game rules and action definitions
│   │   ├── __init__.py
│   │   ├── actions.py       # Define functions like move_to, speak, use_item
│   │   └── rules.py         # Core game constraints if not fully in KG
│   ├── utils/               # General utility functions, shared constants
│   │   └── ...
│   └── config_loader.py     # Loads and validates engine configuration
├── docs/                    # Project documentation
│   ├── index.md
│   ├── architecture.md
│   ├── getting_started.md
│   ├── configuration.md
│   ├── api.md
│   ├── modules/             # Detailed explanation of each research module
│   │   ├── memory.md
│   │   └── belief_diffusion.md
│   └── contributing.md
├── examples/                # Runnable examples & PoC text adventures
│   ├── simple_adventure/
│   │   ├── main.py          # Script to run this example
│   │   ├── scenario.yaml    # Defines initial KG state, characters
│   │   └── config.yaml      # Engine configuration for this example
│   └── belief_diffusion_demo/
│       └── ...
├── notebooks/               # Jupyter notebooks for analysis, visualization, exploration
│   ├── kg_analysis.ipynb
│   └── experiment_results_viz.ipynb
├── scripts/                 # Helper scripts for development, experiments, data processing
│   ├── run_experiment_sweep.py
│   ├── setup_neo4j.sh
│   └── analyze_logs.py
├── tests/                   # Automated tests (mirroring context_engine structure)
│   ├── __init__.py
│   ├── conftest.py          # Pytest fixtures
│   ├── core/
│   ├── kg/
│   ├── llm/
│   ├── modules/
│   └── test_integration.py
├── .gitignore
├── LICENSE
├── pyproject.toml           # Poetry or Hatch configuration (dependencies, build)
└── README.md                # Project overview, setup, basic usage