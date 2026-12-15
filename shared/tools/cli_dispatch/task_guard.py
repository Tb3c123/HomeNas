"""Paperclip-inspired Atomic Task Lock, Daily Budget Cap & Goal Ancestry for cli_dispatch."""

import contextlib
import datetime as dt
import json
import os
import pathlib
import time
from collections.abc import Iterator
from typing import Any

DEFAULT_DAILY_BUDGET = 40
LOCK_TTL_SEC = 300
EPHEMERAL_TASKS = {"", "adhoc", "batch", "async"}


@contextlib.contextmanager
def task_checkout(state_base: pathlib.Path, task_id: str, role: str, ttl_sec: int = LOCK_TTL_SEC) -> Iterator[str | None]:
    """Atomically lock a real Kanboard task_id to prevent parallel CLI collisions."""
    if task_id in EPHEMERAL_TASKS:
        yield None
        return
    locks_dir = state_base / "locks"
    locks_dir.mkdir(parents=True, exist_ok=True)
    lock_file = locks_dir / f"{task_id}.lock"
    if lock_file.exists():
        try:
            age = time.time() - lock_file.stat().st_mtime
            if age < ttl_sec:
                owner = json.loads(lock_file.read_text(encoding="utf-8")).get("role", "other")
                yield f"Task #{task_id} is locked by '{owner}'."
                return
            lock_file.unlink(missing_ok=True)
        except (OSError, ValueError):
            lock_file.unlink(missing_ok=True)
    try:
        fd = os.open(str(lock_file), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        with os.fdopen(fd, "w", encoding="utf-8") as fp:
            fp.write(json.dumps({"pid": os.getpid(), "role": role, "ts": int(time.time())}))
    except FileExistsError:
        yield f"Task #{task_id} is locked by another worker."
        return
    try:
        yield None
    finally:
        lock_file.unlink(missing_ok=True)


def check_and_consume_budget(
    state_base: pathlib.Path, limit: int | None = None, today: str | None = None,
) -> dict[str, Any]:
    cap = limit if limit is not None else int(os.environ.get("CLI_DISPATCH_DAILY_BUDGET", DEFAULT_DAILY_BUDGET))
    day = today or dt.date.today().isoformat()
    state_base.mkdir(parents=True, exist_ok=True)
    bfile = state_base / "budget.json"
    data = {"date": day, "count": 0}
    if bfile.is_file():
        try:
            loaded = json.loads(bfile.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and loaded.get("date") == day:
                data["count"] = int(loaded.get("count", 0))
        except (OSError, ValueError):
            pass
    if data["count"] >= cap:
        return {"allowed": False, "count": data["count"], "limit": cap}
    data["count"] += 1
    bfile.write_text(json.dumps(data), encoding="utf-8")
    return {"allowed": True, "count": data["count"], "limit": cap}


def read_project_goal(proj_dir: pathlib.Path) -> str:
    """Extract a 1-line Goal Ancestry summary from .ai/PLAN.md or memory/MEMORY.md."""
    plan = proj_dir / ".ai" / "PLAN.md"
    if plan.is_file():
        for ln in plan.read_text(encoding="utf-8").splitlines()[:10]:
            s = ln.strip().lstrip("#*- ").strip()
            if s and not s.lower().startswith("files"):
                return s[:140]
    mem = proj_dir / "memory" / "MEMORY.md"
    if mem.is_file():
        for ln in mem.read_text(encoding="utf-8").splitlines()[:15]:
            if "[PINNED]" in ln:
                return ln.strip().lstrip("- ").strip()[:140]
    return ""
