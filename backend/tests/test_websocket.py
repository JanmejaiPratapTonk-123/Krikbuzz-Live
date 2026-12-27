import asyncio
import json
import socket

import pytest
import uvicorn
import websockets

from app.core.database import session_scope
from app.services.match_service import step_match_delivery
from app.simulator.engine import DeliveryOutcome


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def _start_test_server(app):
    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(0.05)
    return server, task, port


@pytest.mark.asyncio
async def test_websocket_sequential_and_reconnect_replay(app_ctx):
    server, task, port = await _start_test_server(app_ctx)
    try:
        # Produce seq 1..5 before client 1 joins
        for _ in range(5):
            async with session_scope() as session:
                await step_match_delivery(
                    session, "demo", outcome=DeliveryOutcome(runs_off_bat=1), broadcast=True
                )

        # Client connects with since=2 -> must receive 3, 4, 5 then live 6, 7
        uri = f"ws://127.0.0.1:{port}/ws?matchId=demo&since=2"
        async with websockets.connect(
            uri, origin="https://krikbuzz-live-rho-swart.vercel.app"
        ) as ws:
            replayed = []
            for _ in range(3):
                msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=3.0))
                if msg["type"] == "ball":
                    replayed.append(msg["seq"])
            assert replayed == [3, 4, 5]

            # Generate live deliveries 6, 7
            for _ in range(2):
                async with session_scope() as session:
                    await step_match_delivery(
                        session, "demo", outcome=DeliveryOutcome(runs_off_bat=4), broadcast=True
                    )

            live = []
            while len(live) < 2:
                msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=3.0))
                if msg.get("type") == "ball":
                    live.append(msg["seq"])
            assert live == [6, 7]
    finally:
        server.should_exit = True
        await task


@pytest.mark.asyncio
async def test_websocket_concurrent_clients_no_drops(app_ctx):
    server, task, port = await _start_test_server(app_ctx)
    try:
        num_clients = 25
        num_balls = 10

        async def run_client(idx: int):
            received = []
            uri = f"ws://127.0.0.1:{port}/ws?matchId=demo&since=0"
            async with websockets.connect(uri) as ws:
                while len(received) < num_balls:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=5.0))
                    if msg.get("type") == "ball":
                        received.append(msg["seq"])
            return received

        client_tasks = [asyncio.create_task(run_client(i)) for i in range(num_clients)]
        await asyncio.sleep(0.25)

        for _ in range(num_balls):
            async with session_scope() as session:
                await step_match_delivery(
                    session, "demo", outcome=DeliveryOutcome(runs_off_bat=2), broadcast=True
                )
            await asyncio.sleep(0.02)

        results = await asyncio.gather(*client_tasks)
        expected = list(range(1, num_balls + 1))
        for seqs in results:
            assert seqs == expected
    finally:
        server.should_exit = True
        await task
