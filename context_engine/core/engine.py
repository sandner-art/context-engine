# context_engine/core/engine.py

import logging
import asyncio
import yaml # Import YAML library
from pathlib import Path
from typing import Optional, Any, Dict # Ensure necessary types are here

# --- Section 1: Imports ---
# Standard libraries first

# Then, third-party libraries (if any were directly needed here)

# Then, imports from OUR application packages
# Configuration is usually needed early
from context_engine.config_loader import load_config, EngineSettings

# Base classes needed for type hints and initialization logic
from context_engine.kg.base import BaseKnowledgeGraph, NodeID, EdgeID, NodeData, EdgeData
from context_engine.llm.base import BaseLLMClient

# Specific implementations needed for initialization
# Check imports within these files to ensure they don't import 'Engine' from here
from context_engine.kg.memory import MemoryKnowledgeGraph
# from context_engine.kg.neo4j import Neo4jKnowledgeGraph # Example for later
from context_engine.llm.clients.ollama import OllamaClient
# from context_engine.llm.clients.openai_api import OpenAIClient # Example for later

# Core components this Engine orchestrates
# Check imports within these files!
from .event_bus import EventBus
from context_engine.agents.agent_manager import AgentManager
from .simulation_loop import SimulationLoop
# --- End Section 1 ---


# Get logger for this module
logger = logging.getLogger(__name__)


# --- Section 2: Class Definition ---
# Ensure this class definition is at the top level, not indented
class Engine:
    """
    Main orchestrator for the Context-Engine simulation.
    Initializes components (Config, KG, LLM, EventBus, AgentManager, SimLoop),
    manages startup/shutdown, loads scenarios, and holds references to core components.
    """
    # Check for typos in 'Engine' here

    # Method definitions (__init__, _initialize_kg, _initialize_llm, load_scenario, start, stop, run_simulation)
    # These methods were provided in the previous response and seem okay internally,
    # assuming the imports they rely on don't cause circular dependencies back to 'Engine'.
    def __init__(self):
        """Initializes the engine, loads configuration, and sets up core components."""
        logger.info("Initializing Context-Engine...")
        self.settings: EngineSettings = load_config() # Config includes logging setup now
        self.event_bus = EventBus()
        self.kg: BaseKnowledgeGraph = self._initialize_kg()
        self.llm_client: BaseLLMClient = self._initialize_llm()
        self.agent_manager = AgentManager(self.settings, self.event_bus, self.kg, self.llm_client)
        self.simulation_loop = SimulationLoop(self.settings) # Basic init for now
        self._is_running = False
        self.current_scenario_data: Optional[Dict[str, Any]] = None
        logger.info("Context-Engine core components initialized.")

    def _initialize_kg(self) -> BaseKnowledgeGraph:
        """Initializes the Knowledge Graph instance based on settings."""
        logger.info(f"Initializing Knowledge Graph (Type: {self.settings.kg.type})...")
        try:
            if self.settings.kg.type == "neo4j":
                 logger.warning("Neo4j KG backend selected but not implemented. Using MemoryKG.")
                 return MemoryKnowledgeGraph() # Fallback
            elif self.settings.kg.type == "memory":
                 logger.debug("Using MemoryKnowledgeGraph.")
                 return MemoryKnowledgeGraph()
            else:
                 logger.error(f"Unsupported KG type: {self.settings.kg.type}. Falling back to memory.")
                 return MemoryKnowledgeGraph()
        except Exception as e:
            logger.exception(f"Failed to initialize Knowledge Graph: {e}")
            raise RuntimeError("KG Initialization Failed") from e

    def _initialize_llm(self) -> BaseLLMClient:
        """Initializes the LLM Client instance based on settings."""
        logger.info("Initializing LLM Client...")
        try:
             logger.info("Using OllamaClient as default LLM backend.")
             return OllamaClient(self.settings) # Pass EngineSettings
        except Exception as e:
            logger.exception(f"Failed to initialize LLM Client: {e}")
            raise RuntimeError("LLM Initialization Failed") from e

    async def load_scenario(self, scenario_name: str) -> bool:
        """
        Loads initial KG state from a scenario YAML file.
        Clears the existing graph before loading. Publishes SCENARIO_LOADED event.
        Located in: configured scenario_dir / scenario_name / scenario.yaml.
        """
        scenario_path = self.settings.scenario_dir / scenario_name / "scenario.yaml"
        logger.info(f"Attempting to load scenario from: {scenario_path}")
        self.current_scenario_data = None

        if not scenario_path.is_file():
            logger.error(f"Scenario file not found: {scenario_path}")
            await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name, "success": False, "error": "File Not Found"})
            return False

        try:
            await self.kg.clear()
            logger.debug(f"Cleared existing KG data before loading '{scenario_name}'.")
            with open(scenario_path, 'r', encoding='utf-8') as f:
                scenario_data = yaml.safe_load(f)

            if not scenario_data:
                logger.error(f"Scenario file is empty or invalid YAML: {scenario_path}")
                await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name, "success": False, "error": "Empty or Invalid YAML"})
                return False

            self.current_scenario_data = scenario_data

            nodes_loaded = 0
            nodes_spec = scenario_data.get("nodes", [])
            if isinstance(nodes_spec, list):
                for node_info in nodes_spec:
                    node_id = node_info.get("node_id")
                    node_type = node_info.get("type")
                    data = node_info.get("data", {}) or {}
                    if node_id:
                        if node_type and 'type' not in data: data['type'] = node_type
                        await self.kg.add_node(node_id, data=data)
                        nodes_loaded += 1
                    else: logger.warning(f"Skipping node in scenario '{scenario_name}' due to missing 'node_id'. Spec: {node_info}")
                logger.info(f"Loaded {nodes_loaded} nodes from scenario '{scenario_name}'.")
            else: logger.warning(f"'nodes' key not found or not a list in scenario '{scenario_name}'.")

            edges_loaded = 0
            edges_spec = scenario_data.get("edges", [])
            if isinstance(edges_spec, list):
                 for edge_info in edges_spec:
                     u = edge_info.get("u")
                     v = edge_info.get("v")
                     edge_type = edge_info.get("type")
                     data = edge_info.get("data", {}) or {}
                     if u and v:
                         if edge_type and 'relation_type' not in data: data['relation_type'] = edge_type
                         await self.kg.add_edge(u, v, data=data)
                         edges_loaded += 1
                     else: logger.warning(f"Skipping edge in scenario '{scenario_name}' due to missing 'u' or 'v'. Spec: {edge_info}")
                 logger.info(f"Loaded {edges_loaded} edges from scenario '{scenario_name}'.")
            else: logger.warning(f"'edges' key not found or not a list in scenario '{scenario_name}'.")

            logger.info(f"Scenario '{scenario_name}' loaded successfully into KG.")
            await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name, "success": True})
            return True

        except yaml.YAMLError as e:
             logger.exception(f"Error parsing scenario YAML file {scenario_path}: {e}")
             await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name, "success": False, "error": "YAML Parsing Error"})
             return False
        except Exception as e:
             logger.exception(f"Error processing scenario '{scenario_name}' during KG loading: {e}")
             await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name, "success": False, "error": "KG Loading Error"})
             return False

    async def start(self, scenario_name: Optional[str] = None):
        """
        Initializes and starts core engine components (Event Bus, Agent Manager)
        and loads a scenario if specified. Does not start the main SimulationLoop automatically.
        """
        if self._is_running:
            logger.warning("Engine start requested but is already running.")
            return

        if scenario_name:
             logger.info(f"Loading scenario '{scenario_name}' before starting components...")
             load_success = await self.load_scenario(scenario_name)
             if not load_success:
                  logger.error(f"Failed to load scenario '{scenario_name}'. Engine start aborted.")
                  return

        logger.info("Starting core engine components (Event Bus, Agent Manager)...")
        try:
            await self.event_bus.start()
            await self.agent_manager.start_manager()
            self._is_running = True
            logger.info("Engine started and core components are active.")
        except Exception as e:
             logger.exception(f"Failed to start engine components: {e}")
             await self.stop() # Attempt cleanup if start fails mid-way

    async def stop(self):
        """
        Stops the engine components (Simulation Loop, Agent Manager, Event Bus,
        LLM client, KG client) gracefully in reverse order of startup/dependency.
        """
        if not self._is_running:
            logger.info("Engine stop requested but not running or already stopped.")
            return
        logger.info("Stopping engine components...")
        self._is_running = False # Mark as stopping first

        # --- Stop Components ---
        # try: # Stop SimLoop first if running
        #     if self.simulation_loop and self.simulation_loop._is_running: await self.simulation_loop.stop()
        # except Exception as e: logger.exception(f"Error stopping Simulation Loop: {e}")
        try: # Stop Agent Manager
            if self.agent_manager: await self.agent_manager.stop_manager()
        except Exception as e: logger.exception(f"Error stopping Agent Manager: {e}")
        try: # Stop Event Bus
            if self.event_bus and self.event_bus._task and not self.event_bus._task.done(): await self.event_bus.stop()
        except Exception as e: logger.exception(f"Error stopping Event Bus: {e}")
        try: # Close LLM Client
            if self.llm_client: await self.llm_client.close()
        except Exception as e: logger.exception(f"Error closing LLM Client: {e}")
        # try: # Close KG Client
        #     if self.kg and hasattr(self.kg, 'close'): await self.kg.close()
        # except Exception as e: logger.exception(f"Error closing KG Client: {e}")

        self.current_scenario_data = None # Clear scenario data
        logger.info("Engine stopped.")


    async def run_simulation(self):
         """Explicitly starts the main simulation loop (placeholder)."""
         logger.warning("Engine.run_simulation() placeholder - SimulationLoop not started automatically.")
         pass
# --- End Section 2 ---


# --- Section 3: Main Execution Block ---
# This block only runs when the script is executed directly (e.g., python -m ...)
async def main():
    # Configure basic logging JUST for this direct test run.
    # The Engine init will configure logging properly based on files/env vars.
    logging.basicConfig(level=logging.DEBUG)
    logger_main = logging.getLogger(__name__) # Get logger for this block
    logger_main.info("--- Running Engine Direct Test ---")

    # Check scenario file existence before initializing Engine
    scenario_to_load = "simple_adventure"
    engine_settings_for_paths: Optional[EngineSettings] = None
    try:
        # Load config minimally just to get paths - Engine will reload fully
        engine_settings_for_paths = load_config()
    except Exception as config_e:
         logger_main.exception(f"TEST FAILED: Could not load config to find scenario path: {config_e}")
         return

    scenario_path = engine_settings_for_paths.scenario_dir / scenario_to_load / "scenario.yaml"
    if not scenario_path.is_file():
         logger_main.error(f"TEST FAILED: Scenario file not found at {scenario_path}. Please create it.")
         return

    # Initialize the engine instance for the test run
    # Use 'test_engine' to avoid any potential confusion with the class name 'Engine'
    test_engine: Optional[Engine] = None
    try:
        # *** Check this line carefully for typos: Engine vs engine ***
        test_engine = Engine()
        logger_main.info("Engine instance created for test.")

        logger_main.info(f"Attempting to start engine and load scenario: {scenario_to_load}")
        await test_engine.start(scenario_name=scenario_to_load) # Calls load_scenario internally

        if test_engine._is_running:
            logger_main.info("Engine started successfully after scenario load attempt.")

            # Verify KG state after load
            if isinstance(test_engine.kg, MemoryKnowledgeGraph):
                 print("\n--- KG State After Load ---")
                 graph = test_engine.kg._graph # Access internal graph for inspection
                 print(f"Nodes ({len(graph.nodes)}): {list(graph.nodes(data=True))}")
                 print(f"Edges ({len(graph.edges)}): {list(graph.edges(data=True, keys=True))}")
                 player_data = await test_engine.kg.get_node("player")
                 npc_data = await test_engine.kg.get_node("npc_goblin")
                 print(f"Player Data: {player_data}")
                 print(f"NPC Data: {npc_data}")
                 print("-------------------------\n")
            else:
                 print("KG is not MemoryKnowledgeGraph, cannot directly inspect state easily.")

            print("Engine running (Event Bus active)... Press Ctrl+C to stop test.")
            await asyncio.Event().wait() # Wait indefinitely until interrupted

        else:
             logger_main.error("Engine failed to start. Check logs for scenario load errors.")

    except KeyboardInterrupt:
         print("\nEngine test interrupted by user.")
    except NameError as ne:
         # Catch NameError specifically here for debugging
         logger_main.exception(f"TEST FAILED: NameError occurred - Is 'Engine' class visible? Error: {ne}")
    except Exception as e:
         # Log any other exception during engine start or the wait loop
         logging.exception(f"Engine main test failed: {e}")
    finally:
        # Ensure graceful shutdown
        if test_engine and test_engine._is_running:
             logger_main.info("Stopping engine from finally block...")
             await test_engine.stop()
        print("\n--- Exiting Engine Test ---")


if __name__ == "__main__":
    # Run the async main function defined above
    asyncio.run(main())
# --- End Section 3 ---