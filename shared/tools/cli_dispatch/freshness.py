#!/usr/bin/env python3
"""0-Token CLI Flag Drift & ToS Docs Freshness Checker."""

import argparse
import datetime as dt
import json
import pathlib
import shutil
import subprocess
import sys
from typing import Any

DEFAULT_CONTRACTS = pathlib.Path(__file__).resolve().parents[2] / "templates" / "cli_contracts.json"


def load_contracts(path: pathlib.Path = DEFAULT_CONTRACTS) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def check_tos_ttl(contracts: dict[str, Any], today: dt.date | None = None) -> dict[str, Any]:
    ref_day = today or dt.date.today()
    verified = dt.date.fromisoformat(str(contracts["last_verified"]))
    ttl_days = int(contracts.get("ttl_days", 30))
    age_days = (ref_day - verified).days
    stale = age_days > ttl_days
    return {"stale": stale, "age_days": age_days, "ttl_days": ttl_days, "last_verified": str(verified)}


def check_cli_flags(contracts: dict[str, Any], bins: dict[str, str] | None = None) -> list[str]:
    warnings: list[str] = []
    for name, spec in contracts.get("clis", {}).items():
        exe = (bins or {}).get(name, name)
        if not (pathlib.Path(exe).is_file() or shutil.which(exe)):
            continue
        help_args = spec.get("help_cmd", ["--help"])
        try:
            proc = subprocess.run([exe, *help_args], text=True, capture_output=True, timeout=8, check=False)
            help_text = f"{proc.stdout}\n{proc.stderr}"
        except (OSError, subprocess.TimeoutExpired) as exc:
            warnings.append(f"{name}: failed to run help check ({exc})")
            continue
        missing = [flag for flag in spec.get("required_flags", []) if flag not in help_text]
        if missing:
            warnings.append(f"{name}: missing expected flags {missing} (CLI updated?)")
    return warnings


def run_freshness_check(
    contracts_path: pathlib.Path = DEFAULT_CONTRACTS,
    bins: dict[str, str] | None = None,
    today: dt.date | None = None,
) -> dict[str, Any]:
    contracts = load_contracts(contracts_path)
    ttl = check_tos_ttl(contracts, today=today)
    flag_warnings = check_cli_flags(contracts, bins=bins)
    warnings = list(flag_warnings)
    if ttl["stale"]:
        warnings.append(f"CLI/ToS docs stale ({ttl['age_days']}d > {ttl['ttl_days']}d since {ttl['last_verified']}).")
    return {"ok": not warnings, "ttl": ttl, "warnings": warnings}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cli-freshness", description="Check 3-CLI flags & ToS docs TTL")
    parser.add_argument("--contracts", default=str(DEFAULT_CONTRACTS))
    parser.add_argument("--check-ttl", action="store_true", help="Only check ToS docs TTL (for CI)")
    args = parser.parse_args(argv)
    cpath = pathlib.Path(args.contracts)
    if args.check_ttl:
        ttl = check_tos_ttl(load_contracts(cpath))
        print(json.dumps(ttl, ensure_ascii=False))
        return 1 if ttl["stale"] else 0
    res = run_freshness_check(cpath)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
