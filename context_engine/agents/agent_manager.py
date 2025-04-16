# context_engine/agents/agent_manager.py

import logging
import asyncio
import json # For parsing LLM JSON output and MockLLM
from typing import Dict, List, Optional, Any, Union # Ensure all needed types are here

# Import necessary components from the project
from context_engine.config_loader import EngineSettings, LLMSettings, PROJECT_ROOT, load_config # Import load_config
from context_engine.core.event_bus import EventBus
# Import base types first
from context_engine.kg.base import BaseKnowledgeGraph, NodeID, EdgeID, NodeData, EdgeData
from context_engine.llm.base import BaseLLMClient, LLMResponse
# Then import things that use the base types/config
from context_engine.llm.prompt_manager import PromptManager
from .base_agent import BaseAgent # The conceptual agent class
from .perception import perceive_simple_context # Function to get agent context
from .planning import plan_action_simple, PlannedAction, FALLBACK_ACTION # Planning function and types
from context_engine.simulation.actions import ACTION_DISPATCHER # Action execution functions

# Import Path for file operations in test block
from pathlib import Path
# Import real client needed for testing (and potentially httpx for its exceptions)
from context_engine.llm.clients.ollama import OllamaClient
import httpx # Import for exception handling in test block AND for planning function

# Set up logger for this module
logger = logging.getLogger(__name__)

# --- AgentManager Class Definition ---
class AgentManager:
    """
    Manages agents within the simulation. Finds agents in the KG,
    orchestrates their update cycle (Perception -> Planning -> Execution),
    and handles registration based on events.
    """
    def __init__(
        self,
        settings: EngineSettings, # Expects the specific settings instance to use
        event_bus: EventBus,
        kg_client: BaseKnowledgeGraph,
        llm_client: BaseLLMClient # Expects the specific client instance to use
    ):
        """
        Initializes the AgentManager.

        Args:
            settings: The engine configuration instance to use.
            event_bus: The shared event bus instance.
            kg_client: The initialized knowledge graph client instance.
            llm_client: The initialized language model client instance.
        """
        self.settings = settings # Store the passed settings
        self.event_bus = event_bus
        self.kg_client = kg_client
        self.llm_client = llm_client # Store the passed LLM client
        # Store agents found in the KG - maps node_id to BaseAgent instance
        self.agents: Dict[NodeID, BaseAgent] = {}
        self._is_running = False # Flag if manager background tasks are active
        self.prompt_manager: Optional[PromptManager] = None # Initialize as None

        # Initialize PromptManager using template dir from the passed settings
        try:
            if self.settings.prompt_template_dir.is_dir():
                self.prompt_manager = PromptManager(self.settings.prompt_template_dir)
                logger.info(f"AgentManager PromptManager initialized with: {self.settings.prompt_template_dir}")
            else:
                 logger.error(f"Prompt template directory specified in settings does not exist: {self.settings.prompt_template_dir}")
                 raise FileNotFoundError(f"Prompt template directory not found: {self.settings.prompt_template_dir}")
        except Exception as e:
            logger.exception(f"Failed to initialize PromptManager during AgentManager init: {e}")
            raise RuntimeError("AgentManager cannot function without PromptManager.") from e

        # Log the default model name from the LLM client it was given
        logger.info(f"AgentManager initialized. Using LLM client {type(self.llm_client)} with default model '{getattr(self.llm_client, 'default_model', 'N/A')}'")

    async def find_and_register_agents(self, agent_type: str = "Character") -> None:
        """
        Queries the KG for nodes of a specific type (default 'Character')
        and registers BaseAgent instances for them in self.agents.
        Usually triggered after a scenario load.
        """
        logger.info(f"Searching for agents of type '{agent_type}' in KG...")
        self.agents.clear() # Clear any previously registered agents
        try:
            agent_nodes = await self.kg_client.find_nodes({"type": agent_type})
            logger.debug(f"Found potential agent nodes: {agent_nodes}")

            for node_id in agent_nodes:
                self.agents[node_id] = BaseAgent(node_id)
                logger.info(f"Registered agent: {node_id}")

            logger.info(f"Registered {len(self.agents)} agents of type '{agent_type}'.")
            await self.event_bus.publish("AGENTS_REGISTERED", {"count": len(self.agents), "type": agent_type})

        except Exception as e:
            logger.exception(f"Error finding or registering agents of type '{agent_type}': {e}")

    async def find_and_register_agents_handler(self, payload: dict):
         """Event handler callback for SCENARIO_LOADED event."""
         scenario_name = payload.get("scenario_name", "unknown")
         success = payload.get("success", False)
         if success:
             logger.info(f"SCENARIO_LOADED event received for '{scenario_name}', finding agents...")
             await self.find_and_register_agents()
         else:
              logger.warning(f"SCENARIO_LOADED event for '{scenario_name}' indicated failure. Skipping agent registration.")


    async def update_agents(self, current_turn: int):
         """
         Orchestrates the Perception -> Planning -> Execution (P->P->E) cycle
         for all registered agents for the given turn. Runs updates concurrently.
         """
         if not self.agents: return
         if not self.prompt_manager:
              logger.error("PromptManager unavailable. Cannot update agents.")
              return

         logger.info(f"--- Updating {len(self.agents)} Agents: Turn {current_turn} ---")
         update_tasks = [
             asyncio.create_task(self._update_single_agent(agent_id, current_turn))
             for agent_id in self.agents.keys()
         ]
         if update_tasks: await asyncio.gather(*update_tasks)
         logger.info(f"--- Finished Agent Updates: Turn {current_turn} ---")

    async def _update_single_agent(self, agent_id: NodeID, current_turn: int):
        """Performs the P->P->E cycle for one agent."""
        # --- ADDED LOGGING HERE ---
        logger.debug(f"Agent {agent_id} Turn {current_turn}: Using LLM client {type(self.llm_client)} with default model '{getattr(self.llm_client, 'default_model', 'N/A')}'")
        # --- END ADDED LOGGING ---
        logger.debug(f"Starting update for agent: {agent_id} (Turn: {current_turn})")
        planned_action: PlannedAction = FALLBACK_ACTION

        try:
            if not self.prompt_manager: raise RuntimeError("PromptManager missing during agent update")

            perceived_context = await perceive_simple_context(self.kg_client, agent_id)
            if not perceived_context:
                logger.warning(f"Agent {agent_id} perception failed (no context found). Agent will WAIT.")
            else:
                logger.debug(f"Planning action for agent {agent_id}...")
                # Passes the specific llm_client instance held by this AgentManager
                planned_action = await plan_action_simple(
                    self.settings, # Pass the AgentManager's settings
                    self.llm_client, # Pass the AgentManager's LLM client
                    self.prompt_manager,
                    agent_id,
                    perceived_context
                )
                if planned_action is None:
                     logger.warning(f"Planning returned None for agent {agent_id}. Defaulting to WAIT.")
                     planned_action = FALLBACK_ACTION
                logger.info(f"Agent {agent_id} planned action: {planned_action}")

            await self.execute_action(agent_id, planned_action)

        except Exception as e:
             logger.exception(f"Error during full update cycle for agent {agent_id} (Turn {current_turn}): {e}")
             try:
                 logger.info(f"Executing fallback WAIT action for agent {agent_id} due to error in update cycle.")
                 await self.execute_action(agent_id, FALLBACK_ACTION)
             except Exception as fallback_e:
                  logger.exception(f"Error executing fallback WAIT for agent {agent_id}: {fallback_e}")


    async def execute_action(self, agent_id: NodeID, action: PlannedAction):
        """
        Looks up the planned action type in the ACTION_DISPATCHER dictionary
        and calls the corresponding action function from actions.py.
        Passes necessary dependencies (KG, EventBus) to the action function.
        """
        # --- ADD THIS LOG ---
        logger.debug(f"EXECUTE_ACTION for {agent_id}: Using KG client type: {type(self.kg_client)}")
        # --- END ADDED LOG ---

        logger.debug(f"Attempting execution for {agent_id}: Action='{action.action_type}', Params={action.parameters}")
        action_func = ACTION_DISPATCHER.get(action.action_type)

        if action_func:
            try:
                await action_func(
                    kg=self.kg_client, event_bus=self.event_bus,
                    agent_id=agent_id, parameters=action.parameters
                )
                logger.debug(f"Successfully dispatched execution for {action.action_type} for {agent_id}")
            except Exception as e:
                logger.exception(f"Error executing action function '{action.action_type}' for agent {agent_id}: {e}")
                await self.event_bus.publish("AGENT_ACTION_FAILED", {
                     "agent_id": agent_id, "action_type": action.action_type,
                     "parameters": action.parameters, "success": False,
                     "error": f"Execution Error: {e}"
                 })
        else:
            logger.warning(f"Agent '{agent_id}' planned unknown action type '{action.action_type}'. Performing WAIT instead.")
            try:
                await ACTION_DISPATCHER["WAIT"](
                     kg=self.kg_client, event_bus=self.event_bus,
                     agent_id=agent_id, parameters={}
                 )
            except Exception as fallback_e:
                 logger.exception(f"Error executing fallback WAIT for unknown action type for agent {agent_id}: {fallback_e}")

    async def start_manager(self):
         """Starts the AgentManager's background tasks, primarily subscribing to relevant events."""
         if not self.event_bus:
              logger.error("Cannot start AgentManager: EventBus is not initialized.")
              return

         logger.info("Starting AgentManager and subscribing to events...")
         try:
             await self.event_bus.subscribe("SCENARIO_LOADED", self.find_and_register_agents_handler)
             self._is_running = True
             logger.info("AgentManager started and subscribed to events.")
         except Exception as e:
              logger.exception(f"Failed to subscribe AgentManager to events: {e}")
              self._is_running = False


    async def stop_manager(self):
         """Stops AgentManager background tasks and unsubscribes from events."""
         logger.info("Stopping AgentManager...")
         if self.event_bus and getattr(self.event_bus, '_task', None) and not self.event_bus._task.done():
              try:
                  if "SCENARIO_LOADED" in self.event_bus._subscribers and self.find_and_register_agents_handler in self.event_bus._subscribers.get("SCENARIO_LOADED", []):
                      await self.event_bus.unsubscribe("SCENARIO_LOADED", self.find_and_register_agents_handler)
              except Exception as e:
                   logger.warning(f"Could not unsubscribe agent handler during stop: {e}")
         else:
             logger.warning("EventBus not available/running during AgentManager stop, cannot unsubscribe.")

         self._is_running = False
         self.agents.clear()
         logger.info("AgentManager stopped.")


# --- Main block for testing AgentManager directly ---
# This block only runs when executing: python -m context_engine.agents.agent_manager
if __name__ == "__main__":
    # Imports required specifically for this test block
    import asyncio
    import json
    import httpx # For exception handling if using real client
    from context_engine.core.event_bus import EventBus
    # Import load_config
    from context_engine.config_loader import EngineSettings, LLMSettings, PROJECT_ROOT, load_config
    from pathlib import Path

    # MockKG class definition remains the same as previous version...
    class MockKG(BaseKnowledgeGraph):
        # (Using the more complete MockKG definition from previous responses)
        _nodes: Dict[NodeID, NodeData] = {
            "player": {"name": "Hero", "hp": 100, "type": "Character", "goals": ["Explore"], "current_state": "idle", "mood": "curious"},
            "npc_goblin": {"name": "Gruk", "hp": 25, "type": "Character", "goals": ["Guard chest"], "current_state": "idle", "mood": "grumpy"},
            "start_room": {"name": "Start Room", "description": "A dusty room with a wooden chest.", "type": "Location", "exits": {"north":"corridor_1"}},
            "corridor_1": {"name": "Corridor", "description": "A narrow stone corridor. It feels damp.", "type": "Location", "exits": {}},
            "key_01": {"name": "Rusty Key", "description": "An old iron key, covered in rust.", "type": "Item"},
            # ADD is_locked STATE TO CHEST
            "chest_01": {"name": "Wooden Chest", "description": "A sturdy wooden chest. It seems locked.", "type": "Item", "is_locked": True, "state": "locked"},
        }
        _edges: Dict[EdgeID, EdgeData] = {
            ("player", "start_room", 0): {"relation_type": "LOCATED_IN"},
            ("npc_goblin", "start_room", 1): {"relation_type": "LOCATED_IN"},
            ("key_01", "start_room", 2): {"relation_type": "LOCATED_IN"}, # Key in start room
            ("chest_01", "start_room", 3): {"relation_type": "LOCATED_IN"}, # Chest in start room
        }
        _memories: Dict[NodeID, Dict] = {}

        async def find_nodes(self, conditions: Dict[str, Any]) -> List[NodeID]: logger.debug(f"[MockKG] find_nodes: {conditions}"); results = [nid for nid, data in self._nodes.items() if all(data.get(k) == v for k,v in conditions.items())]; return results
        async def get_node(self, node_id: NodeID) -> Optional[NodeData]:
            # logger.debug(f"[MockKG] get_node: {node_id}") # Reduced verbosity
            node_data = self._nodes.get(node_id)
            if node_data: return node_data.copy()
            else: return None
        async def find_edges(self, conditions: Dict[str, Any]) -> List[EdgeID]:
             # logger.debug(f"[MockKG] find_edges: {conditions}"); # Reduced verbosity
             u_match=conditions.get("u"); v_match=conditions.get("v"); r_type=conditions.get("relation_type");
             data_conds={k:v for k,v in conditions.items() if k not in ['u','v','relation_type']}
             results = []
             for (u, v, k), d in list(self._edges.items()):
                 edge_data = d if d else {}
                 match = True
                 if u_match is not None and u != u_match: match = False
                 if v_match is not None and v != v_match: match = False
                 if r_type is not None and edge_data.get("relation_type") != r_type: match = False
                 if match and data_conds:
                     if not all(edge_data.get(dk) == dv for dk, dv in data_conds.items()): match = False
                 if match: results.append((u, v, k))
             logger.debug(f"[MockKG] find_edges found {len(results)} for {conditions}") # Log count instead
             return results

        async def update_node(self, node_id: NodeID, data: NodeData, **kwargs) -> None: logger.debug(f"[MockKG] update_node: {node_id} with {data}"); node = self._nodes.get(node_id); node.update(data) if node else None # Use debug level
        async def remove_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> None:
             edge_key_found = None
             if key is None:
                 for ek in list(self._edges.keys()):
                     if ek[0] == u and ek[1] == v: edge_key_found = ek; break
             else: edge_key_found = (u, v, key)
             if edge_key_found and edge_key_found in self._edges:
                 logger.debug(f"[MockKG] remove_edge: {edge_key_found}") # Use debug level
                 del self._edges[edge_key_found]
             else: logger.warning(f"[MockKG] remove_edge failed: Edge ({u}, {v}, key={key}) not found.")
        async def add_edge(self, u: NodeID, v: NodeID, data: Optional[EdgeData] = None, **kwargs) -> Optional[EdgeID]:
            # logger.info(f"[MockKG] add_edge: ({u},{v}) with {data}") # Reduced verbosity
            if not await self.has_node(u): await self.add_node(u, data={"name": u, "type": "Unknown"}, inferred=True)
            if not await self.has_node(v): await self.add_node(v, data={"name": v, "type": "Unknown"}, inferred=True)
            keys = [k for ku,kv,k in self._edges if ku==u and kv==v]
            new_key = max(keys + [-1]) + 1
            edge_key=(u,v,new_key)
            self._edges[edge_key]=data or {}
            self._edges[edge_key].update(kwargs)
            logger.debug(f"[MockKG] Added edge: {edge_key} data: {self._edges[edge_key]}") # Use debug level
            return edge_key
        async def has_node(self, node_id: NodeID) -> bool: return node_id in self._nodes
        async def add_node(self, node_id: NodeID, data: Optional[NodeData] = None, **kwargs) -> None:
            if node_id not in self._nodes:
                self._nodes[node_id] = data or {}
                self._nodes[node_id].update(kwargs)
                if 'name' not in self._nodes[node_id]: self._nodes[node_id]['name'] = node_id
                if 'type' not in self._nodes[node_id]: self._nodes[node_id]['type'] = 'Implicit'
                logger.debug(f"[MockKG] Added node: {node_id} with data {self._nodes[node_id]}")
            else:
                if data: self._nodes[node_id].update(data)
                self._nodes[node_id].update(kwargs)
                logger.debug(f"[MockKG] Updated node: {node_id} with data {kwargs or data}")
            if data and data.get("type") == "Memory": self._memories[node_id] = data
        async def get_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> Optional[EdgeData]:
            if key is not None: return self._edges.get((u, v, key))
            for ek, data in self._edges.items():
                if ek[0] == u and ek[1] == v: return data
            return None
        async def update_edge(self, u: NodeID, v: NodeID, data: EdgeData, key: Optional[Any] = None, **kwargs) -> None: pass
        async def has_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> bool:
            if key is not None: return (u, v, key) in self._edges
            for ek in self._edges:
                if ek[0] == u and ek[1] == v: return True
            return False
        async def get_neighbors(self, node_id: NodeID) -> List[NodeID]: return [v for u,v,k in self._edges if u == node_id]
        async def remove_node(self, node_id: NodeID) -> None: pass
        async def clear(self) -> None: self._nodes.clear(); self._edges.clear(); self._memories.clear(); logger.debug("[MockKG] Cleared.")
        async def close(self) -> None: logger.debug("MockKG closed.")

    # --- Main Async Function for Test (Refined Structure) ---
    async def main():
        """Runs the agent manager test using the real OllamaClient."""
        # 1. Load config ONCE for logging setup AND base settings
        #    (Comment out ENGINE__LLM__DEFAULT_MODEL_NAME in .env if testing overrides)
        try:
            # Use force_reload=True to ensure we get .env settings if testing that
            base_settings = load_config(force_reload=True)
            logger_main = logging.getLogger(__name__) # Get logger after logging is configured
            logger_main.info(f"Base settings loaded. Log Level: {base_settings.log_level}, .env LLM: {base_settings.llm.default_model_name}")
        except Exception as config_e:
            logging.basicConfig(level=logging.ERROR) # Minimal fallback logging
            logging.exception("TEST FAILED: Could not load base configuration.")
            return

        # 2. Create the specific settings override for THIS test run
        test_settings = base_settings.model_copy(
            update={'llm': LLMSettings(default_model_name="mistral")} # Force mistral for this test
        )
        logger_main.info(f"Test specific settings created. LLM for test: {test_settings.llm.default_model_name}")

        # Ensure Prompt Template Exists
        template_path = PROJECT_ROOT / "config/prompts"
        template_name = "agent_reasoning_simple.j2"
        if not (template_path / template_name).is_file():
             logger_main.error(f"TEST FAILED: Prompt template not found at {template_path / template_name}")
             return

        # Test Execution Components
        event_bus: Optional[EventBus] = None
        kg_client: Optional[BaseKnowledgeGraph] = None
        # Create LLM client DIRECTLY using the test settings
        llm_client: Optional[BaseLLMClient] = OllamaClient(test_settings)
        agent_manager: Optional[AgentManager] = None
        test_success = True

        try:
            # Initialize EventBus and KG
            event_bus = EventBus()
            kg_client = MockKG()
            await event_bus.start()

            # Log the client created outside the main try block
            logger_main.info(f"Using LLM Client: {type(llm_client)}")
            logger_main.info(f"Default LLM Model from Client Instance: {llm_client.default_model}") # Should be mistral

            # Initialize AgentManager using the test_settings and the pre-created llm_client
            agent_manager = AgentManager(test_settings, event_bus, kg_client, llm_client)
            # The AgentManager's internal self.llm_client is now definitively the one created above
            if not agent_manager.prompt_manager: raise RuntimeError("PromptManager failed init")
            await agent_manager.start_manager()

            logger_main.info("--- Simulating SCENARIO_LOADED ---")
            await event_bus.publish("SCENARIO_LOADED", {"scenario_name": "mock", "success": True})
            await asyncio.sleep(0.1)
            logger_main.info(f"Agents found: {list(agent_manager.agents.keys())}")
            if not ("player" in agent_manager.agents and "npc_goblin" in agent_manager.agents):
                raise RuntimeError("Agent registration failed")

            # --- Update Goals ---
            await kg_client.update_node("player", {"goals": ["Explore", "Find the key"]})
            await kg_client.update_node("npc_goblin", {"goals": ["Guard chest", "Yell at intruders"]})
            logger_main.info("Updated agent goals in MockKG for testing.")

            # --- Run Update Loop ---
            for turn in range(1, 4): # Turns 1, 2, 3
                 logger_main.info(f"\n--- Testing agent update loop (Turn {turn}) ---")
                 await agent_manager.update_agents(current_turn=turn)
                 await asyncio.sleep(0.1) # Allow actions to process

        except httpx.RequestError as http_e:
             logger_main.error(f"HTTP Connection Error: Could not connect to Ollama. Is it running? {http_e}")
             test_success = False
        except Exception as test_e:
             logger_main.exception(f"Error during agent manager test execution: {test_e}")
             test_success = False
        finally:
             # Cleanup components
             logger_main.info("--- Cleaning up test components ---")
             if agent_manager: await agent_manager.stop_manager()
             if event_bus: await event_bus.stop()
             if llm_client: await llm_client.close() # llm_client is guaranteed to be assigned now
             if kg_client: await kg_client.close()
             logger_main.info(f"\n--- Test Complete (Success: {test_success}) ---")

    # --- Script Entry Point ---
    if __name__ == "__main__":
        # Ensure the .env override is commented out for this test run if you want to force 'mistral'
        # Example .env line to comment out:
        # # ENGINE__LLM__DEFAULT_MODEL_NAME="llava"
        asyncio.run(main())