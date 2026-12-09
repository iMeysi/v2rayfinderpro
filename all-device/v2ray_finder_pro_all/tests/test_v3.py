"""Comprehensive unit & integration test suite for V2Ray Finder Pro v3."""

import asyncio
import base64
import json
import re
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from v2ray_finder_pro.exporter import export_all, render_clash_yaml, render_singbox_json
from v2ray_finder_pro.geoip import country_code_to_flag
from v2ray_finder_pro.parser import (
    deduplicate_servers,
    extract_uris_from_text,
    parse_uri,
    rename_config_uri,
)
from v2ray_finder_pro.storage import HistoryStore
from v2ray_finder_pro.tester import compute_final_score, run_local_tcp_tests
from v2ray_finder_pro.web_server import SubscriptionState, create_server
from v2ray_finder_pro.xray_tester import build_xray_config


SAMPLE_VLESS = (
    "vless://f7b5d933-d966-46f2-bf16-7824eeb41dfc@193.233.127.196:8445"
    "?security=reality&encryption=none&pbk=mv_C6anmb0xLo3au9iO2ScAXg6VUM2e-44mRk76yhhs"
    "&fp=firefox&type=tcp&flow=xtls-rprx-vision&sni=nl03.oasisv.su&sid=e632bdae512b4ccc#OldName"
)
SAMPLE_VMESS_OBJ = {
    "v": "2", "ps": "old-vmess", "add": "1.2.3.4", "port": "443",
    "id": "11111111-1111-1111-1111-111111111111", "net": "ws",
    "path": "/ws", "host": "cdn.example.com", "tls": "tls", "sni": "cdn.example.com"
}
SAMPLE_VMESS = "vmess://" + base64.b64encode(json.dumps(SAMPLE_VMESS_OBJ).encode()).decode()
SAMPLE_TROJAN = "trojan://secretpass@5.6.7.8:443?security=tls&sni=t.example.com&type=grpc&serviceName=mygrpc#Trojan1"
SAMPLE_SS = "ss://" + base64.b64encode(b"aes-256-gcm:mysecretpass").decode() + "@9.9.9.9:8388#SS1"


class TestV2RayFinderProV3(unittest.TestCase):
    def test_zero_persian_or_arabic_characters_in_project(self):
        """Ensure 100% of the repository text is strictly English."""
        project_root = Path(__file__).resolve().parent.parent
        persian_re = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
        checked = 0
        for p in project_root.rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts:
                text = p.read_text(encoding="utf-8", errors="ignore")
                match = persian_re.search(text)
                self.assertIsNone(match, f"Non-English Persian/Arabic character found in {p}: {match}")
                checked += 1
        self.assertGreaterEqual(checked, 15)

    def test_parse_all_protocols(self):
        vless = parse_uri(SAMPLE_VLESS, quality_score=90, remote_latency_ms=120)
        self.assertIsNotNone(vless)
        self.assertEqual(vless.protocol, "vless")
        self.assertEqual(vless.security, "reality")
        self.assertEqual(vless.pbk, "mv_C6anmb0xLo3au9iO2ScAXg6VUM2e-44mRk76yhhs")
        self.assertEqual(vless.sid, "e632bdae512b4ccc")
        self.assertEqual(vless.flow, "xtls-rprx-vision")

        vmess = parse_uri(SAMPLE_VMESS, quality_score=80)
        self.assertIsNotNone(vmess)
        self.assertEqual(vmess.protocol, "vmess")
        self.assertEqual(vmess.transport, "ws")
        self.assertEqual(vmess.path, "/ws")

        trojan = parse_uri(SAMPLE_TROJAN, quality_score=75)
        self.assertIsNotNone(trojan)
        self.assertEqual(trojan.protocol, "trojan")
        self.assertEqual(trojan.service_name, "mygrpc")

        ss = parse_uri(SAMPLE_SS, quality_score=70)
        self.assertIsNotNone(ss)
        self.assertEqual(ss.protocol, "ss")
        self.assertEqual(ss.ss_method, "aes-256-gcm")
        self.assertEqual(ss.credential, "mysecretpass")

    def test_extract_base64_subscription(self):
        raw = f"{SAMPLE_VLESS}\n{SAMPLE_TROJAN}\n{SAMPLE_SS}"
        b64 = base64.b64encode(raw.encode()).decode()
        extracted = extract_uris_from_text(b64)
        self.assertEqual(len(extracted), 3)

    def test_dedup_flag_and_rename(self):
        s1 = parse_uri(SAMPLE_VLESS, quality_score=70, remote_latency_ms=300)
        s2 = parse_uri(SAMPLE_VLESS.replace("#OldName", "#Dup"), quality_score=95, remote_latency_ms=90)
        deduped = deduplicate_servers([s1, s2])
        self.assertEqual(len(deduped), 1)
        srv = deduped[0]
        srv.country_code = "DE"
        srv.flag = country_code_to_flag("DE")
        srv.xray_verified = True
        renamed = rename_config_uri(srv, rank=1)
        self.assertIn("DE", srv.remark)
        self.assertIn("[XRAY]", srv.remark)
        self.assertTrue(renamed.startswith("vless://"))

    def test_xray_config_generation(self):
        for uri in (SAMPLE_VLESS, SAMPLE_VMESS, SAMPLE_TROJAN, SAMPLE_SS):
            srv = parse_uri(uri)
            cfg = build_xray_config(srv, local_http_port=18080)
            self.assertEqual(cfg["inbounds"][0]["port"], 18080)
            self.assertEqual(cfg["outbounds"][0]["tag"], "proxy")

    def test_sqlite_history_and_geoip_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = HistoryStore(Path(tmp) / "history.db")
            srv = parse_uri(SAMPLE_VLESS, quality_score=85, remote_latency_ms=100)
            srv.country_code = "NL"
            store.record_outcomes([(srv, True)])
            store.record_outcomes([(srv, True)])
            store.record_outcomes([(srv, False)])
            store.enrich_with_history([srv])
            self.assertEqual(srv.checks_total, 3)
            self.assertAlmostEqual(srv.uptime_pct, 66.666, places=1)

            store.save_geoip_batch({"1.1.1.1": {"country_code": "US", "country_name": "United States", "city": "LA", "isp": "Cloudflare"}})
            cached = store.get_cached_geoip(["1.1.1.1"])
            self.assertEqual(cached["1.1.1.1"]["country_code"], "US")

    def test_local_tcp_ping_against_localhost(self):
        async def _run():
            async def handle(reader, writer):
                writer.close()
                await writer.wait_closed()

            server = await asyncio.start_server(handle, "127.0.0.1", 0)
            port = server.sockets[0].getsockname()[1]
            try:
                srv = parse_uri(f"vless://uuid@127.0.0.1:{port}?security=reality&type=tcp#local")
                await run_local_tcp_tests([srv], probes=2, timeout=2.0, max_workers=5)
                self.assertIsNotNone(srv.local_latency_ms)
                self.assertEqual(srv.packet_loss_pct, 0.0)
                score = compute_final_score(srv)
                self.assertGreater(score, 65.0)
            finally:
                server.close()
                await server.wait_closed()

        asyncio.run(_run())

    def test_all_seven_exporters_and_live_server(self):
        servers = [
            parse_uri(SAMPLE_VLESS, quality_score=92, remote_latency_ms=80),
            parse_uri(SAMPLE_VMESS, quality_score=80, remote_latency_ms=140),
            parse_uri(SAMPLE_TROJAN, quality_score=78, remote_latency_ms=110),
            parse_uri(SAMPLE_SS, quality_score=72, remote_latency_ms=160),
        ]
        for idx, s in enumerate(servers, start=1):
            s.local_latency_ms = 60.0 + idx * 15
            s.country_code = "DE"
            s.flag = country_code_to_flag("DE")
            compute_final_score(s)
            rename_config_uri(s, rank=idx)

        all_formats = ["txt", "sub", "clash", "singbox", "json", "csv", "html"]
        with tempfile.TemporaryDirectory() as tmp:
            generated = export_all(servers, Path(tmp), all_formats, ["vless", "vmess", "trojan", "ss"])
            self.assertEqual(set(generated.keys()), set(all_formats))
            for path in generated.values():
                self.assertTrue(path.exists())
                self.assertGreater(path.stat().st_size, 20)

            # Validate Sing-box JSON parses cleanly
            sb_obj = json.loads(generated["singbox"].read_text(encoding="utf-8"))
            self.assertIn("outbounds", sb_obj)
            self.assertGreaterEqual(len(sb_obj["outbounds"]), 6)

            # Validate Clash YAML structure
            clash_txt = generated["clash"].read_text(encoding="utf-8")
            self.assertIn("AUTO-FASTEST", clash_txt)
            self.assertIn("reality-opts:", clash_txt)

        # Test built-in HTTP Live Subscription Server endpoints
        state = SubscriptionState(servers)
        httpd = create_server("127.0.0.1", 0, state)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            for endpoint, expect in [
                ("/", "V2Ray Finder Pro v3.0 Dashboard"),
                ("/sub", ""),
                ("/sub/raw", "vless://"),
                ("/sub/clash", "proxy-groups:"),
                ("/sub/singbox", '"urltest"'),
                ("/api/servers", '"total": 4'),
                ("/api/status", '"total_servers": 4'),
            ]:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}{endpoint}", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    body = resp.read().decode("utf-8")
                    if expect:
                        self.assertIn(expect, body)
        finally:
            httpd.shutdown()
            httpd.server_close()


    def test_bootstrap_and_shell_script_syntax(self):
        import subprocess
        from v2ray_finder_pro.bootstrap import save_github_token, ensure_env_file

        project_root = Path(__file__).resolve().parent.parent
        start_sh = project_root / "start.sh"
        start_bat = project_root / "start.bat"
        self.assertTrue(start_sh.exists())
        self.assertTrue(start_bat.exists())

        # Validate bash syntax of start.sh without executing it
        res = subprocess.run(["bash", "-n", str(start_sh)], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"start.sh syntax error: {res.stderr}")

        # Verify .env token helper
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            (tmp_root / ".env.example").write_text("GITHUB_TOKEN=ghp_your_token_here\n", encoding="utf-8")
            env_file = ensure_env_file(tmp_root)
            self.assertTrue(env_file.exists())
            save_github_token("ghp_test_token_123", env_file)
            self.assertIn("GITHUB_TOKEN=ghp_test_token_123", env_file.read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
