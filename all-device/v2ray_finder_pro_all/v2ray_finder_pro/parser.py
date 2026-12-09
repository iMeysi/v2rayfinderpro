"""Full URI parser, normalizer, deduplicator, and remark rewriter for V2Ray protocols."""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple
from urllib.parse import parse_qs, quote, unquote, urlparse, urlunparse


@dataclass
class ServerConfig:
    raw_config: str
    protocol: str
    host: str
    port: int
    credential: str = ""
    security: str = "none"
    transport: str = "tcp"
    sni: str = ""
    flow: str = ""
    fingerprint: str = ""
    pbk: str = ""
    sid: str = ""
    spx: str = ""
    alpn: List[str] = field(default_factory=list)
    path: str = ""
    host_header: str = ""
    service_name: str = ""
    header_type: str = ""
    encryption: str = "none"
    ss_method: str = ""
    allow_insecure: bool = False
    xhttp_mode: str = ""
    remark: str = ""
    source: str = "v2ray-finder"

    # GeoIP metadata
    ip: str = ""
    country_code: str = ""
    country_name: str = ""
    city: str = ""
    isp: str = ""
    flag: str = ""

    # Performance & reliability metrics
    quality_score: float = 0.0
    remote_latency_ms: Optional[float] = None
    local_latency_ms: Optional[float] = None
    min_latency_ms: Optional[float] = None
    jitter_ms: Optional[float] = None
    packet_loss_pct: float = 0.0
    real_delay_ms: Optional[float] = None
    xray_verified: bool = False
    download_mbps: Optional[float] = None
    uptime_pct: Optional[float] = None
    checks_total: int = 0
    final_score: float = 0.0
    final_config: str = ""

    def __post_init__(self) -> None:
        if not self.final_config:
            self.final_config = self.raw_config

    @property
    def effective_latency_ms(self) -> Optional[float]:
        if self.real_delay_ms is not None:
            return self.real_delay_ms
        if self.local_latency_ms is not None:
            return self.local_latency_ms
        return self.remote_latency_ms

    @property
    def dedup_key(self) -> Tuple[str, str, int, str, str, str]:
        return (
            self.protocol.lower(),
            self.host.lower().strip("[]"),
            self.port,
            self.credential,
            self.sni.lower(),
            self.transport.lower(),
        )

    @property
    def storage_key(self) -> str:
        return f"{self.protocol.lower()}|{self.host.lower().strip('[]')}|{self.port}|{self.credential[:16]}"

    def to_dict(self) -> Dict[str, object]:
        return {
            "protocol": self.protocol,
            "host": self.host,
            "ip": self.ip,
            "port": self.port,
            "country_code": self.country_code,
            "country_name": self.country_name,
            "city": self.city,
            "isp": self.isp,
            "flag": self.flag,
            "security": self.security,
            "transport": self.transport,
            "sni": self.sni,
            "flow": self.flow,
            "fingerprint": self.fingerprint,
            "remark": self.remark,
            "source": self.source,
            "quality_score": round(self.quality_score, 1),
            "remote_latency_ms": round(self.remote_latency_ms, 1) if self.remote_latency_ms is not None else None,
            "local_latency_ms": round(self.local_latency_ms, 1) if self.local_latency_ms is not None else None,
            "real_delay_ms": round(self.real_delay_ms, 1) if self.real_delay_ms is not None else None,
            "xray_verified": self.xray_verified,
            "download_mbps": round(self.download_mbps, 2) if self.download_mbps is not None else None,
            "jitter_ms": round(self.jitter_ms, 1) if self.jitter_ms is not None else None,
            "packet_loss_pct": round(self.packet_loss_pct, 1),
            "uptime_pct": round(self.uptime_pct, 1) if self.uptime_pct is not None else None,
            "checks_total": self.checks_total,
            "final_score": round(self.final_score, 1),
            "config": self.final_config,
        }


def _safe_b64decode(text: str) -> bytes:
    cleaned = text.strip().replace("-", "+").replace("_", "/")
    pad = (-len(cleaned)) % 4
    cleaned += "=" * pad
    return base64.b64decode(cleaned)


def _first(qs: Dict[str, List[str]], key: str, default: str = "") -> str:
    vals = qs.get(key)
    if not vals:
        return default
    return vals[0] or default


def _parse_vless_or_trojan(uri: str, protocol: str) -> Optional[ServerConfig]:
    try:
        parsed = urlparse(uri)
        if not parsed.hostname or not parsed.port:
            return None
        qs = parse_qs(parsed.query, keep_blank_values=True)
        default_sec = "tls" if protocol == "trojan" else "none"
        security = _first(qs, "security", default_sec).lower()
        transport = _first(qs, "type", "tcp").lower()
        host_header = _first(qs, "host", "")
        sni = _first(qs, "sni", "") or host_header
        alpn_raw = _first(qs, "alpn", "")
        alpn = [a.strip() for a in alpn_raw.split(",") if a.strip()]
        allow_insecure = _first(qs, "allowInsecure", "0").lower() in ("1", "true") or _first(qs, "insecure", "0").lower() in ("1", "true")

        return ServerConfig(
            raw_config=uri,
            protocol=protocol,
            host=parsed.hostname,
            port=int(parsed.port),
            credential=unquote(parsed.username or ""),
            security=security,
            transport=transport,
            sni=sni,
            flow=_first(qs, "flow", ""),
            fingerprint=_first(qs, "fp", ""),
            pbk=_first(qs, "pbk", ""),
            sid=_first(qs, "sid", ""),
            spx=_first(qs, "spx", ""),
            alpn=alpn,
            path=_first(qs, "path", ""),
            host_header=host_header,
            service_name=_first(qs, "serviceName", ""),
            header_type=_first(qs, "headerType", ""),
            encryption=_first(qs, "encryption", "none"),
            allow_insecure=allow_insecure,
            xhttp_mode=_first(qs, "mode", ""),
            remark=unquote(parsed.fragment) if parsed.fragment else "",
        )
    except Exception:
        return None


def _parse_vmess(uri: str) -> Optional[ServerConfig]:
    try:
        payload = uri[len("vmess://"):].strip()
        raw_json = _safe_b64decode(payload).decode("utf-8", errors="ignore")
        obj = json.loads(raw_json)
        host = str(obj.get("add", "")).strip()
        port = int(obj.get("port", 0))
        if not host or port <= 0:
            return None
        tls_val = str(obj.get("tls", "")).lower()
        security = "tls" if tls_val in ("tls", "1", "true") else (tls_val or "none")
        transport = str(obj.get("net", "tcp")).lower() or "tcp"
        host_header = str(obj.get("host", "") or "")
        sni = str(obj.get("sni", "") or host_header)
        alpn_raw = str(obj.get("alpn", "") or "")
        alpn = [a.strip() for a in alpn_raw.split(",") if a.strip()]
        return ServerConfig(
            raw_config=uri,
            protocol="vmess",
            host=host,
            port=port,
            credential=str(obj.get("id", "")),
            security=security,
            transport=transport,
            sni=sni,
            fingerprint=str(obj.get("fp", "") or ""),
            alpn=alpn,
            path=str(obj.get("path", "") or ""),
            host_header=host_header,
            service_name=str(obj.get("path", "") or "") if transport == "grpc" else "",
            header_type=str(obj.get("type", "") or ""),
            encryption=str(obj.get("scy", "auto") or "auto"),
            remark=str(obj.get("ps", "") or ""),
        )
    except Exception:
        return None


def _parse_ss(uri: str) -> Optional[ServerConfig]:
    try:
        parsed = urlparse(uri)
        remark = unquote(parsed.fragment) if parsed.fragment else ""
        host = parsed.hostname
        port = parsed.port
        method = ""
        password = ""

        if host and port and parsed.username:
            # SIP002: ss://BASE64(method:password)@host:port or ss://method:password@host:port
            if parsed.password:
                method = unquote(parsed.username)
                password = unquote(parsed.password)
            else:
                try:
                    decoded = _safe_b64decode(unquote(parsed.username)).decode("utf-8", errors="ignore")
                    if ":" in decoded:
                        method, password = decoded.split(":", 1)
                    else:
                        password = decoded
                except Exception:
                    password = unquote(parsed.username)
        else:
            # Legacy: ss://BASE64(method:password@host:port)#remark
            body = uri[len("ss://"):].split("#", 1)[0].split("?", 1)[0]
            decoded = _safe_b64decode(body).decode("utf-8", errors="ignore")
            if "@" not in decoded:
                return None
            userinfo, hostport = decoded.rsplit("@", 1)
            if ":" not in hostport:
                return None
            host, port_s = hostport.rsplit(":", 1)
            port = int(port_s)
            if ":" in userinfo:
                method, password = userinfo.split(":", 1)
            else:
                password = userinfo

        if not host or not port:
            return None
        return ServerConfig(
            raw_config=uri,
            protocol="ss",
            host=host,
            port=int(port),
            credential=password,
            ss_method=method or "aes-256-gcm",
            security="none",
            transport="tcp",
            remark=remark,
        )
    except Exception:
        return None


def parse_uri(
    uri: str,
    quality_score: float = 0.0,
    remote_latency_ms: Optional[float] = None,
    source: str = "v2ray-finder",
) -> Optional[ServerConfig]:
    """Parse a single V2Ray URI string into a structured ServerConfig object."""
    clean = uri.strip()
    if not clean or "://" not in clean:
        return None
    scheme = clean.split("://", 1)[0].lower()
    cfg: Optional[ServerConfig] = None
    if scheme in ("vless", "trojan"):
        cfg = _parse_vless_or_trojan(clean, scheme)
    elif scheme == "vmess":
        cfg = _parse_vmess(clean)
    elif scheme == "ss":
        cfg = _parse_ss(clean)

    if cfg is not None:
        cfg.quality_score = float(quality_score or 0.0)
        cfg.remote_latency_ms = float(remote_latency_ms) if remote_latency_ms is not None else None
        cfg.source = source
    return cfg


def extract_uris_from_text(text: str) -> List[str]:
    """Extract V2Ray URIs from plain text or a Base64-encoded subscription payload."""
    stripped = text.strip()
    if not stripped:
        return []

    prefixes = ("vless://", "vmess://", "trojan://", "ss://")
    lines = [ln.strip() for ln in stripped.splitlines() if ln.strip()]

    if not any(ln.lower().startswith(prefixes) for ln in lines[:5]):
        try:
            decoded = _safe_b64decode(stripped).decode("utf-8", errors="ignore")
            lines = [ln.strip() for ln in decoded.splitlines() if ln.strip()]
        except Exception:
            pass

    return [ln for ln in lines if ln.lower().startswith(prefixes)]


def deduplicate_servers(servers: Iterable[ServerConfig]) -> List[ServerConfig]:
    """Deduplicate servers, keeping the highest quality / lowest latency variant."""
    best: Dict[Tuple[str, str, int, str, str, str], ServerConfig] = {}
    for srv in servers:
        key = srv.dedup_key
        existing = best.get(key)
        if existing is None:
            best[key] = srv
            continue
        srv_lat = srv.effective_latency_ms if srv.effective_latency_ms is not None else float("inf")
        ext_lat = existing.effective_latency_ms if existing.effective_latency_ms is not None else float("inf")
        if (srv.quality_score, -srv_lat) > (existing.quality_score, -ext_lat):
            best[key] = srv
    return list(best.values())


def rename_config_uri(srv: ServerConfig, rank: int) -> str:
    """Rewrite the config remark cleanly (e.g. 'DE | 52ms | VLESS | REALITY/TCP | #1')."""
    lat = srv.effective_latency_ms
    lat_str = f"{int(round(lat))}ms" if lat is not None else "N/A"
    sec_str = srv.security.upper() if srv.security and srv.security != "none" else "PLAIN"
    net_str = srv.transport.upper()
    prefix = f"{srv.flag} {srv.country_code} | " if srv.country_code else ""
    verified_tag = " [XRAY]" if srv.xray_verified else ""
    label = f"{prefix}{lat_str} | {srv.protocol.upper()} | {sec_str}/{net_str}{verified_tag} | #{rank}"
    srv.remark = label

    if srv.protocol == "vmess":
        try:
            payload = srv.raw_config[len("vmess://"):].strip()
            obj = json.loads(_safe_b64decode(payload).decode("utf-8"))
            obj["ps"] = label
            encoded = base64.b64encode(
                json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            ).decode("ascii")
            srv.final_config = f"vmess://{encoded}"
            return srv.final_config
        except Exception:
            srv.final_config = srv.raw_config
            return srv.final_config

    try:
        parsed = urlparse(srv.raw_config)
        rebuilt = urlunparse(parsed._replace(fragment=quote(label, safe="")))
        srv.final_config = rebuilt
        return rebuilt
    except Exception:
        srv.final_config = srv.raw_config
        return srv.final_config
