# context_engine/core/engine.py

import logging
import asyncio
import yaml
        
import time
from pathlib import Path
from typing import Optional, Any, Dict

# --- Section 1: Imports ---
from context_engine.config_loader import load_config, EngineSettings
from context_engine.kg.base import BaseKnowledgeGraph
from context_engine.llm.base import BaseLLMClient
from context_engine.kg.memory import MemoryKnowledgeGraph
# Import Neo4j conditionally or handle ImportErrors later if making it truly optional
try:
    from context_engine.kg.neo4j import Neo4jKnowledgeGraph
    NEO4J_AVAILABLE = True
except ImportError:
    NEO4J_AVAILABLE = False
    Neo4jKnowledgeGraph = None # Define as None if import fails
# from context_engine.llm.clients.ollama import OllamaClient # LLM selection logic needed
# Import specific LLM client based on config later
from context_engine.llm.clients.ollama import OllamaClient # Keep Ollama default for now

from .event_bus import EventBus
from context_engine.agents.agent_manager import AgentManager
from .simulation_loop import SimulationLoop
# --- End Section 1 ---

logger = logging.getLogger(__name__)

# --- Section 2: Class Definition ---
class Engine:
    """
    Main orchestrator for the Context-Engine simulation.
    Initializes components, manages startup/shutdown, loads scenarios.
    """
    def __init__(self):
        logger.info("Initializing Context-Engine...")
        self.settings: EngineSettings = load_config()
        self.event_bus = EventBus()
        self.kg: BaseKnowledgeGraph = self._initialize_kg() # Must happen before LLM/AgentManager if they need KG
        self.llm_client: BaseLLMClient = self._initialize_llm()
        self.agent_manager = AgentManager(self.settings, self.event_bus, self.kg, self.llm_client)
        self.simulation_loop = SimulationLoop(self.settings, self.event_bus, self.agent_manager)
        self._is_running = False
        self.current_scenario_data: Optional[Dict[str, Any]] = None
        logger.info("Context-Engine core components initialized.")

    def _initialize_kg(self) -> BaseKnowledgeGraph:
        """Initializes the Knowledge Graph instance based on settings."""
        kg_type = self.settings.kg.type
        logger.info(f"Initializing Knowledge Graph based on settings.kg.type: '{kg_type}'")
        try:
            if kg_type == "neo4j":
                if not NEO4J_AVAILABLE:
                     logger.error("Neo4j KG type selected, but 'neo4j' package not installed or import failed. Falling back to MemoryKG.")
                     return MemoryKnowledgeGraph()

                logger.info("Attempting to initialize Neo4jKnowledgeGraph...")
                if not all([self.settings.kg.neo4j_uri, self.settings.kg.neo4j_user, self.settings.kg.neo4j_password]):
                     logger.error("Neo4j settings missing (URI, user, or password). Falling back to MemoryKG.")
                     return MemoryKnowledgeGraph()
                try:
                    # Ensure Neo4jKnowledgeGraph is not None before instantiating
                    if Neo4jKnowledgeGraph:
                        neo4j_kg = Neo4jKnowledgeGraph(self.settings.kg)
                        # Add verify connectivity call here? Requires await, might complicate sync init
                        logger.info("Neo4jKnowledgeGraph initialized successfully instance created.")
                        return neo4j_kg
                    else: # Should not happen if NEO4J_AVAILABLE is True, but safety check
                         raise ImportError("Neo4jKnowledgeGraph class definition missing despite successful import check.")
                except Exception as neo4j_e:
                    logger.exception(f"Failed to initialize Neo4jKnowledgeGraph: {neo4j_e}. Falling back to MemoryKG.")
                    return MemoryKnowledgeGraph()

            elif kg_type == "memory":
                 logger.info("Initializing MemoryKnowledgeGraph.")
                 return MemoryKnowledgeGraph()
            else:
                 logger.error(f"Unsupported KG type specified: '{kg_type}'. Falling back to MemoryKG.")
                 return MemoryKnowledgeGraph()

        except Exception as e:
            logger.exception(f"Unexpected error during KG initialization: {e}. Falling back to MemoryKG.")
            return MemoryKnowledgeGraph()

    def _initialize_llm(self) -> BaseLLMClient:
        """Initializes the LLM Client instance based on settings."""
        # TODO: Add logic to select LLM client based on settings
        logger.info("Initializing LLM Client...")
        try:
             # Assuming Ollama is the primary/default for now based on logs
             logger.info(f"Using OllamaClient as default LLM backend (Model: {self.settings.llm.default_model_name}).")
             return OllamaClient(self.settings)
        except Exception as e:
            logger.exception(f"Failed to initialize LLM Client: {e}")
            raise RuntimeError("LLM Initialization Failed") from e

    async def load_scenario(self, scenario_name: str) -> bool:
        """
        Loads initial KG state from a scenario YAML file.
        Clears the existing graph before loading. Returns True on success, False on failure.
        """


        scenario_path = self.settings.scenario_dir / scenario_name / "scenario.yaml"
        logger.info(f"Attempting to load scenario '{scenario_name}' into KG type: {type(self.kg)}")
        self.current_scenario_data = None # Reset scenario data
        scenario_load_success = True # Assume success initially

        if not scenario_path.is_file(): # Check file existence first
            logger.error(f"Scenario file not found: {scenario_path}")
            await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name, "success": False, "error": "File Not Found"})
            return False

        try:
            # --- Added Logging and Check Around Clear ---
            logger.info(f"Attempting to clear KG (type: {type(self.kg)}) before loading '{scenario_name}'...")
            clear_start_time = time.time()
            await self.kg.clear()
            clear_duration = time.time() - clear_start_time
            # Check if a known node from *any* previous state still exists. Using 'player' as a common example.
            known_node_exists = await self.kg.has_node("player") # Check for 'player' specifically
            logger.info(f"KG clear completed for '{scenario_name}' in {clear_duration:.3f}s. Post-clear check for 'player' node existence: {known_node_exists}")
            if known_node_exists:
                 logger.error(f"CRITICAL KG CLEAR FAILED: Node 'player' still exists after clear operation during load of '{scenario_name}'!")
                 # Optionally raise an error or return False to halt loading if clear fails
                 # scenario_load_success = False # Mark as failed immediately
                 # return False # Stop if clear fails
            # --- End Added Logging ---

            with open(scenario_path, 'r', encoding='utf-8') as f:
                scenario_data = yaml.safe_load(f)

            if not scenario_data: # Check for empty/invalid YAML
                logger.error(f"Scenario file is empty or invalid YAML: {scenario_path}")
                await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name, "success": False, "error": "Empty or Invalid YAML"})
                return False

            self.current_scenario_data = scenario_data # Store raw data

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
                            nodes_loaded += 1
                        except Exception as node_e:
                            logger.error(f"Scenario Load: FAILED node '{node_id}'. Error: {node_e}", exc_info=True) # Log exception
                            scenario_load_success = False # <<< MARK AS FAILURE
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
                             edges_loaded += 1
                         except Exception as edge_e:
                            logger.error(f"Scenario Load: FAILED edge ({u})->({v}). Error: {edge_e}", exc_info=True) # Log exception
                            scenario_load_success = False # <<< MARK AS FAILURE
                     else: logger.warning("Scenario Load: Skipping edge due to missing 'u' or 'v'.")
                 logger.info(f"Attempted loading {len(edges_spec)} edges, successfully added {edges_loaded}.")
            else: logger.warning("'edges' key not found or not a list in scenario.")

            # --- Final check based on success flag ---
            if not scenario_load_success:
                 logger.error(f"One or more errors occurred during scenario '{scenario_name}' loading. Load failed.")
                 # Don't publish success event if there were errors
                 await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name, "success": False, "error": "Errors during node/edge creation"})
                 self.current_scenario_data = None # Clear scenario data if load failed
                 return False # <<< RETURN FALSE

            logger.info(f"Scenario '{scenario_name}' loading process completed successfully into KG.")
            await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name, "success": True})
            return True # Return True only if everything succeeded

        except yaml.YAMLError as e:
             logger.exception(f"Error parsing scenario YAML file {scenario_path}: {e}")
             await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name, "success": False, "error": "YAML Parsing Error"})
             self.current_scenario_data = None
             return False # Ensure False return
        except Exception as e:
             logger.exception(f"General Error processing scenario '{scenario_name}': {e}")
             await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name, "success": False, "error": f"Unexpected KG Loading Error: {e}"})
             self.current_scenario_data = None
             return False # Ensure False return

    async def start(self, scenario_name: Optional[str] = None) -> bool: # <<< Return boolean
        """
        Initializes and starts core engine components (Event Bus, Agent Manager, Simulation Loop).
        Loads a scenario if specified. Returns True on full success, False otherwise.
        Handles stopping existing simulation loop if called again.
        """
        if self._is_running:
            logger.info("Engine start requested but already running. Stopping existing simulation first...")
            # Ensure previous loop is stopped before restarting
            await self.simulation_loop.stop()
            # Do we need to stop/restart agent manager too? Maybe if agents depend on scenario.
            await self.agent_manager.stop_manager()
            self._is_running = False # Mark as not running before restart attempt

        logger.info("Starting core engine components...")
        load_success = True # Assume success unless scenario load fails
        try:
            # Start Event Bus first
            await self.event_bus.start() # Should be safe to call if already started? Check EventBus.start()
            # Start Agent Manager (subscribes to events)
            await self.agent_manager.start_manager() # Needs to re-subscribe after stop

            # Load scenario *after* Agent Manager is subscribed
            if scenario_name:
                logger.info(f"Loading scenario '{scenario_name}'...")
                load_success = await self.load_scenario(scenario_name) # <<< Capture result
                if not load_success:
                    logger.error(f"Failed to load scenario '{scenario_name}'. Engine start failed.")
                    await self.stop() # Cleanup attempt
                    return False # <<< Return False
                # Allow time for SCENARIO_LOADED event to be processed (agent registration)
                await asyncio.sleep(0.1)
            else:
                 logger.warning("Engine starting without a specific scenario loaded.")
                 # Reset scenario data if none loaded
                 self.current_scenario_data = None
                 # Ensure agents are cleared if no scenario is loaded after a previous one
                 self.agent_manager.agents.clear()


            # Start the Simulation Loop
            await self.simulation_loop.run()

            self._is_running = True
            logger.info("Engine started and core components are active.")
            return True # <<< Return True on full success

        except Exception as e:
             logger.exception(f"Failed to start engine components: {e}")
             await self.stop() # Attempt cleanup
             return False # <<< Return False on exception


    async def stop(self):
        """
        Stops the engine components gracefully.
        """
        # Check if *any* component might still be running
        sim_running = getattr(self.simulation_loop, '_is_running', False)
        bus_running = self.event_bus._task is not None and not self.event_bus._task.done() if hasattr(self.event_bus, '_task') else False
        agent_mgr_running = getattr(self.agent_manager, '_is_running', False)

        if not self._is_running and not sim_running and not bus_running and not agent_mgr_running:
             logger.info("Engine stop requested but not running or already stopped.")
             return

        logger.info("Stopping engine components...")
        self._is_running = False # Mark as stopping first

        # Stop in reverse order of dependency/startup
        try:
            if self.simulation_loop: await self.simulation_loop.stop()
        except Exception as e: logger.exception(f"Error stopping Simulation Loop: {e}")
        try:
            if self.agent_manager: await self.agent_manager.stop_manager()
        except Exception as e: logger.exception(f"Error stopping Agent Manager: {e}")
        try:
            if self.event_bus: await self.event_bus.stop()
        except Exception as e: logger.exception(f"Error stopping Event Bus: {e}")
        try:
            if self.llm_client and hasattr(self.llm_client, 'close'): await self.llm_client.close()
        except Exception as e: logger.exception(f"Error closing LLM Client: {e}")
        try:
            if self.kg and hasattr(self.kg, 'close'): await self.kg.close()
        except Exception as e: logger.exception(f"Error closing KG Client: {e}")

        self.current_scenario_data = None
        logger.info("Engine stopped.")

# --- Section 3: Main Execution Block (for direct testing) ---
async def main():
    # ... (direct test logic remains the same as previously updated) ...
    logging.basicConfig(level=logging.DEBUG) # Basic logging for test
    logger_main = logging.getLogger(__name__)
    logger_main.info("--- Running Engine Direct Test with Integrated Simulation Loop ---")
    scenario_to_load = "simple_adventure"
    try:
        temp_settings = load_config()
        scenario_path = temp_settings.scenario_dir / scenario_to_load / "scenario.yaml"
        if not scenario_path.is_file():
            logger_main.error(f"TEST FAILED: Scenario file not found at {scenario_path}.")
            return
    except Exception as config_e:
         logger_main.exception(f"TEST FAILED: Could not load config: {config_e}")
         return

    test_engine: Optional[Engine] = None
    try:
        test_engine = Engine()
        logger_main.info("Engine instance created for test.")
        logger_main.info(f"Attempting to start engine, load scenario '{scenario_to_load}', and run loop...")
        start_success = await test_engine.start(scenario_name=scenario_to_load)

        if start_success:
            logger_main.info("Engine started successfully and simulation loop is running.")
            print("Engine running... Press Ctrl+C to stop.")
            await asyncio.Event().wait()
        else:
             logger_main.error("Engine failed to start. Check logs.")

    except KeyboardInterrupt: print("\nEngine test interrupted."); logger_main.info("KeyboardInterrupt.")
    except Exception as e: logger_main.exception(f"Engine main test failed: {e}")
    finally:
        if test_engine:
             logger_main.info("Stopping engine from finally block...")
             await test_engine.stop()
        logger_main.info("--- Exiting Engine Test ---")


if __name__ == "__main__":
    asyncio.run(main())