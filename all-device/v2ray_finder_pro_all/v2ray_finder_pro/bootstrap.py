"""Self-bootstrapping dependency installer, Termux utilities, and interactive menu."""

from __future__ import annotations

import importlib.util
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple


REQUIRED_IMPORTS: List[Tuple[str, str]] = [
    ("v2ray_finder", "v2ray-finder>=0.1.0"),
    ("rich", "rich>=13.7.0"),
    ("dotenv", "python-dotenv>=1.0.0"),
]


def is_termux() -> bool:
    """Return True if running inside Termux on Android."""
    return bool(os.environ.get("TERMUX_VERSION")) or Path("/data/data/com.termux/files/usr").exists()


def find_missing_packages() -> List[str]:
    """Check which required third-party Python packages are not yet installed."""
    missing: List[str] = []
    for mod_name, pip_spec in REQUIRED_IMPORTS:
        if importlib.util.find_spec(mod_name) is None:
            missing.append(pip_spec)
    return missing


def ensure_dependencies(project_root: Optional[Path] = None, quiet: bool = False) -> bool:
    """Automatically install missing Python requirements via pip."""
    if os.environ.get("V2RAY_NO_AUTO_INSTALL", "").lower() in ("1", "true", "yes"):
        return True

    missing = find_missing_packages()
    if not missing:
        return True

    req_file = (project_root or Path(__file__).resolve().parent.parent) / "requirements.txt"
    if not quiet:
        print(f"[SETUP] Missing Python packages detected: {', '.join(missing)}")
        print("[SETUP] Installing dependencies automatically via pip...")

    cmd = [sys.executable, "-m", "pip", "install"]
    if req_file.exists():
        cmd.extend(["-r", str(req_file)])
    else:
        cmd.extend(missing)

    try:
        subprocess.check_call(cmd)
        if not quiet:
            print("[SETUP] All dependencies installed successfully.\n")
        return True
    except subprocess.CalledProcessError as exc:
        if not quiet:
            print(f"[WARN] Automatic pip install returned exit code {exc.returncode}.")
            print("       Try running: pip install -r requirements.txt")
        return False


def ensure_env_file(project_root: Optional[Path] = None) -> Path:
    """Ensure .env exists by copying .env.example if necessary."""
    base = project_root or Path(__file__).resolve().parent.parent
    env_path = base / ".env"
    example_path = base / ".env.example"
    if not env_path.exists() and example_path.exists():
        shutil.copyfile(example_path, env_path)
    return env_path


def save_github_token(token: str, env_path: Path) -> None:
    """Update or insert GITHUB_TOKEN inside the .env file."""
    clean = token.strip()
    if not clean:
        return
    lines: List[str] = []
    replaced = False
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.strip().startswith("GITHUB_TOKEN="):
                lines.append(f"GITHUB_TOKEN={clean}")
                replaced = True
            else:
                lines.append(line)
    if not replaced:
        lines.append(f"GITHUB_TOKEN={clean}")
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.environ["GITHUB_TOKEN"] = clean


def copy_to_android_downloads(output_dir: Path) -> Optional[Path]:
    """Copy exported artifacts into Android shared Downloads folder on Termux."""
    downloads_root = Path.home() / "storage" / "downloads"
    if not downloads_root.exists():
        return None
    target_dir = downloads_root / "v2ray_finder_pro"
    target_dir.mkdir(parents=True, exist_ok=True)
    if not output_dir.exists():
        return None
    copied = 0
    for item in output_dir.iterdir():
        if item.is_file():
            shutil.copy2(item, target_dir / item.name)
            copied += 1
    return target_dir if copied > 0 else None


def prompt_menu_argv(project_root: Optional[Path] = None) -> Optional[List[str]]:
    """Display a mobile/Termux-friendly interactive menu and return CLI argv for cli.main()."""
    base = project_root or Path(__file__).resolve().parent.parent
    env_path = ensure_env_file(base)
    env_label = "Termux (Android)" if is_termux() else sys.platform

    while True:
        print("\n" + "=" * 62)
        print(f"  V2Ray Finder Pro v3.1  |  Interactive Launcher ({env_label})")
        print("=" * 62)
        print("  1) Quick Scan         - Healthy VLESS + Local Ping + GeoIP")
        print("  2) Stealth REALITY    - VLESS REALITY only (< 350ms, Top 40)")
        print("  3) All Protocols      - VLESS + VMess + Trojan + SS")
        print("  4) Live Web Server    - Dashboard & Sub URL on port 8080")
        print("  5) Xray Real Verify   - End-to-end HTTP test via Xray-core")
        print("  6) Local File Mode    - Test & clean your own .txt file")
        print("  7) Custom Arguments   - Enter custom CLI flags manually")
        print("  8) Set GitHub Token   - Save GITHUB_TOKEN into .env")
        if is_termux():
            print("  9) Copy to Downloads  - Copy output/ to Android Downloads")
        print("  0) Exit")
        print("=" * 62)

        try:
            choice = input("Select an option [1]: ").strip() or "1"
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            return None

        if choice == "0":
            return None
        if choice == "1":
            args = ["-p", "vless", "--max-latency", "800"]
            if is_termux():
                args.append("--copy-to-downloads")
            return args
        if choice == "2":
            args = [
                "-p", "vless",
                "--security", "reality",
                "--max-latency", "350",
                "--probes", "3",
                "--limit", "40",
            ]
            if is_termux():
                args.append("--copy-to-downloads")
            return args
        if choice == "3":
            args = ["-p", "all", "--probes", "2", "--limit", "100"]
            if is_termux():
                args.append("--copy-to-downloads")
            return args
        if choice == "4":
            port = input("Port [8080]: ").strip() or "8080"
            watch = input("Auto-refresh interval in minutes (0 = off) [30]: ").strip() or "30"
            return [
                "-p", "vless",
                "--security", "reality",
                "--serve",
                "--host", "0.0.0.0" if is_termux() else "127.0.0.1",
                "--port", port,
                "--watch", watch,
            ]
        if choice == "5":
            speed_n = input("Speed-test top N servers (0 = skip) [3]: ").strip() or "3"
            args = [
                "-p", "vless",
                "--xray-test",
                "--xray-max-candidates", "30",
                "--speed-test-top", speed_n,
            ]
            if is_termux():
                args.append("--copy-to-downloads")
            return args
        if choice == "6":
            fp = input("Path to local config file (e.g. working_vless.txt): ").strip()
            if not fp:
                print("[WARN] File path cannot be empty.")
                continue
            args = ["--skip-finder", "--extra-file", fp, "-p", "all", "--max-latency", "600"]
            if is_termux():
                args.append("--copy-to-downloads")
            return args
        if choice == "7":
            raw = input("Enter CLI flags (e.g. -p vless --countries DE NL --limit 25): ").strip()
            try:
                return shlex.split(raw)
            except ValueError as exc:
                print(f"[ERROR] Invalid arguments: {exc}")
                continue
        if choice == "8":
            tok = input("Paste your GitHub Personal Access Token: ").strip()
            if tok:
                save_github_token(tok, env_path)
                print(f"[OK] Saved GITHUB_TOKEN to {env_path}")
            else:
                print("[WARN] No token entered.")
            continue
        if choice == "9" and is_termux():
            dest = copy_to_android_downloads(base / "output")
            if dest:
                print(f"[OK] Copied exported files to: {dest}")
            else:
                print("[WARN] Could not copy. Ensure output/ has files and run 'termux-setup-storage' once.")
            continue

        print("[WARN] Invalid selection. Please choose a valid number.")
