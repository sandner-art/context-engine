# context_engine/agents/agent_manager.py

import logging
import asyncio
import json # <<<< FIXED: Added json import
from typing import Dict, List, Optional, Any

# Import necessary components
from context_engine.config_loader import EngineSettings, PROJECT_ROOT # Added PROJECT_ROOT
from context_engine.core.event_bus import EventBus
from context_engine.kg.base import BaseKnowledgeGraph, NodeID, EdgeID, NodeData, EdgeData
from context_engine.llm.base import BaseLLMClient, LLMResponse
from context_engine.llm.prompt_manager import PromptManager
from .base_agent import BaseAgent
from .perception import perceive_simple_context
from .planning import plan_action_simple, PlannedAction, FALLBACK_ACTION
from context_engine.simulation.actions import ACTION_DISPATCHER

logger = logging.getLogger(__name__)

class AgentManager:
    """
    Manages agents within the simulation. Finds agents, orchestrates updates.
    """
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
        self.prompt_manager: Optional[PromptManager] = None
        try:
            if settings.prompt_template_dir.is_dir():
                self.prompt_manager = PromptManager(settings.prompt_template_dir)
            else:
                 logger.error(f"Prompt template directory not found: {settings.prompt_template_dir}")
                 raise FileNotFoundError(f"Prompt template directory not found: {settings.prompt_template_dir}")
        except Exception as e:
            logger.exception(f"Failed to initialize PromptManager: {e}")
            raise RuntimeError("AgentManager cannot function without PromptManager.") from e
        logger.info("AgentManager initialized.")

    async def find_and_register_agents(self, agent_type: str = "Character") -> None:
        """Queries KG for agent nodes and registers them."""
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
            logger.exception(f"Error finding/registering agents: {e}")

    async def find_and_register_agents_handler(self, payload: dict):
         """Event handler for SCENARIO_LOADED."""
         scenario_name = payload.get("scenario_name", "unknown")
         success = payload.get("success", False)
         if success:
             logger.info(f"SCENARIO_LOADED event received for '{scenario_name}', finding agents...")
             await self.find_and_register_agents()
         else:
              logger.warning(f"SCENARIO_LOADED '{scenario_name}' failed. Skipping agent registration.")

    async def update_agents(self, current_turn: int):
         """Orchestrates the Perception -> Planning -> Execution cycle for all agents."""
         if not self.agents: return
         if not self.prompt_manager: logger.error("PromptManager unavailable. Cannot update agents."); return

         logger.info(f"--- Updating {len(self.agents)} Agents: Turn {current_turn} ---")
         update_tasks = [
             asyncio.create_task(self._update_single_agent(agent_id, current_turn))
             for agent_id in self.agents.keys() # Iterate safely
         ]
         if update_tasks: await asyncio.gather(*update_tasks)
         logger.info(f"--- Finished Agent Updates: Turn {current_turn} ---")

    async def _update_single_agent(self, agent_id: NodeID, current_turn: int):
        """P -> P -> E cycle for one agent."""
        logger.debug(f"Starting update for agent: {agent_id} (Turn: {current_turn})")
        planned_action: PlannedAction = FALLBACK_ACTION
        try:
            if not self.prompt_manager: raise RuntimeError("PromptManager missing")
            perceived_context = await perceive_simple_context(self.kg_client, agent_id)
            if not perceived_context:
                logger.warning(f"Agent {agent_id} perception failed. Agent will WAIT.")
            else:
                planned_action = await plan_action_simple(
                    self.settings, self.llm_client, self.prompt_manager,
                    agent_id, perceived_context
                )
                if planned_action is None: planned_action = FALLBACK_ACTION
                logger.info(f"Agent {agent_id} planned action: {planned_action}")
            await self.execute_action(agent_id, planned_action)
        except Exception as e:
             logger.exception(f"Error during update cycle for agent {agent_id} (Turn {current_turn}): {e}")
             try:
                 logger.info(f"Executing fallback WAIT action for agent {agent_id} due to error.")
                 await self.execute_action(agent_id, FALLBACK_ACTION)
             except Exception as fallback_e: logger.exception(f"Error executing fallback WAIT for agent {agent_id}: {fallback_e}")

    async def execute_action(self, agent_id: NodeID, action: PlannedAction):
        """Looks up and executes the planned action function."""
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
                await self.event_bus.publish("AGENT_ACTION_FAILED", {"agent_id": agent_id, "action_type": action.action_type, "parameters": action.parameters, "success": False, "error": f"Execution Error: {e}"})
        else:
            logger.warning(f"Agent '{agent_id}' planned unknown action type '{action.action_type}'. Performing WAIT instead.")
            try:
                await ACTION_DISPATCHER["WAIT"](kg=self.kg_client, event_bus=self.event_bus, agent_id=agent_id, parameters={})
            except Exception as fallback_e: logger.exception(f"Error executing fallback WAIT for unknown action for agent {agent_id}: {fallback_e}")

    async def start_manager(self):
         """Starts background tasks, like subscribing to events."""
         if not self.event_bus: logger.error("Cannot start AgentManager: EventBus missing."); return
         logger.info("Starting AgentManager and subscribing to events...")
         try:
             await self.event_bus.subscribe("SCENARIO_LOADED", self.find_and_register_agents_handler)
             self._is_running = True
             logger.info("AgentManager started and subscribed.")
         except Exception as e: logger.exception(f"Failed to subscribe AgentManager to events: {e}"); self._is_running = False

    async def stop_manager(self):
         """Stops background tasks and unsubscribes from events."""
         logger.info("Stopping AgentManager...")
         if self.event_bus and getattr(self.event_bus, '_task', None) and not self.event_bus._task.done():
              try: await self.event_bus.unsubscribe("SCENARIO_LOADED", self.find_and_register_agents_handler)
              except Exception as e: logger.warning(f"Could not unsubscribe agent handler: {e}")
         else: logger.warning("EventBus not available/running during AgentManager stop.")
         self._is_running = False
         self.agents.clear()
         logger.info("AgentManager stopped.")


# --- Main block for testing AgentManager directly ---
# NOTE: This block only runs when executing: python -m context_engine.agents.agent_manager
if __name__ == "__main__":
    # Ensure all necessary imports for this block are present
    import asyncio
    import json # Needed for MockLLM
    from context_engine.core.event_bus import EventBus
    from context_engine.config_loader import EngineSettings, PROJECT_ROOT # Needed for paths/settings
    from pathlib import Path # Import Path for template check

    async def main(): # <<< ALL test logic MUST be inside this async function >>>
        logging.basicConfig(level=logging.DEBUG)

        # Define Mocks (ensure methods match Base classes and cover executed paths)
        class MockKG(BaseKnowledgeGraph): # Defined inside async main
            _nodes = { "player": {"name": "Hero", "hp": 100, "type": "Character", "goals": ["Explore"], "current_state": "idle", "mood": "curious"}, "npc_goblin": {"name": "Gruk", "hp": 25, "type": "Character", "goals": ["Guard chest"], "current_state": "idle", "mood": "grumpy"}, "start_room": {"name": "Start Room", "description": "A room.", "type": "Location", "exits": {"north":"corridor_1"}}, "corridor_1": {"name": "Corridor", "description": "A corridor.", "type": "Location"} }
            _edges = { ("player", "start_room", 0): {"relation_type": "LOCATED_IN"}, ("npc_goblin", "start_room", 0): {"relation_type": "LOCATED_IN"} }
            # Implementations using logger.debug/info
            async def find_nodes(self, conditions: Dict[str, Any]) -> List[NodeID]: logger.debug(f"[MockKG] find_nodes: {conditions}"); results = [nid for nid, data in self._nodes.items() if all(data.get(k) == v for k,v in conditions.items())]; return results
            async def get_node(self, node_id: NodeID) -> Optional[NodeData]: logger.debug(f"[MockKG] get_node: {node_id}"); return self._nodes.get(node_id)
            async def find_edges(self, conditions: Dict[str, Any]) -> List[EdgeID]: logger.debug(f"[MockKG] find_edges: {conditions}"); u_match=conditions.get("u"); v_match=conditions.get("v"); data_conds={k:v for k,v in conditions.items() if k not in ['u','v']}; results=[(u,v,k) for (u,v,k),d in self._edges.items() if (u_match is None or u==u_match) and (v_match is None or v==v_match) and all(d.get(dk)==dv for dk,dv in data_conds.items())]; return results
            async def update_node(self, node_id: NodeID, data: NodeData, **kwargs) -> None: logger.info(f"[MockKG] update_node: {node_id} with {data}"); node = self._nodes.get(node_id); node.update(data) if node else None
            async def remove_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> None: edge_key = (u, v, key if key is not None else 0); logger.info(f"[MockKG] remove_edge: {edge_key}"); self._edges.pop(edge_key, None)
            async def add_edge(self, u: NodeID, v: NodeID, data: Optional[EdgeData] = None, **kwargs) -> Optional[EdgeID]: logger.info(f"[MockKG] add_edge: ({u},{v}) with {data}"); keys = [k for ku,kv,k in self._edges if ku==u and kv==v]; new_key = max(keys + [-1]) + 1; edge_key=(u,v,new_key); self._edges[edge_key]=data or {}; self._edges[edge_key].update(kwargs); return edge_key
            async def has_node(self, node_id: NodeID) -> bool: return node_id in self._nodes
            # --- FIXED Stubs for other methods ---
            async def add_node(self, node_id: NodeID, data: Optional[NodeData] = None, **kwargs) -> None: # Full method definition
                if node_id not in self._nodes:
                    self._nodes[node_id] = data or {}
                    self._nodes[node_id].update(kwargs)
                    logger.debug(f"[MockKG] Stub add_node: {node_id}")
                else:
                    logger.debug(f"[MockKG] Stub add_node: Node {node_id} already exists")
            async def get_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> Optional[EdgeData]: return self._edges.get((u, v, key if key is not None else 0))
            async def update_edge(self, u: NodeID, v: NodeID, data: EdgeData, key: Optional[Any] = None, **kwargs) -> None: logger.debug(f"[MockKG] Stub update_edge: ({u},{v},{key})"); pass
            async def has_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> bool: return (u, v, key if key is not None else 0) in self._edges
            async def get_neighbors(self, node_id: NodeID) -> List[NodeID]: return [v for u,v,k in self._edges if u == node_id]
            async def remove_node(self, node_id: NodeID) -> None: logger.debug(f"[MockKG] Stub remove_node: {node_id}"); pass
            async def clear(self) -> None: logger.debug("[MockKG] Stub clear"); pass
            async def close(self) -> None: logger.debug("MockKG closed.")

        class MockLLM(BaseLLMClient): # Defined inside async main
            async def generate(self, prompt: str, **kwargs) -> LLMResponse: # Correct type hint usage
                logger.debug(f"[MockLLM] prompt: {prompt[:100]}...")
                action = "WAIT"
                params = {}
                reasoning = "Default mock reasoning."
                if "Gruk" in prompt:
                    action = "SPEAK"
                    params = {"message": "Grrr!"}
                    reasoning = "Gruk is grumpy."
                elif "Hero" in prompt:
                    action = "MOVE"
                    params = {"direction": "north"}
                    reasoning = "Hero wants to explore."
                response_text = json.dumps({ # Use json import
                    "reasoning": reasoning, "action": action, "parameters": params
                })
                return LLMResponse(text=response_text, model_name="mock") # Use imported LLMResponse
            async def close(self) -> None: logger.debug("MockLLM closed.")


        settings = EngineSettings() # Defined inside async main

        # Ensure prompt template exists for test
        template_path = PROJECT_ROOT / "config/prompts"
        template_name = "agent_reasoning_simple.j2"
        template_path.mkdir(parents=True, exist_ok=True)
        if not (template_path / template_name).exists():
             logger.info(f"Creating dummy template: {template_path / template_name}")
             dummy_template = """
             Agent: {{ agent.name | default(agent.node_id) }}. Goals: {{ agent.goals | default([]) | join(', ') }}. Respond JSON.
             """ # Simplified dummy template
             with open(template_path / template_name, "w") as f: f.write(dummy_template)


        # Initialize components inside async main
        event_bus = EventBus()
        kg_client = MockKG()
        llm_client = MockLLM()
        await event_bus.start()

        agent_manager: Optional[AgentManager] = None # Define scope
        test_success = True
        try:
            agent_manager = AgentManager(settings, event_bus, kg_client, llm_client)
            if not agent_manager.prompt_manager:
                 logger.error("TEST FAILED: Prompt manager did not initialize.")
                 test_success = False
            else:
                await agent_manager.start_manager()

                print("--- Simulating SCENARIO_LOADED ---")
                await event_bus.publish("SCENARIO_LOADED", {"scenario_name": "mock", "success": True}) # Publish success
                await asyncio.sleep(0.1) # Allow event processing
                print(f"Agents found: {list(agent_manager.agents.keys())}")
                # assert "player" in agent_manager.agents and "npc_goblin" in agent_manager.agents # Assertion for clarity

                print("\n--- Testing agent update loop (Turn 1) ---")
                await agent_manager.update_agents(current_turn=1)

                print("\n--- Testing agent update loop (Turn 2) ---")
                await agent_manager.update_agents(current_turn=2)

        except Exception as test_e:
             logger.exception(f"Error during agent manager test execution: {test_e}")
             test_success = False
        finally:
             # Cleanup components
             if agent_manager: await agent_manager.stop_manager()
             if event_bus: await event_bus.stop()
             if llm_client: await llm_client.close()
             if kg_client: await kg_client.close()
             print(f"\n--- Test Complete (Success: {test_success}) ---")


    # This remains at the top level of the file
    asyncio.run(main()) # Runs the async main function