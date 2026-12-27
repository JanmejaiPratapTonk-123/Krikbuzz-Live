import asyncio
from dataclasses import dataclass, field
import logging
from typing import Any, Dict, List, Optional, Set

from fastapi import WebSocket

logger = logging.getLogger(__name__)


@dataclass(eq=False)
class ClientConnection:
    websocket: WebSocket
    match_id: str
    queue: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(maxsize=512))
    replaying: bool = False
    replay_buffer: List[Dict[str, Any]] = field(default_factory=list)
    last_sent_seq: int = 0
    sender_task: Optional[asyncio.Task] = None
    closed: bool = False


class ConnectionManager:
    """Room-based WebSocket manager with bounded queues, slow-client isolation, and race-free replay."""

    def __init__(self, heartbeat_seconds: float = 20.0, send_timeout_seconds: float = 5.0) -> None:
        self._rooms: Dict[str, Set[ClientConnection]] = {}
        self._room_locks: Dict[str, asyncio.Lock] = {}
        self._heartbeat_seconds = heartbeat_seconds
        self._send_timeout_seconds = send_timeout_seconds

    def _get_lock(self, match_id: str) -> asyncio.Lock:
        lock = self._room_locks.get(match_id)
        if lock is None:
            lock = asyncio.Lock()
            self._room_locks[match_id] = lock
        return lock

    def client_count(self, match_id: Optional[str] = None) -> int:
        if match_id is not None:
            return len(self._rooms.get(match_id, set()))
        return sum(len(clients) for clients in self._rooms.values())

    async def register_client(
        self, websocket: WebSocket, match_id: str, replaying: bool = False
    ) -> ClientConnection:
        await websocket.accept()
        client = ClientConnection(
            websocket=websocket,
            match_id=match_id,
            replaying=replaying,
        )
        async with self._get_lock(match_id):
            self._rooms.setdefault(match_id, set()).add(client)
        client.sender_task = asyncio.create_task(self._sender_loop(client))
        return client

    async def finish_replay(
        self,
        client: ClientConnection,
        replayed_balls: List[Dict[str, Any]],
    ) -> None:
        """Enqueue DB-replayed balls then flush buffered live events without gaps or duplicates."""
        max_seq = 0
        for ball_event in replayed_balls:
            seq = int(ball_event.get("seq", 0))
            if seq > client.last_sent_seq:
                self._enqueue_nowait(client, ball_event)
                client.last_sent_seq = seq
            if seq > max_seq:
                max_seq = seq

        async with self._get_lock(client.match_id):
            buffered = list(client.replay_buffer)
            client.replay_buffer.clear()
            client.replaying = False

            for event in buffered:
                if event.get("type") == "ball":
                    seq = int(event.get("seq", 0))
                    if seq <= client.last_sent_seq:
                        continue
                    client.last_sent_seq = seq
                self._enqueue_nowait(client, event)

    async def unregister_client(self, client: ClientConnection) -> None:
        if client.closed:
            return
        client.closed = True
        async with self._get_lock(client.match_id):
            room = self._rooms.get(client.match_id)
            if room is not None:
                room.discard(client)
                if not room:
                    self._rooms.pop(client.match_id, None)

        if client.sender_task is not None and client.sender_task is not asyncio.current_task():
            client.sender_task.cancel()
            try:
                await client.sender_task
            except asyncio.CancelledError:
                pass

    async def broadcast_local(self, match_id: str, event: Dict[str, Any]) -> None:
        """Fan out an event to all connected clients in a match room without blocking."""
        async with self._get_lock(match_id):
            clients = list(self._rooms.get(match_id, set()))
            for client in clients:
                if client.closed:
                    continue
                if client.replaying:
                    # Bound replay buffer too in case of huge backlog
                    if len(client.replay_buffer) < 2000:
                        client.replay_buffer.append(event)
                    continue

                if event.get("type") == "ball":
                    seq = int(event.get("seq", 0))
                    if seq <= client.last_sent_seq:
                        continue
                    client.last_sent_seq = seq

                self._enqueue_nowait(client, event)

    def _enqueue_nowait(self, client: ClientConnection, event: Dict[str, Any]) -> None:
        if client.closed:
            return
        try:
            client.queue.put_nowait(event)
        except asyncio.QueueFull:
            # Slow client isolation: drop oldest or disconnect slow consumer
            logger.warning("Dropping slow WebSocket client on match=%s", client.match_id)
            client.closed = True
            asyncio.create_task(self.unregister_client(client))

    async def broadcast_pong(self, client: ClientConnection) -> None:
        self._enqueue_nowait(client, {"type": "pong"})

    async def _sender_loop(self, client: ClientConnection) -> None:
        try:
            while not client.closed:
                try:
                    event = await asyncio.wait_for(
                        client.queue.get(), timeout=self._heartbeat_seconds
                    )
                except asyncio.TimeoutError:
                    event = {"type": "ping"}

                await asyncio.wait_for(
                    client.websocket.send_json(event),
                    timeout=self._send_timeout_seconds,
                )
        except asyncio.CancelledError:
            raise
        except Exception:
            await self.unregister_client(client)


ws_manager = ConnectionManager()
