"""Scoped temporary plugin enable/disable helper for single-project agy_dispatch calls."""

import contextlib
import json
import subprocess
from collections.abc import Iterator


def list_enabled_plugins(agy_bin: str = "agy", timeout: int = 10) -> set[str]:
    try:
        proc = subprocess.run(
            [agy_bin, "plugin", "list", "--json"],
            text=True, capture_output=True, timeout=timeout, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return set()
    if proc.returncode != 0 or not (proc.stdout or "").strip():
        return set()
    try:
        data = json.loads(proc.stdout)
    except ValueError:
        return set()
    items = data if isinstance(data, list) else data.get("plugins", []) if isinstance(data, dict) else []
    return {
        str(item["name"]).strip()
        for item in items
        if isinstance(item, dict) and item.get("name") and item.get("enabled", True)
    }


@contextlib.contextmanager
def temporary_plugins(agy_bin: str, plugins: list[str], active: bool = True) -> Iterator[None]:
    if not active or not plugins:
        yield
        return
    already = list_enabled_plugins(agy_bin=agy_bin)
    to_enable = [p for p in plugins if p and p not in already]
    enabled_now: list[str] = []
    try:
        for name in to_enable:
            proc = subprocess.run([agy_bin, "plugin", "enable", name], text=True, capture_output=True, timeout=15, check=False)
            if proc.returncode == 0:
                enabled_now.append(name)
        yield
    finally:
        for name in reversed(enabled_now):
            subprocess.run([agy_bin, "plugin", "disable", name], text=True, capture_output=True, timeout=15, check=False)
