# V2Ray Finder Pro (v3.0)

A fast, modular, 100% English Python toolkit for discovering, parsing, GeoIP-tagging, verifying, ranking, and serving healthy V2Ray proxy configurations (`VLESS`, `VMess`, `Trojan`, and `Shadowsocks`).

## Highlights & Features

- **Multi-Protocol Support & Deep Filtering:** Parse and filter `vless://`, `vmess://`, `trojan://`, and `ss://` (SIP002 & legacy) by security (`reality`, `tls`, `none`), transport (`tcp`, `ws`, `grpc`, `xhttp`, `httpupgrade`), and ISO country codes (`--countries`, `--exclude-countries`).
- **Concurrent Local TCP Ping & Stability Metrics:** Uses `asyncio` with configurable concurrency (`--workers`) and multiple probes (`--probes`) to measure real RTT, jitter, and packet loss directly from your own network.
- **Optional Real End-to-End Xray-Core Verification (`--xray-test`):** Automatically generates temporary Xray configs, runs isolated local proxy tunnels, measures real HTTP delay (`https://www.gstatic.com/generate_204`), and supports optional download speed benchmarking (`--speed-test-top`).
- **GeoIP Country Lookup & Flag Tagging:** Async DNS resolution + batched GeoIP enrichment (country, city, ISP, flag emoji) cached locally in SQLite so repeat scans are instant.
- **SQLite Uptime History (`data/history.db`):** Tracks pass/fail rates across runs so consistently reliable servers rank above flaky endpoints.
- **Smart Composite Scoring (0-100):** Combines latency (40%), quality + Xray verification (25%), connection stability (15%), security protocol tier `REALITY > TLS` (10%), and historical uptime (10%).
- **7 Export Formats:**
  - `txt` — Plaintext URI list
  - `sub` — Base64 subscription ready for v2rayNG, Hiddify, Streisand, Shadowrocket
  - `clash` — Clash Meta / Mihomo YAML with `PROXY`, `AUTO-FASTEST`, and `FALLBACK` groups
  - `singbox` — Sing-box JSON profile with `selector` and `urltest` outbounds
  - `html` — Interactive dark dashboard with live search, country chips, sorting, server inspector modal, and one-click copy/download
  - `json` & `csv` — Structured datasets for analytics or automation
- **Built-in Live Web Dashboard & Subscription Server (`--serve`):** Host a local HTTP endpoint (`/`, `/sub`, `/sub/raw`, `/sub/clash`, `/sub/singbox`, `/api/servers`) and combine it with `--watch` for continuous background updates.
- **Zero-Bloat Architecture:** Uses Python standard library for async networking, SQLite, HTTP server, and YAML/JSON generation; works even if `rich` or `python-dotenv` are not installed.

## Quick Start

```bash
pip install -r requirements.txt
cp .env.example .env
# Add your GITHUB_TOKEN inside .env
```

Or install as a CLI command:

```bash
pip install -e .
v2ray-finder-pro --help
```

## Usage Examples

```bash
# 1. Default run (VLESS + local TCP ping + GeoIP + TXT/Sub/Clash/Sing-box/HTML/JSON)
python run.py

# 2. Fast REALITY-only VLESS configs in Europe under 300ms
python run.py -p vless --security reality --countries DE NL FR FI --max-latency 300 --limit 30

# 3. All protocols with 3 TCP probes + real Xray-core HTTP verification + speed test top 5
python run.py -p all --probes 3 --xray-test --speed-test-top 5

# 4. Run using a saved JSON preset profile
python run.py --profile profiles/fast_reality.json

# 5. Clean, test, GeoIP-tag, and export your own local config file without GitHub API
python run.py --skip-finder --extra-file working_vless.txt --max-latency 400

# 6. Launch the Live Web Dashboard & Subscription Server + auto-refresh every 30 minutes
python run.py -p vless --security reality --serve --port 8080 --watch 30
```

When `--serve` is running, import `http://127.0.0.1:8080/sub` into your V2Ray client or `http://127.0.0.1:8080/sub/clash` into Clash Meta / Mihomo, and open `http://127.0.0.1:8080/` in your browser.

## Project Layout

```text
v2ray_finder_pro/
  run.py                        # Direct CLI entry point
  pyproject.toml                # Package metadata & console script
  requirements.txt              # Dependencies
  profiles/fast_reality.json    # Sample preset profile
  v2ray_finder_pro/
    config.py                   # CLI parser, .env & JSON profile loader
    fetcher.py                  # Multi-source fetcher (v2ray-finder, files, URLs)
    parser.py                   # URI parser, deduplicator & flag remark rewriter
    geoip.py                    # Async DNS + batched GeoIP + flag helper
    storage.py                  # SQLite uptime history & GeoIP cache
    tester.py                   # Async TCP ping & composite scoring engine
    xray_tester.py              # Xray-core end-to-end URL & speed verifier
    exporter.py                 # TXT, Base64, Clash, Sing-box, JSON, CSV, HTML
    web_server.py               # Built-in HTTP Dashboard & Subscription server
    ui.py                       # Rich terminal UI with plain fallback
    cli.py                      # Pipeline orchestrator & watch scheduler
  tests/
    test_v3.py                  # Automated unit & integration tests
```

## Running Tests

```bash
python -m unittest discover -s tests -v
```
