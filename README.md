# ⚡ **V2Ray Finder Pro** `v3.0`

***High-Performance V2Ray Discovery, Real Xray-Core Verification, GeoIP Filtering & Live Subscription Server***

*Discover, deduplicate, benchmark from your own network, track historical uptime, and serve ready-to-import subscriptions for **v2rayNG**, **Hiddify**, **Clash Meta (Mihomo)**, and **Sing-box**.*

## ✨ Key Features

* **⚡ Async Local TCP Benchmarking:** Concurrently probes servers from *your own network* using `asyncio` to measure real **average latency**, **jitter**, and **packet loss**.

* **🧪 End-to-End `Xray-core` Verification (`--xray-test`):** Spins up real local Xray tunnels to verify actual HTTP connectivity (`generate_204`) and optionally runs **real download speed tests (Mbps)** on top candidates (`--speed-test-top`).

* **🌍 GeoIP Resolution & Country Filtering:** Batch-resolves server IPs to Country, City, and ISP with local caching. Filter by `--countries DE NL FI` or block with `--exclude-countries CN RU`, and automatically tag configs with country flags.

* **🧠 Smart Composite Scoring (0–100):** Ranks every server by combining **real latency**, **source quality**, **stability (low jitter/loss)**, **historical SQLite uptime**, and **protocol security** (`REALITY > TLS > Plain`).

* **🗂️ Smart Deduplication & Clean Renaming:** Eliminates duplicate endpoints across sources and rewrites messy remarks into clean client-ready labels:

  > `🇩🇪 DE | 64ms | VLESS | REALITY/TCP [XRAY] | #1`

* **🌐 Built-In Live Web Dashboard & Subscription Server (`--serve`):** Zero-dependency HTTP server providing an interactive dark-mode dashboard, one-click scan refresh, and live subscription URLs for every major client.

* **📦 7 Export Formats:** `TXT`, `Base64 Subscription`, `Clash Meta YAML`, `Sing-box JSON`, `Interactive HTML Dashboard`, `JSON`, and `CSV`.

* **🔄 Watch Mode & JSON Profiles:** Auto-refresh every `N` minutes (`--watch 30`) and save reusable scan presets in `profiles/*.json`.

## 🚀 Quick Start

### 1. Clone & Install

```
git clone https://github.com/your-username/v2ray-finder-pro.git
cd v2ray-finder-pro

pip install -r requirements.txt
# Optional: install globally as the `v2ray-finder-pro` CLI command
pip install -e .

```

### 2. Configure Environment

```
cp .env.example .env

```

Edit `.env` and add your GitHub Personal Access Token to avoid GitHub API rate limits:

```
GITHUB_TOKEN=ghp_your_token_here
MAX_LATENCY_MS=800
MIN_QUALITY_SCORE=60
OUTPUT_DIR=output

```

### 3. Run Your First Scan

```
python run.py

```

## 💻 Usage Examples

```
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

```

## 🌐 Live Web Server Endpoints (`--serve`)

When running with `--serve --port 8080`, the built-in server exposes:

| Endpoint | Description | Client Compatibility | 
| ----- | ----- | ----- | 
| `http://127.0.0.1:8080/` | Interactive Dark-Mode Web Dashboard (search, country chips, refresh button) | Any Browser | 
| `http://127.0.0.1:8080/sub` | Live Base64 Subscription | v2rayNG, Hiddify, Shadowrocket, v2rayN | 
| `http://127.0.0.1:8080/sub/clash` | Live Clash Meta / Mihomo YAML Subscription | Clash Verge, Mihomo, FlClash | 
| `http://127.0.0.1:8080/sub/singbox` | Live Sing-box JSON Profile | Sing-box, Nekoray, Hiddify | 
| `http://127.0.0.1:8080/sub/raw` | Plain-text URI list | Scripts & manual copy | 
| `http://127.0.0.1:8080/api/servers` | Full JSON API with latency, GeoIP, uptime & score | Custom integrations | 

## 📂 Output Files & Formats

By default, all exported artifacts are saved in `output/` (customizable via `-o` or `OUTPUT_DIR`):

| Format Flag | Default Filename | Purpose | 
| ----- | ----- | ----- | 
| `txt` | `output/working_vless.txt` | Raw URI list (one config per line) | 
| `sub` | `output/subscription_vless_b64.txt` | Standard Base64 subscription payload | 
| `clash` | `output/clash_vless.yaml` | Ready-to-use Clash Meta config (`PROXY`, `AUTO-FASTEST`, `FALLBACK`) | 
| `singbox` | `output/singbox_vless.json` | Ready-to-use Sing-box config (`selector` & `urltest`) | 
| `html` | `output/dashboard_vless.html` | Standalone offline interactive HTML dashboard | 
| `json` | `output/servers_vless.json` | Structured metadata & benchmark metrics | 
| `csv` | `output/servers_vless.csv` | Spreadsheet-friendly export (UTF-8 BOM) | 

> **Note:** When scanning `all` or more than 2 protocols, `_vless` automatically becomes `_all` (e.g., `output/working_all.txt`). Historical uptime and GeoIP cache are stored in `data/history.db`.

## 🧩 Supported Protocols

* **VLESS:** `REALITY`, `TLS`, `XTLS-Vision`, `TCP`, `WS`, `gRPC`, `XHTTP`, `HTTPUpgrade`

* **VMess:** Standard Base64 JSON (`TLS`, `WS`, `TCP`, `gRPC`)

* **Trojan:** `TLS`, `TCP`, `WS`, `gRPC`

* **Shadowsocks (`ss://`):** Legacy Base64 & SIP002 URI formats

## ⚙️ JSON Profiles

Store your favorite CLI configurations in `profiles/` (example: `profiles/fast_reality.json`):

```
{
  "protocols": ["vless"],
  "security": "reality",
  "max_latency": 300,
  "min_quality": 70,
  "probes": 3,
  "limit": 30,
  "formats": ["txt", "sub", "clash", "singbox", "html", "json"]
}

```

Run it anytime with:

```
python run.py --profile profiles/fast_reality.json

```

## 🏗️ Project Architecture

```
v2ray_finder_pro/
├── run.py                        # Direct CLI entry point
├── pyproject.toml                # Package metadata & global CLI script
├── requirements.txt              # Python dependencies
├── profiles/
│   └── fast_reality.json         # Example reusable scan profile
├── v2ray_finder_pro/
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

## 🧪 Running Tests

```
python -m unittest discover -s tests -v

```

## 🛠️ Troubleshooting

* **GitHub Rate Limit Error:** Set a valid `GITHUB_TOKEN` in `.env` or pass `--token ghp_...`.

* **`--xray-test` says `xray` binary not found:** Install [Xray-core](https://github.com/XTLS/Xray-core/releases) and ensure `xray` is in your system `PATH` (or pass `--xray-bin /path/to/xray`).

* **No servers pass latency filter:** Increase `--max-latency` (e.g., `--max-latency 1200`) or use `--no-local-ping` if your current network blocks direct TCP probes.

## 📄 License

Distributed under the **MIT License**. See `LICENSE` for more information.
