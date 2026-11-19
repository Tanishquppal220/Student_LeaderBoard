from unittest.mock import AsyncMock

import pytest
from starlette.testclient import TestClient

from app.api.v1.websockets import ConnectionManager
from app.core.redis import publish_leaderboard_event
from app.main import app


def test_websocket_connection_and_handshake():
    """Verify client connects to /ws/leaderboard, receives initial handshake, and handles ping/pong."""
    with TestClient(app) as test_client:
        with test_client.websocket_connect("/ws/leaderboard") as ws:
            handshake = ws.receive_json()
            assert handshake["type"] == "CONNECTED"
            assert "timestamp" in handshake

            # Send ping text
            ws.send_text("ping")
            pong = ws.receive_json()
            assert pong["type"] == "PONG"


def test_websocket_api_v1_route():
    """Verify client connects via /api/v1/leaderboard/ws route."""
    with TestClient(app) as test_client:
        with test_client.websocket_connect("/api/v1/leaderboard/ws") as ws:
            handshake = ws.receive_json()
            assert handshake["type"] == "CONNECTED"

            # Send ping JSON
            ws.send_text('{"type":"ping"}')
            pong = ws.receive_json()
            assert pong["type"] == "PONG"


@pytest.mark.asyncio
async def test_connection_manager_lifecycle_and_broadcast():
    """Test ConnectionManager connect, broadcast, and disconnect handling."""
    manager = ConnectionManager()

    mock_ws_1 = AsyncMock()
    mock_ws_2 = AsyncMock()

    await manager.connect(mock_ws_1)
    await manager.connect(mock_ws_2)
    assert len(manager.active_connections) == 2

    # Broadcast event
    test_event = {"type": "SCORE_UPDATED", "student_id": "test-uuid", "new_score": 95.0}
    await manager.broadcast(test_event)

    mock_ws_1.send_json.assert_called_once_with(test_event)
    mock_ws_2.send_json.assert_called_once_with(test_event)

    # Disconnect
    await manager.disconnect(mock_ws_1)
    assert len(manager.active_connections) == 1
    assert mock_ws_1 not in manager.active_connections
    assert mock_ws_2 in manager.active_connections


@pytest.mark.asyncio
async def test_connection_manager_handles_failing_client():
    """Verify dead connections are pruned without raising exceptions during broadcast."""
    manager = ConnectionManager()

    good_ws = AsyncMock()
    bad_ws = AsyncMock()
    bad_ws.send_json.side_effect = RuntimeError("Socket already closed")

    await manager.connect(good_ws)
    await manager.connect(bad_ws)
    assert len(manager.active_connections) == 2

    await manager.broadcast({"type": "PING"})
    # bad_ws should be removed automatically
    assert len(manager.active_connections) == 1
    assert good_ws in manager.active_connections
    assert bad_ws not in manager.active_connections


@pytest.mark.asyncio
async def test_publish_leaderboard_event_helper():
    """Verify publish_leaderboard_event runs and returns a boolean status."""
    result = await publish_leaderboard_event(
        "TEST_PING", {"message": "unit testing pubsub"}
    )
    assert isinstance(result, bool)
