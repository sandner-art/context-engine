# context_engine/core/event_bus.py

import asyncio
import logging
from typing import Optional, Any, Callable, Coroutine, Dict, List, Awaitable, Set

logger = logging.getLogger(__name__)

# --- Type Hinting ---
EventType = str
EventPayload = Any
# Callback for specific event type (receives payload only)
SpecificCallback = Callable[[EventPayload], Awaitable[None]]
# Callback for all event types (receives type and payload)
GenericCallback = Callable[[EventType, EventPayload], Awaitable[None]]

class EventBus:
    """
    A simple asynchronous event bus using asyncio Queues.
    Allows subscribing to specific event types or all events.
    """
    def __init__(self):
        # Using sets for subscribers to prevent duplicates automatically
        self._specific_subscribers: Dict[EventType, Set[SpecificCallback]] = {}
        self._generic_subscribers: Set[GenericCallback] = set()
        self._queue: asyncio.Queue = asyncio.Queue()
        self._task: Optional[asyncio.Task] = None
        logger.info("Event Bus initialized.")

    async def subscribe(self, event_type: EventType, callback: SpecificCallback):
        """Register a callback coroutine for a specific event type."""
        if not asyncio.iscoroutinefunction(callback):
             logger.error(f"Callback for {event_type} is not an async function: {callback.__name__}")
             return # Or raise TypeError

        # Use setdefault to create set if key doesn't exist, then add callback
        self._specific_subscribers.setdefault(event_type, set()).add(callback)
        logger.debug(f"Callback {callback.__name__} subscribed to specific event type '{event_type}'")

    async def subscribe_all(self, callback: GenericCallback):
        """Register a callback coroutine that receives all events (with type)."""
        if not asyncio.iscoroutinefunction(callback):
             logger.error(f"Generic callback is not an async function: {callback.__name__}")
             return # Or raise TypeError

        if callback not in self._generic_subscribers:
            self._generic_subscribers.add(callback)
            logger.debug(f"Generic callback {callback.__name__} subscribed to all events.")
        else:
            logger.warning(f"Generic callback {callback.__name__} already subscribed.")

    async def unsubscribe(self, event_type: EventType, callback: SpecificCallback):
        """Unregister a specific callback for a specific event type."""
        if event_type in self._specific_subscribers:
            # Use discard() which doesn't raise error if callback not found
            self._specific_subscribers[event_type].discard(callback)
            logger.debug(f"Attempted unsubscribe for callback {callback.__name__} from specific event type '{event_type}'")
            # Clean up empty sets
            if not self._specific_subscribers[event_type]:
                del self._specific_subscribers[event_type]
        else:
             logger.warning(f"Cannot unsubscribe specific callback {callback.__name__}: Event type '{event_type}' not found.")

    async def unsubscribe_all(self, callback: GenericCallback):
        """Unregister a generic callback."""
        if callback in self._generic_subscribers:
            self._generic_subscribers.discard(callback)
            logger.debug(f"Generic callback {callback.__name__} unsubscribed from all events.")
        else:
            logger.warning(f"Generic callback {callback.__name__} not found for unsubscribe_all.")

    async def publish(self, event_type: EventType, payload: EventPayload = None):
        """Publish an event (type, payload) to the internal queue."""
        # Ensure payload is reasonably safe (or add serialization here if needed later)
        logger.debug(f"Publishing event '{event_type}' with payload: {payload}")
        await self._queue.put((event_type, payload))

    async def _process_events(self):
        """Continuously process events from the queue and notify subscribers."""
        logger.info("Event bus processing loop starting...")
        while True:
            try:
                # Wait for an event from the queue
                event_type, payload = await self._queue.get()
                logger.debug(f"Processing event '{event_type}'...")

                # Create tasks for all relevant handlers
                tasks = []

                # Notify specific subscribers
                if event_type in self._specific_subscribers:
                    # Iterate over copy of set in case of modification during await
                    for callback in list(self._specific_subscribers[event_type]):
                        tasks.append(asyncio.create_task(callback(payload))) # Pass only payload

                # Notify generic subscribers
                # Iterate over copy of set
                for callback in list(self._generic_subscribers):
                    tasks.append(asyncio.create_task(callback(event_type, payload))) # Pass type AND payload

                # Execute handlers concurrently
                if tasks:
                    # gather will wait for all tasks, return_exceptions catches individual handler errors
                    results = await asyncio.gather(*tasks, return_exceptions=True)
                    # Log any exceptions from handlers
                    for i, result in enumerate(results):
                         if isinstance(result, Exception):
                              # Difficult to map back to exact callback easily here without more tracking
                              logger.error(f"Exception occurred in an event handler for '{event_type}': {result}", exc_info=result)

                self._queue.task_done() # Mark item processed from queue
                logger.debug(f"Finished processing handlers for event '{event_type}'.")

            except asyncio.CancelledError:
                # Expected way to stop the loop
                logger.info("Event bus processing task cancelled.")
                break # Exit the while loop
            except Exception as e:
                # Catch unexpected errors in the loop itself (e.g., queue issues)
                logger.exception(f"Critical error in event bus processing loop for event ({event_type}): {e}")
                # Consider whether to continue or break on critical errors
                # If we continue, ensure task_done is called if appropriate
                # if not self._queue.empty() and not self._queue.get_nowait()[0] == event_type: # Risky check
                #      self._queue.task_done() # Avoid potential deadlock?

    async def start(self):
        """Start the event processing loop if not already running."""
        if self._task is None or self._task.done():
            logger.info("Starting event bus processing loop task...")
            self._task = asyncio.create_task(self._process_events())
            # Add short sleep to allow task to start properly
            await asyncio.sleep(0.01)
        else:
            logger.warning("Event bus processing loop task already running or not cleaned up.")

    async def stop(self):
        """Stop the event processing loop gracefully."""
        task_to_stop = self._task # Reference task before potentially setting self._task to None
        if task_to_stop and not task_to_stop.done():
            logger.info("Stopping event bus processing loop task...")
            task_to_stop.cancel()
            try:
                # Wait for the task to finish cancelling
                await asyncio.wait_for(task_to_stop, timeout=2.0)
            except asyncio.CancelledError:
                logger.info("Event bus processing loop task successfully cancelled.")
            except asyncio.TimeoutError:
                logger.warning("Event bus processing loop task did not stop within timeout.")
            except Exception as e:
                logger.error(f"Error awaiting cancelled event bus task: {e}", exc_info=True)
        else:
             logger.info("Event bus processing loop task not running or already stopped.")
        self._task = None # Ensure task reference is cleared


# Example usage (for testing this file directly)
async def _test_specific_subscriber(payload: Any):
    logger.info(f"Specific Subscriber received: {payload}")
    await asyncio.sleep(0.1)

async def _test_generic_subscriber(event_type: EventType, payload: Any):
     logger.info(f"Generic Subscriber received Type='{event_type}', Payload={payload}")
     await asyncio.sleep(0.05)

async def main():
    logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    bus = EventBus()
    await bus.start()

    await bus.subscribe("TEST_EVENT", _test_specific_subscriber)
    await bus.subscribe_all(_test_generic_subscriber)
    await bus.subscribe("OTHER_EVENT", _test_specific_subscriber) # Subscribe specific for OTHER

    await bus.publish("TEST_EVENT", {"data": 1})
    await bus.publish("OTHER_EVENT", "hello")
    await bus.publish("UNSUBBED_EVENT", ["list", "data"])

    await asyncio.sleep(0.5) # Allow events to process

    await bus.unsubscribe("TEST_EVENT", _test_specific_subscriber)
    await bus.unsubscribe_all(_test_generic_subscriber)

    logger.info("--- Publishing after unsubscribe ---")
    await bus.publish("TEST_EVENT", {"data": 2}) # Should only be handled by generic (if it wasn't unsubbed)
    await bus.publish("OTHER_EVENT", "world") # Should only be handled by specific

    await asyncio.sleep(0.5)

    await bus.stop()

if __name__ == "__main__":
     asyncio.run(main())