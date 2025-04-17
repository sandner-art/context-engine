# context_engine/api/endpoints/streaming.py

import logging
import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException # Added HTTPException
from typing import Any, Optional

# Import the global WebSocketManager instance
from ..websocket_manager import websocket_manager

# Import EventBus and dependency provider
from ...core.event_bus import EventBus, EventType, EventPayload, GenericCallback # Import types
from ..dependencies import get_engine_dependency_ws # <--- Import the WS-specific dependency

from ...core.engine import Engine # Import the Engine class for type hinting

logger = logging.getLogger(__name__)
router = APIRouter()

# --- Event Handler Task ---
_event_listener_task: Optional[asyncio.Task] = None

# <<< ADDED Helper Function >>>
def get_listener_task_status() -> str:
    """Returns the status of the listener task."""
    if _event_listener_task is None:
        return "not_started"
    if _event_listener_task.done():
        try:
            # Accessing result() raises the exception if the task failed
            _event_listener_task.result()
            return "done_ok"
        except asyncio.CancelledError:
            return "cancelled"
        except Exception as e:
            # Log the actual exception here for better debugging if needed
            # logger.error(f"Listener task reported done_error: {e}", exc_info=True)
            return f"done_error ({type(e).__name__})"
    # Check if the task is suspended (might indicate an issue)
    # Note: Checking for suspension might not be straightforward/reliable in all cases
    # if _event_listener_task.cr_await is not None: return "suspended?" # Example, needs careful implementation
    return "running"
# <<< END ADDED Helper >>>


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
             "TURN_START", "TURN_END", "SCENARIO_LOADED", "AGENTS_REGISTERED"
         ]
         try:
             if event_type in events_to_forward:
                 logger.debug(f"Listener Handler ({listener_task_name}): Queueing event {event_type}") # Added task name
                 # Ensure payload is JSON serializable (basic check)
                 # A more robust check might involve trying json.dumps here
                 # or ensuring all published payloads are inherently serializable.
                 await queue.put({"event_type": event_type, "payload": payload})
         except Exception as handler_e:
             logger.error(f"Error in listener handler wrapper ({listener_task_name}) putting event ({event_type}) onto WebSocket queue: {handler_e}", exc_info=True)

    # Subscribe the handler to the main event bus
    # --- Enhanced Logging around Subscription ---
    try:
        logger.info(f"Listener Task ({listener_task_name}): Attempting event_bus.subscribe_all...")
        # Ensure EventBus has subscribe_all that accepts GenericCallback
        if not hasattr(event_bus, 'subscribe_all') or not callable(event_bus.subscribe_all):
             logger.error(f"Listener Task ({listener_task_name}): FAILED - EventBus missing 'subscribe_all' method.")
             raise AttributeError("EventBus does not have 'subscribe_all' method.")

        await event_bus.subscribe_all(generic_handler_wrapper)
        subscribed = True # Mark subscription as successful
        logger.info(f"Listener Task ({listener_task_name}): Successfully subscribed to EventBus events (using subscribe_all).")
    except AttributeError as attr_e:
         logger.error(f"Listener Task ({listener_task_name}): FAILED - EventBus attribute error during subscription.")
         # Task will exit here due to the exception propagating up
         raise attr_e # Re-raise to ensure the task fails clearly
    except Exception as sub_e:
         logger.exception(f"Listener Task ({listener_task_name}): FAILED during event bus subscription.")
         # Task will exit here
         raise sub_e # Re-raise
    # --- End Enhanced Logging ---


    # Process events from the local queue and broadcast
    try:
        while True:
            try:
                event_data = await queue.get()
                logger.debug(f"Listener Task ({listener_task_name}): Dequeued event {event_data}")
                try:
                    # Ensure the event_data is serializable before broadcasting
                    # If add_memory handles non-serializable content, the payload here might be problematic
                    # Consider adding a try-except block around json.dumps for debugging payload issues
                    # import json
                    # try:
                    #    json.dumps(event_data)
                    # except TypeError as json_err:
                    #    logger.error(f"Listener Task ({listener_task_name}): Payload for event {event_data.get('event_type')} is not JSON serializable: {json_err}. Payload: {event_data.get('payload')}")
                    #    # Decide how to handle: skip broadcast, send error message, etc.
                    #    # continue # Skip broadcasting this event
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
         # This will catch the re-raised subscription error if it happened
         logger.exception(f"FATAL Error caught in WebSocket EventBus listener task ({listener_task_name}): {e}")
    finally:
         # Cleanup on exit
         logger.info(f"STOPPING EventBus listener task ({listener_task_name}). Cleaning up subscriptions...")
         # Ensure unsubscribe logic is correct based on EventBus implementation
         if subscribed:
             try:
                 if hasattr(event_bus, 'unsubscribe_all') and callable(event_bus.unsubscribe_all):
                      await event_bus.unsubscribe_all(generic_handler_wrapper)
                      logger.info(f"Listener Task ({listener_task_name}): Successfully unsubscribed generic handler.")
                 else:
                      logger.warning(f"Listener Task ({listener_task_name}): EventBus has no unsubscribe_all method, cannot automatically unsubscribe handler.")
             except Exception as unsub_e:
                 logger.error(f"Listener Task ({listener_task_name}): Error unsubscribing WebSocket listener: {unsub_e}", exc_info=True)


async def start_event_listener(event_bus: EventBus):
    """Starts the event listener task if not already running."""
    global _event_listener_task
    if _event_listener_task is None or _event_listener_task.done():
        logger.info("Creating and starting WebSocket event listener task...")
        _event_listener_task = asyncio.create_task(event_bus_listener(event_bus), name="WebSocketEventListener")
        # Status check is now deferred to lifespan/endpoint
    else:
        logger.info("WebSocket event listener task already running.")


async def stop_event_listener():
     """Stops the event listener task."""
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
          if _event_listener_task is task_to_stop: _event_listener_task = None # Clear reference only if it's the one we stopped
     else: logger.info("WebSocket event listener task not running or already stopped.")


# --- WebSocket Endpoint ---
@router.websocket("/ws/events")
async def websocket_endpoint(
    websocket: WebSocket,
    engine: Engine = Depends(get_engine_dependency_ws) # <--- Use the WS-specific dependency
):
    """WebSocket endpoint to stream engine events to the client."""
    client_host = websocket.client.host if websocket.client else "unknown"
    client_port = websocket.client.port if websocket.client else "unknown"
    client_id = f"{client_host}:{client_port}"
    logger.info(f"WebSocket endpoint entered for client: {client_id}")

    # --- Check Listener Status BEFORE Accepting ---
    # This check remains the same, but the engine dependency is resolved differently
    listener_status = get_listener_task_status()
    if listener_status != "running":
        logger.error(f"CRITICAL: WS Endpoint {client_id}: Event listener task is not running (Status: {listener_status})! Rejecting connection pre-accept.")
        raise HTTPException(status_code=503, detail=f"WebSocket listener service unavailable (Status: {listener_status}).")

    logger.info(f"WS Endpoint {client_id}: Listener task confirmed running (Status: {listener_status}). Proceeding to accept...")

    try:
        await websocket.accept()
        logger.info(f"WebSocket accepted connection from: {client_id}")
        await websocket_manager.connect(websocket)

        # Keep the connection alive - wait for disconnect
        while True:
            try:
                # Wait for potential messages from client or disconnect
                data = await websocket.receive_text()
                logger.debug(f"WebSocket received text from {client_id}: {data}")
                # Add logic here if clients need to send messages to server (e.g., send_message command)
                # Example: await websocket.send_text(f"Server received: {data}")
            except WebSocketDisconnect as e:
                 logger.info(f"WebSocket client {client_id} disconnected cleanly (code: {e.code}, reason: '{e.reason}').")
                 break # Exit loop
            except RuntimeError as e:
                 # Catch specific "Connection is closed" error which can happen if disconnect occurs mid-receive
                 if "Connection is closed" in str(e): logger.warning(f"WebSocket connection for {client_id} already closed during receive.")
                 else: logger.error(f"Runtime error during WebSocket receive for {client_id}: {e}", exc_info=True)
                 break
            except Exception as inner_e:
                 # Catch other errors during the receive loop
                 logger.error(f"Error during WebSocket receive for {client_id}: {inner_e}", exc_info=True)
                 break # Exit loop on error
    except HTTPException as http_e: # Catch the 503 we might raise pre-accept
         # This block might not be strictly necessary if the exception prevents endpoint execution,
         # but it's here for completeness. The error is primarily logged before raising.
         logger.error(f"HTTPException caught in WS endpoint setup for {client_id}: {http_e.status_code} - {http_e.detail}")
         # Cannot close websocket here as accept likely didn't happen
    except Exception as e:
         # Catch errors during initial accept/connect or other unexpected issues post-accept
         logger.error(f"Error in WebSocket endpoint execution for {client_id} (post-accept check): {e}", exc_info=True)
         # Try to close the connection gracefully if possible (accept might have succeeded)
         try: await websocket.close(code=1011, reason="Internal server error during WebSocket handling.")
         except: pass # Ignore errors during close attempt
    finally:
        # Ensure cleanup in manager regardless of how the endpoint exits
        logger.info(f"Cleaning up WebSocket connection manager entry for: {client_id}")
        websocket_manager.disconnect(websocket)
        logger.info(f"Finished WebSocket endpoint execution for: {client_id}")