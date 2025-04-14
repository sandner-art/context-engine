# context_engine/core/engine.py

import logging
import asyncio
import yaml # Ensure PyYAML is installed (should be from pyproject.toml)
from pathlib import Path
from typing import Optional, Any

# Import configuration loader
from context_engine.config_loader import load_config, EngineSettings

# Import base classes for KG and LLM
from context_engine.kg.base import BaseKnowledgeGraph
from context_engine.llm.base import BaseLLMClient

# Import specific implementations for initialization based on config
from context_engine.kg.memory import MemoryKnowledgeGraph
# from context_engine.kg.neo4j import Neo4jKnowledgeGraph # Example for later
from context_engine.llm.clients.ollama import OllamaClient
# from context_engine.llm.clients.openai_api import OpenAIClient # Example for later

# Import other core components
from .event_bus import EventBus
# Import SimulationLoop and AgentManager when they are ready to be initialized
# from .simulation_loop import SimulationLoop
# from context_engine.agents.agent_manager import AgentManager


logger = logging.getLogger(__name__)

class Engine:
    """
    Main orchestrator for the Context-Engine simulation.
    Initializes components, manages the main loop (placeholder),
    loads scenarios, and handles state.
    """
    # --- __init__, _initialize_kg, _initialize_llm remain the same ---
    def __init__(self):
        logger.info("Initializing Context-Engine...")
        self.settings: EngineSettings = load_config()
        self.event_bus = EventBus()
        self.kg: BaseKnowledgeGraph = self._initialize_kg()
        self.llm_client: BaseLLMClient = self._initialize_llm()
        self._is_running = False
        self.current_scenario_data: Optional[dict] = None
        logger.info("Context-Engine initialized (KG and LLM).")

    def _initialize_kg(self) -> BaseKnowledgeGraph:
        logger.info(f"Initializing Knowledge Graph (Type: {self.settings.kg.type})...")
        try:
            if self.settings.kg.type == "neo4j":
                 logger.warning("Neo4j KG backend selected but not fully implemented. Using MemoryKG.")
                 return MemoryKnowledgeGraph()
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
        logger.info("Initializing LLM Client...")
        try:
             logger.info("Using OllamaClient.")
             return OllamaClient(self.settings)
        except Exception as e:
            logger.exception(f"Failed to initialize LLM Client: {e}")
            raise RuntimeError("LLM Initialization Failed") from e


    # --- IMPLEMENTED load_scenario ---
    async def load_scenario(self, scenario_name: str) -> bool:
        """
        Loads initial KG state from a scenario YAML file located in
        configured scenario_dir/<scenario_name>/scenario.yaml.
        Clears the existing graph before loading.
        """
        # Construct path using configured scenario directory
        scenario_path = self.settings.scenario_dir / scenario_name / "scenario.yaml"
        logger.info(f"Attempting to load scenario from: {scenario_path}")
        self.current_scenario_data = None # Reset scenario data

        if not scenario_path.is_file():
            logger.error(f"Scenario file not found: {scenario_path}")
            return False

        try:
            # --- Clear Graph ---
            await self.kg.clear()
            logger.debug(f"Cleared existing KG data before loading '{scenario_name}'.")

            # --- Load YAML ---
            with open(scenario_path, 'r', encoding='utf-8') as f:
                scenario_data = yaml.safe_load(f)

            if not scenario_data:
                logger.error(f"Scenario file is empty or invalid YAML: {scenario_path}")
                return False

            self.current_scenario_data = scenario_data # Store raw data

            # --- Load Nodes ---
            nodes_loaded = 0
            if "nodes" in scenario_data and isinstance(scenario_data["nodes"], list):
                for node_spec in scenario_data["nodes"]:
                    node_id = node_spec.get("node_id")
                    node_type = node_spec.get("type") # Use this for potential validation/typing
                    data = node_spec.get("data", {})

                    if node_id:
                        # Ensure essential 'data' exists, even if empty
                        if data is None: data = {}
                        # Add node_type to data dict if not already present
                        if node_type and 'type' not in data:
                            data['type'] = node_type
                        # Use await to call the async KG method
                        await self.kg.add_node(node_id, data=data)
                        nodes_loaded += 1
                    else:
                         logger.warning(f"Skipping node in scenario '{scenario_name}' due to missing 'node_id'. Spec: {node_spec}")
                logger.info(f"Loaded {nodes_loaded} nodes from scenario '{scenario_name}'.")
            else:
                 logger.warning(f"No 'nodes' list found or invalid format in scenario '{scenario_name}' at {scenario_path}")

            # --- Load Edges ---
            edges_loaded = 0
            if "edges" in scenario_data and isinstance(scenario_data["edges"], list):
                 for edge_spec in scenario_data["edges"]:
                     u = edge_spec.get("u")
                     v = edge_spec.get("v")
                     edge_type = edge_spec.get("type") # Use as 'relation_type' or other key
                     data = edge_spec.get("data", {})

                     if u and v:
                         # Ensure essential 'data' exists, even if empty
                         if data is None: data = {}
                         # Add edge_type to data dict, common practice is 'relation_type' or 'type'
                         if edge_type and 'relation_type' not in data:
                              data['relation_type'] = edge_type
                         # Use await to call the async KG method
                         await self.kg.add_edge(u, v, data=data)
                         edges_loaded += 1
                     else:
                          logger.warning(f"Skipping edge in scenario '{scenario_name}' due to missing 'u' or 'v'. Spec: {edge_spec}")
                 logger.info(f"Loaded {edges_loaded} edges from scenario '{scenario_name}'.")
            else:
                 logger.warning(f"No 'edges' list found or invalid format in scenario '{scenario_name}' at {scenario_path}")

            # --- Optional: Load World State ---
            # if "world_state" in scenario_data:
            #     # Store world_state appropriately, perhaps on the engine or a dedicated state object
            #     # self.world_state = scenario_data["world_state"]
            #     logger.info(f"Loaded world state variables for '{scenario_name}': {scenario_data['world_state']}")


            logger.info(f"Scenario '{scenario_name}' loaded successfully into KG.")
            # Publish event indicating success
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


    # --- start and stop methods remain largely the same, but rely on load_scenario ---
    async def start(self, scenario_name: Optional[str] = None):
        if self._is_running:
            logger.warning("Engine start requested but already running.")
            return

        if scenario_name:
             logger.info(f"Loading scenario '{scenario_name}' before starting components...")
             load_success = await self.load_scenario(scenario_name)
             if not load_success:
                  logger.error(f"Failed to load scenario '{scenario_name}'. Engine will not start.")
                  return # Crucial: Don't start if scenario fails

        logger.info("Starting engine components (Event Bus)...")
        self._is_running = True
        await self.event_bus.start() # Start event bus processing

        logger.info("Engine started and ready.") # Ready state after components start


    async def stop(self):
        if not self._is_running:
            logger.warning("Engine stop requested but not running.")
            return
        logger.info("Stopping engine components...")
        self._is_running = False

        # Stop components, ensuring cleanup even if errors occurred
        try:
             if self.event_bus and self.event_bus._task and not self.event_bus._task.done():
                  await self.event_bus.stop()
        except Exception as e:
             logger.exception(f"Error stopping Event Bus: {e}")

        try:
             if self.llm_client:
                  await self.llm_client.close()
        except Exception as e:
             logger.exception(f"Error closing LLM Client: {e}")

        # Add KG close if needed
        # try:
        #     if self.kg and hasattr(self.kg, 'close'): await self.kg.close()
        # except Exception as e:
        #     logger.exception(f"Error closing KG Client: {e}")

        logger.info("Engine stopped.")

    # ... (step method placeholder) ...


# --- Updated main block for testing load_scenario ---
async def main():
    logging.basicConfig(level=logging.DEBUG) # Use DEBUG to see KG logs
    logger.info("--- Running Engine Direct Test ---")

    # Ensure the example scenario file exists first
    scenario_to_load = "simple_adventure"
    settings_temp = load_config() # Load once to get paths
    scenario_path = settings_temp.scenario_dir / scenario_to_load / "scenario.yaml"
    if not scenario_path.is_file():
         logger.error(f"TEST FAILED: Scenario file not found at {scenario_path}. Please create it.")
         # Optionally create a dummy one for testing
         # scenario_path.parent.mkdir(parents=True, exist_ok=True)
         # with open(scenario_path, "w") as f:
         #      f.write("scenario_id: dummy\nnodes:\n  - node_id: test\n    data:\n      name: Test Node")
         # logger.info(f"Created dummy scenario file at {scenario_path}")
         return # Stop test if scenario doesn't exist

    # Now initialize the engine
    engine = Engine()

    logger.info(f"Attempting to start engine and load scenario: {scenario_to_load}")
    await engine.start(scenario_name=scenario_to_load) # Calls load_scenario internally

    if engine._is_running:
        logger.info("Engine started successfully after scenario load attempt.")

        # Verify KG state after load
        if isinstance(engine.kg, MemoryKnowledgeGraph):
             print("\n--- KG State After Load ---")
             graph = engine.kg._graph # Access internal graph for inspection
             print(f"Nodes ({len(graph.nodes)}): {list(graph.nodes(data=True))}") # Print nodes with data
             print(f"Edges ({len(graph.edges)}): {list(graph.edges(data=True, keys=True))}") # Print edges with data/keys
             # Example specific checks based on simple_adventure scenario
             player_data = await engine.kg.get_node("player")
             start_room_data = await engine.kg.get_node("start_room")
             print(f"Player Data: {player_data}")
             print(f"Start Room Data: {start_room_data}")
             print(f"Player Neighbors (Successors): {await engine.kg.get_neighbors('player')}") # Should be empty unless edge added
             print(f"Start Room Neighbors (Successors): {await engine.kg.get_neighbors('start_room')}") # Should be empty
             player_loc_edge = await engine.kg.find_edges({"u": "player", "v": "start_room", "relation_type": "LOCATED_IN"}) # Requires modifying find_edges or adding specific query
             # print(f"Player LOCATED_IN start_room Edge: {player_loc_edge}") # Requires modifying find_edges or adding specific query

             print("-------------------------\n")
        else:
             print("KG is not MemoryKnowledgeGraph, cannot directly inspect state easily.")
             # Add checks using find_nodes/find_edges if needed for other backends
             nodes = await engine.kg.find_nodes({"type": "Character"})
             print(f"Found {len(nodes)} Character nodes: {nodes}")


        print("Engine running... Press Ctrl+C to stop test.")
        try:
             while True: await asyncio.sleep(3600) # Keep alive
        except asyncio.CancelledError:
             logger.info("Main test loop cancelled.")

    else:
         logger.error("Engine failed to start. Check logs for scenario load errors.")

    await engine.stop()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nEngine test interrupted by user.")
    except Exception as e:
         logging.exception(f"Engine main test failed: {e}")
    finally:
        print("\n--- Exiting Engine Test ---")