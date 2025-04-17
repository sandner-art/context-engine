# context_engine/api/websocket_manager.py
import logging
from typing import List, Dict
from fastapi import WebSocket
import asyncio

logger = logging.getLogger(__name__)

class WebSocketManager:
    """Manages active WebSocket connections."""
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        logger.info("WebSocketManager initialized.")

    async def connect(self, websocket: WebSocket):
        """
        Adds a WebSocket connection to the active connections.
        Note: The WebSocket should already be accepted before passing to this method.
        """
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected: {websocket.client}. Total connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        """Removes a WebSocket connection."""
        if websocket in self.active_connections:
             self.active_connections.remove(websocket)
             logger.info(f"WebSocket disconnected: {websocket.client}. Total connections: {len(self.active_connections)}")
        else:
             logger.warning(f"Attempted to disconnect unknown WebSocket: {websocket.client}")


    async def broadcast(self, message: dict):
        """Sends a JSON message to all active connections."""
        # Create a list of tasks for sending messages concurrently
        tasks = []
        # Iterate over a copy of the list in case disconnect happens during broadcast
        disconnected_sockets = []
        for connection in list(self.active_connections):
             # Check if socket is still valid before sending? FastAPI handles this mostly.
            tasks.append(connection.send_json(message))

        if not tasks:
            return # No connections to broadcast to

        logger.debug(f"Broadcasting message to {len(tasks)} connection(s): {message}")
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle connections that might have closed during broadcast
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                 # Handle potential errors during send (e.g., client disconnected abruptly)
                 connection = list(self.active_connections)[i] # Get corresponding connection
                 logger.warning(f"Error broadcasting to WebSocket {connection.client}: {result}. Disconnecting.")
                 # Schedule disconnection - doing it directly in loop can be tricky
                 disconnected_sockets.append(connection)

        # Remove disconnected sockets after iteration
        for socket in disconnected_sockets:
            self.disconnect(socket)

# --- Global instance (Simple approach for single server process) ---
# For multi-worker setups (like production uvicorn), a shared backend like Redis pub/sub
# would be needed for broadcasting across processes. For local dev, this is fine.
websocket_manager = WebSocketManager()