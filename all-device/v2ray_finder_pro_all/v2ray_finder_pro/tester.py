"""Concurrent async TCP latency & stability tester + smart composite scoring."""

from __future__ import annotations

import asyncio
import statistics
import time
from typing import Callable, List, Optional

from .parser import ServerConfig


async def _tcp_probe(host: str, port: int, timeout: float) -> Optional[float]:
    """Perform a single TCP handshake probe and return RTT in milliseconds."""
    start = time.perf_counter()
    writer = None
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port),
            timeout=timeout,
        )
        return (time.perf_counter() - start) * 1000.0
    except Exception:
        return None
    finally:
        if writer is not None:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass


async def _test_single_server(
    srv: ServerConfig,
    sem: asyncio.Semaphore,
    probes: int,
    timeout: float,
    on_progress: Optional[Callable[[], None]] = None,
) -> ServerConfig:
    samples: List[float] = []
    async with sem:
        for _ in range(probes):
            rtt = await _tcp_probe(srv.host, srv.port, timeout)
            if rtt is not None:
                samples.append(rtt)

    if samples:
        srv.local_latency_ms = statistics.mean(samples)
        srv.min_latency_ms = min(samples)
        srv.jitter_ms = statistics.pstdev(samples) if len(samples) > 1 else 0.0
        srv.packet_loss_pct = ((probes - len(samples)) / probes) * 100.0
    else:
        srv.local_latency_ms = None
        srv.min_latency_ms = None
        srv.jitter_ms = None
        srv.packet_loss_pct = 100.0

    if on_progress is not None:
        on_progress()
    return srv


async def run_local_tcp_tests(
    servers: List[ServerConfig],
    probes: int = 2,
    timeout: float = 3.0,
    max_workers: int = 50,
    on_progress: Optional[Callable[[], None]] = None,
) -> List[ServerConfig]:
    """Concurrently measure real TCP latency, jitter, and packet loss from your local network."""
    if not servers:
        return []
    sem = asyncio.Semaphore(max(1, max_workers))
    tasks = [
        asyncio.create_task(_test_single_server(srv, sem, probes, timeout, on_progress))
        for srv in servers
    ]
    await asyncio.gather(*tasks)
    return servers


def compute_final_score(srv: ServerConfig, max_latency_ms: float = 800.0) -> float:
    """
    Compute a unified 0-100 ranking score combining:
      - Effective latency performance (40%)
      - Source quality & Xray end-to-end verification (25%)
      - Connection stability: low packet loss & jitter (15%)
      - Modern security layer bonus: REALITY > TLS > plain (10%)
      - Historical reliability / uptime % from SQLite history (10%)
    """
    lat = srv.effective_latency_ms
    if lat is None or lat < 0:
        latency_score = 0.0
    else:
        cap = max(max_latency_ms, 100.0)
        latency_score = max(0.0, 100.0 * (1.0 - min(lat, cap) / cap))

    quality_part = min(max(srv.quality_score, 0.0), 100.0)
    if quality_part == 0.0 and srv.source != "v2ray-finder":
        quality_part = 72.0
    if srv.xray_verified:
        quality_part = min(100.0, quality_part + 15.0)

    loss_penalty = srv.packet_loss_pct
    jitter_penalty = min((srv.jitter_ms or 0.0) * 0.4, 30.0)
    stability_score = max(0.0, 100.0 - loss_penalty - jitter_penalty)

    sec = srv.security.lower()
    if sec == "reality":
        security_score = 100.0
    elif sec == "tls":
        security_score = 80.0
    else:
        security_score = 40.0

    # Historical reliability defaults to neutral 75 when no prior runs exist
    history_score = srv.uptime_pct if srv.uptime_pct is not None else 75.0

    score = (
        0.40 * latency_score
        + 0.25 * quality_part
        + 0.15 * stability_score
        + 0.10 * security_score
        + 0.10 * history_score
    )
    srv.final_score = round(score, 2)
    return srv.final_score
