#!/usr/bin/env python3
"""DEPRECATED shim: use `shared.tools.cli_dispatch.cli` instead."""

import sys

from shared.tools.cli_dispatch.cli import main as _main

if __name__ == "__main__":
    print("[DEPRECATED] Use shared.tools.cli_dispatch.cli instead.", file=sys.stderr)
    sys.exit(_main())
