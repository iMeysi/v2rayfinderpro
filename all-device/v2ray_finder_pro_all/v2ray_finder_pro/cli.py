"""Main CLI pipeline, Xray/GeoIP orchestration, watch scheduler, and live server runner."""

from __future__ import annotations

import asyncio
import logging
import sys
import threading
import time
from typing import List, Optional, Tuple

from .bootstrap import copy_to_android_downloads, is_termux, prompt_menu_argv
from .config import AppConfig, parse_config
from .exporter import export_all
from .fetcher import FetchError, fetch_all_sources
from .geoip import enrich_servers_geoip
from .parser import ServerConfig, deduplicate_servers, rename_config_uri
from .storage import HistoryStore
from .tester import compute_final_score, run_local_tcp_tests
from .ui import RICH_AVAILABLE, TerminalUI
from .web_server import SubscriptionState, create_server
from .xray_tester import find_xray_binary, run_xray_speed_tests, run_xray_verification


def _setup_logging(log_file: Optional[str]) -> None:
    if not log_file:
        return
    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )


def filter_servers_pre(servers: List[ServerConfig], cfg: AppConfig) -> List[ServerConfig]:
    """Filter servers by protocol, security layer, and transport before network probing."""
    out: List[ServerConfig] = []
    for s in servers:
        if s.protocol.lower() not in cfg.protocols:
            continue
        if cfg.security_filter and s.security.lower() != cfg.security_filter:
            continue
        if cfg.transport_filter and s.transport.lower() != cfg.transport_filter:
            continue
        out.append(s)
    return out


def filter_servers_geo(servers: List[ServerConfig], cfg: AppConfig) -> List[ServerConfig]:
    """Filter servers by include/exclude ISO country codes."""
    if not cfg.include_countries and not cfg.exclude_countries:
        return servers
    out: List[ServerConfig] = []
    for s in servers:
        cc = (s.country_code or "").upper()
        if cfg.include_countries and cc not in cfg.include_countries:
            continue
        if cfg.exclude_countries and cc in cfg.exclude_countries:
            continue
        out.append(s)
    return out


def _run_with_progress(ui: TerminalUI, label: str, total: int, coro_factory) -> None:
    if ui.use_rich and RICH_AVAILABLE and total > 0:
        from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed}/{task.total}"),
            TimeElapsedColumn(),
            console=ui.console,
        ) as progress:
            tid = progress.add_task(label, total=total)
            asyncio.run(coro_factory(lambda: progress.advance(tid, 1)))
    else:
        asyncio.run(coro_factory(None))


def execute_scan(cfg: AppConfig, ui: TerminalUI) -> Tuple[int, List[ServerConfig]]:
    """Run a single full discovery, testing, GeoIP, scoring, and export pipeline."""
    ui.banner(cfg)
    ui.info("Fetching server configs from configured sources...")
    logging.info("Starting scan pipeline")

    try:
        raw_servers, warnings = fetch_all_sources(cfg)
    except FetchError as exc:
        ui.error(str(exc))
        logging.error("Fetch failed: %s", exc)
        return 1, []

    for w in warnings:
        ui.warn(w)

    if not raw_servers:
        ui.warn("No configs were returned by any source.")
        return 0, []

    ui.info(f"Fetched {len(raw_servers)} raw configs.")

    filtered = filter_servers_pre(raw_servers, cfg)
    ui.info(f"After protocol/security/transport filters: {len(filtered)} configs.")

    if cfg.deduplicate:
        filtered = deduplicate_servers(filtered)
        ui.info(f"After smart deduplication: {len(filtered)} unique configs.")

    if not filtered:
        ui.warn("No configs matched your filter criteria.")
        return 0, []

    store: Optional[HistoryStore] = HistoryStore(cfg.db_path) if cfg.use_history else None
    outcomes: List[Tuple[ServerConfig, bool]] = []

    if cfg.local_ping:
        ui.info(
            f"Running local async TCP ping ({len(filtered)} servers, "
            f"{cfg.local_ping_probes} probes, {cfg.max_workers} workers)..."
        )
        _run_with_progress(
            ui,
            "TCP Latency Probes...",
            len(filtered),
            lambda cb: run_local_tcp_tests(
                filtered,
                probes=cfg.local_ping_probes,
                timeout=cfg.local_ping_timeout,
                max_workers=cfg.max_workers,
                on_progress=cb,
            ),
        )
        reachable: List[ServerConfig] = []
        for s in filtered:
            ok = s.local_latency_ms is not None
            outcomes.append((s, ok))
            if ok:
                reachable.append(s)
        filtered = reachable
        ui.info(f"Reachable from your local network: {len(filtered)} servers.")

    if not filtered:
        if store and outcomes:
            store.record_outcomes(outcomes)
        ui.warn("No servers responded to local TCP probes.")
        return 0, []

    # Optional real end-to-end Xray-core verification
    if cfg.xray_test:
        xray_bin = find_xray_binary(cfg.xray_path)
        if not xray_bin:
            ui.warn(
                "Xray executable not found in PATH (or --xray-path). "
                "Skipping real URL tests and falling back to TCP ping results."
            )
        else:
            filtered.sort(
                key=lambda s: s.effective_latency_ms if s.effective_latency_ms is not None else float("inf")
            )
            candidates = filtered[:cfg.xray_max_candidates]
            ui.info(
                f"Running real end-to-end Xray HTTP tests on top {len(candidates)} candidates "
                f"(URL: {cfg.test_url})..."
            )
            _run_with_progress(
                ui,
                "Xray End-to-End Verify...",
                len(candidates),
                lambda cb: run_xray_verification(
                    candidates,
                    xray_bin=xray_bin,
                    test_url=cfg.test_url,
                    timeout=cfg.xray_timeout,
                    max_workers=cfg.xray_workers,
                    on_progress=cb,
                ),
            )
            verified = [s for s in candidates if s.xray_verified]
            ui.info(f"Xray end-to-end verified: {len(verified)} / {len(candidates)} servers.")
            filtered = verified

            if cfg.speed_test_top > 0 and filtered:
                filtered.sort(key=lambda s: s.real_delay_ms if s.real_delay_ms is not None else float("inf"))
                speed_targets = filtered[:cfg.speed_test_top]
                ui.info(f"Running download speed benchmark on top {len(speed_targets)} Xray-verified servers...")
                _run_with_progress(
                    ui,
                    "Speed Benchmarking...",
                    len(speed_targets),
                    lambda cb: run_xray_speed_tests(
                        speed_targets,
                        xray_bin=xray_bin,
                        test_url=cfg.test_url,
                        speed_url=cfg.speed_test_url,
                        timeout=max(cfg.xray_timeout, 12.0),
                        max_workers=4,
                        on_progress=cb,
                    ),
                )

    # GeoIP lookup + country filtering
    if cfg.enable_geoip and filtered:
        ui.info(f"Resolving GeoIP locations for {len(filtered)} servers...")
        asyncio.run(enrich_servers_geoip(filtered, store=store))
        filtered = filter_servers_geo(filtered, cfg)
        if cfg.include_countries or cfg.exclude_countries:
            ui.info(f"After country filters: {len(filtered)} servers.")

    # Update & query historical uptime metrics
    if store is not None:
        if outcomes:
            store.record_outcomes(outcomes)
        else:
            store.record_outcomes([(s, True) for s in filtered])
        store.enrich_with_history(filtered)

    # Latency threshold & composite scoring
    final_servers: List[ServerConfig] = []
    for s in filtered:
        lat = s.effective_latency_ms
        if lat is not None and lat <= cfg.max_latency_ms:
            compute_final_score(s, max_latency_ms=cfg.max_latency_ms)
            final_servers.append(s)

    if not final_servers:
        ui.warn(f"No servers found with latency under {cfg.max_latency_ms:.0f}ms.")
        return 0, []

    final_servers.sort(
        key=lambda s: (
            -s.final_score,
            s.effective_latency_ms if s.effective_latency_ms is not None else float("inf"),
        )
    )

    if cfg.limit > 0:
        final_servers = final_servers[:cfg.limit]

    if cfg.rename_configs:
        for idx, s in enumerate(final_servers, start=1):
            rename_config_uri(s, rank=idx)

    ui.show_top_table(final_servers)
    generated = export_all(final_servers, cfg.output_dir, cfg.formats, cfg.protocols)
    ui.show_exports(generated)
    if cfg.copy_to_downloads and is_termux():
        dest = copy_to_android_downloads(cfg.output_dir)
        if dest:
            ui.success(f"Copied exported files to Android Downloads: {dest}")
        else:
            ui.warn("Android Downloads folder not accessible. Run 'termux-setup-storage' once in Termux.")
    logging.info("Scan finished: %d healthy servers exported.", len(final_servers))
    return 0, final_servers


def main(argv: Optional[List[str]] = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if "--menu" in raw_argv:
        chosen = prompt_menu_argv()
        if chosen is None:
            return 0
        raw_argv = chosen
    cfg = parse_config(raw_argv)
    _setup_logging(cfg.log_file)
    ui = TerminalUI(no_color=cfg.no_color)

    if cfg.serve:
        code, servers = execute_scan(cfg, ui)
        state = SubscriptionState(servers)

        def _refresh_action() -> None:
            _, fresh = execute_scan(cfg, ui)
            if fresh:
                state.update(fresh)

        httpd = create_server(cfg.serve_host, cfg.serve_port, state, on_refresh=_refresh_action)
        ui.show_server_endpoints(cfg.serve_host, cfg.serve_port)

        if cfg.watch_minutes > 0:
            ui.info(f"Auto-refresh enabled every {cfg.watch_minutes:g} minute(s) alongside web server.")

            def _watch_loop() -> None:
                while True:
                    time.sleep(cfg.watch_minutes * 60.0)
                    _refresh_action()

            threading.Thread(target=_watch_loop, daemon=True).start()

        ui.info("Press Ctrl+C to stop the server.")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            ui.info("Live subscription server stopped.")
        finally:
            httpd.server_close()
        return code

    if cfg.watch_minutes <= 0:
        code, _ = execute_scan(cfg, ui)
        return code

    ui.info(f"Watch mode active: refreshing every {cfg.watch_minutes:g} minute(s) (Ctrl+C to quit).")
    try:
        while True:
            execute_scan(cfg, ui)
            ui.info(f"Sleeping for {cfg.watch_minutes:g} minute(s) until next scan...")
            time.sleep(cfg.watch_minutes * 60.0)
    except KeyboardInterrupt:
        ui.info("Watch scheduler stopped by user.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
