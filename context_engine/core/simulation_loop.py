# context_engine/core/simulation_loop.py

import asyncio
import logging
from context_engine.config_loader import EngineSettings
from .event_bus import EventBus # Import EventBus
from context_engine.agents.agent_manager import AgentManager # Import AgentManager
from typing import Optional, Any, Callable, Coroutine, Dict, List

logger = logging.getLogger(__name__)

class SimulationLoop:
    """
    Manages the progression of game time or turns and triggers agent updates.
    """
    # Add AgentManager and EventBus back to init
    def __init__(
        self,
        settings: EngineSettings,
        event_bus: EventBus,
        agent_manager: AgentManager
    ):
        self.settings = settings
        self.event_bus = event_bus
        self.agent_manager = agent_manager
        self._is_running = False
        self._task: Optional[asyncio.Task] = None
        self._current_turn = 0
        # Example: Time step in seconds if using real-time simulation
        self._time_step = settings.simulation_time_step if hasattr(settings, 'simulation_time_step') else 1.0 # Get from settings or default

        logger.info("Simulation Loop initialized.")


    async def _run_loop(self):
        """The main loop logic."""
        logger.info("Simulation loop starting.")
        while self._is_running:
            loop_start_time = asyncio.get_event_loop().time()

            # 1. Advance Time/Turn
            self._current_turn += 1
            logger.debug(f"--- Simulation Turn {self._current_turn} Start ---")

            # 2. Publish Time Event (Uncommented)
            await self.event_bus.publish("TURN_START", {"turn": self._current_turn})
            await self.event_bus.publish("TIME_UPDATE", {"turn": self._current_turn, "timestamp": loop_start_time})

            # 3. Trigger Agent Updates (Uncommented)
            logger.debug("Triggering agent updates...")
            await self.agent_manager.update_agents(self._current_turn) # Pass current turn

            # 4. Publish End Turn Event (Uncommented)
            await self.event_bus.publish("TURN_END", {"turn": self._current_turn})

            logger.debug(f"--- Simulation Turn {self._current_turn} End ---")

            # 5. Wait for next step (controls loop speed)
            loop_end_time = asyncio.get_event_loop().time()
            elapsed_time = loop_end_time - loop_start_time
            sleep_duration = max(0, self._time_step - elapsed_time)
            if sleep_duration == 0:
                logger.warning(f"Loop execution ({elapsed_time:.3f}s) exceeded time step ({self._time_step:.3f}s).")
            try:
                # Use asyncio.sleep which handles cancellation gracefully
                await asyncio.sleep(sleep_duration)
            except asyncio.CancelledError:
                 logger.info("Simulation loop sleep interrupted by cancellation.")
                 break # Exit loop immediately on cancellation


    async def run(self):
        """Start the simulation loop as an asyncio task."""
        if self._is_running:
            logger.warning("Simulation loop is already running.")
            return
        if self._task is None or self._task.done():
            self._is_running = True
            self._task = asyncio.create_task(self._run_loop())
            logger.info(f"Simulation loop started (Task: {self._task.get_name()}).") # Log task name
        else:
             logger.warning("Simulation loop task exists but wasn't cleaned up properly?")


    async def stop(self):
        """Stop the simulation loop gracefully."""
        if not self._is_running:
            logger.info("Simulation loop is not running or already stopped.") # Changed warning to info
            return
        if self._task and not self._task.done():
            task_name = self._task.get_name() # Get name before cancellation
            logger.info(f"Stopping simulation loop (Task: {task_name})...")
            self._is_running = False # Signal loop to stop BEFORE cancelling
            self._task.cancel() # Cancel the task
            try:
                await self._task # Wait for the task to acknowledge cancellation
            except asyncio.CancelledError:
                logger.info(f"Simulation loop task {task_name} cancelled successfully.") # Expected
            except Exception as e:
                 logger.exception(f"Unexpected error waiting for simulation loop task {task_name} to stop: {e}")
        else:
             logger.warning("Simulation loop stop called but no active task found.")
        self._task = None
        self._is_running = False # Ensure flag is false


    async def tick(self):
        """Manually execute one turn (for testing or API control)."""
        if self._is_running:
             logger.warning("Cannot tick manually while loop is running.")
             return

        self._current_turn += 1
        logger.info(f"--- Manual Tick: Turn {self._current_turn} Start ---")
        loop_start_time = asyncio.get_event_loop().time()

        # Publish events and update agents, similar to _run_loop
        await self.event_bus.publish("TURN_START", {"turn": self._current_turn})
        await self.event_bus.publish("TIME_UPDATE", {"turn": self._current_turn, "timestamp": loop_start_time})

        logger.debug("Triggering agent updates (manual tick)...")
        await self.agent_manager.update_agents(self._current_turn)

        await self.event_bus.publish("TURN_END", {"turn": self._current_turn})

        logger.info(f"--- Manual Tick: Turn {self._current_turn} End ---")