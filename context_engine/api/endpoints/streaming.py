# context_engine/api/endpoints/streaming.py

import logging
import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from typing import Any, Optional

# Import the global WebSocketManager instance
from ..websocket_manager import websocket_manager

# Import EventBus and dependency provider
from ...core.event_bus import EventBus, EventType, EventPayload, SpecificCallback # Import SpecificCallback for temp handler
from ..dependencies import get_engine_dependency # Engine provides EventBus

logger = logging.getLogger(__name__)
router = APIRouter()

# --- Event Handler Task ---
# This task will listen to the engine's EventBus and broadcast messages
_event_listener_task: Optional[asyncio.Task] = None

async def event_bus_listener(event_bus: EventBus):
    """Listens to the event bus and broadcasts relevant messages."""
    listener_task_name = asyncio.current_task().get_name() if asyncio.current_task() else "UnknownListenerTask"
    logger.info(f"STARTING EventBus listener task ({listener_task_name})...")
    queue: asyncio.Queue = asyncio.Queue()

    # --- Define Handler for specific event type (Temporary for testing) ---
    async def turn_start_handler(payload: EventPayload):
         """Specific handler for TURN_START, puts event onto queue."""
         try:
             logger.debug("Listener Handler: Queueing TURN_START")
             # Package consistently with event_type for downstream consumers
             await queue.put({"event_type": "TURN_START", "payload": payload})
         except Exception as handler_e:
             logger.error(f"Error putting event (TURN_START) onto WebSocket queue: {handler_e}", exc_info=True)
    # --- End Specific Handler ---

    # Subscribe the specific handler
    try:
        # --- TEMPORARY: Subscribe only to TURN_START ---
        await event_bus.subscribe("TURN_START", turn_start_handler)
        logger.info(f"Subscribed WebSocket listener TEMPORARILY to specific event 'TURN_START'.")
        # --- END TEMPORARY ---
    except Exception as sub_e:
         logger.error(f"Failed to subscribe WebSocket listener to event bus: {sub_e}", exc_info=True)
         return # Exit task if subscription fails

    # Process events from the local queue and broadcast
    try:
        while True:
            try:
                # Wait for an event from the queue
                event_data = await queue.get()
                logger.debug(f"Listener Task ({listener_task_name}): Dequeued event {event_data}")
                # Add try block around broadcast itself
                try:
                    await websocket_manager.broadcast(event_data)
                except Exception as broadcast_e:
                     # Log errors during the broadcast process
                     logger.error(f"Listener Task ({listener_task_name}): Error broadcasting WebSocket message: {broadcast_e}. Data: {event_data}", exc_info=True)
                finally:
                     # Always mark task done, even if broadcast failed for some clients
                     queue.task_done()
            except asyncio.CancelledError:
                logger.info(f"Listener Task ({listener_task_name}): Cancellation requested inside loop.")
                raise # Re-raise cancellation to exit the while loop
            except Exception as loop_e:
                 # Catch errors within the broadcast loop (e.g., from queue.get?)
                 logger.error(f"Listener Task ({listener_task_name}): Error during broadcast loop: {loop_e}", exc_info=True)
                 # Avoid tight loop on persistent error, wait a bit
                 await asyncio.sleep(1)

    except asyncio.CancelledError:
        # Log cancellation when caught outside the main while loop
        logger.info(f"Listener Task ({listener_task_name}): Cancelled.")
    except Exception as e:
         # Catch any other unexpected errors during setup/subscription
         logger.exception(f"FATAL Error in WebSocket EventBus listener task ({listener_task_name}): {e}")
    finally:
         # Cleanup on exit
         logger.info(f"STOPPING EventBus listener task ({listener_task_name}). Cleaning up subscriptions...")
         # Attempt to unsubscribe (adjust based on actual subscription method used)
         try:
             # Use the specific handler name used for subscription
             await event_bus.unsubscribe("TURN_START", turn_start_handler)
             logger.info("Successfully unsubscribed TURN_START handler.")
         except Exception as unsub_e:
             logger.error(f"Error unsubscribing WebSocket listener: {unsub_e}", exc_info=True)


async def start_event_listener(event_bus: EventBus):
    """Starts the event listener task if not already running."""
    global _event_listener_task
    if _event_listener_task is None or _event_listener_task.done():
        logger.info("Creating and starting WebSocket event listener task...")
        _event_listener_task = asyncio.create_task(event_bus_listener(event_bus), name="WebSocketEventListener") # Give task a name
        # Add a small delay to allow the task to start and potentially log init errors
        await asyncio.sleep(0.05)
        # Check if it crashed immediately after starting
        if _event_listener_task.done():
             logger.error("WebSocket event listener task terminated immediately after starting. Check logs for errors.")
             try:
                 # If the task finished due to an exception, .result() will raise it
                 _event_listener_task.result()
             except Exception as e:
                 logger.exception(f"Listener task startup exception: {e}")
             _event_listener_task = None # Clear reference to crashed task
    else:
        logger.info("WebSocket event listener task already running.")


async def stop_event_listener():
     """Stops the event listener task."""
     global _event_listener_task
     task_to_stop = _event_listener_task # Grab reference
     if task_to_stop and not task_to_stop.done():
          task_name = task_to_stop.get_name() # Get name for logging
          logger.info(f"Attempting to stop WebSocket event listener task ({task_name})...")
          task_to_stop.cancel()
          try:
              # Wait for the task to finish cancelling with a timeout
              await asyncio.wait_for(task_to_stop, timeout=2.0)
          except asyncio.CancelledError:
              # This is the expected outcome
              logger.info(f"WebSocket event listener task ({task_name}) successfully cancelled.")
          except asyncio.TimeoutError:
               logger.warning(f"WebSocket event listener task ({task_name}) did not stop within timeout.")
          except Exception as e:
               # Log any other errors during cancellation waiting
               logger.error(f"Error awaiting cancelled listener task ({task_name}): {e}", exc_info=True)
          # Clear the global reference ONLY if it's the task we tried to stop
          if _event_listener_task is task_to_stop:
                _event_listener_task = None
     else:
          logger.info("WebSocket event listener task not running or already stopped.")


# --- WebSocket Endpoint ---
@router.websocket("/ws/events")
async def websocket_endpoint(websocket: WebSocket, engine = Depends(get_engine_dependency)):
    """WebSocket endpoint to stream engine events to the client."""
    client_host = websocket.client.host if websocket.client else "unknown"
    client_port = websocket.client.port if websocket.client else "unknown"
    client_id = f"{client_host}:{client_port}"
    logger.info(f"WebSocket endpoint entered for client: {client_id}")

    try:
        # 1. Accept the connection FIRST
        logger.debug(f"Attempting to accept WebSocket connection for {client_id}")
        await websocket.accept()
        logger.info(f"WebSocket accepted connection from: {client_id}")

        # 2. Add to the manager using its connect method
        await websocket_manager.connect(websocket) # Pass accepted socket to manager

        # 3. Ensure the listener task is running (critical step)
        # await start_event_listener(engine.event_bus)
        global _event_listener_task
        if _event_listener_task is None or _event_listener_task.done():
             logger.error(f"CRITICAL: WS Endpoint {client_id}: Listener task failed to start or is not running. Closing connection.")
             # Close the connection gracefully from server-side if listener is broken
             await websocket.close(code=1011, reason="Internal server error: Event listener failed")
             websocket_manager.disconnect(websocket) # Manually disconnect if closing early
             return # Exit endpoint handler

        # 4. Keep the connection alive - wait for disconnect loop
        while True:
            try:
                # Keep connection open. receive_text() waits for message or disconnect.
                # Set a reasonable timeout? Or rely solely on WebSocketDisconnect?
                # Let's use receive_text() as it detects disconnects properly.
                data = await websocket.receive_text()
                # You might not expect client messages, but log if received
                logger.debug(f"WebSocket received unexpected text from {client_id}: {data}")
                # Handle client messages here in future if needed (e.g., client subscribing to specific events)
            except WebSocketDisconnect as e:
                 logger.info(f"WebSocket client {client_id} disconnected cleanly (code: {e.code}, reason: '{e.reason}').")
                 break # Exit the loop
            except RuntimeError as e:
                 if "Connection is closed" in str(e): # Check specific error message
                      logger.warning(f"WebSocket connection for {client_id} already closed when trying to receive.")
                 else:
                      logger.error(f"Runtime error during WebSocket receive for {client_id}: {e}", exc_info=True)
                 break # Exit loop on runtime errors too
            except Exception as inner_e:
                 # Catch other potential errors during receive
                 logger.error(f"Error during WebSocket receive for {client_id}: {inner_e}", exc_info=True)
                 break # Exit loop on other errors too

    except Exception as e:
         # Catch errors during initial accept or manager.connect
         logger.error(f"Error establishing WebSocket connection with {client_id}: {e}", exc_info=True)
         # Attempt to close server-side if possible
         try: await websocket.close(code=1011)
         except: pass
    finally:
         # Always ensure disconnection from manager on exit
         logger.info(f"Cleaning up WebSocket connection for: {client_id}")
         websocket_manager.disconnect(websocket) # Use manager's disconnect method