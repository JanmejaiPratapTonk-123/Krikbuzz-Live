"""
WebSocket Load & Reconnect Replay Benchmark Script for Krikbuzz Live.

Simulates 50+ concurrent WebSocket fans receiving >= 20 live deliveries each,
plus mid-stream disconnect/reconnect replay while new deliveries are generated.

Usage:
    python scripts/ws_load_test.py --ws-url ws://127.0.0.1:8000/ws --api-url http://127.0.0.1:8000 --clients 50 --deliveries 20
"""
import argparse
import asyncio
from dataclasses import dataclass, field
import json
import math
import statistics
import time
from typing import Dict, List

import httpx
import websockets


@dataclass
class ClientMetrics:
    client_id: int
    received_seqs: List[int] = field(default_factory=list)
    latencies_ms: List[float] = field(default_factory=list)
    duplicates: int = 0
    out_of_order: int = 0
    reconnected: bool = False
    reconnect_ok: bool = True


async def run_fan_client(
    client_id: int,
    ws_base_url: str,
    match_id: str,
    start_seq: int,
    target_count: int,
    reconnect_mid_stream: bool,
    timeout_sec: float = 90.0,
) -> ClientMetrics:
    metrics = ClientMetrics(client_id=client_id)
    seen: set[int] = set()
    last_seq = start_seq
    did_reconnect = False
    deadline = time.monotonic() + timeout_sec

    while len(seen) < target_count and time.monotonic() < deadline:
        uri = f"{ws_base_url}?matchId={match_id}&since={last_seq}"
        just_reconnected = did_reconnect
        connect_ts = time.time()
        try:
            async with websockets.connect(uri, ping_interval=None) as ws:
                if did_reconnect:
                    metrics.reconnected = True
                while len(seen) < target_count and time.monotonic() < deadline:
                    remaining = max(0.5, deadline - time.monotonic())
                    raw = await asyncio.wait_for(ws.recv(), timeout=remaining)
                    recv_ts = time.time()
                    msg = json.loads(raw)
                    if msg.get("type") != "ball":
                        continue

                    seq = int(msg["seq"])
                    if seq in seen:
                        metrics.duplicates += 1
                    else:
                        if metrics.received_seqs and seq <= metrics.received_seqs[-1]:
                            metrics.out_of_order += 1
                        seen.add(seq)
                        metrics.received_seqs.append(seq)
                        last_seq = max(last_seq, seq)

                        # Measure live delivery latency (exclude balls created before reconnect)
                        created_at = msg.get("created_at")
                        if created_at and seq > start_seq:
                            try:
                                from datetime import datetime, timezone
                                dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                                if dt.tzinfo is None:
                                    dt = dt.replace(tzinfo=timezone.utc)
                                ball_ts = dt.timestamp()
                                if not just_reconnected or ball_ts >= connect_ts:
                                    latency_ms = max(0.0, (recv_ts - ball_ts) * 1000.0)
                                    if latency_ms < 30000:
                                        metrics.latencies_ms.append(latency_ms)
                            except Exception:
                                pass

                    # Simulate mid-stream disconnect after 8 live balls for designated clients
                    if reconnect_mid_stream and not did_reconnect and len(seen) >= 8:
                        did_reconnect = True
                        await asyncio.sleep(2.5)  # miss 1+ deliveries while disconnected
                        break
        except Exception:
            if did_reconnect:
                metrics.reconnect_ok = False
            await asyncio.sleep(0.3)

    return metrics


async def main() -> int:
    parser = argparse.ArgumentParser(description="Krikbuzz Live 50-client WS Load Test")
    parser.add_argument("--ws-url", default="ws://127.0.0.1:8000/ws")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    parser.add_argument("--match-id", default="demo")
    parser.add_argument("--clients", type=int, default=50)
    parser.add_argument("--deliveries", type=int, default=20)
    parser.add_argument("--timeout", type=float, default=90.0)
    args = parser.parse_args()

    async with httpx.AsyncClient(base_url=args.api_url, timeout=10.0) as http:
        health = await http.get("/api/health")
        health.raise_for_status()
        match_info = (await http.get(f"/api/matches/{args.match_id}")).json()
        start_seq = int(match_info["last_seq"])

    print(
        f"Starting WS load test: {args.clients} clients, "
        f"{args.deliveries} live balls each (start_seq={start_seq})..."
    )

    tasks = [
        asyncio.create_task(
            run_fan_client(
                client_id=i,
                ws_base_url=args.ws_url,
                match_id=args.match_id,
                start_seq=start_seq,
                target_count=args.deliveries,
                reconnect_mid_stream=(i % 5 == 0),  # 10 clients test live reconnect replay
                timeout_sec=args.timeout,
            )
        )
        for i in range(args.clients)
    ]

    results = await asyncio.gather(*tasks)

    total_expected = args.clients * args.deliveries
    total_received = sum(len(m.received_seqs) for m in results)
    total_missing = sum(max(0, args.deliveries - len(m.received_seqs)) for m in results)
    total_duplicates = sum(m.duplicates for m in results)
    total_out_of_order = sum(m.out_of_order for m in results)
    all_latencies = [lat for m in results for lat in m.latencies_ms]

    reconnect_clients = [m for m in results if m.client_id % 5 == 0]
    reconnect_success = sum(1 for m in reconnect_clients if m.reconnected and m.reconnect_ok and len(m.received_seqs) >= args.deliveries)

    avg_lat = statistics.mean(all_latencies) if all_latencies else 0.0
    sorted_lat = sorted(all_latencies)
    p95_idx = min(len(sorted_lat) - 1, math.ceil(0.95 * len(sorted_lat)) - 1) if sorted_lat else 0
    p95_lat = sorted_lat[p95_idx] if sorted_lat else 0.0
    max_lat = max(sorted_lat) if sorted_lat else 0.0

    report: Dict[str, object] = {
        "clients": args.clients,
        "deliveries_per_client": args.deliveries,
        "total_messages_expected": total_expected,
        "total_messages_received": total_received,
        "missing_deliveries": total_missing,
        "duplicate_deliveries": total_duplicates,
        "out_of_order_deliveries": total_out_of_order,
        "avg_latency_ms": round(avg_lat, 2),
        "p95_latency_ms": round(p95_lat, 2),
        "max_latency_ms": round(max_lat, 2),
        "reconnect_clients_tested": len(reconnect_clients),
        "reconnect_success_count": reconnect_success,
    }
    print(json.dumps(report, indent=2))

    passed = (
        total_missing == 0
        and total_duplicates == 0
        and total_out_of_order == 0
        and max_lat < 1000.0
        and reconnect_success == len(reconnect_clients)
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
