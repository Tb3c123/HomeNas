#!/usr/bin/env python3
"""0-Token Harness Health Check (`doctor`) for HomeNas & Child Projects."""

import argparse
import json
import pathlib
import shutil
import subprocess
import sys
from typing import Any

from shared.tools.cli_dispatch.freshness import DEFAULT_CONTRACTS, run_freshness_check
from shared.tools.cli_dispatch.plugins import list_enabled_plugins
from shared.tools.guardrails.skill_audit import audit_skills_tree
from shared.tools.project_loader.cli_footprint import prunable_paths

HEAVY_GLOBAL_PLUGINS = {"science", "flutter", "android-cli-plugin", "superpowers"}
MAX_CLI_FOOTPRINT_MB = 300.0  # applies to prunable sessions/logs only; installed binaries are INFO


def _dir_size_mb(path: pathlib.Path) -> float:
    if not path.is_dir():
        return 0.0
    total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file() and not f.is_symlink())
    return round(total / (1024 * 1024), 1)


def _check_cmd(cmd: list[str]) -> bool:
    exe = shutil.which(cmd[0])
    if not exe:
        return False
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=False).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def run_doctor(
    repo_root: pathlib.Path,
    workspace_root: pathlib.Path | None = None,
    agy_bin: str = "agy",
    check_docker: bool = True,
) -> dict[str, Any]:
    ws = workspace_root or repo_root.parent
    checks: list[dict[str, str]] = []
    warnings: list[str] = []

    for label, cmd in [
        ("python3", ["python3", "--version"]),
        ("git", ["git", "--version"]),
        ("node", ["node", "--version"]),
        ("pytest", ["python3", "-m", "pytest", "--version"]),
        ("ruff", ["ruff", "--version"]),
        ("agy", [agy_bin, "--version"]),
    ]:
        ok = _check_cmd(cmd)
        checks.append({"name": label, "status": "OK" if ok else "WARN"})
        if not ok:
            warnings.append(f"Missing CLI/module: {label}")

    for opt_name, opt_cmd in [
        ("skillevaluator (optional)", ["skillevaluator", "--version"]),
        ("claude (optional)", ["claude", "--version"]),
        ("codex (optional)", ["codex", "--version"]),
    ]:
        checks.append({"name": opt_name, "status": "OK" if _check_cmd(opt_cmd) else "INFO"})

    shared_link = ws / "shared" / "dev_skills" / "CATALOG.md"
    link_ok = shared_link.is_file()
    checks.append({"name": "workspace_shared_link", "status": "OK" if link_ok else "WARN"})
    if not link_ok:
        warnings.append(f"Missing shared link: {shared_link} (run bootstrap_workspace)")

    enabled_plugins = list_enabled_plugins(agy_bin=agy_bin) if (pathlib.Path(agy_bin).is_file() or shutil.which(agy_bin)) else set()
    heavy_on = sorted(enabled_plugins & HEAVY_GLOBAL_PLUGINS)
    checks.append({"name": "global_plugins_hygiene", "status": "WARN" if heavy_on else "OK"})
    if heavy_on:
        warnings.append(f"Heavy global plugins enabled: {', '.join(heavy_on)} (run agy plugin disable)")

    skill_res = audit_skills_tree(repo_root, run_evaluator=False)
    stray_cnt = len(skill_res["stray"])
    checks.append({"name": "stray_skills_audit", "status": "WARN" if stray_cnt else "OK"})
    if stray_cnt:
        warnings.append(f"Found {stray_cnt} stray SKILL.md outside skills/ or shared/dev_skills/")

    if check_docker and shutil.which("docker"):
        proc = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True, timeout=5, check=False)
        running = set((proc.stdout or "").splitlines())
        core_ok = {"kanboard", "homenas-watchdog"}.issubset(running)
        checks.append({"name": "docker_core_stack", "status": "OK" if core_ok else "WARN"})
        if not core_ok:
            warnings.append("Core containers (kanboard / homenas-watchdog) not both running")

    home = pathlib.Path.home()
    total_mb = round(sum(_dir_size_mb(p) for p in prunable_paths(home, repo_root)), 1)
    all_mb = round(sum(_dir_size_mb(p) for p in [home / ".claude", home / ".codex", home / ".gemini"]), 1)
    checks.append({"name": "cli_installed_footprint", "status": "INFO", "mb": round(max(all_mb - total_mb, 0.0), 1)})
    foot_ok = total_mb <= MAX_CLI_FOOTPRINT_MB
    checks.append({"name": "cli_storage_footprint", "status": "OK" if foot_ok else "WARN"})
    if not foot_ok:
        warnings.append(f"CLI sessions/runs footprint is {total_mb} MB (> {MAX_CLI_FOOTPRINT_MB} MB); run `python3 -m shared.tools.project_loader.cli_footprint` (dry-run) then `--apply`.")

    if DEFAULT_CONTRACTS.is_file():
        fresh = run_freshness_check(DEFAULT_CONTRACTS, bins={"agy": agy_bin})
        checks.append({"name": "cli_contracts_freshness", "status": "OK" if fresh["ok"] else "WARN"})
        warnings.extend(fresh["warnings"])

    return {"ok": len(warnings) == 0, "checks": checks, "warnings": warnings}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="doctor", description="HomeNas 0-Token Harness Doctor")
    p.add_argument("--root", default=".")
    p.add_argument("--workspace", default=None)
    p.add_argument("--agy-bin", default="agy")
    p.add_argument("--no-docker", action="store_true")
    p.add_argument("--strict", action="store_true")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)

    repo = pathlib.Path(args.root).resolve()
    ws = pathlib.Path(args.workspace).resolve() if args.workspace else repo.parent
    res = run_doctor(repo, ws, agy_bin=args.agy_bin, check_docker=not args.no_docker)
    if args.as_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        for c in res["checks"]:
            icon = {"OK": "✅", "WARN": "⚠️", "INFO": "ℹ️"}.get(c["status"], "•")
            print(f"{icon} {c['name']}: {c['status']}")
        if res["warnings"]:
            print("\nWarnings:")
            for w in res["warnings"]:
                print(f"- {w}")
    return 1 if (args.strict and not res["ok"]) else 0


if __name__ == "__main__":
    sys.exit(main())
