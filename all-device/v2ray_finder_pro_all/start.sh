#!/usr/bin/env bash
# ============================================================================
# V2Ray Finder Pro v3.1 — One-Command Auto-Installer & Launcher
# Works seamlessly on Termux (Android), Linux, and macOS.
#
# Usage:
#   bash start.sh                         # Install deps + open interactive menu
#   bash start.sh -p vless --serve        # Install deps + run with CLI flags
#   bash start.sh --reinstall             # Force reinstall Python dependencies
#   bash start.sh --install-xray          # Also install Xray-core (Termux)
#   bash start.sh --setup-only            # Install prerequisites only and exit
# ============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

REINSTALL=0
INSTALL_XRAY=0
SETUP_ONLY=0
APP_ARGS=()

for arg in "$@"; do
  case "$arg" in
    --reinstall)
      REINSTALL=1
      ;;
    --install-xray)
      INSTALL_XRAY=1
      ;;
    --setup-only)
      SETUP_ONLY=1
      ;;
    *)
      if [ "$arg" = "--xray-test" ]; then
        INSTALL_XRAY=1
      fi
      APP_ARGS+=("$arg")
      ;;
  esac
done

IS_TERMUX=0
if [ -n "${TERMUX_VERSION:-}" ] || [ -d "/data/data/com.termux/files/usr" ]; then
  IS_TERMUX=1
fi

log()  { printf "\033[1;36m[SETUP]\033[0m %s\n" "$1"; }
ok()   { printf "\033[1;32m[OK]\033[0m    %s\n" "$1"; }
warn() { printf "\033[1;33m[WARN]\033[0m  %s\n" "$1"; }
err()  { printf "\033[1;31m[ERROR]\033[0m %s\n" "$1"; }

echo "============================================================"
if [ "$IS_TERMUX" -eq 1 ]; then
  echo "  V2Ray Finder Pro v3.1 — Termux (Android) Auto-Launcher"
else
  echo "  V2Ray Finder Pro v3.1 — Auto-Installer & Launcher"
fi
echo "============================================================"

# ----------------------------------------------------------------------------
# Step 1: Ensure System Packages & Python are installed
# ----------------------------------------------------------------------------
if [ "$IS_TERMUX" -eq 1 ]; then
  MISSING_SYS=()
  command -v python >/dev/null 2>&1 || MISSING_SYS+=(python)
  command -v git >/dev/null 2>&1 || MISSING_SYS+=(git)

  if [ "${#MISSING_SYS[@]}" -gt 0 ]; then
    log "Installing Termux base packages: ${MISSING_SYS[*]} openssl libffi ..."
    pkg update -y
    pkg install -y "${MISSING_SYS[@]}" openssl libffi
  fi

  if [ "$INSTALL_XRAY" -eq 1 ] && ! command -v xray >/dev/null 2>&1; then
    log "Installing Xray-core on Termux..."
    pkg install -y xray || warn "Could not install xray via pkg. You can install it manually later."
  fi

  if [ ! -d "$HOME/storage/downloads" ]; then
    warn "Android shared storage is not linked yet."
    warn "Optional: run 'termux-setup-storage' once to allow copying configs to Downloads."
  fi

  PYTHON_SYS="$(command -v python || command -v python3)"
else
  if command -v python3 >/dev/null 2>&1; then
    PYTHON_SYS="$(command -v python3)"
  elif command -v python >/dev/null 2>&1; then
    PYTHON_SYS="$(command -v python)"
  else
    err "Python 3 is not installed. Please install Python 3.9+ first."
    exit 1
  fi

  if [ "$INSTALL_XRAY" -eq 1 ] && ! command -v xray >/dev/null 2>&1; then
    warn "Xray binary not found in PATH. Install Xray-core or pass --xray-path <path>."
  fi
fi

ok "Detected Python: $($PYTHON_SYS --version 2>&1)"

# ----------------------------------------------------------------------------
# Step 2: Set up Virtual Environment (with clean Termux fallback)
# ----------------------------------------------------------------------------
VENV_DIR="$SCRIPT_DIR/.venv"
PYTHON_BIN="$PYTHON_SYS"

if [ ! -d "$VENV_DIR" ]; then
  log "Creating virtual environment in .venv ..."
  if "$PYTHON_SYS" -m venv "$VENV_DIR" >/dev/null 2>&1; then
    ok "Virtual environment created."
  else
    warn "Could not create .venv (common on some minimal environments); using system Python."
    rm -rf "$VENV_DIR"
  fi
fi

if [ -x "$VENV_DIR/bin/python" ]; then
  PYTHON_BIN="$VENV_DIR/bin/python"
fi

# ----------------------------------------------------------------------------
# Step 3: Install Python Dependencies (cached via requirements.txt checksum)
# ----------------------------------------------------------------------------
STAMP_FILE="$SCRIPT_DIR/.deps_hash"
REQ_HASH="$("$PYTHON_BIN" -c 'import hashlib, pathlib; print(hashlib.sha256(pathlib.Path("requirements.txt").read_bytes()).hexdigest())')"

NEED_INSTALL=0
if [ "$REINSTALL" -eq 1 ] || [ ! -f "$STAMP_FILE" ]; then
  NEED_INSTALL=1
elif [ "$(cat "$STAMP_FILE" 2>/dev/null || true)" != "$REQ_HASH" ]; then
  NEED_INSTALL=1
elif ! "$PYTHON_BIN" -c "import v2ray_finder, rich, dotenv" >/dev/null 2>&1; then
  NEED_INSTALL=1
fi

if [ "$NEED_INSTALL" -eq 1 ]; then
  log "Ensuring pip is ready..."
  "$PYTHON_BIN" -m ensurepip --upgrade >/dev/null 2>&1 || true
  "$PYTHON_BIN" -m pip install --upgrade pip >/dev/null 2>&1 || true

  log "Installing Python dependencies from requirements.txt ..."
  "$PYTHON_BIN" -m pip install -r "$SCRIPT_DIR/requirements.txt"
  printf "%s\n" "$REQ_HASH" > "$STAMP_FILE"
  ok "All Python dependencies are installed."
else
  ok "Dependencies already up to date (use --reinstall to force)."
fi

# ----------------------------------------------------------------------------
# Step 4: Initialize .env if missing
# ----------------------------------------------------------------------------
if [ ! -f "$SCRIPT_DIR/.env" ] && [ -f "$SCRIPT_DIR/.env.example" ]; then
  cp "$SCRIPT_DIR/.env.example" "$SCRIPT_DIR/.env"
  ok "Created .env from .env.example."
fi

if [ -t 0 ] && [ "$SETUP_ONLY" -eq 0 ] && [ -f "$SCRIPT_DIR/.env" ]; then
  if grep -q "GITHUB_TOKEN=ghp_your_token_here" "$SCRIPT_DIR/.env" 2>/dev/null; then
    echo ""
    warn "No GitHub token configured yet (recommended to avoid GitHub API rate limits)."
    printf "Paste GITHUB_TOKEN now (or press Enter to skip): "
    read -r USER_TOKEN || true
    if [ -n "${USER_TOKEN:-}" ]; then
      "$PYTHON_BIN" -c '
import pathlib, sys
from v2ray_finder_pro.bootstrap import save_github_token
save_github_token(sys.argv[1], pathlib.Path(".env"))
' "$USER_TOKEN"
      ok "Saved GITHUB_TOKEN into .env."
    fi
  fi
fi

if [ "$SETUP_ONLY" -eq 1 ]; then
  ok "Setup complete. Run 'bash start.sh' anytime to launch V2Ray Finder Pro."
  exit 0
fi

# ----------------------------------------------------------------------------
# Step 5: Launch V2Ray Finder Pro
# ----------------------------------------------------------------------------
export V2RAY_NO_AUTO_INSTALL=1

if [ "${#APP_ARGS[@]}" -eq 0 ] && [ -t 0 ]; then
  exec "$PYTHON_BIN" "$SCRIPT_DIR/run.py" --menu
else
  exec "$PYTHON_BIN" "$SCRIPT_DIR/run.py" "${APP_ARGS[@]}"
fi
