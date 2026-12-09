"""Optional real end-to-end HTTP URL delay & download speed tester via local Xray-core."""

from __future__ import annotations

import asyncio
import json
import shutil
import socket
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .parser import ServerConfig


def find_xray_binary(custom_path: Optional[str] = None) -> Optional[str]:
    """Locate the xray binary from custom path or system PATH."""
    if custom_path:
        p = Path(custom_path)
        if p.exists() and p.is_file():
            return str(p)
        return None
    for candidate in ("xray", "xray.exe"):
        found = shutil.which(candidate)
        if found:
            return found
    return None


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _build_stream_settings(srv: ServerConfig) -> Dict[str, Any]:
    stream: Dict[str, Any] = {
        "network": srv.transport or "tcp",
        "security": srv.security if srv.security in ("tls", "reality") else "none",
    }

    if srv.security == "tls":
        tls_cfg: Dict[str, Any] = {"allowInsecure": srv.allow_insecure}
        if srv.sni:
            tls_cfg["serverName"] = srv.sni
        if srv.fingerprint:
            tls_cfg["fingerprint"] = srv.fingerprint
        if srv.alpn:
            tls_cfg["alpn"] = srv.alpn
        stream["tlsSettings"] = tls_cfg
    elif srv.security == "reality":
        reality_cfg: Dict[str, Any] = {
            "publicKey": srv.pbk,
            "shortId": srv.sid,
            "fingerprint": srv.fingerprint or "chrome",
        }
        if srv.sni:
            reality_cfg["serverName"] = srv.sni
        if srv.spx:
            reality_cfg["spiderX"] = srv.spx
        stream["realitySettings"] = reality_cfg

    net = (srv.transport or "tcp").lower()
    if net == "ws":
        ws_cfg: Dict[str, Any] = {"path": srv.path or "/"}
        if srv.host_header:
            ws_cfg["headers"] = {"Host": srv.host_header}
        stream["wsSettings"] = ws_cfg
    elif net == "grpc":
        stream["grpcSettings"] = {"serviceName": srv.service_name or srv.path.lstrip("/")}
    elif net == "xhttp":
        xhttp_cfg: Dict[str, Any] = {"path": srv.path or "/"}
        if srv.host_header:
            xhttp_cfg["host"] = srv.host_header
        if srv.xhttp_mode:
            xhttp_cfg["mode"] = srv.xhttp_mode
        stream["xhttpSettings"] = xhttp_cfg
    elif net == "httpupgrade":
        hu_cfg: Dict[str, Any] = {"path": srv.path or "/"}
        if srv.host_header:
            hu_cfg["host"] = srv.host_header
        stream["httpupgradeSettings"] = hu_cfg
    elif net == "tcp" and srv.header_type == "http":
        stream["tcpSettings"] = {
            "header": {
                "type": "http",
                "request": {
                    "path": [srv.path or "/"],
                    "headers": {"Host": [srv.host_header]} if srv.host_header else {},
                },
            }
        }
    return stream


def build_xray_outbound(srv: ServerConfig) -> Dict[str, Any]:
    """Convert a ServerConfig into a valid Xray-core outbound JSON object."""
    proto = srv.protocol.lower()
    if proto == "vless":
        user: Dict[str, Any] = {
            "id": srv.credential,
            "encryption": srv.encryption or "none",
        }
        if srv.flow:
            user["flow"] = srv.flow
        return {
            "tag": "proxy",
            "protocol": "vless",
            "settings": {"vnext": [{"address": srv.host, "port": srv.port, "users": [user]}]},
            "streamSettings": _build_stream_settings(srv),
        }

    if proto == "vmess":
        return {
            "tag": "proxy",
            "protocol": "vmess",
            "settings": {
                "vnext": [
                    {
                        "address": srv.host,
                        "port": srv.port,
                        "users": [
                            {
                                "id": srv.credential,
                                "security": srv.encryption or "auto",
                            }
                        ],
                    }
                ]
            },
            "streamSettings": _build_stream_settings(srv),
        }

    if proto == "trojan":
        return {
            "tag": "proxy",
            "protocol": "trojan",
            "settings": {
                "servers": [{"address": srv.host, "port": srv.port, "password": srv.credential}]
            },
            "streamSettings": _build_stream_settings(srv),
        }

    if proto == "ss":
        return {
            "tag": "proxy",
            "protocol": "shadowsocks",
            "settings": {
                "servers": [
                    {
                        "address": srv.host,
                        "port": srv.port,
                        "method": srv.ss_method or "aes-256-gcm",
                        "password": srv.credential,
                    }
                ]
            },
        }

    raise ValueError(f"Unsupported protocol for Xray outbound: {proto}")


def build_xray_config(srv: ServerConfig, local_http_port: int) -> Dict[str, Any]:
    """Build a complete minimal Xray-core config exposing a local HTTP proxy inbound."""
    return {
        "log": {"loglevel": "none"},
        "inbounds": [
            {
                "tag": "http-in",
                "listen": "127.0.0.1",
                "port": local_http_port,
                "protocol": "http",
                "settings": {},
            }
        ],
        "outbounds": [build_xray_outbound(srv)],
    }


def _http_via_proxy(proxy_port: int, url: str, timeout: float, read_bytes: int = 0) -> Optional[tuple]:
    """Perform an HTTP GET through the local Xray HTTP proxy and return (elapsed_ms, bytes_read)."""
    proxy_url = f"http://127.0.0.1:{proxy_port}"
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
    )
    req = urllib.request.Request(url, headers={"User-Agent": "V2RayFinderPro/3.0"})
    start = time.perf_counter()
    try:
        with opener.open(req, timeout=timeout) as resp:
            if resp.status >= 400:
                return None
            if read_bytes > 0:
                data = resp.read(read_bytes)
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                return elapsed_ms, len(data)
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return elapsed_ms, 0
    except Exception:
        return None


async def _wait_for_port(port: int, timeout: float = 2.5) -> bool:
    deadline = time.perf_counter() + timeout
    while time.perf_counter() < deadline:
        try:
            _, writer = await asyncio.wait_for(asyncio.open_connection("127.0.0.1", port), timeout=0.25)
            writer.close()
            await writer.wait_closed()
            return True
        except Exception:
            await asyncio.sleep(0.08)
    return False


async def _verify_single_server(
    srv: ServerConfig,
    xray_bin: str,
    test_url: str,
    timeout: float,
    sem: asyncio.Semaphore,
    speed_url: Optional[str] = None,
    on_progress: Optional[Callable[[], None]] = None,
) -> ServerConfig:
    async with sem:
        port = _pick_free_port()
        cfg = build_xray_config(srv, local_http_port=port)
        proc = None
        tmp_path: Optional[Path] = None
        try:
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
                json.dump(cfg, tf)
                tmp_path = Path(tf.name)

            proc = await asyncio.create_subprocess_exec(
                xray_bin, "run", "-c", str(tmp_path),
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )

            ready = await _wait_for_port(port, timeout=2.5)
            if ready:
                res = await asyncio.to_thread(_http_via_proxy, port, test_url, timeout, 0)
                if res is not None:
                    srv.real_delay_ms = res[0]
                    srv.xray_verified = True

                    if speed_url:
                        spd = await asyncio.to_thread(_http_via_proxy, port, speed_url, max(timeout, 12.0), 2_000_000)
                        if spd is not None and spd[0] > 0 and spd[1] > 0:
                            seconds = spd[0] / 1000.0
                            srv.download_mbps = (spd[1] * 8.0) / (seconds * 1_000_000.0)
        except Exception:
            pass
        finally:
            if proc is not None:
                try:
                    proc.terminate()
                    await asyncio.wait_for(proc.wait(), timeout=2.0)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except Exception:
                    pass

    if on_progress is not None:
        on_progress()
    return srv


async def run_xray_verification(
    servers: List[ServerConfig],
    xray_bin: str,
    test_url: str = "https://www.gstatic.com/generate_204",
    timeout: float = 8.0,
    max_workers: int = 12,
    on_progress: Optional[Callable[[], None]] = None,
) -> List[ServerConfig]:
    """Verify real end-to-end HTTP connectivity for each server through local Xray-core."""
    if not servers:
        return []
    sem = asyncio.Semaphore(max(1, max_workers))
    tasks = [
        asyncio.create_task(
            _verify_single_server(srv, xray_bin, test_url, timeout, sem, None, on_progress)
        )
        for srv in servers
    ]
    await asyncio.gather(*tasks)
    return servers


async def run_xray_speed_tests(
    servers: List[ServerConfig],
    xray_bin: str,
    test_url: str,
    speed_url: str,
    timeout: float = 12.0,
    max_workers: int = 4,
    on_progress: Optional[Callable[[], None]] = None,
) -> List[ServerConfig]:
    """Measure real download throughput (Mbps) on top servers via Xray-core."""
    if not servers:
        return []
    sem = asyncio.Semaphore(max(1, max_workers))
    tasks = [
        asyncio.create_task(
            _verify_single_server(srv, xray_bin, test_url, timeout, sem, speed_url, on_progress)
        )
        for srv in servers
    ]
    await asyncio.gather(*tasks)
    return servers
