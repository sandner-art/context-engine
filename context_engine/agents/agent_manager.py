# context_engine/agents/agent_manager.py

import logging
import asyncio
import json # For parsing LLM JSON output and MockLLM
from typing import Dict, List, Optional, Any, Union # Ensure all needed types are here

# Import necessary components from the project
from context_engine.config_loader import EngineSettings, LLMSettings, PROJECT_ROOT # Import necessary settings classes and PROJECT_ROOT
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
        settings: EngineSettings,
        event_bus: EventBus,
        kg_client: BaseKnowledgeGraph,
        llm_client: BaseLLMClient
    ):
        """
        Initializes the AgentManager.

        Args:
            settings: The loaded engine configuration.
            event_bus: The shared event bus instance.
            kg_client: The initialized knowledge graph client instance.
            llm_client: The initialized language model client instance.
        """
        self.settings = settings
        self.event_bus = event_bus
        self.kg_client = kg_client
        self.llm_client = llm_client
        # Store agents found in the KG - maps node_id to BaseAgent instance
        self.agents: Dict[NodeID, BaseAgent] = {}
        self._is_running = False # Flag if manager background tasks are active
        self.prompt_manager: Optional[PromptManager] = None # Initialize as None

        # Initialize PromptManager using template dir from settings
        try:
            # Ensure the directory path from settings is valid before passing
            if settings.prompt_template_dir.is_dir():
                self.prompt_manager = PromptManager(settings.prompt_template_dir)
                logger.info(f"AgentManager PromptManager initialized with: {settings.prompt_template_dir}") # Added log
            else:
                 logger.error(f"Prompt template directory specified in settings does not exist: {settings.prompt_template_dir}")
                 # This is critical for planning, raise an error.
                 raise FileNotFoundError(f"Prompt template directory not found: {settings.prompt_template_dir}")
        except Exception as e:
            logger.exception(f"Failed to initialize PromptManager during AgentManager init: {e}")
            # Re-raise as the manager likely cannot function without it.
            raise RuntimeError("AgentManager cannot function without PromptManager.") from e

        logger.info("AgentManager initialized.")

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
                # Create a simple BaseAgent wrapper; most agent logic uses KG data directly
                self.agents[node_id] = BaseAgent(node_id)
                logger.info(f"Registered agent: {node_id}")

            logger.info(f"Registered {len(self.agents)} agents of type '{agent_type}'.")
            # Publish an event indicating agents are ready
            await self.event_bus.publish("AGENTS_REGISTERED", {"count": len(self.agents), "type": agent_type})

        except Exception as e:
            logger.exception(f"Error finding or registering agents of type '{agent_type}': {e}")

    async def find_and_register_agents_handler(self, payload: dict):
         """Event handler callback for SCENARIO_LOADED event."""
         scenario_name = payload.get("scenario_name", "unknown")
         success = payload.get("success", False)
         if success:
             logger.info(f"SCENARIO_LOADED event received for '{scenario_name}', finding agents...")
             # Find agents of the default type after successful scenario load
             await self.find_and_register_agents()
         else:
              logger.warning(f"SCENARIO_LOADED event for '{scenario_name}' indicated failure. Skipping agent registration.")


    async def update_agents(self, current_turn: int):
         """
         Orchestrates the Perception -> Planning -> Execution (P->P->E) cycle
         for all registered agents for the given turn. Runs updates concurrently.
         """
         if not self.agents:
             # logger.debug(f"Turn {current_turn}: No agents to update.") # Can be noisy
             return # Nothing to do if no agents are registered
         if not self.prompt_manager:
              # This should ideally not happen due to check in __init__
              logger.error("PromptManager unavailable. Cannot update agents.")
              return

         logger.info(f"--- Updating {len(self.agents)} Agents: Turn {current_turn} ---")
         # Create asyncio tasks for each agent's update cycle
         update_tasks = [
             asyncio.create_task(self._update_single_agent(agent_id, current_turn))
             for agent_id in self.agents.keys() # Iterate over current agent IDs
         ]
         # Wait for all updates for this turn to complete
         if update_tasks:
              await asyncio.gather(*update_tasks)
         logger.info(f"--- Finished Agent Updates: Turn {current_turn} ---")

    async def _update_single_agent(self, agent_id: NodeID, current_turn: int):
        """Performs the P->P->E cycle for one agent."""
        logger.debug(f"Starting update for agent: {agent_id} (Turn: {current_turn})")
        planned_action: PlannedAction = FALLBACK_ACTION # Default to WAIT if any step fails

        try:
            # --- 1. Perception ---
            # This check might be redundant if __init__ raises error, but safe
            if not self.prompt_manager: raise RuntimeError("PromptManager missing during agent update")

            perceived_context = await perceive_simple_context(self.kg_client, agent_id)
            if not perceived_context:
                logger.warning(f"Agent {agent_id} perception failed (no context found). Agent will WAIT.")
                # Keep planned_action as FALLBACK_ACTION (WAIT)
            else:
                # --- 2. Planning ---
                logger.debug(f"Planning action for agent {agent_id}...")
                planned_action = await plan_action_simple(
                    self.settings,        # Engine settings
                    self.llm_client,       # LLM client instance
                    self.prompt_manager,   # Prompt manager instance
                    agent_id,              # Agent being planned for
                    perceived_context    # Context from perception step
                )
                # Ensure we always have a valid PlannedAction object
                if planned_action is None:
                     logger.warning(f"Planning returned None for agent {agent_id}. Defaulting to WAIT.")
                     planned_action = FALLBACK_ACTION
                logger.info(f"Agent {agent_id} planned action: {planned_action}")

            # --- 3. Execution ---
            # Execute the planned action (or the fallback WAIT)
            await self.execute_action(agent_id, planned_action)

        except Exception as e:
             # Catch any unexpected error during the full P->P->E cycle for this agent
             logger.exception(f"Error during full update cycle for agent {agent_id} (Turn {current_turn}): {e}")
             try:
                 # Attempt to execute a graceful fallback (WAIT) if the main cycle failed
                 logger.info(f"Executing fallback WAIT action for agent {agent_id} due to error in update cycle.")
                 await self.execute_action(agent_id, FALLBACK_ACTION)
             except Exception as fallback_e:
                  # Log if even the fallback fails
                  logger.exception(f"Error executing fallback WAIT for agent {agent_id}: {fallback_e}")


    async def execute_action(self, agent_id: NodeID, action: PlannedAction):
        """
        Looks up the planned action type in the ACTION_DISPATCHER dictionary
        and calls the corresponding action function from actions.py.
        Passes necessary dependencies (KG, EventBus) to the action function.
        """
        logger.debug(f"Attempting execution for {agent_id}: Action='{action.action_type}', Params={action.parameters}")
        # Lookup action function using the standardized uppercase action type
        action_func = ACTION_DISPATCHER.get(action.action_type)

        if action_func:
            try:
                # Call the function associated with the action type
                await action_func(
                    kg=self.kg_client,
                    event_bus=self.event_bus,
                    agent_id=agent_id,
                    parameters=action.parameters # Pass parameters from planning
                )
                logger.debug(f"Successfully dispatched execution for {action.action_type} for {agent_id}")
                # Note: Success/failure events (AGENT_ACTION_EXECUTED) are published by the action functions now
            except Exception as e:
                # Log error if the action function itself raises an exception during execution
                logger.exception(f"Error executing action function '{action.action_type}' for agent {agent_id}: {e}")
                # Publish a generic execution failure event if the action didn't publish its own
                await self.event_bus.publish("AGENT_ACTION_FAILED", {
                     "agent_id": agent_id, "action_type": action.action_type,
                     "parameters": action.parameters, "success": False,
                     "error": f"Execution Error: {e}"
                 })
        else:
            # Handle cases where LLM hallucinates an action type not in the dispatcher
            logger.warning(f"Agent '{agent_id}' planned unknown action type '{action.action_type}'. Performing WAIT instead.")
            try:
                # Execute WAIT as a safe fallback
                await ACTION_DISPATCHER["WAIT"](
                     kg=self.kg_client, event_bus=self.event_bus,
                     agent_id=agent_id, parameters={} # WAIT takes no parameters
                 )
            except Exception as fallback_e:
                 logger.exception(f"Error executing fallback WAIT for unknown action type for agent {agent_id}: {fallback_e}")


    async def start_manager(self):
         """Starts the AgentManager's background tasks, primarily subscribing to relevant events."""
         if not self.event_bus:
              logger.error("Cannot start AgentManager: EventBus is not initialized.")
              return # Or raise error

         logger.info("Starting AgentManager and subscribing to events...")
         try:
             # Subscribe to events needed for agent management
             await self.event_bus.subscribe("SCENARIO_LOADED", self.find_and_register_agents_handler)
             # Add other subscriptions here if needed (e.g., TIME_UPDATE)
             self._is_running = True
             logger.info("AgentManager started and subscribed to events.")
         except Exception as e:
              logger.exception(f"Failed to subscribe AgentManager to events: {e}")
              self._is_running = False # Ensure not marked as running if setup failed


    async def stop_manager(self):
         """Stops AgentManager background tasks and unsubscribes from events."""
         logger.info("Stopping AgentManager...")
         # Unsubscribe from events, checking if bus is still available and running
         if self.event_bus and getattr(self.event_bus, '_task', None) and not self.event_bus._task.done():
              try:
                  # Check if handler was actually subscribed before unsubscribing
                  # (This check might be overly cautious depending on EventBus impl)
                  if "SCENARIO_LOADED" in self.event_bus._subscribers and self.find_and_register_agents_handler in self.event_bus._subscribers.get("SCENARIO_LOADED", []):
                      await self.event_bus.unsubscribe("SCENARIO_LOADED", self.find_and_register_agents_handler)
                  # Unsubscribe from other events if needed
              except Exception as e:
                   logger.warning(f"Could not unsubscribe agent handler during stop: {e}")
         else:
             logger.warning("EventBus not available/running during AgentManager stop, cannot unsubscribe.")

         self._is_running = False # Mark as stopped
         self.agents.clear() # Clear registered agents list on stop
         logger.info("AgentManager stopped.")


# --- Main block for testing AgentManager directly ---
# This block only runs when executing: python -m context_engine.agents.agent_manager
if __name__ == "__main__":
    # Imports required specifically for this test block
    import asyncio
    import json
    import httpx # For exception handling if using real client
    from context_engine.core.event_bus import EventBus
    from context_engine.config_loader import EngineSettings, LLMSettings, PROJECT_ROOT, load_config # load_config needed for logging setup
    from pathlib import Path

    # --- Mock Classes defined OUTSIDE main for better type hint resolution ---
    class MockKG(BaseKnowledgeGraph):
        # (Using the more complete MockKG definition from previous responses)
        _nodes: Dict[NodeID, NodeData] = {
            "player": {"name": "Hero", "hp": 100, "type": "Character", "goals": ["Explore"], "current_state": "idle", "mood": "curious"},
            "npc_goblin": {"name": "Gruk", "hp": 25, "type": "Character", "goals": ["Guard chest"], "current_state": "idle", "mood": "grumpy"},
            "start_room": {"name": "Start Room", "description": "A dusty room with a wooden chest.", "type": "Location", "exits": {"north":"corridor_1"}},
            "corridor_1": {"name": "Corridor", "description": "A narrow stone corridor. It feels damp.", "type": "Location", "exits": {}}, # No exits from corridor for testing
            "key_01": {"name": "Rusty Key", "description": "An old iron key, covered in rust.", "type": "Item"},
            "chest_01": {"name": "Wooden Chest", "description": "A sturdy wooden chest. It seems locked.", "type": "Item"}, # Added chest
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
            logger.debug(f"[MockKG] get_node: {node_id}")
            node_data = self._nodes.get(node_id)
            if node_data: return node_data.copy()
            else: return None
        async def find_edges(self, conditions: Dict[str, Any]) -> List[EdgeID]:
             logger.debug(f"[MockKG] find_edges: {conditions}");
             u_match=conditions.get("u"); v_match=conditions.get("v"); r_type=conditions.get("relation_type");
             data_conds={k:v for k,v in conditions.items() if k not in ['u','v','relation_type']}
             results = []
             # Iterate safely over a copy of items if modifications happen during iteration elsewhere (unlikely here)
             for (u, v, k), d in list(self._edges.items()):
                 edge_data = d if d else {} # Ensure edge_data is a dict
                 match = True
                 if u_match is not None and u != u_match: match = False
                 if v_match is not None and v != v_match: match = False
                 if r_type is not None and edge_data.get("relation_type") != r_type: match = False
                 if match and data_conds: # Only check data conditions if primary conditions match
                     if not all(edge_data.get(dk) == dv for dk, dv in data_conds.items()):
                         match = False
                 if match:
                     results.append((u, v, k))
             return results

        async def update_node(self, node_id: NodeID, data: NodeData, **kwargs) -> None: logger.info(f"[MockKG] update_node: {node_id} with {data}"); node = self._nodes.get(node_id); node.update(data) if node else None
        async def remove_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> None:
             edge_key_found = None
             # Need to find the exact key if None is passed potentially
             if key is None: # Find the first matching edge if key is None
                 for ek in list(self._edges.keys()): # Iterate over copy of keys
                     if ek[0] == u and ek[1] == v:
                         edge_key_found = ek
                         break
             else:
                 edge_key_found = (u, v, key)

             if edge_key_found and edge_key_found in self._edges:
                 logger.info(f"[MockKG] remove_edge: {edge_key_found}")
                 del self._edges[edge_key_found]
             else:
                 logger.warning(f"[MockKG] remove_edge failed: Edge ({u}, {v}, key={key}) not found.")

        async def add_edge(self, u: NodeID, v: NodeID, data: Optional[EdgeData] = None, **kwargs) -> Optional[EdgeID]:
            logger.info(f"[MockKG] add_edge: ({u},{v}) with {data}")
            if not await self.has_node(u): await self.add_node(u, data={"name": u, "type": "Unknown"}, inferred=True) # Add node if missing
            if not await self.has_node(v): await self.add_node(v, data={"name": v, "type": "Unknown"}, inferred=True) # Add node if missing
            keys = [k for ku,kv,k in self._edges if ku==u and kv==v]
            new_key = max(keys + [-1]) + 1
            edge_key=(u,v,new_key)
            self._edges[edge_key]=data or {}
            self._edges[edge_key].update(kwargs)
            return edge_key
        async def has_node(self, node_id: NodeID) -> bool: return node_id in self._nodes
        async def add_node(self, node_id: NodeID, data: Optional[NodeData] = None, **kwargs) -> None:
            if node_id not in self._nodes:
                self._nodes[node_id] = data or {}
                self._nodes[node_id].update(kwargs)
                # Ensure base fields exist if added implicitly
                if 'name' not in self._nodes[node_id]: self._nodes[node_id]['name'] = node_id
                if 'type' not in self._nodes[node_id]: self._nodes[node_id]['type'] = 'Implicit'
                logger.debug(f"[MockKG] Added node: {node_id} with data {self._nodes[node_id]}")
            else: # Update if exists
                if data: self._nodes[node_id].update(data)
                self._nodes[node_id].update(kwargs)
                logger.debug(f"[MockKG] Updated node: {node_id} with data {kwargs or data}")
            if data and data.get("type") == "Memory": self._memories[node_id] = data # Store memories

        async def get_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> Optional[EdgeData]:
            if key is not None: return self._edges.get((u, v, key))
            # Find first edge if key is None
            for ek, data in self._edges.items():
                if ek[0] == u and ek[1] == v: return data
            return None

        async def update_edge(self, u: NodeID, v: NodeID, data: EdgeData, key: Optional[Any] = None, **kwargs) -> None: pass
        async def has_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> bool:
            if key is not None: return (u, v, key) in self._edges
            # Check if *any* edge exists between u and v
            for ek in self._edges:
                if ek[0] == u and ek[1] == v: return True
            return False
        async def get_neighbors(self, node_id: NodeID) -> List[NodeID]: return [v for u,v,k in self._edges if u == node_id]
        async def remove_node(self, node_id: NodeID) -> None: pass
        async def clear(self) -> None: self._nodes.clear(); self._edges.clear(); self._memories.clear(); logger.debug("[MockKG] Cleared.")
        async def close(self) -> None: logger.debug("MockKG closed.")

    # --- Main Async Function for Test ---
    async def main():
        """Runs the agent manager test using the real OllamaClient."""
        # Configure logging BEFORE creating any components that might log
        load_config() # This handles setting up logging based on file/env vars
        logger_main = logging.getLogger(__name__) # Get logger for this block

        # Initialize Settings
        try:
            # Use mistral for testing the new actions
            settings = EngineSettings(llm=LLMSettings(default_model_name="mistral"))
            logger_main.info(f"Test using EngineSettings with default LLM: {settings.llm.default_model_name}")
        except Exception as config_e:
            logger_main.exception(f"TEST FAILED: Could not load/create settings: {config_e}")
            return

        # Ensure Prompt Template Exists
        template_path = PROJECT_ROOT / "config/prompts"
        template_name = "agent_reasoning_simple.j2"
        # Check assumes prompt manager init will fail if it's not there now
        if not (template_path / template_name).is_file():
             logger_main.error(f"TEST FAILED: Prompt template not found at {template_path / template_name}")
             # Optionally create a dummy one here if needed for basic tests
             # dummy_template = "..."
             # with open(template_path / template_name, "w") as f: f.write(dummy_template)
             return # Exit if critical prompt is missing

        # Test Execution Components
        event_bus: Optional[EventBus] = None
        kg_client: Optional[BaseKnowledgeGraph] = None
        llm_client: Optional[BaseLLMClient] = None # Initialized to None
        agent_manager: Optional[AgentManager] = None
        test_success = True

        try:
            # Initialize components
            event_bus = EventBus()
            kg_client = MockKG() # Use Mock KG - Ensure it includes items now
            llm_client = OllamaClient(settings) # Assign llm_client
            await event_bus.start()

            # --- Logging moved here ---
            logger_main.info(f"Using LLM Client: {type(llm_client)}")
            logger_main.info(f"Default LLM Model from Settings: {llm_client.default_model}")
            # --- End moved logging ---

            agent_manager = AgentManager(settings, event_bus, kg_client, llm_client)
            if not agent_manager.prompt_manager: raise RuntimeError("PromptManager failed init")
            await agent_manager.start_manager()

            logger_main.info("--- Simulating SCENARIO_LOADED ---")
            await event_bus.publish("SCENARIO_LOADED", {"scenario_name": "mock", "success": True})
            await asyncio.sleep(0.1) # Allow event handler to run
            logger_main.info(f"Agents found: {list(agent_manager.agents.keys())}")
            if not ("player" in agent_manager.agents and "npc_goblin" in agent_manager.agents):
                raise RuntimeError("Agent registration failed")

            # --- Add Goals to encourage interaction ---
            await kg_client.update_node("player", {"goals": ["Explore", "Find the key"]})
            await kg_client.update_node("npc_goblin", {"goals": ["Guard chest", "Yell at intruders"]})
            logger_main.info("Updated agent goals in MockKG for testing.")

            logger_main.info("\n--- Testing agent update loop (Turn 1) ---")
            await agent_manager.update_agents(current_turn=1)
            await asyncio.sleep(0.1) # Allow actions to process

            logger_main.info("\n--- Testing agent update loop (Turn 2) ---")
            await agent_manager.update_agents(current_turn=2)
            await asyncio.sleep(0.1)

            logger_main.info("\n--- Testing agent update loop (Turn 3) ---") # Add another turn
            await agent_manager.update_agents(current_turn=3)
            await asyncio.sleep(0.1)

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
             # This check in finally is now safe
             if llm_client: await llm_client.close()
             if kg_client: await kg_client.close()
             logger_main.info(f"\n--- Test Complete (Success: {test_success}) ---")

    # --- Script Entry Point ---
    if __name__ == "__main__":
        asyncio.run(main())