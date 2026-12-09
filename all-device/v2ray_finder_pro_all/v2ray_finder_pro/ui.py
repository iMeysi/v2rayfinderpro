"""Rich-powered terminal UI with clean plain-text fallback (100% English)."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List

from . import __app_name__, __version__
from .config import AppConfig
from .parser import ServerConfig

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


class TerminalUI:
    def __init__(self, no_color: bool = False) -> None:
        self.use_rich = RICH_AVAILABLE and not no_color
        self.console = Console(no_color=no_color) if self.use_rich else None

    def banner(self, cfg: AppConfig) -> None:
        info = (
            f"Protocols: {', '.join(p.upper() for p in cfg.protocols)} | "
            f"Max Latency: {cfg.max_latency_ms:.0f}ms | "
            f"Local Ping: {'ON' if cfg.local_ping else 'OFF'} | "
            f"Xray Verify: {'ON' if cfg.xray_test else 'OFF'} | "
            f"GeoIP: {'ON' if cfg.enable_geoip else 'OFF'}"
        )
        if self.use_rich and self.console:
            self.console.print(
                Panel.fit(
                    f"[bold cyan]{__app_name__} v{__version__}[/bold cyan]\n[dim]{info}[/dim]",
                    border_style="cyan",
                )
            )
        else:
            print("=" * 84)
            print(f"{__app_name__} v{__version__}")
            print(info)
            print("=" * 84)

    def info(self, msg: str) -> None:
        if self.use_rich and self.console:
            self.console.print(f"[cyan][*][/cyan] {msg}")
        else:
            print(f"[INFO] {msg}")

    def success(self, msg: str) -> None:
        if self.use_rich and self.console:
            self.console.print(f"[bold green][OK][/bold green] {msg}")
        else:
            print(f"[OK] {msg}")

    def warn(self, msg: str) -> None:
        if self.use_rich and self.console:
            self.console.print(f"[bold yellow][WARN][/bold yellow] {msg}")
        else:
            print(f"[WARN] {msg}")

    def error(self, msg: str) -> None:
        if self.use_rich and self.console:
            self.console.print(f"[bold red][ERROR][/bold red] {msg}")
        else:
            print(f"[ERROR] {msg}")

    def show_top_table(self, servers: List[ServerConfig], top_n: int = 15) -> None:
        if self.use_rich and self.console:
            table = Table(
                title=f"Top {min(len(servers), top_n)} Healthy Servers",
                header_style="bold magenta",
            )
            table.add_column("#", justify="right", style="dim")
            table.add_column("Loc")
            table.add_column("Proto", style="cyan")
            table.add_column("Sec", style="magenta")
            table.add_column("Net")
            table.add_column("Latency", justify="right")
            table.add_column("Jitter", justify="right")
            table.add_column("Uptime", justify="right")
            table.add_column("Score", justify="right", style="bold green")
            table.add_column("Endpoint")

            for idx, s in enumerate(servers[:top_n], start=1):
                lat = s.effective_latency_ms
                if lat is None:
                    lat_str = "[dim]N/A[/dim]"
                elif lat <= 150:
                    lat_str = f"[green]{lat:.0f} ms[/green]"
                elif lat <= 350:
                    lat_str = f"[yellow]{lat:.0f} ms[/yellow]"
                else:
                    lat_str = f"[red]{lat:.0f} ms[/red]"
                jit_str = f"{s.jitter_ms:.0f}ms" if s.jitter_ms is not None else "-"
                up_str = f"{s.uptime_pct:.0f}%" if s.uptime_pct is not None else "New"
                loc_str = f"{s.flag} {s.country_code}".strip() if s.country_code else "--"
                proto_str = f"{s.protocol.upper()}{'*' if s.xray_verified else ''}"
                table.add_row(
                    str(idx),
                    loc_str,
                    proto_str,
                    s.security.upper(),
                    s.transport.upper(),
                    lat_str,
                    jit_str,
                    up_str,
                    f"{s.final_score:.1f}",
                    f"{s.host}:{s.port}",
                )
            self.console.print(table)
        else:
            print(f"\nTop {min(len(servers), top_n)} Healthy Servers:")
            print(f"{'#':<4} {'Loc':<5} {'Proto':<8} {'Sec':<8} {'Net':<6} {'Lat(ms)':<9} {'Uptime':<7} {'Score':<6} {'Endpoint'}")
            print("-" * 86)
            for idx, s in enumerate(servers[:top_n], start=1):
                lat = f"{s.effective_latency_ms:.0f}" if s.effective_latency_ms is not None else "N/A"
                up_str = f"{s.uptime_pct:.0f}%" if s.uptime_pct is not None else "New"
                loc = s.country_code or "--"
                print(
                    f"{idx:<4} {loc:<5} {s.protocol.upper():<8} {s.security.upper():<8} "
                    f"{s.transport.upper():<6} {lat:<9} {up_str:<7} {s.final_score:<6.1f} {s.host}:{s.port}"
                )

    def show_exports(self, generated: Dict[str, Path]) -> None:
        if self.use_rich and self.console:
            lines = [f"[bold green]{fmt.upper():<8}[/bold green] -> {path}" for fmt, path in generated.items()]
            self.console.print(Panel("\n".join(lines), title="Exported Artifacts", border_style="green"))
        else:
            print("\nExported Artifacts:")
            for fmt, path in generated.items():
                print(f"  [{fmt.upper():<7}] {path}")

    def show_server_endpoints(self, host: str, port: int) -> None:
        base = f"http://{host}:{port}"
        lines = [
            f"Dashboard       : {base}/",
            f"Base64 Sub URL  : {base}/sub",
            f"Raw URIs        : {base}/sub/raw",
            f"Clash Meta YAML : {base}/sub/clash",
            f"Sing-box JSON   : {base}/sub/singbox",
            f"JSON API        : {base}/api/servers",
        ]
        if self.use_rich and self.console:
            self.console.print(Panel("\n".join(lines), title="Live Subscription Server Running", border_style="bright_blue"))
        else:
            print("\nLive Subscription Server Running:")
            for ln in lines:
                print("  " + ln)
