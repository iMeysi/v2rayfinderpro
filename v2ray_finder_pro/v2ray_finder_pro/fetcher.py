"""Multi-source config fetcher: v2ray-finder library + custom local files & subscription URLs."""

from __future__ import annotations

import time
import urllib.request
from pathlib import Path
from typing import List, Optional, Tuple

from .config import AppConfig
from .parser import ServerConfig, extract_uris_from_text, parse_uri


class FetchError(RuntimeError):
    """Raised when fetching servers fails with an actionable error message."""


def _fetch_from_v2ray_finder(cfg: AppConfig, retries: int = 2) -> List[ServerConfig]:
    try:
        from v2ray_finder import V2RayServerFinder, RateLimitError
    except ImportError as exc:
        raise FetchError(
            "The 'v2ray-finder' package is not installed. Run: pip install v2ray-finder"
        ) from exc

    last_err: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            finder = V2RayServerFinder.from_env()
            raw_servers = finder.get_servers_with_health(
                check_health=True,
                health_timeout=cfg.health_timeout,
                min_quality_score=cfg.min_quality_score,
                filter_unhealthy=True,
            )
            results: List[ServerConfig] = []
            for item in raw_servers or []:
                uri = item.get("config", "")
                parsed = parse_uri(
                    uri=uri,
                    quality_score=item.get("quality_score", 0.0),
                    remote_latency_ms=item.get("latency_ms"),
                    source="v2ray-finder",
                )
                if parsed is not None:
                    results.append(parsed)
            return results
        except RateLimitError as exc:
            raise FetchError(
                f"GitHub API rate limit exceeded: {exc}\n"
                "Tip: Add a valid GITHUB_TOKEN to your .env file or pass --token <TOKEN>."
            ) from exc
        except Exception as exc:
            err_msg = str(exc)
            if "rate limit" in err_msg.lower():
                raise FetchError(
                    f"GitHub API rate limit exceeded: {err_msg}\n"
                    "Tip: Set a valid GITHUB_TOKEN in your environment or .env file."
                ) from exc
            last_err = exc
            if attempt < retries:
                time.sleep(2 * attempt)

    raise FetchError(f"Failed to fetch servers from v2ray-finder: {last_err}")


def _fetch_from_file(file_path: str) -> List[ServerConfig]:
    path = Path(file_path)
    if not path.exists():
        raise FetchError(f"Input file not found: {file_path}")
    text = path.read_text(encoding="utf-8", errors="ignore")
    uris = extract_uris_from_text(text)
    servers: List[ServerConfig] = []
    for uri in uris:
        parsed = parse_uri(uri, quality_score=0.0, remote_latency_ms=None, source=f"file:{path.name}")
        if parsed is not None:
            servers.append(parsed)
    return servers


def _fetch_from_url(url: str, timeout: float = 15.0) -> List[ServerConfig]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "V2RayFinderPro/3.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        text = resp.read().decode("utf-8", errors="ignore")
    uris = extract_uris_from_text(text)
    servers: List[ServerConfig] = []
    for uri in uris:
        parsed = parse_uri(uri, quality_score=0.0, remote_latency_ms=None, source=f"url:{url[:40]}")
        if parsed is not None:
            servers.append(parsed)
    return servers


def fetch_all_sources(cfg: AppConfig) -> Tuple[List[ServerConfig], List[str]]:
    """Fetch configs from all configured sources. Returns (servers, warnings)."""
    all_servers: List[ServerConfig] = []
    warnings: List[str] = []

    if not cfg.skip_finder:
        try:
            all_servers.extend(_fetch_from_v2ray_finder(cfg))
        except FetchError as exc:
            if not cfg.extra_files and not cfg.extra_urls:
                raise
            warnings.append(str(exc))

    for fp in cfg.extra_files:
        try:
            all_servers.extend(_fetch_from_file(fp))
        except Exception as exc:
            warnings.append(f"Failed to read local file '{fp}': {exc}")

    for url in cfg.extra_urls:
        try:
            all_servers.extend(_fetch_from_url(url))
        except Exception as exc:
            warnings.append(f"Failed to fetch remote subscription '{url}': {exc}")

    return all_servers, warnings
