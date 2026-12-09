#!/usr/bin/env python3
"""Self-bootstrapping CLI entry point for V2Ray Finder Pro v3.1."""

import sys
from pathlib import Path

from v2ray_finder_pro.bootstrap import ensure_dependencies


def _entry() -> int:
    argv = sys.argv[1:]
    skip_flags = {"-h", "--help", "--no-auto-install"}
    if not any(flag in argv for flag in skip_flags):
        ensure_dependencies(project_root=Path(__file__).resolve().parent)

    from v2ray_finder_pro.cli import main

    return main(argv)


if __name__ == "__main__":
    sys.exit(_entry())
