# context_engine/core/engine.py

import logging
import asyncio
import yaml
from pathlib import Path
from typing import Optional, Any, Dict

# --- Section 1: Imports ---
from context_engine.config_loader import load_config, EngineSettings
from context_engine.kg.base import BaseKnowledgeGraph # NodeID, EdgeID, NodeData, EdgeData implied
from context_engine.llm.base import BaseLLMClient
from context_engine.kg.memory import MemoryKnowledgeGraph
from context_engine.kg.neo4j import Neo4jKnowledgeGraph
from context_engine.llm.clients.ollama import OllamaClient
# from context_engine.llm.clients.openai_api import OpenAIClient
from .event_bus import EventBus
from context_engine.agents.agent_manager import AgentManager
from .simulation_loop import SimulationLoop # SimulationLoop now needs AgentManager/EventBus
# --- End Section 1 ---

logger = logging.getLogger(__name__)

# --- Section 2: Class Definition ---
class Engine:
    """
    Main orchestrator for the Context-Engine simulation.
    Initializes components (Config, KG, LLM, EventBus, AgentManager, SimLoop),
    manages startup/shutdown, loads scenarios, and holds references to core components.
    """
    def __init__(self):
        logger.info("Initializing Context-Engine...")
        self.settings: EngineSettings = load_config()
        self.event_bus = EventBus()
        self.kg: BaseKnowledgeGraph = self._initialize_kg()
        self.llm_client: BaseLLMClient = self._initialize_llm()
        # AgentManager needs EventBus, KG, LLM
        self.agent_manager = AgentManager(self.settings, self.event_bus, self.kg, self.llm_client)
        # SimulationLoop now needs EventBus and AgentManager
        self.simulation_loop = SimulationLoop(self.settings, self.event_bus, self.agent_manager)
        self._is_running = False
        self.current_scenario_data: Optional[Dict[str, Any]] = None
        logger.info("Context-Engine core components initialized.")

    def _initialize_kg(self) -> BaseKnowledgeGraph:
        """Initializes the Knowledge Graph instance based on settings."""
        # Logging the type BEFORE the decision might be helpful
        logger.info(f"Initializing Knowledge Graph based on settings.kg.type: '{self.settings.kg.type}'")
        try:
            # --- Check this condition carefully ---
            if self.settings.kg.type == "neo4j":
                 logger.info("Attempting to initialize Neo4jKnowledgeGraph...")
                 # Check if settings are sufficient
                 if not all([self.settings.kg.neo4j_uri, self.settings.kg.neo4j_user, self.settings.kg.neo4j_password]):
                      logger.error("Neo4j settings missing (URI, user, or password). Falling back to MemoryKG.")
                      return MemoryKnowledgeGraph() # Fallback
                 try:
                     # Instantiate Neo4j KG
                     neo4j_kg = Neo4jKnowledgeGraph(self.settings.kg)
                     # Optional: Verify connection immediately? Requires making init async or running verify here.
                     # For now, let's assume init succeeds if no exception.
                     logger.info("Neo4jKnowledgeGraph initialized successfully.")
                     return neo4j_kg
                 except Exception as neo4j_e:
                     logger.exception(f"Failed to initialize Neo4jKnowledgeGraph: {neo4j_e}. Falling back to MemoryKG.")
                     return MemoryKnowledgeGraph() # Fallback on specific Neo4j init error

            elif self.settings.kg.type == "memory":
                 logger.info("Initializing MemoryKnowledgeGraph.") # Changed log level
                 return MemoryKnowledgeGraph()
            else:
                 # Handle unexpected KG type
                 logger.error(f"Unsupported KG type specified: '{self.settings.kg.type}'. Falling back to MemoryKG.")
                 return MemoryKnowledgeGraph()

        except Exception as e:
            # Catch errors during the settings check or MemoryKG init
            logger.exception(f"Unexpected error during KG initialization: {e}. Falling back to MemoryKG.")
            return MemoryKnowledgeGraph() # Ultimate fallback

    def _initialize_llm(self) -> BaseLLMClient:
        """Initializes the LLM Client instance based on settings."""
        # TODO: Add logic to select LLM client based on settings
        logger.info("Initializing LLM Client...")
        try:
             # Assuming Ollama is the primary/default for now based on logs
             logger.info(f"Using OllamaClient as default LLM backend (Model: {self.settings.llm.default_model_name}).")
             return OllamaClient(self.settings) # Pass EngineSettings
        except Exception as e:
            logger.exception(f"Failed to initialize LLM Client: {e}")
            raise RuntimeError("LLM Initialization Failed") from e

    async def load_scenario(self, scenario_name: str) -> bool:
        """ Loads initial KG state from a scenario YAML file. """
        scenario_path = self.settings.scenario_dir / scenario_name / "scenario.yaml"
        logger.info(f"Attempting to load scenario '{scenario_name}' into KG type: {type(self.kg)}")
        self.current_scenario_data = None

        if not scenario_path.is_file(): # Check file existence first
            logger.error(f"Scenario file not found: {scenario_path}")
            await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name, "success": False, "error": "File Not Found"})
            return False

        try:
            # Clear should work fine
            logger.info(f"Clearing existing KG data before loading '{scenario_name}'...")
            await self.kg.clear()
            logger.debug(f"KG cleared for scenario '{scenario_name}'.")

            with open(scenario_path, 'r', encoding='utf-8') as f:
                scenario_data = yaml.safe_load(f)

            if not scenario_data: # Check for empty/invalid YAML
                logger.error(f"Scenario file is empty or invalid YAML: {scenario_path}")
                await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name, "success": False, "error": "Empty or Invalid YAML"})
                return False

            self.current_scenario_data = scenario_data

            # --- Load Nodes ---
            nodes_loaded = 0
            nodes_spec = scenario_data.get("nodes", [])
            logger.debug(f"Found {len(nodes_spec)} node specifications in scenario.")
            if isinstance(nodes_spec, list):
                for node_info in nodes_spec:
                    node_id = node_info.get("node_id")
                    data = node_info.get("data", {}) or {}
                    # Ensure 'type' from top level is included if not in data
                    node_type = node_info.get("type")
                    if node_type and 'type' not in data:
                        data['type'] = node_type

                    if node_id:
                        try:
                            # Log before adding node
                            logger.debug(f"Scenario Load: Adding node '{node_id}' with data: {data}")
                            await self.kg.add_node(node_id, data=data)
                            # Log AFTER adding node, maybe check if it exists?
                            # node_exists = await self.kg.has_node(node_id) # Might be slow
                            # logger.debug(f"Scenario Load: Node '{node_id}' added. Exists check: {node_exists}")
                            nodes_loaded += 1
                        except Exception as node_e:
                            logger.error(f"Scenario Load: FAILED to add node '{node_id}'. Error: {node_e}", exc_info=True) # Log exception
                    else: logger.warning("Scenario Load: Skipping node due to missing 'node_id'.")
                logger.info(f"Attempted loading {len(nodes_spec)} nodes, successfully added {nodes_loaded}.")
            else: logger.warning("'nodes' key not found or not a list in scenario.")

            # --- Load Edges ---
            edges_loaded = 0
            edges_spec = scenario_data.get("edges", [])
            logger.debug(f"Found {len(edges_spec)} edge specifications in scenario.")
            if isinstance(edges_spec, list):
                 for edge_info in edges_spec:
                     u = edge_info.get("u")
                     v = edge_info.get("v")
                     data = edge_info.get("data", {}) or {}
                     # Ensure 'relation_type' from top level is included if not in data
                     edge_type = edge_info.get("type") # Often used for relation type
                     if edge_type and 'relation_type' not in data:
                          data['relation_type'] = edge_type

                     if u and v:
                         try:
                             # Log before adding edge
                             logger.debug(f"Scenario Load: Adding edge ({u})->({v}) with data: {data}")
                             await self.kg.add_edge(u, v, data=data)
                             # Log AFTER adding edge, maybe check if it exists?
                             # edge_exists = await self.kg.has_edge(u, v, key=data.get('relation_type')) # Check specific type
                             # logger.debug(f"Scenario Load: Edge ({u})->({v}) type '{data.get('relation_type')}' added. Exists check: {edge_exists}")
                             edges_loaded += 1
                         except Exception as edge_e:
                            logger.error(f"Scenario Load: FAILED to add edge ({u})->({v}). Error: {edge_e}", exc_info=True) # Log exception
                     else: logger.warning("Scenario Load: Skipping edge due to missing 'u' or 'v'.")
                 logger.info(f"Attempted loading {len(edges_spec)} edges, successfully added {edges_loaded}.")
            else: logger.warning("'edges' key not found or not a list in scenario.")

            # Final check - were nodes/edges actually loaded?
            if nodes_loaded == 0 and edges_loaded == 0 and (nodes_spec or edges_spec):
                 logger.error("Scenario specified nodes/edges, but none were successfully added to the KG!")
                 # Fall through to publish failure?

            logger.info(f"Scenario '{scenario_name}' loading process completed into KG.")
            await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name, "success": True})
            return True

        # Error Handling remains the same..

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
        Initializes and starts core engine components (Event Bus, Agent Manager, Simulation Loop)
        and loads a scenario if specified.
        """
        if self._is_running:
            logger.warning("Engine start requested but is already running.")
            return

        logger.info("Starting core engine components (Event Bus, Agent Manager, Simulation Loop)...")
        try:
            # Start Event Bus first as others depend on it
            await self.event_bus.start()
            # Start Agent Manager (subscribes to events)
            await self.agent_manager.start_manager()

            # Load scenario *after* Agent Manager is subscribed to SCENARIO_LOADED
            if scenario_name:
                logger.info(f"Loading scenario '{scenario_name}'...")
                load_success = await self.load_scenario(scenario_name)
                if not load_success:
                    logger.error(f"Failed to load scenario '{scenario_name}'. Engine start aborted.")
                    # Attempt cleanup even if start failed
                    await self.stop()
                    return
                # Allow time for SCENARIO_LOADED event to be processed by AgentManager
                await asyncio.sleep(0.1)
            else:
                 logger.warning("Engine starting without a specific scenario loaded.")

            # *** Start the Simulation Loop ***
            await self.simulation_loop.run()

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
        if not self._is_running and self.simulation_loop._task is None and self.event_bus._task is None: # Check if already stopped
             logger.info("Engine stop requested but not running or already stopped.")
             return

        logger.info("Stopping engine components...")
        self._is_running = False # Mark as stopping first

        # --- Stop Components ---
        try: # Stop SimLoop first
            if self.simulation_loop: await self.simulation_loop.stop()
        except Exception as e: logger.exception(f"Error stopping Simulation Loop: {e}")

        try: # Stop Agent Manager
            if self.agent_manager: await self.agent_manager.stop_manager()
        except Exception as e: logger.exception(f"Error stopping Agent Manager: {e}")

        try: # Stop Event Bus
            if self.event_bus: await self.event_bus.stop()
        except Exception as e: logger.exception(f"Error stopping Event Bus: {e}")

        try: # Close LLM Client
            if self.llm_client and hasattr(self.llm_client, 'close'):
                 await self.llm_client.close()
        except Exception as e: logger.exception(f"Error closing LLM Client: {e}")

        try: # Close KG Client (if it has a close method)
            if self.kg and hasattr(self.kg, 'close'):
                 await self.kg.close()
        except Exception as e: logger.exception(f"Error closing KG Client: {e}")

        self.current_scenario_data = None # Clear scenario data
        logger.info("Engine stopped.")

    # Remove placeholder run_simulation as loop starts automatically now
    # async def run_simulation(self): ...

# --- End Section 2 ---


# --- Section 3: Main Execution Block (Updated) ---
async def main():
    """Test function for running the engine directly with the integrated loop."""
    # Logging is configured by load_config() inside Engine init
    logger_main = logging.getLogger(__name__)
    logger_main.info("--- Running Engine Direct Test with Integrated Simulation Loop ---")

    # Check scenario file existence before initializing Engine
    scenario_to_load = "simple_adventure" # Ensure this scenario file exists
    try:
        # Load config once to check paths if needed, Engine reloads internally
        temp_settings = load_config()
        scenario_path = temp_settings.scenario_dir / scenario_to_load / "scenario.yaml"
        if not scenario_path.is_file():
            logger_main.error(f"TEST FAILED: Scenario file not found at {scenario_path}. Please create it.")
            # Create dummy scenario for basic test?
            # scenario_path.parent.mkdir(parents=True, exist_ok=True)
            # with open(scenario_path, "w") as f:
            #     f.write("nodes:\n  - node_id: player\n    type: Character\n")
            # logger_main.warning("Created minimal dummy scenario file.")
            return # Exit if scenario missing

    except Exception as config_e:
         logger_main.exception(f"TEST FAILED: Could not load config to find scenario path: {config_e}")
         return

    test_engine: Optional[Engine] = None
    try:
        test_engine = Engine()
        logger_main.info("Engine instance created for test.")

        logger_main.info(f"Attempting to start engine, load scenario '{scenario_to_load}', and run simulation loop...")
        # Engine.start now loads scenario and starts the loop
        await test_engine.start(scenario_name=scenario_to_load)

        if test_engine._is_running and test_engine.simulation_loop._is_running:
            logger_main.info("Engine started successfully and simulation loop is running.")
            # Let it run for a duration or until interrupted
            print("Engine running... Press Ctrl+C to stop.")
            # Keep running indefinitely, loop is handled by asyncio task
            await asyncio.Event().wait()

        else:
             logger_main.error("Engine or SimulationLoop failed to start. Check logs.")

    except KeyboardInterrupt:
         print("\nEngine test interrupted by user.")
         logger_main.info("KeyboardInterrupt received.")
    except Exception as e:
         logger_main.exception(f"Engine main test failed: {e}")
    finally:
        # Ensure graceful shutdown
        if test_engine: # Check if engine was instantiated
             logger_main.info("Stopping engine from finally block...")
             await test_engine.stop()
        logger_main.info("--- Exiting Engine Test ---")


if __name__ == "__main__":
    asyncio.run(main())
# --- End Section 3 ---