# context_engine/api/endpoints/streaming.py

import logging
import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from typing import Any, Optional

# Import the global WebSocketManager instance
from ..websocket_manager import websocket_manager

# Import EventBus and dependency provider
from ...core.event_bus import EventBus, EventType, EventPayload, GenericCallback # Import types
from ..dependencies import get_engine_dependency # Engine provides EventBus

logger = logging.getLogger(__name__)
router = APIRouter()

# --- Event Handler Task ---
_event_listener_task: Optional[asyncio.Task] = None

async def event_bus_listener(event_bus: EventBus):
    """Listens to the event bus and broadcasts relevant messages."""
    listener_task_name = asyncio.current_task().get_name() if asyncio.current_task() else "UnknownListenerTask"
    logger.info(f"STARTING EventBus listener task ({listener_task_name})...")
    queue: asyncio.Queue = asyncio.Queue()
    subscribed = False # Flag to track subscription status for cleanup

    # Define the handler that puts events onto the queue
    async def generic_handler_wrapper(event_type: EventType, payload: EventPayload):
         """Puts relevant events onto the listener's internal queue."""
         events_to_forward = [
             "AGENT_ACTION_EXECUTED", "AGENT_SAID", "ENTITY_EXAMINED",
             "ITEM_PICKED_UP", "ITEM_DROPPED", "CHEST_UNLOCKED",
             "TURN_START", "TURN_END", "SCENARIO_LOADED", "AGENTS_REGISTERED" # Added registration event
         ]
         try:
             if event_type in events_to_forward:
                 logger.debug(f"Listener Handler: Queueing event {event_type}")
                 await queue.put({"event_type": event_type, "payload": payload})
         except Exception as handler_e:
             logger.error(f"Error in listener handler wrapper putting event ({event_type}) onto WebSocket queue: {handler_e}", exc_info=True)

    # Subscribe the handler to the main event bus
    try:
        await event_bus.subscribe_all(generic_handler_wrapper)
        subscribed = True # Mark subscription as successful
        logger.info(f"Subscribed WebSocket listener to EventBus events (using subscribe_all).")
    except AttributeError:
         logger.error("EventBus does not have 'subscribe_all' method. WebSocket broadcasting cannot start.")
         return # Exit task if subscription method is missing
    except Exception as sub_e:
         logger.error(f"Failed to subscribe WebSocket listener to event bus: {sub_e}", exc_info=True)
         return # Exit task if subscription fails

    # Process events from the local queue and broadcast
    try:
        while True:
            try:
                event_data = await queue.get()
                logger.debug(f"Listener Task ({listener_task_name}): Dequeued event {event_data}")
                try:
                    await websocket_manager.broadcast(event_data)
                except Exception as broadcast_e:
                     logger.error(f"Listener Task ({listener_task_name}): Error broadcasting WebSocket message: {broadcast_e}. Data: {event_data}", exc_info=True)
                finally:
                     queue.task_done()
            except asyncio.CancelledError:
                logger.info(f"Listener Task ({listener_task_name}): Cancellation requested inside loop.")
                raise # Re-raise cancellation to exit the while loop
            except Exception as loop_e:
                 logger.error(f"Listener Task ({listener_task_name}): Error during broadcast loop: {loop_e}", exc_info=True)
                 await asyncio.sleep(1) # Avoid tight loop on error

    except asyncio.CancelledError:
        logger.info(f"Listener Task ({listener_task_name}): Cancelled.")
    except Exception as e:
         logger.exception(f"FATAL Error in WebSocket EventBus listener task ({listener_task_name}): {e}")
    finally:
         # Cleanup on exit
         logger.info(f"STOPPING EventBus listener task ({listener_task_name}). Cleaning up subscriptions...")
         # --- Added Finally block for unsubscribe ---
         if subscribed: # Only unsubscribe if subscription was successful
             try:
                 if hasattr(event_bus, 'unsubscribe_all'):
                      await event_bus.unsubscribe_all(generic_handler_wrapper)
                      logger.info("Successfully unsubscribed generic handler.")
                 else:
                      logger.warning("EventBus has no unsubscribe_all method.")
             except Exception as unsub_e:
                 logger.error(f"Error unsubscribing WebSocket listener: {unsub_e}", exc_info=True)
         # --- End Finally block ---


async def start_event_listener(event_bus: EventBus):
    """Starts the event listener task if not already running."""
    global _event_listener_task
    if _event_listener_task is None or _event_listener_task.done():
        logger.info("Creating and starting WebSocket event listener task...")
        _event_listener_task = asyncio.create_task(event_bus_listener(event_bus), name="WebSocketEventListener")
        await asyncio.sleep(0.05)
        if _event_listener_task.done():
             logger.error("WebSocket event listener task terminated immediately after starting. Check logs for errors.")
             try: _event_listener_task.result()
             except Exception as e: logger.exception(f"Listener task startup exception: {e}")
             _event_listener_task = None
    else:
        logger.info("WebSocket event listener task already running.")


async def stop_event_listener():
     """Stops the event listener task."""
     # ... (stop logic remains the same as previous full version) ...
     global _event_listener_task
     task_to_stop = _event_listener_task
     if task_to_stop and not task_to_stop.done():
          task_name = task_to_stop.get_name()
          logger.info(f"Attempting to stop WebSocket event listener task ({task_name})...")
          task_to_stop.cancel()
          try: await asyncio.wait_for(task_to_stop, timeout=2.0)
          except asyncio.CancelledError: logger.info(f"WebSocket event listener task ({task_name}) successfully cancelled.")
          except asyncio.TimeoutError: logger.warning(f"WebSocket event listener task ({task_name}) did not stop within timeout.")
          except Exception as e: logger.error(f"Error awaiting cancelled listener task ({task_name}): {e}", exc_info=True)
          if _event_listener_task is task_to_stop: _event_listener_task = None
     else: logger.info("WebSocket event listener task not running or already stopped.")


# --- WebSocket Endpoint ---
@router.websocket("/ws/events")
async def websocket_endpoint(websocket: WebSocket, engine = Depends(get_engine_dependency)):
    """WebSocket endpoint to stream engine events to the client."""
    # ... (endpoint logic remains the same as previous full version, calling manager.connect/disconnect) ...
    client_host = websocket.client.host if websocket.client else "unknown"
    client_port = websocket.client.port if websocket.client else "unknown"
    client_id = f"{client_host}:{client_port}"
    logger.info(f"WebSocket endpoint entered for client: {client_id}")
    try:
        await websocket.accept()
        logger.info(f"WebSocket accepted connection from: {client_id}")
        await websocket_manager.connect(websocket) # Use manager's connect method

        # Ensure listener task is running (critical step)
        await start_event_listener(engine.event_bus)
        global _event_listener_task
        if _event_listener_task is None or _event_listener_task.done():
             logger.error(f"CRITICAL: WS Endpoint {client_id}: Listener task failed to start or is not running. Closing connection.")
             await websocket.close(code=1011, reason="Internal server error: Event listener failed")
             websocket_manager.disconnect(websocket)
             return

        # Keep connection alive loop
        while True:
            try:
                data = await websocket.receive_text()
                logger.debug(f"WebSocket received unexpected text from {client_id}: {data}")
            except WebSocketDisconnect as e:
                 logger.info(f"WebSocket client {client_id} disconnected cleanly (code: {e.code}, reason: '{e.reason}').")
                 break
            except RuntimeError as e:
                 if "Connection is closed" in str(e):
                      logger.warning(f"WebSocket connection for {client_id} already closed when trying to receive.")
                 else:
                      logger.error(f"Runtime error during WebSocket receive for {client_id}: {e}", exc_info=True)
                 break
            except Exception as inner_e:
                 logger.error(f"Error during WebSocket receive for {client_id}: {inner_e}", exc_info=True)
                 break
    except Exception as e:
         logger.error(f"Error establishing WebSocket connection with {client_id}: {e}", exc_info=True)
         try: await websocket.close(code=1011)
         except: pass
    finally:
        logger.info(f"Cleaning up WebSocket connection for: {client_id}")
        websocket_manager.disconnect(websocket) # Use manager's disconnect method