# context_engine/agents/agent_manager.py

import logging
import asyncio
from typing import Dict, List, Optional, Any # Ensure Any is imported

from context_engine.config_loader import EngineSettings
from context_engine.core.event_bus import EventBus
from context_engine.kg.base import BaseKnowledgeGraph, NodeID, EdgeID, NodeData, EdgeData
from context_engine.llm.base import BaseLLMClient, LLMResponse
from context_engine.llm.prompt_manager import PromptManager # Import PromptManager
from .base_agent import BaseAgent
# Import the new perception and planning functions/classes
from .perception import perceive_simple_context
from .planning import plan_action_simple, PlannedAction

logger = logging.getLogger(__name__)

class AgentManager:
    def __init__(
        self,
        settings: EngineSettings,
        event_bus: EventBus,
        kg_client: BaseKnowledgeGraph,
        llm_client: BaseLLMClient
    ):
        self.settings = settings
        self.event_bus = event_bus
        self.kg_client = kg_client
        self.llm_client = llm_client
        self.agents: Dict[NodeID, BaseAgent] = {}
        self._is_running = False
        # Initialize PromptManager - requires template dir from settings
        try:
            self.prompt_manager = PromptManager(settings.prompt_template_dir)
        except Exception as e:
            logger.exception(f"Failed to initialize PromptManager in AgentManager: {e}")
            # Decide how critical this is - maybe raise error?
            self.prompt_manager = None # Indicate failure

        logger.info("AgentManager initialized.")

    # ... (find_and_register_agents, find_and_register_agents_handler methods) ...
    async def find_and_register_agents(self, agent_type: str = "Character") -> None:
        # ... (implementation remains the same) ...
        logger.info(f"Searching for agents of type '{agent_type}' in KG...")
        self.agents.clear()
        try:
            agent_nodes = await self.kg_client.find_nodes({"type": agent_type})
            logger.debug(f"Found potential agent nodes: {agent_nodes}")
            for node_id in agent_nodes:
                self.agents[node_id] = BaseAgent(node_id)
                logger.info(f"Registered agent: {node_id}")
            logger.info(f"Registered {len(self.agents)} agents of type '{agent_type}'.")
            await self.event_bus.publish("AGENTS_REGISTERED", {"count": len(self.agents), "type": agent_type})
        except Exception as e:
            logger.exception(f"Error finding or registering agents: {e}")

    async def find_and_register_agents_handler(self, payload: dict):
         logger.info("SCENARIO_LOADED event received, finding agents...")
         await self.find_and_register_agents()


    # --- IMPLEMENTED update_agents ---
    async def update_agents(self, current_turn: int):
         """
         Orchestrates the update cycle for all registered agents:
         Perception -> Planning (LLM) -> Execution (Placeholder).
         """
         if not self.agents:
             # logger.debug(f"Turn {current_turn}: No agents registered to update.")
             return
         if not self.prompt_manager:
              logger.error("PromptManager not available in AgentManager. Cannot update agents.")
              return

         logger.info(f"--- Updating {len(self.agents)} Agents: Turn {current_turn} ---")

         # Create tasks for concurrent updates (optional, can do sequentially)
         update_tasks = []
         agent_ids = list(self.agents.keys()) # Get IDs to iterate over

         for agent_id in agent_ids:
             # Create a task for each agent's update cycle
             update_tasks.append(
                 asyncio.create_task(self._update_single_agent(agent_id, current_turn))
             )

         # Wait for all agent updates for this turn to complete
         if update_tasks:
             await asyncio.gather(*update_tasks)

         logger.info(f"--- Finished Agent Updates: Turn {current_turn} ---")

    async def _update_single_agent(self, agent_id: NodeID, current_turn: int):
        """Performs the Perception -> Planning -> Execution cycle for one agent."""
        logger.debug(f"Updating agent: {agent_id} (Turn: {current_turn})")
        try:
            # 1. Perception: Get relevant KG data for the agent
            # Ensure prompt_manager is available before proceeding
            if not self.prompt_manager: raise RuntimeError("PromptManager not initialized")

            perceived_context = await perceive_simple_context(self.kg_client, agent_id)
            if not perceived_context:
                logger.warning(f"Agent {agent_id} perception failed. Skipping turn.")
                return

            # 2. Planning/Reasoning: Call LLM based on context, goals, state
            planned_action: PlannedAction = await plan_action_simple(
                self.settings,
                self.llm_client,
                self.prompt_manager,
                agent_id,
                perceived_context
            )
            logger.info(f"Agent {agent_id} planned action: {planned_action}")

            # 3. Execution: Perform the action, update KG (Placeholder)
            # await self.execute_action(agent_id, planned_action)
            logger.debug(f"Execution placeholder for agent {agent_id}, action: {planned_action.action_type}")

        except Exception as e:
             logger.exception(f"Error updating agent {agent_id} during turn {current_turn}: {e}")


    # Placeholder for execution logic (to be added later)
    # async def execute_action(self, agent_id: NodeID, action: PlannedAction):
    #      logger.info(f"Executing action for {agent_id}: {action.action_type} {action.parameters}")
    #      # Add logic here to call simulation functions (e.g., move, speak)
    #      # These functions would then update the KG state
    #      pass


    # ... (start_manager, stop_manager methods remain the same) ...
    async def start_manager(self):
         await self.event_bus.subscribe("SCENARIO_LOADED", self.find_and_register_agents_handler)
         self._is_running = True
         logger.info("AgentManager started.")

    async def stop_manager(self):
         if self.event_bus and self.event_bus._task and not self.event_bus._task.done():
              try: await self.event_bus.unsubscribe("SCENARIO_LOADED", self.find_and_register_agents_handler)
              except Exception as e: logger.warning(f"Could not unsubscribe agent handler: {e}")
         self._is_running = False
         logger.info("AgentManager stopped.")


# --- Updated main block for testing AgentManager ---
async def main():
     logging.basicConfig(level=logging.DEBUG)

     # --- Mock Components ---
     class MockKG(BaseKnowledgeGraph):
         _nodes = {
             "player": {"name": "Hero", "hp": 100, "type": "Character", "goals": ["Explore"], "current_state": "idle", "mood": "curious"},
             "npc_goblin": {"name": "Gruk", "hp": 25, "type": "Character", "goals": ["Guard chest"], "current_state": "idle", "mood": "grumpy"},
             "start_room": {"name": "Start Room", "description": "A room.", "type": "Location"}
         }
         _edges = {
             ("player", "start_room", 0): {"relation_type": "LOCATED_IN"},
             ("npc_goblin", "start_room", 0): {"relation_type": "LOCATED_IN"}
         }
         async def find_nodes(self, conditions: Dict[str, Any]) -> List[NodeID]:
             results = []
             for node_id, data in self._nodes.items():
                 match = True
                 for k, v in conditions.items():
                     if data.get(k) != v: match = False; break
                 if match: results.append(node_id)
             return results
         async def get_node(self, node_id: NodeID) -> Optional[NodeData]: return self._nodes.get(node_id)
         async def find_edges(self, conditions: Dict[str, Any]) -> List[EdgeID]:
             results = []
             u_match = conditions.get("u")
             v_match = conditions.get("v")
             data_conditions = {k: v for k, v in conditions.items() if k not in ["u", "v"]}
             for (u, v, k), data in self._edges.items():
                 if u_match is not None and u != u_match: continue
                 if v_match is not None and v != v_match: continue
                 match = True
                 if data_conditions:
                     if data is None: match = False
                     else:
                         for c_key, c_value in data_conditions.items():
                             if data.get(c_key) != c_value: match = False; break
                 if match: results.append((u, v, k))
             return results
         # Implement other methods as needed or leave as pass
         async def add_node(self, node_id: NodeID, data: Optional[NodeData] = None, **kwargs) -> None: pass
         async def update_node(self, node_id: NodeID, data: NodeData, **kwargs) -> None: pass
         async def remove_node(self, node_id: NodeID) -> None: pass
         async def has_node(self, node_id: NodeID) -> bool: return node_id in self._nodes
         async def add_edge(self, u: NodeID, v: NodeID, data: Optional[EdgeData] = None, **kwargs) -> Optional[EdgeID]: return None
         async def get_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> Optional[EdgeData]: return self._edges.get((u,v,key))
         async def update_edge(self, u: NodeID, v: NodeID, data: EdgeData, key: Optional[Any] = None, **kwargs) -> None: pass
         async def remove_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> None: pass
         async def has_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> bool: return (u,v,key) in self._edges
         async def get_neighbors(self, node_id: NodeID) -> List[NodeID]: return [v for u,v,k in self._edges if u == node_id]
         async def clear(self) -> None: self._nodes.clear(); self._edges.clear()
         async def close(self) -> None: logger.debug("MockKG closed.")

     class MockLLM(BaseLLMClient):
          async def generate(self, prompt: str, **kwargs) -> LLMResponse:
              logger.debug(f"MockLLM received prompt snippet: {prompt[:100]}...")
              # Simulate JSON response based on who is asking
              action = "WAIT"
              params = {}
              if "Gruk" in prompt:
                  action = "SPEAK"
                  params = {"message": "Grrr... don't touch chest!"}
              elif "Hero" in prompt:
                   action = "MOVE" # Placeholder
                   params = {"direction": "north"}

              response_text = json.dumps({
                  "reasoning": "Mock reasoning.",
                  "action": action,
                  "parameters": params
              })
              return LLMResponse(text=response_text, model_name="mock")
          async def close(self) -> None: logger.debug("MockLLM closed.")

     from context_engine.core.event_bus import EventBus
     from context_engine.config_loader import EngineSettings, PROJECT_ROOT # Import PROJECT_ROOT
     settings = EngineSettings()

     # --- Create dummy prompt template for test ---
     template_path = PROJECT_ROOT / "config/prompts"
     template_name = "agent_reasoning_simple.j2"
     template_path.mkdir(parents=True, exist_ok=True)
     if not (template_path / template_name).exists():
          logger.info(f"Creating dummy template: {template_path / template_name}")
          with open(template_path / template_name, "w") as f:
              # Create a minimal version of the template for the test
              f.write("Agent: {{ agent.name }}. Location: {{ location.name }}. Goals: {{ agent.goals | join(', ') }}. Respond in JSON.")
     # --- End template creation ---


     event_bus = EventBus()
     kg_client = MockKG()
     llm_client = MockLLM()
     await event_bus.start()

     agent_manager = AgentManager(settings, event_bus, kg_client, llm_client)
     if not agent_manager.prompt_manager: # Check if prompt manager failed
          logger.error("TEST FAILED: Prompt manager did not initialize.")
          return

     await agent_manager.start_manager()

     print("--- Finding agents after SCENARIO_LOADED event ---")
     await event_bus.publish("SCENARIO_LOADED", {"scenario_name": "mock_scenario"})
     await asyncio.sleep(0.1) # Give event bus time to process
     print(f"Agents found: {list(agent_manager.agents.keys())}")

     print("\n--- Testing agent update loop (Turn 1) ---")
     await agent_manager.update_agents(current_turn=1)
     print("\n--- Testing agent update loop (Turn 2) ---")
     await agent_manager.update_agents(current_turn=2)

     await agent_manager.stop_manager()
     await event_bus.stop()
     await llm_client.close()
     await kg_client.close() # Call close on mock KG


if __name__ == "__main__":
    import asyncio
    import json # Import json for MockLLM response
    asyncio.run(main())