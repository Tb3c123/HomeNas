"""HTTP bridge for dispatching agy, claude and codex inside Cascade."""

import json
import os
import pathlib
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from typing import Any

DEFAULT_TOKEN_FILE = pathlib.Path("/DATA/AppData/cascade/internal_token")


def _summarize(raw: str, max_lines: int = 3) -> str:
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    return " | ".join(lines[:max_lines])[:240] if lines else "(no output)"


def resolve_cascade_endpoint(
    env: Mapping[str, str] | None = None,
    token_file: pathlib.Path = DEFAULT_TOKEN_FILE,
) -> tuple[str, str] | None:
    src = env if env is not None else os.environ
    url = src.get("CASCADE_INTERNAL_URL")
    token = src.get("CASCADE_INTERNAL_TOKEN")
    if url and token:
        return url, token
    try:
        if token_file.is_file():
            token = token_file.read_text(encoding="utf-8").strip()
            if token:
                return "http://127.0.0.1:8098/internal/delegate", token
    except (OSError, UnicodeDecodeError):
        return None
    return None


def should_use_cascade(backend: str, env: Mapping[str, str] | None = None) -> bool:
    return backend in ("agy", "claude", "codex") and resolve_cascade_endpoint(env) is not None


def current_session(
    backend: str, role: str, workspace_id: str, env: Mapping[str, str] | None = None, timeout: int = 5,
) -> dict[str, Any] | None:
    """Phiên Cascade đang dùng cho dự án + vai trò; None = Cascade không chạy hoặc không có chat nào."""
    if not should_use_cascade(backend, env):
        return None
    ep = resolve_cascade_endpoint(env)
    if ep is None:
        return None
    url, token = ep
    src = env if env is not None else os.environ
    query = urllib.parse.urlencode({
        "workspace_id": workspace_id, "role": role, "cli": backend, "exclude": src.get("CASCADE_THREAD_ID") or "",
    })
    req = urllib.request.Request(
        f"{url.split('/internal/')[0]}/internal/sessions/current?{query}", headers={"X-Internal-Token": token},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("found") else None


def dispatch_via_cascade(
    backend: str,
    role: str,
    prompt: str,
    model: str | None,
    proj_dir: pathlib.Path,
    workspace_id: str | None = None,
    cid: str | None = None,
    timeout: int = 600,
    env: Mapping[str, str] | None = None,
) -> tuple[str, str, str]:
    ep = resolve_cascade_endpoint(env)
    if ep is None:
        return "FALLBACK", "", "No Cascade endpoint"
    url, token = ep
    src = env if env is not None else os.environ
    payload: dict[str, Any] = {
        "workspace_id": workspace_id or proj_dir.name.lower(),
        "cli": backend,
        "role": role,
        "prompt": prompt,
        "model": model,
        "thread_id": src.get("CASCADE_THREAD_ID") or cid or "",
        "run_id": src.get("CASCADE_RUN_ID") or "",
        "message_id": src.get("CASCADE_ACTIVE_MSG_ID") or src.get("CASCADE_MESSAGE_ID") or "",
        "execution_mode": src.get("CASCADE_EXECUTION_MODE", "dispatch"),
        "cwd": str(proj_dir),
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Internal-Token": token},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = str(data.get("text") or "")
            return "DONE", text, _summarize(text)
    except urllib.error.HTTPError as exc:
        if exc.code == 400:
            return "FALLBACK", str(exc), "Fallback to local CLI."
        body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        if exc.code == 409:
            return "BUSY", body, "Target thread đang bận (HTTP 409 Conflict, fail-fast)."
        if exc.code == 429:
            return "RATE_LIMITED", body, "HTTP 429 rate limit hit (fail-fast, 0 retries)."
        return "FAILED", f"HTTP {exc.code}: {body}", _summarize(body or str(exc))
    except TimeoutError as exc:
        return "TIMEOUT", f"Timeout after {timeout}s: {exc}", f"Timed out after {timeout}s (fail-fast)."
    except (urllib.error.URLError, OSError) as exc:
        return "FALLBACK", str(exc), "Fallback to local CLI."
    except ValueError as exc:
        return "FAILED", str(exc), _summarize(str(exc))
