# context_engine/api/endpoints/streaming.py
import logging
import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from typing import Any, Optional

# Import the global WebSocketManager instance
from ..websocket_manager import websocket_manager

# Import EventBus and dependency provider
from ...core.event_bus import EventBus
from ..dependencies import get_engine_dependency # Engine provides EventBus

logger = logging.getLogger(__name__)
router = APIRouter()

# --- Event Handler Task ---
# This task will listen to the engine's EventBus and broadcast messages
_event_listener_task: Optional[asyncio.Task] = None

async def event_bus_listener(event_bus: EventBus):
    """Listens to the event bus and broadcasts relevant messages."""
    # Define which events to forward to the UI
    # Use '*' to forward all events, or list specific event types
    events_to_forward = ["AGENT_ACTION_EXECUTED", "AGENT_SAID", "ENTITY_EXAMINED",
                         "ITEM_PICKED_UP", "ITEM_DROPPED", "CHEST_UNLOCKED",
                         "TURN_START", "TURN_END", "SCENARIO_LOADED"] # Add more as needed

    logger.info("Starting EventBus listener for WebSocket broadcasting...")
    # Create a queue specific for this listener task
    queue = asyncio.Queue()

    async def event_handler(payload: Any):
        # This coroutine is called by the EventBus subscription
        # It puts the received event onto our local queue
        # We extract the event type from the payload if necessary, or get it from subscribe_all
        # For simplicity, assume payload might contain type or use subscribe_all
        await queue.put(payload) # Put the raw payload (which might include type)

    # Subscribe to events using the handler
    # Option 1: Subscribe individually (if EventBus requires it)
    # for event_type in events_to_forward:
    #     await event_bus.subscribe(event_type, event_handler)
    # Option 2: Subscribe to all and filter later (if EventBus supports subscribe_all)
    # This requires modifying the EventBus class to pass the event_type *with* the payload
    # Let's assume for now we modify EventBus later if needed, or just forward listed events
    async def generic_handler_wrapper(event_type: str, payload: Any):
         # We need event_type here to filter
         if event_type in events_to_forward:
             await queue.put({"event_type": event_type, "payload": payload})

    await event_bus.subscribe_all(generic_handler_wrapper) # Assumes EventBus has subscribe_all
    logger.info(f"Subscribed WebSocket listener to EventBus events: {events_to_forward}")


    # Process events from the local queue and broadcast
    try:
        while True:
            event_data = await queue.get()
            logger.debug(f"WebSocket Listener received event: {event_data}")
            await websocket_manager.broadcast(event_data)
            queue.task_done()
    except asyncio.CancelledError:
        logger.info("WebSocket EventBus listener task cancelled.")
    except Exception as e:
         logger.exception(f"Error in WebSocket EventBus listener task: {e}")
    finally:
         # Unsubscribe when task stops (requires modification to EventBus or handler tracking)
         logger.info("WebSocket EventBus listener task stopped. Unsubscribing...")
         # await event_bus.unsubscribe_all(generic_handler_wrapper) # Assumes unsubscribe_all exists
         # Or unsubscribe individually if subscribed that way


async def start_event_listener(event_bus: EventBus):
    """Starts the event listener task if not already running."""
    global _event_listener_task
    if _event_listener_task is None or _event_listener_task.done():
        logger.info("Creating and starting WebSocket event listener task.")
        _event_listener_task = asyncio.create_task(event_bus_listener(event_bus))
    else:
        logger.info("WebSocket event listener task already running.")

async def stop_event_listener():
     """Stops the event listener task."""
     global _event_listener_task
     if _event_listener_task and not _event_listener_task.done():
          logger.info("Stopping WebSocket event listener task...")
          _event_listener_task.cancel()
          try:
              await _event_listener_task
          except asyncio.CancelledError:
              logger.info("WebSocket event listener task successfully cancelled.")
          _event_listener_task = None
     else:
          logger.info("WebSocket event listener task not running or already stopped.")


# --- WebSocket Endpoint ---
@router.websocket("/ws/events")
async def websocket_endpoint(websocket: WebSocket, engine = Depends(get_engine_dependency)):
    """WebSocket endpoint to stream engine events to the client."""
    try:
        # 1. Accept the connection FIRST
        await websocket.accept()
        logger.info(f"WebSocket accepted connection from: {websocket.client}")

        # 2. Add to the manager
        websocket_manager.active_connections.append(websocket) # Add directly for now
        logger.info(f"WebSocket connected and added to manager. Total: {len(websocket_manager.active_connections)}")

        # 3. Ensure the listener task is running (should be started by lifespan)
        # We rely on the lifespan manager to start the listener task.
        # Checking here is just for confirmation.
        global _event_listener_task
        if _event_listener_task is None or _event_listener_task.done():
             logger.warning("WebSocket endpoint connected, but event listener task is not running!")
             # Optionally try starting it again? Or just log?
             # await start_event_listener(engine.event_bus)

        # 4. Keep the connection alive - wait for disconnect
        while True:
            # Waiting for receive allows detecting disconnect immediately
            # Add a timeout? Maybe not needed if relying on disconnect exception.
            try:
                # Wait for client message (even if none expected) or disconnect
                data = await websocket.receive_text()
                logger.debug(f"WebSocket received unexpected text from {websocket.client}: {data}")
                # Handle client messages here if needed in the future
            except WebSocketDisconnect:
                 # Expected way to exit the loop
                 logger.info(f"WebSocket client {websocket.client} disconnected cleanly.")
                 break # Exit the loop
            except Exception as inner_e:
                 # Catch other potential errors during receive
                 logger.error(f"Error during WebSocket receive for {websocket.client}: {inner_e}", exc_info=True)
                 break # Exit loop on other errors too


    except Exception as e:
         # Catch errors during initial accept or other setup before the main loop
         logger.error(f"Error establishing WebSocket connection with {websocket.client}: {e}", exc_info=True)
         # Attempt to close if possible
         try: await websocket.close(code=1011)
         except: pass
    finally:
         # Always ensure disconnection from manager on exit
        logger.info(f"Cleaning up WebSocket connection for: {websocket.client}")
        websocket_manager.disconnect(websocket)