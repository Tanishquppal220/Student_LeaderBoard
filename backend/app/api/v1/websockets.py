import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Set

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.redis import LEADERBOARD_EVENTS_CHANNEL, get_redis

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Real-Time Leaderboard WebSockets"])


class ConnectionManager:
    """Manages active WebSocket connections and broadcasts real-time leaderboard events."""

    def __init__(self) -> None:
        self.active_connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        """Accept and register an active WebSocket client."""
        await websocket.accept()
        async with self._lock:
            self.active_connections.add(websocket)
        logger.info(
            "WebSocket client connected. Active connections: %d",
            len(self.active_connections),
        )

    async def disconnect(self, websocket: WebSocket) -> None:
        """Remove a disconnected WebSocket client."""
        async with self._lock:
            self.active_connections.discard(websocket)
        logger.info(
            "WebSocket client disconnected. Active connections: %d",
            len(self.active_connections),
        )

    async def broadcast(self, message: Dict[str, Any]) -> None:
        """Broadcast a JSON message to all active WebSocket clients."""
        async with self._lock:
            connections: List[WebSocket] = list(self.active_connections)

        if not connections:
            return

        dead_connections: List[WebSocket] = []
        for ws in connections:
            try:
                await ws.send_json(message)
            except Exception as e:
                logger.debug(
                    "Failed to send message to client, marking for removal: %s", e
                )
                dead_connections.append(ws)

        if dead_connections:
            async with self._lock:
                for ws in dead_connections:
                    self.active_connections.discard(ws)


# Global singleton manager
ws_manager = ConnectionManager()


async def redis_pubsub_listener(manager: ConnectionManager) -> None:
    """
    Background subscriber task that listens for events on Redis Pub/Sub
    and broadcasts them to all connected WebSocket clients.
    """
    logger.info(
        "Starting Redis Pub/Sub listener on channel: %s", LEADERBOARD_EVENTS_CHANNEL
    )
    while True:
        pubsub = None
        try:
            client = await get_redis()
            pubsub = client.pubsub()
            await pubsub.subscribe(LEADERBOARD_EVENTS_CHANNEL)
            logger.info(
                "Successfully subscribed to Redis channel: %s",
                LEADERBOARD_EVENTS_CHANNEL,
            )

            async for message in pubsub.listen():
                if message is None:
                    continue
                msg_type = message.get("type")
                if msg_type == "message":
                    raw_data = message.get("data")
                    if isinstance(raw_data, str):
                        try:
                            event_data = json.loads(raw_data)
                            await manager.broadcast(event_data)
                        except json.JSONDecodeError:
                            logger.warning(
                                "Invalid JSON in Redis message: %s", raw_data
                            )
                    elif isinstance(raw_data, dict):
                        await manager.broadcast(raw_data)
        except asyncio.CancelledError:
            logger.info("Redis Pub/Sub listener cancelled.")
            if pubsub:
                try:
                    await pubsub.unsubscribe(LEADERBOARD_EVENTS_CHANNEL)
                    if hasattr(pubsub, "aclose"):
                        await pubsub.aclose()
                    else:
                        await pubsub.close()
                except Exception:
                    pass
            break
        except Exception as e:
            logger.warning("Redis Pub/Sub listener error: %s. Reconnecting in 3s...", e)
            if pubsub:
                try:
                    if hasattr(pubsub, "aclose"):
                        await pubsub.aclose()
                    else:
                        await pubsub.close()
                except Exception:
                    pass
            await asyncio.sleep(3)


@router.websocket("/leaderboard/ws")
async def leaderboard_websocket_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for real-time leaderboard updates.
    Broadcasts score changes, rank shifts, and podium transitions.
    """
    await ws_manager.connect(websocket)
    # Send initial handshake message
    await websocket.send_json(
        {
            "type": "CONNECTED",
            "message": "Connected to real-time leaderboard stream",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    try:
        while True:
            # Handle incoming ping / messages from client
            text_data = await websocket.receive_text()
            if text_data in ("ping", '{"type":"ping"}', '{"action":"ping"}'):
                await websocket.send_json({"type": "PONG"})
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception as e:
        logger.debug("WebSocket client terminated with error: %s", e)
        await ws_manager.disconnect(websocket)
