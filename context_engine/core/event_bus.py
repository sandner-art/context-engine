# context_engine/core/event_bus.py

import asyncio
import logging
from typing import Optional, Any, Callable, Coroutine, Dict, List

logger = logging.getLogger(__name__)

# Simple Event Type (can be expanded later)
EventType = str
EventPayload = Any

class EventBus:
    """
    A simple asynchronous event bus using asyncio Queues.
    Allows different components to subscribe to event types and publish events.
    """
    def __init__(self):
        self._subscribers: Dict[EventType, List[Callable[[EventPayload], Coroutine]]] = {}
        self._queue: asyncio.Queue = asyncio.Queue()
        self._task: Optional[asyncio.Task] = None
        logger.info("Event Bus initialized.")

    async def subscribe(self, event_type: EventType, callback: Callable[[EventPayload], Coroutine]):
        """Register a callback coroutine for a specific event type."""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        if callback not in self._subscribers[event_type]:
            self._subscribers[event_type].append(callback)
            logger.debug(f"Callback {callback.__name__} subscribed to event type '{event_type}'")
        else:
            logger.warning(f"Callback {callback.__name__} already subscribed to event type '{event_type}'")

    async def unsubscribe(self, event_type: EventType, callback: Callable[[EventPayload], Coroutine]):
        """Unregister a callback coroutine for a specific event type."""
        if event_type in self._subscribers and callback in self._subscribers[event_type]:
            self._subscribers[event_type].remove(callback)
            logger.debug(f"Callback {callback.__name__} unsubscribed from event type '{event_type}'")
            if not self._subscribers[event_type]:
                del self._subscribers[event_type] # Clean up empty lists
        else:
             logger.warning(f"Callback {callback.__name__} not found for event type '{event_type}' or event type doesn't exist.")


    async def publish(self, event_type: EventType, payload: EventPayload = None):
        """Publish an event to the queue."""
        logger.debug(f"Publishing event '{event_type}' with payload: {payload}")
        await self._queue.put((event_type, payload))

    async def _process_events(self):
        """Continuously process events from the queue."""
        while True:
            try:
                event_type, payload = await self._queue.get()
                logger.debug(f"Processing event '{event_type}'...")
                if event_type in self._subscribers:
                    # Execute all subscriber callbacks concurrently
                    tasks = [
                        asyncio.create_task(callback(payload))
                        for callback in self._subscribers[event_type]
                    ]
                    if tasks:
                         await asyncio.gather(*tasks) # Wait for all handlers of this event
                self._queue.task_done()
                logger.debug(f"Finished processing event '{event_type}'.")
            except asyncio.CancelledError:
                logger.info("Event processing task cancelled.")
                break
            except Exception as e:
                logger.exception(f"Error processing event ({event_type}, {payload}): {e}")
                # Optionally retry or handle specific errors

    async def start(self):
        """Start the event processing loop."""
        if self._task is None or self._task.done():
            logger.info("Starting event bus processing loop...")
            self._task = asyncio.create_task(self._process_events())
        else:
            logger.warning("Event bus processing loop already running.")

    async def stop(self):
        """Stop the event processing loop gracefully."""
        if self._task and not self._task.done():
            logger.info("Stopping event bus processing loop...")
            self._task.cancel()
            try:
                await self._task # Allow cancellation to propagate
            except asyncio.CancelledError:
                pass # Expected cancellation
            logger.info("Event bus processing loop stopped.")
        else:
             logger.info("Event bus processing loop not running or already stopped.")
        self._task = None # Reset task

# Example usage (for testing this file directly)
async def _test_subscriber_1(payload: Any):
    print(f"Subscriber 1 received: {payload}")
    await asyncio.sleep(0.1) # Simulate work

async def _test_subscriber_2(payload: Any):
    print(f"Subscriber 2 received different event: {payload}")
    await asyncio.sleep(0.2) # Simulate work

async def main():
    logging.basicConfig(level=logging.DEBUG)
    bus = EventBus()
    await bus.start()

    # Subscribe callbacks
    await bus.subscribe("TEST_EVENT", _test_subscriber_1)
    await bus.subscribe("OTHER_EVENT", _test_subscriber_2)
    await bus.subscribe("TEST_EVENT", _test_subscriber_1) # Test duplicate subscribe warning

    # Publish events
    await bus.publish("TEST_EVENT", {"data": 123})
    await bus.publish("OTHER_EVENT", "hello world")
    await bus.publish("TEST_EVENT", {"data": 456})
    await bus.publish("UNHANDLED_EVENT", "this won't be processed")

    # Wait for queue to likely empty (simple approach for testing)
    await asyncio.sleep(1)

    await bus.unsubscribe("TEST_EVENT", _test_subscriber_1)
    await bus.unsubscribe("NON_EXISTENT", _test_subscriber_1) # Test unsubscribe warning

    await bus.stop()

if __name__ == "__main__":
     asyncio.run(main())