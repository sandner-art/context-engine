Generated starting point for `docs/configuration.md`. This covers the main configuration methods currently used in the project.

We will enhance this with more specific details, default values where applicable, and examples as needed, synchronized with `config_loader.py` and `.env.example` (in future state).

# Context-Engine Configuration

This document explains how to configure the Context-Engine application using environment variables, configuration files, and command-line arguments (if applicable).

## Primary Configuration Method: `.env` File

The primary way to configure the engine, especially for sensitive information like API keys and database credentials, is through an environment variable file named `.env` located in the project's root directory (`context-engine/`).

The application uses `pydantic-settings` to automatically load variables from this file when the `EngineSettings` object is created (`config_loader.py`).

**Create a `.env` file in the project root with the following structure (example):**

```dotenv
# .env file

# --- Logging ---
# Log level for the application (DEBUG, INFO, WARNING, ERROR, CRITICAL)
# This overrides the root logger level in logging.yaml
LOG_LEVEL=DEBUG

# --- Knowledge Graph ---
# Specify the KG backend: "memory" or "neo4j"
KG_TYPE=neo4j

# Neo4j Connection Details (only needed if KG_TYPE=neo4j)
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_neo4j_password # Replace with your actual password

# --- Large Language Model ---
# Default model name to use for LLM calls (e.g., Ollama model name)
# Ensure this model is available in your target LLM service (e.g., Ollama)
ENGINE__LLM__DEFAULT_MODEL_NAME=mistral

# Default temperature for LLM generation (0.0 to ~2.0, higher is more creative/random)
# ENGINE__LLM__DEFAULT_TEMPERATURE=0.7 # Optional, defaults defined in code

# API Keys (Optional, if using cloud LLM providers in the future)
# OPENAI_API_KEY=sk-YourOpenAIKey...
# ANTHROPIC_API_KEY=sk-ant-YourAnthropicKey...

# --- Simulation ---
# Time step for the simulation loop in seconds (e.g., 1.0 means one turn per second)
# ENGINE__SIMULATION_TIME_STEP=5.0 # Optional, example value
```

**Key Environment Variables:**

*   `LOG_LEVEL`: Sets the application's root logging level (e.g., `DEBUG`, `INFO`, `WARNING`). Overrides the level set in `logging.yaml`. Defaults to `INFO` if not set.
*   `KG_TYPE`: Determines which Knowledge Graph backend to use.
    *   `memory`: Uses the in-memory `MemoryKnowledgeGraph` (ephemeral, suitable for testing).
    *   `neo4j`: Uses the `Neo4jKnowledgeGraph` connecting to a Neo4j database. Requires `NEO4J_URI`, `NEO4J_USER`, and `NEO4J_PASSWORD` to be set. Defaults to `memory`.
*   `NEO4J_URI`: The Bolt URI for your Neo4j instance (e.g., `bolt://localhost:7687` or `neo4j://your_server:7687`). Required if `KG_TYPE=neo4j`.
*   `NEO4J_USER`: The username for your Neo4j database. Required if `KG_TYPE=neo4j`. Defaults to `neo4j`.
*   `NEO4J_PASSWORD`: The password for your Neo4j database user. Required if `KG_TYPE=neo4j`. **Store securely!**
*   `ENGINE__LLM__DEFAULT_MODEL_NAME`: Specifies the default model identifier passed to the LLM client (e.g., the model name for Ollama like `mistral`, `llama3`, `llava`). Defaults to `mistral`. *Note the double underscore (`__`) for nested settings.*
*   `ENGINE__LLM__DEFAULT_TEMPERATURE`: Sets the default sampling temperature for LLM generation. Defaults to `0.7`.
*   `ENGINE__SIMULATION_TIME_STEP`: Controls the approximate duration of each simulation turn in seconds. Defaults to `1.0`.
*   `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`: Placeholders for API keys if/when clients for these services are implemented.

*(Important: Add your `.env` file to your `.gitignore` to avoid committing sensitive credentials like passwords and API keys to version control!)*

## Configuration Files

### Logging Configuration (`config/logging.yaml`)

*   **Purpose:** Provides fine-grained control over logging formatters, handlers (console, file), and log levels for specific modules within the application.
*   **Format:** Standard Python `logging.config.dictConfig` schema in YAML format.
*   **Interaction with `.env`:** The `LOG_LEVEL` set in `.env` will override the `level` specified under the `root` logger in this file, allowing easy high-level adjustment without editing the YAML. Levels for other loggers defined in the YAML will still be respected unless they inherit from root.

### Prompt Templates (`config/prompts/`)

*   **Purpose:** Stores Jinja2 template files used to generate prompts for the LLM, particularly for agent reasoning and planning.
*   **Usage:** The `PromptManager` loads templates from this directory based on filenames (e.g., `agent_reasoning_simple.j2`). Context data (like agent state, location details, available actions) is passed to the template during rendering.

### Scenario Files (`examples/*/scenario.yaml`)

*   **Purpose:** Define the initial state of the knowledge graph for a specific simulation run (nodes, edges, properties).
*   **Usage:** Loaded by the `Engine` via the `/api/v1/scenarios/load/{scenario_name}` API endpoint or potentially on initial startup.

## Loading Process Summary

1.  The `load_config()` function in `config_loader.py` is called (e.g., during engine initialization or API startup).
2.  `pydantic-settings` initializes the `EngineSettings` model.
3.  It reads default values defined in the `EngineSettings`, `KGSettings`, and `LLMSettings` classes.
4.  It reads the `.env` file from the project root and overrides defaults with any variables found there (using `validation_alias` where specified and handling nested structure via `__`).
5.  It reads actual system environment variables, which can override values from the `.env` file.
6.  The loaded `EngineSettings` object is used to configure the application components.
7.  `setup_logging()` is called, reading `config/logging.yaml` but potentially overriding the root log level based on the loaded `LOG_LEVEL` setting.

---
