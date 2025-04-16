# context_engine/core/event_bus.py

import asyncio
import logging
from typing import Optional, Any, Callable, Coroutine, Dict, List, Awaitable

logger = logging.getLogger(__name__)

EventType = str
EventPayload = Any
SpecificCallback = Callable[[EventPayload], Awaitable[None]]
GenericCallback = Callable[[EventType, EventPayload], Awaitable[None]]

class EventBus:
    """ Event bus supporting specific and generic (all) subscriptions. """
    def __init__(self):
        self._subscribers: Dict[EventType, List[SpecificCallback]] = {}
        self._generic_subscribers: List[GenericCallback] = [] # Keep track of generic subs
        self._queue: asyncio.Queue = asyncio.Queue()
        self._task: Optional[asyncio.Task] = None
        logger.info("Event Bus initialized.")

    async def subscribe(self, event_type: EventType, callback: SpecificCallback):
        """ Register a callback for a specific event type. """
        if not asyncio.iscoroutinefunction(callback):
             logger.error(f"Callback for {event_type} is not async: {callback.__name__}")
             return
        self._subscribers.setdefault(event_type, []).append(callback)
        # Avoid duplicates if needed by checking `if callback not in ...`
        logger.debug(f"Callback {callback.__name__} subscribed to specific event '{event_type}'")

    async def subscribe_all(self, callback: GenericCallback):
        """ Register a callback that receives all events (type, payload). """
        if not asyncio.iscoroutinefunction(callback):
             logger.error(f"Generic callback is not async: {callback.__name__}")
             return
        if callback not in self._generic_subscribers:
            self._generic_subscribers.append(callback)
            logger.debug(f"Generic callback {callback.__name__} subscribed to all events.")
        else:
            logger.warning(f"Generic callback {callback.__name__} already subscribed.")

    async def unsubscribe(self, event_type: EventType, callback: SpecificCallback):
        """ Unregister a specific callback for a specific event type. """
        if event_type in self._subscribers and callback in self._subscribers[event_type]:
            self._subscribers[event_type].remove(callback)
            logger.debug(f"Callback {callback.__name__} unsubscribed from '{event_type}'")
            if not self._subscribers[event_type]: del self._subscribers[event_type]
        else:
            logger.warning(f"Specific callback {callback.__name__} not found for '{event_type}'.")

    async def unsubscribe_all(self, callback: GenericCallback):
        """ Unregister a generic callback. """
        if callback in self._generic_subscribers:
            self._generic_subscribers.remove(callback)
            logger.debug(f"Generic callback {callback.__name__} unsubscribed from all.")
        else:
            logger.warning(f"Generic callback {callback.__name__} not found.")

    async def publish(self, event_type: EventType, payload: EventPayload = None):
        """ Publish an event (type, payload) to the queue. """
        logger.debug(f"Publishing event '{event_type}' with payload: {payload}")
        await self._queue.put((event_type, payload))

    async def _process_events(self):
        """ Process events from queue and notify subscribers. """
        while True:
            try:
                event_type, payload = await self._queue.get()
                logger.debug(f"Processing event '{event_type}'...")
                tasks = []
                # Notify specific subscribers
                if event_type in self._subscribers:
                    for callback in self._subscribers[event_type]:
                        tasks.append(asyncio.create_task(callback(payload)))
                # Notify generic subscribers
                # Iterate over a copy in case list is modified during iteration
                for callback in list(self._generic_subscribers):
                    tasks.append(asyncio.create_task(callback(event_type, payload)))

                if tasks:
                    results = await asyncio.gather(*tasks, return_exceptions=True)
                    # Log any exceptions from handlers
                    for i, result in enumerate(results):
                         if isinstance(result, Exception):
                              # Find corresponding task/callback for better logging? Difficult.
                              logger.error(f"Exception in event handler task: {result}", exc_info=result)

                self._queue.task_done()
                logger.debug(f"Finished processing handlers for event '{event_type}'.")
            except asyncio.CancelledError:
                logger.info("Event processing task cancelled.")
                break
            except Exception as e:
                logger.exception(f"Error in event processing loop for event ({event_type}): {e}")

    async def start(self):
        """ Start the event processing loop. """
        if self._task is None or self._task.done():
            logger.info("Starting event bus processing loop...")
            self._task = asyncio.create_task(self._process_events())
        else:
            logger.warning("Event bus processing loop already running.")

    async def stop(self):
        """ Stop the event processing loop gracefully. """
        # Unsubscribe listeners first? Optional, depends on task cancellation handling.
        # Stop task
        if self._task and not self._task.done():
            logger.info("Stopping event bus processing loop...")
            self._task.cancel()
            try: await self._task
            except asyncio.CancelledError: pass
            logger.info("Event bus processing loop stopped.")
        else: logger.info("Event bus processing loop not running or already stopped.")
        self._task = None
        # Clear subscribers on stop? Or allow re-start with same subs? Let's clear.
        # self._subscribers.clear()
        # self._generic_subscribers.clear()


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