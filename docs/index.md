# Context-Engine Documentation

Welcome to the documentation for the Context-Engine project.

## Overview

Context-Engine is an experimental framework designed to explore the synergy between Knowledge Graphs (KGs) and Large Language Models (LLMs) for creating dynamic and stateful interactive narratives. The initial proof-of-concept focuses on simulating a text-based role-playing game (RPG) environment where autonomous agents, driven by LLM reasoning, interact within a world represented by a KG.

This documentation provides information on the project's architecture, API, configuration, and usage.

## Getting Started

If you're looking to set up and run the project, the best place to start is the main project [**README.md**](../README.md). It contains detailed instructions on prerequisites, installation, configuration (`.env` file), and running the backend server and web UI.

## Key Documentation Sections

*   [**Architecture (`architecture.md`)**](architecture.md): A high-level overview of the system's components (Engine, API, KG, LLM, Agents, Simulation Loop, Event Bus) and how they interact. Includes a component diagram.
*   [**API Reference (`api.md`)**](api.md): Detailed documentation for the FastAPI REST endpoints and the WebSocket event stream, covering how to control the engine, inspect state, and receive real-time updates.
*   [**Configuration (`configuration.md`)**](configuration.md): Explains how to configure the engine using the `.env` file, `logging.yaml`, prompt templates, and scenario files. Lists key configuration variables.
*   [**Developer Guide (`developer_guide.md`)**](developer_guide.md): *(Placeholder)* Intended to cover contribution guidelines, testing procedures, and development environment setup details (to be developed).
*   [**Modules (`modules/`)**](modules/): *(Placeholder)* Intended to contain documentation for specific experimental modules like Memory, Belief Diffusion, etc., as they are implemented.

## Project Structure

For a detailed view of the codebase layout, refer to the project structure outlined in the main [README.md](../README.md) or browse the directories directly.

## Contributing

*(Placeholder)* Information on how to contribute to the project will be added later. Please refer to the Developer Guide once available.

## License

Context-Engine is experimental tool released under the [MIT License](../LICENSE).

---