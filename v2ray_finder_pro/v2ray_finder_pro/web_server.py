"""Built-in local HTTP Dashboard & Live Subscription Server (zero external web dependencies)."""

from __future__ import annotations

import json
import threading
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable, List, Optional

from .exporter import (
    render_base64_sub,
    render_clash_yaml,
    render_html_dashboard,
    render_json_report,
    render_singbox_json,
)
from .parser import ServerConfig


class SubscriptionState:
    """Thread-safe container holding the latest scan results for the live HTTP server."""

    def __init__(self, servers: Optional[List[ServerConfig]] = None) -> None:
        self._lock = threading.RLock()
        self._servers: List[ServerConfig] = list(servers or [])
        self._updated_at: str = datetime.now().isoformat(timespec="seconds")
        self._refreshing: bool = False

    def update(self, servers: List[ServerConfig]) -> None:
        with self._lock:
            self._servers = list(servers)
            self._updated_at = datetime.now().isoformat(timespec="seconds")

    def snapshot(self) -> List[ServerConfig]:
        with self._lock:
            return list(self._servers)

    def status(self) -> dict:
        with self._lock:
            return {
                "total_servers": len(self._servers),
                "updated_at": self._updated_at,
                "refreshing": self._refreshing,
            }

    def set_refreshing(self, value: bool) -> None:
        with self._lock:
            self._refreshing = value


def create_server(
    host: str,
    port: int,
    state: SubscriptionState,
    on_refresh: Optional[Callable[[], None]] = None,
) -> ThreadingHTTPServer:
    """Create a configured ThreadingHTTPServer serving dashboard & subscription endpoints."""

    class Handler(BaseHTTPRequestHandler):
        def _send(self, content: bytes, content_type: str, status: int = HTTPStatus.OK, extra_headers: Optional[dict] = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0].rstrip("/") or "/"
            servers = state.snapshot()

            if path == "/":
                body = render_html_dashboard(servers, live_mode=True).encode("utf-8")
                self._send(body, "text/html; charset=utf-8")
            elif path == "/sub":
                body = render_base64_sub(servers).encode("utf-8")
                self._send(
                    body,
                    "text/plain; charset=utf-8",
                    extra_headers={"Profile-Title": "V2Ray-Finder-Pro"},
                )
            elif path == "/sub/raw":
                body = ("\n".join(s.final_config for s in servers) + ("\n" if servers else "")).encode("utf-8")
                self._send(body, "text/plain; charset=utf-8")
            elif path == "/sub/clash":
                body = render_clash_yaml(servers).encode("utf-8")
                self._send(body, "text/yaml; charset=utf-8")
            elif path == "/sub/singbox":
                body = render_singbox_json(servers).encode("utf-8")
                self._send(body, "application/json; charset=utf-8")
            elif path == "/api/servers":
                body = render_json_report(servers).encode("utf-8")
                self._send(body, "application/json; charset=utf-8")
            elif path == "/api/status":
                body = json.dumps(state.status(), indent=2).encode("utf-8")
                self._send(body, "application/json; charset=utf-8")
            else:
                self._send(b'{"error":"Not Found"}', "application/json; charset=utf-8", HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0].rstrip("/")
            if path == "/api/refresh":
                if on_refresh is not None and not state.status()["refreshing"]:
                    def _worker() -> None:
                        state.set_refreshing(True)
                        try:
                            on_refresh()
                        finally:
                            state.set_refreshing(False)

                    threading.Thread(target=_worker, daemon=True).start()
                    self._send(b'{"status":"refresh_started"}', "application/json; charset=utf-8", HTTPStatus.ACCEPTED)
                else:
                    self._send(b'{"status":"busy_or_unavailable"}', "application/json; charset=utf-8", HTTPStatus.OK)
            else:
                self._send(b'{"error":"Not Found"}', "application/json; charset=utf-8", HTTPStatus.NOT_FOUND)

        def log_message(self, format: str, *args: object) -> None:
            # Suppress default noisy stderr request logs
            return

    return ThreadingHTTPServer((host, port), Handler)
