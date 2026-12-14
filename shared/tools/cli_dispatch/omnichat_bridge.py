"""HTTP Bridge for dispatching claude/codex inside OmniChat via SubAgentCard."""

import json
import os
import pathlib
import urllib.error
import urllib.request
from collections.abc import Mapping
from typing import Any


def _summarize(raw: str, max_lines: int = 3) -> str:
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    return " | ".join(lines[:max_lines])[:240] if lines else "(no output)"


def should_use_omnichat(backend: str, env: Mapping[str, str] | None = None) -> bool:
    src = env if env is not None else os.environ
    return backend in ("claude", "codex") and bool(src.get("OMNICHAT_INTERNAL_URL")) and bool(src.get("OMNICHAT_INTERNAL_TOKEN"))


def dispatch_via_omnichat(
    backend: str,
    role: str,
    prompt: str,
    model: str | None,
    proj_dir: pathlib.Path,
    cid: str | None = None,
    timeout: int = 180,
    env: Mapping[str, str] | None = None,
) -> tuple[str, str, str]:
    src = env if env is not None else os.environ
    payload: dict[str, Any] = {
        "cli": backend,
        "role": role,
        "prompt": prompt,
        "model": model,
        "thread_id": src.get("OMNICHAT_THREAD_ID") or cid,
        "run_id": src.get("OMNICHAT_RUN_ID"),
        "message_id": src.get("OMNICHAT_MESSAGE_ID"),
        "execution_mode": src.get("OMNICHAT_EXECUTION_MODE", "dispatch"),
        "cwd": str(proj_dir),
    }
    req = urllib.request.Request(
        src["OMNICHAT_INTERNAL_URL"],
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Internal-Token": src["OMNICHAT_INTERNAL_TOKEN"]},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = str(data.get("text") or "")
            return "DONE", text, _summarize(text)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        if exc.code == 429:
            return "RATE_LIMITED", body, "HTTP 429 rate limit hit (fail-fast, 0 retries)."
        return "FAILED", f"HTTP {exc.code}: {body}", _summarize(body or str(exc))
    except TimeoutError as exc:
        return "TIMEOUT", f"Timeout after {timeout}s: {exc}", f"Timed out after {timeout}s (fail-fast)."
    except (urllib.error.URLError, ValueError, OSError) as exc:
        return "FAILED", str(exc), _summarize(str(exc))
