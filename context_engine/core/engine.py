# context_engine/core/engine.py

import logging
import asyncio
import yaml # Import YAML library
from pathlib import Path
# Corrected import: Added Optional
from typing import Optional, Any # Added Any for potential future use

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
    def __init__(self):
        """Initializes the engine, loads configuration, and sets up core components."""
        logger.info("Initializing Context-Engine...")
        self.settings: EngineSettings = load_config() # Load config immediately

        # Initialize core components
        self.event_bus = EventBus() # Initialize event bus
        # Initialize KG and LLM using helper methods based on config
        self.kg: BaseKnowledgeGraph = self._initialize_kg()
        self.llm_client: BaseLLMClient = self._initialize_llm()

        # Placeholders for components initialized later or passed differently
        # self.agent_manager = AgentManager(self.settings, self.event_bus, self.kg, self.llm_client)
        # self.simulation_loop = SimulationLoop(self.settings, self.event_bus, self.agent_manager)

        self._is_running = False
        # Optional: Store loaded scenario data if needed beyond KG
        self.current_scenario_data: Optional[dict] = None
        logger.info("Context-Engine initialized (KG and LLM).")

    def _initialize_kg(self) -> BaseKnowledgeGraph:
        """Initializes the Knowledge Graph based on settings."""
        logger.info(f"Initializing Knowledge Graph (Type: {self.settings.kg.type})...")
        try:
            if self.settings.kg.type == "neo4j":
                 # from context_engine.kg.neo4j import Neo4jKnowledgeGraph
                 # return Neo4jKnowledgeGraph(self.settings.kg) # Pass KG settings
                 logger.warning("Neo4j KG backend selected but not fully implemented. Using MemoryKG.")
                 return MemoryKnowledgeGraph() # Fallback to memory for now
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
        """Initializes the LLM Client based on settings."""
        logger.info("Initializing LLM Client...")
        # Add logic here later based on settings to choose client
        try:
             # Example: Prioritize OpenAI if key exists, otherwise use Ollama
             # if self.settings.llm.openai_api_key and self.settings.llm.openai_api_key.get_secret_value():
             #     from context_engine.llm.clients.openai_api import OpenAIClient
             #     logger.info("Using OpenAIClient.")
             #     return OpenAIClient(self.settings) # Pass EngineSettings
             # else:
             # Default to Ollama for now
             logger.info("Using OllamaClient.")
             return OllamaClient(self.settings) # Pass EngineSettings
        except Exception as e:
            logger.exception(f"Failed to initialize LLM Client: {e}")
            raise RuntimeError("LLM Initialization Failed") from e


    async def load_scenario(self, scenario_name: str) -> bool:
        """
        Loads initial KG state from a scenario YAML file located in
        configured scenario_dir/<scenario_name>/scenario.yaml.
        Clears the existing graph before loading.
        """
        scenario_path = self.settings.scenario_dir / scenario_name / "scenario.yaml"
        logger.info(f"Attempting to load scenario from: {scenario_path}")
        self.current_scenario_data = None # Reset scenario data

        if not scenario_path.is_file():
            logger.error(f"Scenario file not found: {scenario_path}")
            return False

        try:
            await self.kg.clear() # Clear existing graph before loading
            logger.debug("Cleared existing KG data.")
            with open(scenario_path, 'r', encoding='utf-8') as f:
                scenario_data = yaml.safe_load(f)

            if not scenario_data:
                logger.error(f"Scenario file is empty or invalid YAML: {scenario_path}")
                return False

            self.current_scenario_data = scenario_data # Store raw scenario data

            # Load nodes
            nodes_loaded = 0
            if "nodes" in scenario_data and isinstance(scenario_data["nodes"], list):
                for node_spec in scenario_data["nodes"]:
                    node_id = node_spec.get("node_id")
                    node_type = node_spec.get("type")
                    data = node_spec.get("data", {})
                    if node_id:
                        if node_type and 'type' not in data: data['type'] = node_type
                        await self.kg.add_node(node_id, data=data)
                        nodes_loaded += 1
                    else:
                         logger.warning(f"Skipping node due to missing 'node_id' in scenario {scenario_path}")
                logger.info(f"Loaded {nodes_loaded} nodes.")
            else:
                 logger.warning(f"No 'nodes' list found or invalid format in scenario {scenario_path}")

            # Load edges
            edges_loaded = 0
            if "edges" in scenario_data and isinstance(scenario_data["edges"], list):
                 for edge_spec in scenario_data["edges"]:
                     u = edge_spec.get("u")
                     v = edge_spec.get("v")
                     edge_type = edge_spec.get("type")
                     data = edge_spec.get("data", {})
                     if u and v:
                         if edge_type and 'relation_type' not in data: data['relation_type'] = edge_type
                         await self.kg.add_edge(u, v, data=data)
                         edges_loaded += 1
                     else:
                          logger.warning(f"Skipping edge due to missing 'u' or 'v' in scenario {scenario_path}")
                 logger.info(f"Loaded {edges_loaded} edges.")
            else:
                 logger.warning(f"No 'edges' list found or invalid format in scenario {scenario_path}")

            logger.info(f"Scenario '{scenario_name}' loaded successfully.")
            # Publish event after successful load
            await self.event_bus.publish("SCENARIO_LOADED", {"scenario_name": scenario_name})
            return True

        except yaml.YAMLError as e:
             logger.exception(f"Error parsing scenario YAML file {scenario_path}: {e}")
             return False
        except Exception as e:
             logger.exception(f"Error loading scenario {scenario_name}: {e}")
             return False


    async def start(self, scenario_name: Optional[str] = None):
        """
        Loads a scenario (if provided) and starts essential engine components
        like the event bus. Does not start the main simulation loop yet.
        """
        if self._is_running:
            logger.warning("Engine start requested but already running.")
            return

        # Load scenario first if specified
        if scenario_name:
             load_success = await self.load_scenario(scenario_name)
             if not load_success:
                  logger.error(f"Failed to load scenario '{scenario_name}'. Engine will not start.")
                  # Optionally reset components or raise an error
                  return

        logger.info("Starting engine components (Event Bus)...")
        self._is_running = True
        await self.event_bus.start() # Start event bus processing
        # Simulation loop start deferred until explicitly called or managed elsewhere
        # await self.simulation_loop.run()

        logger.info("Engine started and ready.")


    async def stop(self):
        """Stops the engine components (event bus, LLM client, KG client) gracefully."""
        if not self._is_running:
            logger.warning("Engine stop requested but not running.")
            return
        logger.info("Stopping engine components...")
        self._is_running = False # Prevent new actions

        # Stop components in reverse order of dependency / startup
        # if self.simulation_loop and self.simulation_loop._is_running:
        #      await self.simulation_loop.stop()
        if self.event_bus and self.event_bus._task and not self.event_bus._task.done():
             await self.event_bus.stop()
        if self.llm_client:
             await self.llm_client.close()
        # Add KG close if needed
        # if self.kg and hasattr(self.kg, 'close'): await self.kg.close()

        logger.info("Engine stopped.")

    # Placeholder for potential manual step execution during testing
    # async def step(self):
    #     """Executes a single step or turn of the simulation (manual trigger)."""
    #     if self._is_running: # Prevent manual step if auto-loop is running
    #          logger.warning("Cannot step manually while engine is running automatically.")
    #          return
    #     logger.debug("Executing manual simulation step...")
    #     # if self.simulation_loop: await self.simulation_loop.tick()
    #     pass


# Example usage block (for testing this file directly)
async def main():
    # Configure basic logging for this direct test run
    # Note: Engine.__init__ calls load_config which sets up logging based on config file
    logging.basicConfig(level=logging.INFO)
    logger.info("--- Running Engine Direct Test ---")
    engine = Engine() # Initialization happens here

    # Example: Start engine and load a scenario
    # Assumes 'simple_adventure' example directory and scenario.yaml exist
    scenario_to_load = "simple_adventure"
    logger.info(f"Attempting to start engine with scenario: {scenario_to_load}")
    await engine.start(scenario_name=scenario_to_load)

    # Check if the engine actually started (scenario loaded)
    if engine._is_running:
        logger.info("Engine started successfully.")
        # Check if data loaded (example KG query)
        if isinstance(engine.kg, MemoryKnowledgeGraph): # Check type for direct access
             print("\n--- KG State After Load ---")
             print(f"Nodes: {list(engine.kg._graph.nodes())}")
             print(f"Edges: {list(engine.kg._graph.edges(data=True, keys=True))}")
             player_data = await engine.kg.get_node("player")
             print(f"Player Data: {player_data}")
             print("-------------------------\n")
        else:
             # Add specific checks for other KG types if needed
             print("KG backend is not MemoryKnowledgeGraph, cannot directly inspect in this test.")
             nodes = await engine.kg.find_nodes({}) # Find all nodes (might be slow)
             print(f"Found {len(nodes)} nodes via find_nodes.")

        # Simulate running - engine loop isn't started by default in this version
        print("Engine running in placeholder state (event bus active)... Press Ctrl+C to stop.")
        try:
             # Keep alive to allow potential background tasks or manual interaction simulation
             while True: await asyncio.sleep(3600) # Sleep for a long time
        except asyncio.CancelledError:
             logger.info("Main test loop cancelled.")

    else:
         logger.error("Engine failed to start, likely due to scenario load error.")

    # Cleanup is handled in finally block
    await engine.stop() # Ensure stop is called even if loop is interrupted


if __name__ == "__main__":
    try:
        # Setup asyncio policy for Windows if needed (less common now)
        # if sys.platform == "win32":
        #      asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nEngine test interrupted by user.")
    except Exception as e:
         logging.exception(f"Engine main test failed: {e}")
    finally:
        # Ensure graceful shutdown on exit
        print("\n--- Exiting Test ---")