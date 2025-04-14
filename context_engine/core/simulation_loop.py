# context_engine/core/simulation_loop.py

import asyncio
import logging
from context_engine.config_loader import EngineSettings
# from .event_bus import EventBus
# from context_engine.agents.agent_manager import AgentManager
from typing import Optional, Any, Callable, Coroutine, Dict, List

logger = logging.getLogger(__name__)

class SimulationLoop:
    """
    Manages the progression of game time or turns and triggers agent updates.
    """
    # def __init__(self, settings: EngineSettings, event_bus: EventBus, agent_manager: AgentManager):
    def __init__(self, settings: EngineSettings): # Simplified init for now
        self.settings = settings
        # self.event_bus = event_bus
        # self.agent_manager = agent_manager
        self._is_running = False
        self._task: Optional[asyncio.Task] = None
        self._current_turn = 0
        # Example: Time step in seconds if using real-time simulation
        self._time_step = 1.0 # e.g., 1 second per loop iteration

        logger.info("Simulation Loop initialized.")


    async def _run_loop(self):
        """The main loop logic."""
        logger.info("Simulation loop starting.")
        while self._is_running:
            loop_start_time = asyncio.get_event_loop().time()

            # 1. Advance Time/Turn
            self._current_turn += 1
            logger.debug(f"--- Simulation Turn {self._current_turn} Start ---")

            # 2. Publish Time Event (example)
            # await self.event_bus.publish("TURN_START", {"turn": self._current_turn})
            # await self.event_bus.publish("TIME_UPDATE", {"turn": self._current_turn, "timestamp": loop_start_time})

            # 3. Trigger Agent Updates (placeholder)
            # logger.debug("Triggering agent updates...")
            # await self.agent_manager.update_agents(self._current_turn) # Or pass time delta

            # 4. Publish End Turn Event (example)
            # await self.event_bus.publish("TURN_END", {"turn": self._current_turn})

            logger.debug(f"--- Simulation Turn {self._current_turn} End ---")

            # 5. Wait for next step (controls loop speed)
            loop_end_time = asyncio.get_event_loop().time()
            elapsed_time = loop_end_time - loop_start_time
            sleep_duration = max(0, self._time_step - elapsed_time)
            if sleep_duration == 0:
                logger.warning(f"Loop execution ({elapsed_time:.3f}s) exceeded time step ({self._time_step}s).")
            await asyncio.sleep(sleep_duration)


    async def run(self):
        """Start the simulation loop as an asyncio task."""
        if self._is_running:
            logger.warning("Simulation loop is already running.")
            return
        if self._task is None or self._task.done():
            self._is_running = True
            self._task = asyncio.create_task(self._run_loop())
        else:
             logger.warning("Simulation loop task exists but wasn't cleaned up properly?")


    async def stop(self):
        """Stop the simulation loop gracefully."""
        if not self._is_running:
            logger.warning("Simulation loop is not running.")
            return
        if self._task and not self._task.done():
            logger.info("Stopping simulation loop...")
            self._is_running = False # Signal loop to stop
            self._task.cancel() # Cancel the task
            try:
                await self._task # Allow cancellation
            except asyncio.CancelledError:
                pass # Expected
            logger.info("Simulation loop stopped.")
        self._task = None

    async def tick(self):
        """Manually execute one turn (for testing)."""
        if self._is_running:
             logger.warning("Cannot tick manually while loop is running.")
             return
        self._current_turn += 1
        logger.info(f"--- Manual Tick: Turn {self._current_turn} ---")
        # await self.event_bus.publish("TURN_START", {"turn": self._current_turn})
        # await self.agent_manager.update_agents(self._current_turn)
        # await self.event_bus.publish("TURN_END", {"turn": self._current_turn})
        logger.info(f"--- Manual Tick Complete ---")


# Example usage (for testing this file directly)
async def main():
    logging.basicConfig(level=logging.DEBUG)
    # Mock settings for testing
    settings = EngineSettings() # Loads defaults/env vars
    loop = SimulationLoop(settings)

    print("Running loop for a few seconds...")
    await loop.run()
    await asyncio.sleep(3.5) # Let it run ~3 turns
    await loop.stop()

    print("\nRunning manual ticks...")
    await loop.tick()
    await loop.tick()

if __name__ == "__main__":
    asyncio.run(main())