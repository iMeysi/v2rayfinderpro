"""Async DNS resolution, batched GeoIP country/ISP lookup, and flag emoji helpers."""

from __future__ import annotations

import asyncio
import ipaddress
import json
import urllib.request
from typing import Dict, List, Optional

from .parser import ServerConfig
from .storage import HistoryStore


def country_code_to_flag(code: str) -> str:
    """Convert a 2-letter ISO country code (e.g. 'DE') into its flag emoji."""
    cc = (code or "").strip().upper()
    if len(cc) != 2 or not cc.isalpha():
        return ""
    return chr(0x1F1E6 + ord(cc[0]) - ord("A")) + chr(0x1F1E6 + ord(cc[1]) - ord("A"))


async def _resolve_host(host: str, sem: asyncio.Semaphore) -> str:
    clean = host.strip("[]")
    try:
        ipaddress.ip_address(clean)
        return clean
    except ValueError:
        pass
    loop = asyncio.get_running_loop()
    async with sem:
        try:
            infos = await asyncio.wait_for(loop.getaddrinfo(clean, None), timeout=3.0)
            if infos:
                return str(infos[0][4][0])
        except Exception:
            return ""
    return ""


def _query_ip_api_batch(ips: List[str], timeout: float = 8.0) -> Dict[str, Dict[str, str]]:
    """Query ip-api.com batch endpoint (up to 100 IPs per request, free tier)."""
    if not ips:
        return {}
    payload = json.dumps(
        [{"query": ip, "fields": "status,query,countryCode,country,city,isp"} for ip in ips]
    ).encode("utf-8")
    req = urllib.request.Request(
        "http://ip-api.com/batch",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "V2RayFinderPro/3.0",
        },
        method="POST",
    )
    results: Dict[str, Dict[str, str]] = {}
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        if isinstance(data, list):
            for entry in data:
                if isinstance(entry, dict) and entry.get("status") == "success":
                    ip = str(entry.get("query", ""))
                    if ip:
                        results[ip] = {
                            "country_code": str(entry.get("countryCode", "")).upper(),
                            "country_name": str(entry.get("country", "")),
                            "city": str(entry.get("city", "")),
                            "isp": str(entry.get("isp", "")),
                        }
    except Exception:
        pass
    return results


async def enrich_servers_geoip(
    servers: List[ServerConfig],
    store: Optional[HistoryStore] = None,
    max_dns_workers: int = 40,
) -> None:
    """Resolve hostnames to IPs and enrich servers with country, city, ISP, and flag."""
    if not servers:
        return

    sem = asyncio.Semaphore(max(1, max_dns_workers))
    unique_hosts = list(dict.fromkeys(s.host for s in servers))
    resolved_list = await asyncio.gather(*(_resolve_host(h, sem) for h in unique_hosts))
    host_to_ip = dict(zip(unique_hosts, resolved_list))

    for s in servers:
        s.ip = host_to_ip.get(s.host, "")

    unique_ips = list(dict.fromkeys(ip for ip in host_to_ip.values() if ip))
    if not unique_ips:
        return

    geo_map: Dict[str, Dict[str, str]] = {}
    if store is not None:
        geo_map.update(store.get_cached_geoip(unique_ips))

    missing_ips = [ip for ip in unique_ips if ip not in geo_map]
    if missing_ips:
        newly_fetched: Dict[str, Dict[str, str]] = {}
        # Fetch in batches of 95 IPs via background thread to avoid blocking event loop
        for idx in range(0, len(missing_ips), 95):
            chunk = missing_ips[idx:idx + 95]
            batch_res = await asyncio.to_thread(_query_ip_api_batch, chunk)
            newly_fetched.update(batch_res)
        geo_map.update(newly_fetched)
        if store is not None and newly_fetched:
            store.save_geoip_batch(newly_fetched)

    for s in servers:
        info = geo_map.get(s.ip)
        if info:
            s.country_code = info.get("country_code", "")
            s.country_name = info.get("country_name", "")
            s.city = info.get("city", "")
            s.isp = info.get("isp", "")
            s.flag = country_code_to_flag(s.country_code)
