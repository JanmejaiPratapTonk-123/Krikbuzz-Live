import asyncio
import json

import pytest

from app.services.pubsub import EventBus
from app.websocket.manager import ConnectionManager


class _FakeRedisPubSub:
    def __init__(self, broker: "_FakeRedisBroker"):
        self._broker = broker
        self._queue: asyncio.Queue = asyncio.Queue()

    async def psubscribe(self, _pattern: str):
        self._broker.subscribers.append(self._queue)

    async def get_message(self, ignore_subscribe_messages: bool = True, timeout: float = 1.0):
        try:
            return await asyncio.wait_for(self._queue.get(), timeout=timeout)
        except asyncio.TimeoutError:
            return None

    async def close(self):
        if self._queue in self._broker.subscribers:
            self._broker.subscribers.remove(self._queue)


class _FakeRedisBroker:
    def __init__(self):
        self.subscribers: list[asyncio.Queue] = []
        self.locks: dict[str, str] = {}

    async def publish(self, channel: str, payload: str):
        for q in self.subscribers:
            await q.put({"channel": channel, "data": payload})

    async def eval(self, _script: str, _numkeys: int, key: str, owner: str, _ttl: str):
        current = self.locks.get(key)
        if current is None or current == owner:
            self.locks[key] = owner
            return 1
        return 0

    def pubsub(self):
        return _FakeRedisPubSub(self)

    async def ping(self):
        return True

    async def aclose(self):
        return None


@pytest.mark.asyncio
async def test_two_instances_fanout_and_single_leader_lock():
    broker = _FakeRedisBroker()
    mgr1 = ConnectionManager()
    mgr2 = ConnectionManager()

    bus1 = EventBus()
    bus2 = EventBus()
    bus1._redis = broker
    bus1._pubsub = broker.pubsub()
    bus1._running = True
    await bus1._pubsub.psubscribe("krikbuzz:match:*")
    bus1.set_local_handler(mgr1.broadcast_local)

    bus2._redis = broker
    bus2._pubsub = broker.pubsub()
    bus2._running = True
    await bus2._pubsub.psubscribe("krikbuzz:match:*")
    bus2.set_local_handler(mgr2.broadcast_local)

    received_1 = []
    received_2 = []

    async def h1(mid, payload):
        received_1.append((mid, payload))

    async def h2(mid, payload):
        received_2.append((mid, payload))

    bus1.set_local_handler(h1)
    bus2.set_local_handler(h2)
    t1 = asyncio.create_task(bus1._listen_loop())
    t2 = asyncio.create_task(bus2._listen_loop())

    try:
        # Leader lock: only instance-1 acquires lock, instance-2 yields
        assert await bus1.try_acquire_leader_lock("krikbuzz:sim:leader:demo", "inst-1", 6) is True
        assert await bus2.try_acquire_leader_lock("krikbuzz:sim:leader:demo", "inst-2", 6) is False

        # Instance-1 publishes ball -> both instances receive it
        await bus1.publish("demo", {"type": "ball", "seq": 42})
        await asyncio.sleep(0.1)

        assert received_1 == [("demo", {"type": "ball", "seq": 42})]
        assert received_2 == [("demo", {"type": "ball", "seq": 42})]
    finally:
        bus1._running = False
        bus2._running = False
        t1.cancel()
        t2.cancel()
        await asyncio.gather(t1, t2, return_exceptions=True)
