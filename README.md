<div align="center">

# ⚡ V2Ray Finder Pro `v3.1`

**High-Performance V2Ray Discovery, Real Xray-Core Verification, GeoIP Filtering & Live Subscription Server**

*Discover, deduplicate, benchmark from your own network, track historical uptime, and serve ready-to-import subscriptions for **v2rayNG**, **Hiddify**, **Clash Meta (Mihomo)**, and **Sing-box** — on **Android (Termux)**, **Linux**, **macOS**, and **Windows**.*

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Platforms](https://img.shields.io/badge/Platforms-Termux%20%7C%20Linux%20%7C%20macOS%20%7C%20Windows-0ea5e9?style=for-the-badge)
![Protocols](https://img.shields.io/badge/Protocols-VLESS%20%7C%20VMess%20%7C%20Trojan%20%7C%20SS-8b5cf6?style=for-the-badge)
![License](https://img.shields.io/badge/License-MIT-22c55e?style=for-the-badge)

</div>

---

## 🚀 Quick Start (All Platforms)

Every command below automatically clones (or updates) the repository, installs all required system and Python dependencies, creates `.env`, and launches the interactive menu.

### 📱 Android (Termux)

1. *(Optional — run once to allow copying exported configs to your phone's `Downloads` folder)*:
   ```bash
   termux-setup-storage
   ```
2. **One-Line Install & Run:**
   ```bash
   pkg update -y && pkg install -y git && (if [ -d ~/v2rayfinderpro/.git ]; then git -C ~/v2rayfinderpro pull; else git clone --depth 1 https://github.com/iMeysi/v2rayfinderpro.git ~/v2rayfinderpro; fi) && cd ~/v2rayfinderpro/all-device/v2ray_finder_pro_all && bash start.sh
   ```
3. *(Optional)* Install **Xray-core** automatically for real end-to-end HTTP & speed testing:
   ```bash
   bash start.sh --install-xray --xray-test
   ```

---

### 🐧 Linux (Ubuntu / Debian / Arch / Fedora)

**One-Line Install & Run:**
```bash
(if [ -d ~/v2rayfinderpro/.git ]; then git -C ~/v2rayfinderpro pull; else git clone --depth 1 https://github.com/iMeysi/v2rayfinderpro.git ~/v2rayfinderpro; fi) && cd ~/v2rayfinderpro/all-device/v2ray_finder_pro_all && bash start.sh
```

> **Note:** Make sure `git` and `python3` (with `python3-venv`) are installed on your system.

---

### 🍎 macOS

**One-Line Install & Run (Terminal):**
```bash
(if [ -d ~/v2rayfinderpro/.git ]; then git -C ~/v2rayfinderpro pull; else git clone --depth 1 https://github.com/iMeysi/v2rayfinderpro.git ~/v2rayfinderpro; fi) && cd ~/v2rayfinderpro/all-device/v2ray_finder_pro_all && bash start.sh
```

> **Note:** If `python3` or `git` is missing, install them via Homebrew (`brew install git python`).

---

### 🪟 Windows

**PowerShell (One-Line Install & Run):**
```powershell
if (Test-Path "$HOME\v2rayfinderpro\.git") { git -C "$HOME\v2rayfinderpro" pull } else { git clone --depth 1 https://github.com/iMeysi/v2rayfinderpro.git "$HOME\v2rayfinderpro" }; cd "$HOME\v2rayfinderpro\all-device\v2ray_finder_pro_all"; .\start.bat
```

**Command Prompt (CMD):**
```cmd
git clone --depth 1 https://github.com/iMeysi/v2rayfinderpro.git "%USERPROFILE%\v2rayfinderpro" && cd /d "%USERPROFILE%\v2rayfinderpro\all-device\v2ray_finder_pro_all" && start.bat
```

---

## ✨ Key Features

* **📱 Cross-Platform Auto-Installer (`start.sh` / `start.bat`):** Automatically detects Termux, Linux, macOS, or Windows, installs missing dependencies, manages `.venv`, caches dependency hashes for instant subsequent launches, and opens a touch-friendly interactive menu.
* **⚡ Async Local TCP Benchmarking:** Concurrently probes servers from *your own network* using `asyncio` to measure real **average latency**, **jitter**, and **packet loss**.
* **🧪 End-to-End `Xray-core` Verification (`--xray-test`):** Spins up real local Xray tunnels to verify actual HTTP connectivity (`generate_204`) and optionally runs **real download speed tests (Mbps)** on top candidates (`--speed-test-top`).
* **🌍 GeoIP Resolution & Country Filtering:** Batch-resolves server IPs to Country, City, and ISP with local caching. Filter by `--countries DE NL FI` or block with `--exclude-countries CN RU`, and automatically tag configs with country flags.
* **🧠 Smart Composite Scoring (0–100):** Ranks every server by combining **real latency**, **source quality**, **stability (low jitter/loss)**, **historical SQLite uptime**, and **protocol security** (`REALITY > TLS > Plain`).
* **🗂️ Smart Deduplication & Clean Renaming:** Eliminates duplicate endpoints across sources and rewrites messy remarks into clean client-ready labels:
  > `🇩🇪 DE | 64ms | VLESS | REALITY/TCP [XRAY] | #1`
* **🌐 Built-In Live Web Dashboard & Subscription Server (`--serve`):** Zero-dependency HTTP server providing an interactive dark-mode dashboard, one-click scan refresh, and live subscription URLs for every major client.
* **📦 7 Export Formats:** `TXT`, `Base64 Subscription`, `Clash Meta YAML`, `Sing-box JSON`, `Interactive HTML Dashboard`, `JSON`, and `CSV`.
* **🔄 Watch Mode & JSON Profiles:** Auto-refresh every `N` minutes (`--watch 30`) and save reusable scan presets in `profiles/*.json`.

---

## ⚙️ Manual Configuration (`.env`)

To avoid GitHub API rate limits, copy `.env.example` to `.env` and add your GitHub Personal Access Token:

```bash
cp .env.example .env
```

```env
GITHUB_TOKEN=ghp_your_token_here
MAX_LATENCY_MS=800
MIN_QUALITY_SCORE=60
OUTPUT_DIR=output
```

---

## 💻 CLI Usage Examples

```bash
# 1. Fast VLESS REALITY configs in Germany, Netherlands & Finland under 300ms
python run.py -p vless --security reality --countries DE NL FI --max-latency 300 --limit 30

# 2. All protocols with 3 TCP probes, real Xray-core verification & speed test on top 5
python run.py -p all --probes 3 --xray-test --speed-test-top 5

# 3. Launch Live Web Dashboard & Subscription Server on port 8080 (auto-refresh every 30 min)
python run.py -p vless --security reality --serve --port 8080 --watch 30

# 4. Clean, deduplicate & benchmark a local config file without GitHub API
python run.py --skip-finder --extra-file working_vless.txt --max-latency 400

# 5. Merge external public subscription URLs with v2ray-finder results
python run.py -p all --extra-url https://example.com/sub.txt --workers 80

# 6. Run using a reusable JSON profile
python run.py --profile profiles/fast_reality.json

# 7. Launcher helper flags
bash start.sh --setup-only      # Install dependencies without running a scan
bash start.sh --reinstall       # Reinstall Python dependencies
bash start.sh --install-xray    # Auto-install xray on Termux
```

---

## 🌐 Live Web Server Endpoints (`--serve`)

When running with `--serve --port 8080`, the built-in server exposes:

| Endpoint | Description | Client Compatibility |
| :--- | :--- | :--- |
| `http://127.0.0.1:8080/` | Interactive Dark-Mode Web Dashboard (search, country chips, refresh button) | Any Browser |
| `http://127.0.0.1:8080/sub` | Live Base64 Subscription | v2rayNG, Hiddify, Shadowrocket, v2rayN |
| `http://127.0.0.1:8080/sub/clash` | Live Clash Meta / Mihomo YAML Subscription | Clash Verge, Mihomo, FlClash |
| `http://127.0.0.1:8080/sub/singbox` | Live Sing-box JSON Profile | Sing-box, Nekoray, Hiddify |
| `http://127.0.0.1:8080/sub/raw` | Plain-text URI list | Scripts & manual copy |
| `http://127.0.0.1:8080/api/servers` | Full JSON API with latency, GeoIP, uptime & score | Custom integrations |

---

## 📂 Output Files & Formats

By default, all exported artifacts are saved in `output/` (customizable via `-o` or `OUTPUT_DIR`):

| Format Flag | Default Filename | Purpose |
| :--- | :--- | :--- |
| `txt` | `output/working_vless.txt` | Raw URI list (one config per line) |
| `sub` | `output/subscription_vless_b64.txt` | Standard Base64 subscription payload |
| `clash` | `output/clash_vless.yaml` | Ready-to-use Clash Meta config (`PROXY`, `AUTO-FASTEST`, `FALLBACK`) |
| `singbox` | `output/singbox_vless.json` | Ready-to-use Sing-box config (`selector` & `urltest`) |
| `html` | `output/dashboard_vless.html` | Standalone offline interactive HTML dashboard |
| `json` | `output/servers_vless.json` | Structured metadata & benchmark metrics |
| `csv` | `output/servers_vless.csv` | Spreadsheet-friendly export (UTF-8 BOM) |

> **Note:** When scanning `all` or more than 2 protocols, `_vless` automatically becomes `_all` (e.g., `output/working_all.txt`). Historical uptime and GeoIP cache are stored in `data/history.db`. On Termux, pass `--copy-to-downloads` to mirror exported files into `~/storage/downloads/v2ray_finder_pro`.

---

## 🧩 Supported Protocols

* **VLESS:** `REALITY`, `TLS`, `XTLS-Vision`, `TCP`, `WS`, `gRPC`, `XHTTP`, `HTTPUpgrade`
* **VMess:** Standard Base64 JSON (`TLS`, `WS`, `TCP`, `gRPC`)
* **Trojan:** `TLS`, `TCP`, `WS`, `gRPC`
* **Shadowsocks (`ss://`):** Legacy Base64 & SIP002 URI formats

---

## 🏗️ Project Architecture

```text
v2ray_finder_pro_all/
├── start.sh                      # Auto-installer & launcher (Termux / Linux / macOS)
├── start.bat                     # Auto-installer & launcher (Windows)
├── run.py                        # Direct CLI entry point
├── pyproject.toml                # Package metadata & global CLI script
├── requirements.txt              # Python dependencies
├── profiles/
│   └── fast_reality.json         # Example reusable scan profile
├── v2ray_finder_pro/
│   ├── bootstrap.py              # Self-installer, interactive menu & Termux export helper
│   ├── cli.py                    # Main pipeline & watch-mode scheduler
│   ├── config.py                 # CLI args, .env & JSON profile loader
│   ├── fetcher.py                # Multi-source fetcher (v2ray-finder, files, URLs)
│   ├── parser.py                 # URI parser, deduplicator & flag renamer
│   ├── geoip.py                  # Async DNS & batched GeoIP lookup with caching
│   ├── storage.py                # SQLite uptime history & GeoIP cache
│   ├── tester.py                 # Concurrent async TCP ping & smart scoring
│   ├── xray_tester.py            # Real Xray-core HTTP & download speed tester
│   ├── exporter.py               # 7-format exporter + interactive HTML generator
│   ├── web_server.py             # Built-in live dashboard & subscription server
│   └── ui.py                     # Rich terminal UI with plain-text fallback
└── tests/
    └── test_v3.py                # Unit & integration test suite
```

---

## 🧪 Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## 🛠️ Troubleshooting

* **GitHub Rate Limit Error:** Set a valid `GITHUB_TOKEN` in `.env` or pass `--token ghp_...`.
* **`--xray-test` says `xray` binary not found:** On Termux run `bash start.sh --install-xray`; on desktop install [Xray-core](https://github.com/XTLS/Xray-core/releases) and ensure `xray` is in your system `PATH` (or pass `--xray-bin /path/to/xray`).
* **No servers pass latency filter:** Increase `--max-latency` (e.g., `--max-latency 1200`) or use `--no-local-ping` if your current network blocks direct TCP probes.

---

## 📄 License

Distributed under the **MIT License**. See `LICENSE` for more information.
