#!/usr/bin/env python3
"""CLI footprint: split prunable (sessions/logs) from installed (binaries) and prune stale entries (dry-run by default)."""

import argparse
import json
import pathlib
import shutil
import sys
import time

DEFAULT_STALE_DAYS = 30
# Only transcript/log/cache dirs. Never auth, config, plugins, skills, packages or releases.
PRUNABLE_REL = (
    ".claude/cache", ".claude/shell-snapshots",
    ".codex/sessions", ".codex/archived_sessions", ".codex/shell_snapshots", ".codex/cache", ".codex/tmp",
    ".gemini/antigravity-cli/brain", ".gemini/antigravity-cli/conversations", ".gemini/antigravity-cli/log",
)
# Stale-pruning is limited to dirs whose entries are independent per-session items.
STALE_PRUNE_REL = (
    ".codex/sessions", ".codex/archived_sessions", ".gemini/antigravity-cli/brain",
    ".gemini/antigravity-cli/conversations", ".gemini/antigravity-cli/log",
)


def dir_size_mb(path: pathlib.Path) -> float:
    if path.is_file():
        return round(path.stat().st_size / (1024 * 1024), 1)
    if not path.is_dir():
        return 0.0
    total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file() and not f.is_symlink())
    return round(total / (1024 * 1024), 1)


def prunable_paths(home: pathlib.Path, repo_root: pathlib.Path) -> list[pathlib.Path]:
    return [home / rel for rel in PRUNABLE_REL] + [repo_root / ".state" / "runs"]


def _entry_mtime(entry: pathlib.Path) -> float:
    times = [entry.stat().st_mtime]
    if entry.is_dir():
        times += [f.stat().st_mtime for f in entry.rglob("*") if not f.is_symlink()]
    return max(times)


def stale_entries(home: pathlib.Path, days: int = DEFAULT_STALE_DAYS, now: float | None = None) -> list[pathlib.Path]:
    cutoff = (time.time() if now is None else now) - days * 86400
    found: list[pathlib.Path] = []
    for rel in STALE_PRUNE_REL:
        base = home / rel
        if base.is_dir():
            found += [e for e in sorted(base.iterdir()) if not e.is_symlink() and _entry_mtime(e) < cutoff]
    return found


def prune(home: pathlib.Path, days: int = DEFAULT_STALE_DAYS, apply: bool = False, now: float | None = None) -> dict[str, object]:
    entries = stale_entries(home, days, now)
    items = [{"path": str(e), "mb": dir_size_mb(e)} for e in entries]
    if apply:
        for e in entries:
            shutil.rmtree(e) if e.is_dir() else e.unlink(missing_ok=True)
    return {"apply": apply, "days": days, "count": len(items), "total_mb": round(sum(i["mb"] for i in items), 1), "items": items}  # type: ignore[misc]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Prune stale CLI session/log data (dry-run unless --apply).")
    ap.add_argument("--days", type=int, default=DEFAULT_STALE_DAYS)
    ap.add_argument("--apply", action="store_true", help="actually delete (default: dry-run)")
    ap.add_argument("--home", default=str(pathlib.Path.home()))
    args = ap.parse_args(argv)
    print(json.dumps(prune(pathlib.Path(args.home), args.days, args.apply), ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
