<div align="center">

# V2Ray Finder Pro (v3.1)

**A fast, modular, zero-bloat Python toolkit for discovering, GeoIP-tagging, TCP/Xray-verifying, ranking, and serving healthy V2Ray proxy configurations.**

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![Termux](https://img.shields.io/badge/Termux-Android%20Ready-000000?logo=android&logoColor=3DDC84)
![Protocols](https://img.shields.io/badge/Protocols-VLESS%20%7C%20VMess%20%7C%20Trojan%20%7C%20SS-0284c7)
![Exports](https://img.shields.io/badge/Exports-TXT%20%7C%20Base64%20%7C%20Clash%20%7C%20Sing--box%20%7C%20HTML-6366f1)

</div>

---

## One-Command Quick Start (Auto-Installs Everything)

No manual setup required — `start.sh` (Termux / Linux / macOS) and `start.bat` (Windows) automatically install missing packages, set up Python, create `.env`, and launch a mobile-friendly interactive menu.

### Termux (Android Phone)

```bash
# 1. (Optional) Grant storage access so exported configs can be copied to Android Downloads
termux-setup-storage

# 2. Enter the project folder and run the auto-installer + launcher
cd v2ray_finder_pro
bash start.sh
```

> `start.sh` automatically detects Termux, installs `python`, `git`, `openssl`, `libffi` (and `xray` if you pass `--install-xray` or `--xray-test`), installs `requirements.txt`, caches dependencies for instant future launches, and opens an interactive touch-friendly menu.

### Linux / macOS

```bash
cd v2ray_finder_pro
bash start.sh
```

### Windows

Double-click **`start.bat`** or run:

```cmd
start.bat
```

### Launcher Helper Flags (`start.sh`)

| Flag | Description |
| :--- | :--- |
| `bash start.sh` | Install prerequisites (first run only) and open the interactive menu |
| `bash start.sh <cli-flags>` | Install prerequisites and run directly with custom CLI flags |
| `bash start.sh --setup-only` | Install all system & Python prerequisites and exit |
| `bash start.sh --reinstall` | Force reinstall all Python dependencies from `requirements.txt` |
| `bash start.sh --install-xray` | Automatically install `xray` (on Termux) alongside Python dependencies |

---

## Key Features

- **Full Multi-Protocol Engine:** Supports `VLESS` (including **REALITY**, **Vision**, **XHTTP**, **gRPC**, **WebSocket**), `VMess`, `Trojan`, and `Shadowsocks` (`ss://` SIP002 & legacy).
- **Local Async TCP Ping & Stability Metrics:** Probes every server directly from your own internet connection using `asyncio`, measuring mean RTT, jitter, and packet loss.
- **Optional Real End-to-End Xray-Core Verification (`--xray-test`):** Launches isolated temporary `xray` proxy tunnels to verify real HTTP connectivity (`https://www.gstatic.com/generate_204`) and optionally runs download throughput benchmarks (`--speed-test-top`).
- **GeoIP Tagging & Country Filtering:** Async DNS resolution + batched GeoIP enrichment (country, city, ISP, flag emoji) cached locally in SQLite. Filter with `--countries DE NL US` or `--exclude-countries CN RU`.
- **SQLite Uptime History (`data/history.db`):** Tracks pass/fail rates across runs so consistently reliable servers rank higher than unstable ones.
- **Smart Composite Scoring (0-100):** Combines latency (40%), quality & Xray verification (25%), stability (15%), security tier `REALITY > TLS` (10%), and historical uptime (10%).
- **7 Export Formats:** `TXT`, `Base64 Subscription`, `Clash Meta / Mihomo YAML`, `Sing-box JSON`, `Interactive HTML Dashboard`, `JSON`, and `CSV`.
- **Built-in Live Web Dashboard & Subscription Server (`--serve`):** Zero-dependency HTTP server hosting live subscription URLs and a dark interactive web dashboard.
- **Self-Bootstrapping Python Entry (`run.py`):** Even if you run `python run.py` directly, missing Python libraries are installed automatically.

---

## CLI Usage Examples

```bash
# 1. Interactive quick-start menu (great on phones / Termux)
python run.py --menu

# 2. Fast REALITY-only VLESS configs in Europe under 300ms
bash start.sh -p vless --security reality --countries DE NL FR FI --max-latency 300 --limit 30

# 3. All protocols + 3 TCP probes + real Xray-core verification + speed-test top 5
bash start.sh -p all --probes 3 --xray-test --speed-test-top 5

# 4. Run using a saved JSON preset profile
bash start.sh --profile profiles/fast_reality.json

# 5. Clean, test, GeoIP-tag & export a local config file without GitHub API
bash start.sh --skip-finder --extra-file working_vless.txt --max-latency 400

# 6. Start Live Web Dashboard & Subscription Server + auto-refresh every 30 minutes
bash start.sh -p vless --security reality --serve --port 8080 --watch 30

# 7. Termux: scan and automatically copy outputs into Android Downloads folder
bash start.sh -p vless --security reality --copy-to-downloads
```

---

## Live Server Endpoints (`--serve`)

When running with `--serve --port 8080`, import these URLs directly into your client or browser:

| Endpoint | Format / Usage |
| :--- | :--- |
| `http://127.0.0.1:8080/` | Interactive dark-mode HTML Dashboard with search, filters & Refresh button |
| `http://127.0.0.1:8080/sub` | Live **Base64 Subscription** (v2rayNG, Hiddify, Streisand, Shadowrocket) |
| `http://127.0.0.1:8080/sub/raw` | Live plaintext URI list |
| `http://127.0.0.1:8080/sub/clash` | Live **Clash Meta / Mihomo** YAML profile (`PROXY`, `AUTO-FASTEST`, `FALLBACK`) |
| `http://127.0.0.1:8080/sub/singbox` | Live **Sing-box** JSON profile (`selector` + `urltest`) |
| `http://127.0.0.1:8080/api/servers` | Full JSON dataset with GeoIP, latency, uptime & composite scores |
| `http://127.0.0.1:8080/api/status` | Server status & last scan timestamp |

---

## Output Files (`output/`)

By default, all exported files are written to `output/` (customizable via `-o` or `OUTPUT_DIR` in `.env`):

| Format | Default File Path (VLESS) | Description |
| :--- | :--- | :--- |
| `txt` | `output/working_vless.txt` | Raw newline-separated proxy URIs |
| `sub` | `output/subscription_vless_b64.txt` | Standard Base64 subscription payload |
| `clash` | `output/clash_vless.yaml` | Ready-to-import Clash Meta / Mihomo config |
| `singbox` | `output/singbox_vless.json` | Ready-to-import Sing-box JSON profile |
| `html` | `output/dashboard_vless.html` | Offline interactive HTML dashboard |
| `json` | `output/servers_vless.json` | Structured JSON report |
| `csv` | `output/servers_vless.csv` | Spreadsheet-compatible CSV (add `-f csv`) |

> When scanning multiple protocols (`-p all`), `vless` in the filenames becomes `all` (e.g., `output/working_all.txt`).

---

## Project Layout

```text
v2ray_finder_pro/
  start.sh                      # Auto-installer & launcher (Termux / Linux / macOS)
  start.bat                     # Auto-installer & launcher (Windows)
  run.py                        # Self-bootstrapping Python CLI entry point
  pyproject.toml                # Package metadata & console script
  requirements.txt              # Python dependencies
  .env.example                  # Sample environment configuration
  profiles/fast_reality.json    # Sample JSON preset profile
  v2ray_finder_pro/
    bootstrap.py                # Auto-pip installer, Termux storage helper & menu
    config.py                   # CLI parser, .env & JSON profile loader
    fetcher.py                  # Multi-source fetcher (v2ray-finder, files, URLs)
    parser.py                   # Multi-protocol URI parser, dedup & flag renamer
    geoip.py                    # Async DNS + batched GeoIP + flag helper
    storage.py                  # SQLite uptime history & GeoIP cache
    tester.py                   # Async TCP ping & composite scoring engine
    xray_tester.py              # Xray-core end-to-end URL & speed verifier
    exporter.py                 # 7-format exporter + interactive HTML dashboard
    web_server.py               # Built-in HTTP Dashboard & Subscription server
    ui.py                       # Rich terminal UI with plain-text fallback
    cli.py                      # Pipeline orchestrator & watch scheduler
  tests/
    test_v3.py                  # Automated unit & integration tests
```

---

## Running Tests

```bash
V2RAY_NO_AUTO_INSTALL=1 python -m unittest discover -s tests -v
```
