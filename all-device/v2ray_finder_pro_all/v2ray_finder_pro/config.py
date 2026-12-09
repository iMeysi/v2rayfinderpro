"""Configuration management via CLI flags, JSON profiles, .env files, and defaults."""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None


SUPPORTED_PROTOCOLS = ("vless", "vmess", "trojan", "ss")
SUPPORTED_FORMATS = ("txt", "sub", "clash", "singbox", "json", "csv", "html")


@dataclass
class AppConfig:
    protocols: List[str] = field(default_factory=lambda: ["vless"])
    security_filter: Optional[str] = None
    transport_filter: Optional[str] = None
    include_countries: List[str] = field(default_factory=list)
    exclude_countries: List[str] = field(default_factory=list)
    enable_geoip: bool = True
    max_latency_ms: float = 800.0
    min_quality_score: float = 60.0
    health_timeout: float = 5.0
    local_ping: bool = True
    local_ping_probes: int = 2
    local_ping_timeout: float = 3.0
    max_workers: int = 50
    xray_test: bool = False
    xray_path: Optional[str] = None
    test_url: str = "https://www.gstatic.com/generate_204"
    xray_timeout: float = 8.0
    xray_workers: int = 12
    xray_max_candidates: int = 40
    speed_test_top: int = 0
    speed_test_url: str = "https://speed.cloudflare.com/__down?bytes=2000000"
    limit: int = 100
    deduplicate: bool = True
    rename_configs: bool = True
    output_dir: Path = field(default_factory=lambda: Path("output"))
    formats: List[str] = field(default_factory=lambda: ["txt", "sub", "clash", "singbox", "html", "json"])
    extra_files: List[str] = field(default_factory=list)
    extra_urls: List[str] = field(default_factory=list)
    skip_finder: bool = False
    db_path: Path = field(default_factory=lambda: Path("data/history.db"))
    use_history: bool = True
    watch_minutes: float = 0.0
    serve: bool = False
    serve_host: str = "127.0.0.1"
    serve_port: int = 8080
    github_token: Optional[str] = None
    log_file: Optional[str] = None
    copy_to_downloads: bool = False
    menu: bool = False
    no_auto_install: bool = False
    no_color: bool = False


def load_env_file(env_path: Optional[str] = None) -> None:
    """Load environment variables from a .env file without overriding existing ones."""
    path = Path(env_path) if env_path else Path(".env")
    if not path.exists():
        return
    if load_dotenv is not None:
        load_dotenv(dotenv_path=path, override=False)
        return
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def _load_profile(profile_path: Optional[str]) -> Dict[str, Any]:
    if not profile_path:
        return {}
    path = Path(profile_path)
    if not path.exists():
        raise FileNotFoundError(f"Profile file not found: {profile_path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Profile JSON must be an object.")
    return data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="v2ray-finder-pro",
        description=(
            "V2Ray Finder Pro v3 — Discover, GeoIP-tag, local-ping & Xray-verify V2Ray servers, "
            "track uptime history, and export Clash/Sing-box/Base64/HTML dashboards."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    src = parser.add_argument_group("Sources & Profiles")
    src.add_argument("--profile", default=None, help="Path to a JSON preset profile file.")
    src.add_argument("--env-file", default=".env", help="Path to .env file.")
    src.add_argument("--token", default=None, help="GitHub token (overrides GITHUB_TOKEN env var).")
    src.add_argument(
        "--extra-file", action="append", default=[],
        help="Additional local file with V2Ray URIs or Base64 subscription (repeatable).",
    )
    src.add_argument(
        "--extra-url", action="append", default=[],
        help="Additional public subscription URL to fetch and merge (repeatable).",
    )
    src.add_argument(
        "--skip-finder", action="store_true",
        help="Skip v2ray-finder API and only process --extra-file / --extra-url sources.",
    )

    flt = parser.add_argument_group("Protocol, Security & GeoIP Filters")
    flt.add_argument(
        "-p", "--protocols", nargs="+", default=["vless"],
        help="Protocols to include (vless, vmess, trojan, ss, or 'all').",
    )
    flt.add_argument(
        "--security", choices=["reality", "tls", "none", "all"], default="all",
        help="Filter by security layer.",
    )
    flt.add_argument(
        "--transport", choices=["tcp", "ws", "grpc", "xhttp", "httpupgrade", "all"], default="all",
        help="Filter by transport network type.",
    )
    flt.add_argument(
        "--countries", nargs="+", default=[],
        help="Only keep servers from these ISO country codes (e.g. DE NL US).",
    )
    flt.add_argument(
        "--exclude-countries", nargs="+", default=[],
        help="Exclude servers from these ISO country codes (e.g. CN RU).",
    )
    flt.add_argument("--no-geoip", action="store_true", help="Disable GeoIP country/ISP lookup.")
    flt.add_argument("--no-dedup", action="store_true", help="Disable smart deduplication.")
    flt.add_argument("--no-rename", action="store_true", help="Keep original config remarks.")
    flt.add_argument("--limit", type=int, default=100, help="Max top servers to keep (0 = unlimited).")

    tst = parser.add_argument_group("Latency, Stability & Xray-Core Verification")
    tst.add_argument(
        "--max-latency", type=float, default=float(os.getenv("MAX_LATENCY_MS", "800")),
        help="Maximum acceptable latency in milliseconds.",
    )
    tst.add_argument(
        "--min-quality", type=float, default=float(os.getenv("MIN_QUALITY_SCORE", "60")),
        help="Minimum quality score (0-100) requested from v2ray-finder.",
    )
    tst.add_argument(
        "--timeout", type=float, default=float(os.getenv("HEALTH_TIMEOUT", "5")),
        help="Remote health check timeout in seconds.",
    )
    tst.add_argument("--no-local-ping", action="store_true", help="Disable local async TCP ping checks.")
    tst.add_argument("--probes", type=int, default=2, help="TCP ping probes per server.")
    tst.add_argument("--ping-timeout", type=float, default=3.0, help="Per-probe TCP timeout (seconds).")
    tst.add_argument("--workers", type=int, default=50, help="Concurrent TCP ping workers.")
    tst.add_argument(
        "--xray-test", action="store_true",
        help="Verify real end-to-end HTTP connectivity through local Xray-core tunnels.",
    )
    tst.add_argument("--xray-path", default=os.getenv("XRAY_PATH"), help="Path to xray executable.")
    tst.add_argument(
        "--test-url", default="https://www.gstatic.com/generate_204",
        help="Target URL used for real Xray end-to-end proxy delay tests.",
    )
    tst.add_argument("--xray-timeout", type=float, default=8.0, help="Timeout per Xray URL test (seconds).")
    tst.add_argument("--xray-workers", type=int, default=12, help="Concurrent Xray test workers.")
    tst.add_argument(
        "--xray-max-candidates", type=int, default=40,
        help="Max top TCP-tested candidates to send through full Xray verification.",
    )
    tst.add_argument(
        "--speed-test-top", type=int, default=0,
        help="Run download throughput test on top N Xray-verified servers (0 = disabled).",
    )

    exp = parser.add_argument_group("Output, History & Live Server")
    exp.add_argument(
        "-o", "--output-dir", default=os.getenv("OUTPUT_DIR", "output"),
        help="Directory where generated files are saved.",
    )
    exp.add_argument(
        "-f", "--formats", nargs="+", default=["txt", "sub", "clash", "singbox", "html", "json"],
        choices=list(SUPPORTED_FORMATS),
        help="Export formats to generate.",
    )
    exp.add_argument("--db-path", default="data/history.db", help="SQLite history & GeoIP cache path.")
    exp.add_argument("--no-history", action="store_true", help="Disable SQLite uptime history tracking.")
    exp.add_argument("--watch", type=float, default=0.0, help="Auto-refresh every N minutes (0 = run once).")
    exp.add_argument("--serve", action="store_true", help="Start built-in Web Dashboard & Subscription Server.")
    exp.add_argument("--host", default="127.0.0.1", help="Bind host for --serve.")
    exp.add_argument("--port", type=int, default=8080, help="Bind port for --serve.")
    exp.add_argument("--log-file", default=None, help="Optional log file path.")
    exp.add_argument("--copy-to-downloads", action="store_true", help="On Termux, copy exported files to Android Downloads folder.")
    exp.add_argument("--menu", action="store_true", help="Launch interactive quick-start menu.")
    exp.add_argument("--no-auto-install", action="store_true", help="Skip automatic pip dependency installation on startup.")
    exp.add_argument("--no-color", action="store_true", help="Disable colored Rich terminal UI.")

    return parser


def parse_config(argv: Optional[List[str]] = None) -> AppConfig:
    load_env_file(".env")
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.env_file and args.env_file != ".env":
        load_env_file(args.env_file)

    profile = _load_profile(args.profile)

    def pick(key: str, default: Any) -> Any:
        return profile.get(key, default)

    raw_protos = [p.lower().strip() for p in pick("protocols", args.protocols)]
    if "all" in raw_protos:
        protocols = list(SUPPORTED_PROTOCOLS)
    else:
        protocols = [p for p in raw_protos if p in SUPPORTED_PROTOCOLS] or ["vless"]

    security_val = str(pick("security", args.security)).lower()
    transport_val = str(pick("transport", args.transport)).lower()

    token = args.token or profile.get("github_token") or os.getenv("GITHUB_TOKEN")
    if token:
        os.environ["GITHUB_TOKEN"] = token

    inc_countries = [c.upper().strip() for c in pick("countries", args.countries) if c.strip()]
    exc_countries = [c.upper().strip() for c in pick("exclude_countries", args.exclude_countries) if c.strip()]

    return AppConfig(
        protocols=protocols,
        security_filter=None if security_val == "all" else security_val,
        transport_filter=None if transport_val == "all" else transport_val,
        include_countries=inc_countries,
        exclude_countries=exc_countries,
        enable_geoip=not args.no_geoip and bool(pick("enable_geoip", True)),
        max_latency_ms=float(pick("max_latency_ms", args.max_latency)),
        min_quality_score=float(pick("min_quality_score", args.min_quality)),
        health_timeout=float(pick("health_timeout", args.timeout)),
        local_ping=not args.no_local_ping and bool(pick("local_ping", True)),
        local_ping_probes=max(1, int(pick("probes", args.probes))),
        local_ping_timeout=max(0.5, float(pick("ping_timeout", args.ping_timeout))),
        max_workers=max(1, int(pick("workers", args.workers))),
        xray_test=bool(args.xray_test or profile.get("xray_test", False)),
        xray_path=args.xray_path or profile.get("xray_path"),
        test_url=str(pick("test_url", args.test_url)),
        xray_timeout=max(1.0, float(pick("xray_timeout", args.xray_timeout))),
        xray_workers=max(1, int(pick("xray_workers", args.xray_workers))),
        xray_max_candidates=max(1, int(pick("xray_max_candidates", args.xray_max_candidates))),
        speed_test_top=max(0, int(pick("speed_test_top", args.speed_test_top))),
        limit=max(0, int(pick("limit", args.limit))),
        deduplicate=not args.no_dedup and bool(pick("deduplicate", True)),
        rename_configs=not args.no_rename and bool(pick("rename_configs", True)),
        output_dir=Path(str(pick("output_dir", args.output_dir))),
        formats=list(dict.fromkeys(pick("formats", args.formats))),
        extra_files=list(args.extra_file) + list(profile.get("extra_files", [])),
        extra_urls=list(args.extra_url) + list(profile.get("extra_urls", [])),
        skip_finder=bool(args.skip_finder or profile.get("skip_finder", False)),
        db_path=Path(str(pick("db_path", args.db_path))),
        use_history=not args.no_history and bool(pick("use_history", True)),
        watch_minutes=max(0.0, float(pick("watch_minutes", args.watch))),
        serve=bool(args.serve or profile.get("serve", False)),
        serve_host=str(pick("serve_host", args.host)),
        serve_port=int(pick("serve_port", args.port)),
        github_token=token,
        log_file=args.log_file or profile.get("log_file"),
        copy_to_downloads=bool(args.copy_to_downloads or profile.get("copy_to_downloads", False)),
        menu=bool(args.menu),
        no_auto_install=bool(args.no_auto_install),
        no_color=bool(args.no_color),
    )
