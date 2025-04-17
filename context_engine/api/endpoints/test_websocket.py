#!/usr/bin/env python3
import asyncio
import websockets
import logging
import json
import sys
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("websocket-test")

# WebSocket connection URL
WS_URL = "ws://127.0.0.1:8000/ws/events"  # Update if needed

async def websocket_client():
    """Connect to the WebSocket server and handle messages."""
    
    try:
        logger.info(f"Connecting to {WS_URL}...")
        connection_start = datetime.now()
        
        # Detailed connection with extended timeouts and debugging
        async with websockets.connect(
            WS_URL, 
            ping_interval=None,  # Disable automatic ping to control connection
            ping_timeout=None,    # Disable ping timeout
            close_timeout=5,      # Wait 5 seconds for graceful close
            max_size=10_000_000,  # 10MB max message size
            max_queue=32,         # Message queue size
        ) as websocket:
            connection_time = (datetime.now() - connection_start).total_seconds()
            logger.info(f"✅ Connected successfully in {connection_time:.3f} seconds!")
            
            # Send a test message
            test_message = {"type": "test", "content": "Hello from test client"}
            logger.info(f"Sending test message: {test_message}")
            await websocket.send(json.dumps(test_message))
            
            # Listen for messages
            while True:
                try:
                    logger.info("Waiting for messages...")
                    message = await websocket.recv()
                    try:
                        # Try to parse as JSON
                        parsed = json.loads(message)
                        logger.info(f"📥 Received message: {json.dumps(parsed, indent=2)}")
                    except json.JSONDecodeError:
                        # Handle plain text
                        logger.info(f"📥 Received raw message: {message}")
                except websockets.exceptions.ConnectionClosed as e:
                    logger.error(f"❌ Connection closed: code={e.code}, reason='{e.reason}'")
                    break

    except websockets.exceptions.WebSocketException as e:
        logger.error(f"❌ WebSocket error: {e.__class__.__name__}: {str(e)}")
    except ConnectionRefusedError:
        logger.error("❌ Connection refused. Is the server running?")
    except Exception as e:
        logger.error(f"❌ Unexpected error: {e.__class__.__name__}: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    logger.info("🔄 Starting WebSocket test client...")
    
    try:
        # Run the client
        asyncio.run(websocket_client())
    except KeyboardInterrupt:
        logger.info("🛑 Test client stopped by user")
    except Exception as e:
        logger.error(f"🛑 Test client error: {e}")
    
    logger.info("🔄 Test client finished")