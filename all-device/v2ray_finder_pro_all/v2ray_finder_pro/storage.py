"""SQLite persistence layer for server uptime history and GeoIP caching."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from .parser import ServerConfig


class HistoryStore:
    """Tracks per-server check history, uptime percentage, and cached GeoIP records."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS server_stats (
                    server_key TEXT PRIMARY KEY,
                    protocol TEXT NOT NULL,
                    host TEXT NOT NULL,
                    port INTEGER NOT NULL,
                    country_code TEXT DEFAULT '',
                    total_checks INTEGER NOT NULL DEFAULT 0,
                    success_checks INTEGER NOT NULL DEFAULT 0,
                    avg_latency_ms REAL,
                    best_latency_ms REAL,
                    last_seen REAL NOT NULL,
                    last_status TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS geoip_cache (
                    ip TEXT PRIMARY KEY,
                    country_code TEXT DEFAULT '',
                    country_name TEXT DEFAULT '',
                    city TEXT DEFAULT '',
                    isp TEXT DEFAULT '',
                    updated_at REAL NOT NULL
                );
                """
            )

    def get_cached_geoip(self, ips: Iterable[str], max_age_seconds: float = 86400 * 7) -> Dict[str, Dict[str, str]]:
        ip_list = list(dict.fromkeys(ip for ip in ips if ip))
        if not ip_list:
            return {}
        cutoff = time.time() - max_age_seconds
        out: Dict[str, Dict[str, str]] = {}
        with self._connect() as conn:
            for idx in range(0, len(ip_list), 200):
                chunk = ip_list[idx:idx + 200]
                placeholders = ",".join("?" for _ in chunk)
                rows = conn.execute(
                    f"SELECT ip, country_code, country_name, city, isp FROM geoip_cache "
                    f"WHERE ip IN ({placeholders}) AND updated_at >= ?",
                    [*chunk, cutoff],
                ).fetchall()
                for r in rows:
                    out[r["ip"]] = {
                        "country_code": r["country_code"] or "",
                        "country_name": r["country_name"] or "",
                        "city": r["city"] or "",
                        "isp": r["isp"] or "",
                    }
        return out

    def save_geoip_batch(self, records: Dict[str, Dict[str, str]]) -> None:
        if not records:
            return
        now = time.time()
        rows = [
            (
                ip,
                info.get("country_code", ""),
                info.get("country_name", ""),
                info.get("city", ""),
                info.get("isp", ""),
                now,
            )
            for ip, info in records.items()
        ]
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO geoip_cache (ip, country_code, country_name, city, isp, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(ip) DO UPDATE SET
                    country_code = excluded.country_code,
                    country_name = excluded.country_name,
                    city = excluded.city,
                    isp = excluded.isp,
                    updated_at = excluded.updated_at
                """,
                rows,
            )

    def record_outcomes(self, results: List[Tuple[ServerConfig, bool]]) -> None:
        """Record pass/fail check outcomes and update rolling averages."""
        if not results:
            return
        now = time.time()
        with self._connect() as conn:
            for srv, passed in results:
                key = srv.storage_key
                lat = srv.effective_latency_ms if passed else None
                existing = conn.execute(
                    "SELECT total_checks, success_checks, avg_latency_ms, best_latency_ms "
                    "FROM server_stats WHERE server_key = ?",
                    (key,),
                ).fetchone()

                if existing is None:
                    total = 1
                    succ = 1 if passed else 0
                    avg_lat = lat
                    best_lat = lat
                else:
                    total = existing["total_checks"] + 1
                    succ = existing["success_checks"] + (1 if passed else 0)
                    prev_avg = existing["avg_latency_ms"]
                    prev_best = existing["best_latency_ms"]
                    if lat is not None:
                        if prev_avg is None:
                            avg_lat = lat
                        else:
                            # Exponential moving average favoring recent observations
                            avg_lat = 0.6 * lat + 0.4 * prev_avg
                        best_lat = min(lat, prev_best) if prev_best is not None else lat
                    else:
                        avg_lat = prev_avg
                        best_lat = prev_best

                conn.execute(
                    """
                    INSERT INTO server_stats (
                        server_key, protocol, host, port, country_code,
                        total_checks, success_checks, avg_latency_ms, best_latency_ms,
                        last_seen, last_status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(server_key) DO UPDATE SET
                        country_code = CASE WHEN excluded.country_code != '' THEN excluded.country_code ELSE server_stats.country_code END,
                        total_checks = excluded.total_checks,
                        success_checks = excluded.success_checks,
                        avg_latency_ms = excluded.avg_latency_ms,
                        best_latency_ms = excluded.best_latency_ms,
                        last_seen = excluded.last_seen,
                        last_status = excluded.last_status
                    """,
                    (
                        key,
                        srv.protocol,
                        srv.host,
                        srv.port,
                        srv.country_code,
                        total,
                        succ,
                        avg_lat,
                        best_lat,
                        now,
                        "ok" if passed else "fail",
                    ),
                )

    def enrich_with_history(self, servers: List[ServerConfig]) -> None:
        """Populate uptime_pct and checks_total on each ServerConfig from SQLite history."""
        if not servers:
            return
        keys = [s.storage_key for s in servers]
        stats_map: Dict[str, Tuple[int, int]] = {}
        with self._connect() as conn:
            for idx in range(0, len(keys), 200):
                chunk = keys[idx:idx + 200]
                placeholders = ",".join("?" for _ in chunk)
                rows = conn.execute(
                    f"SELECT server_key, total_checks, success_checks FROM server_stats "
                    f"WHERE server_key IN ({placeholders})",
                    chunk,
                ).fetchall()
                for r in rows:
                    stats_map[r["server_key"]] = (r["total_checks"], r["success_checks"])

        for srv in servers:
            rec = stats_map.get(srv.storage_key)
            if rec and rec[0] > 0:
                total, succ = rec
                srv.checks_total = total
                srv.uptime_pct = (succ / total) * 100.0
