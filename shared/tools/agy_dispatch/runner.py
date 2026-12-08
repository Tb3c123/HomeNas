"""Ephemeral agy -p Runner with Depth Guard, 429 Fail-Fast, Parallel Batch & State-to-Disk."""

import os
import pathlib
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from shared.tools.agy_dispatch import conversations
from shared.tools.agy_dispatch.plugins import temporary_plugins
from shared.tools.agy_dispatch.registry import DEFAULT_WORKSPACE_ROOT, resolve_project
from shared.tools.run_state.store import DEFAULT_RUNS_DIR, append_step, save_artifact

DEPTH_ENV_VAR = "AGY_DISPATCH_DEPTH"
MAX_HOP_DEPTH = 2
DEFAULT_TIMEOUT_SEC = 180
DEFAULT_MAX_WORKERS = 2
ALLOWED_EFFORTS = ("low", "medium")
TIER_PRESETS: dict[str, tuple[str, str]] = {
    "light": ("gemini-4-hydrogen", "low"),
    "balanced": ("gemini-4-hydrogen", "medium"),
    "deep": ("gemini-4-neon", "medium"),
    "carbon": ("gemini-4-carbon", "medium"),
}

def _current_depth(env: dict[str, str] | None = None) -> int:
    try:
        return int((env if env is not None else os.environ).get(DEPTH_ENV_VAR, "0"))
    except ValueError:
        return 0


def _build_prompt(project_name: str, role: str, task_id: str, prompt: str, resumed: bool = False) -> str:
    tag = f" *(Task #{task_id})*" if task_id and task_id not in ("adhoc", "batch", "async") else ""
    head = f"📩 **Tin nhắn điều phối**{tag}" if resumed else f"📩 **Yêu cầu cho `{role}` ({project_name})**{tag}\nTuân thủ `AGENTS.md`."
    foot = "_Trả lời ngắn gọn bằng Markdown xuống dòng rõ ràng (Trạng thái, Tệp, Kiểm tra, Bước tiếp); dừng nếu tool lỗi 2 lần._"
    return f"{head}\n\n{prompt.strip()}\n\n---\n{foot}"


def _summarize_output(raw: str, max_lines: int = 3) -> str:
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    return " | ".join(lines[:max_lines])[:240] if lines else "(no output)"


def _is_rate_limited(stdout: str, stderr: str) -> bool:
    return any(k in f"{stdout}\n{stderr}".lower() for k in ("429", "rate limit", "resource_exhausted"))


def _resolve_model_effort(model: str | None, effort: str | None, tier: str = "light") -> tuple[str, str]:
    base_model, base_effort = TIER_PRESETS.get(tier, TIER_PRESETS["light"])
    chosen_effort = (effort or base_effort).strip().lower()
    return (model or base_model), (chosen_effort if chosen_effort in ALLOWED_EFFORTS else "medium")


def _build_cmd(
    agy_bin: str, proj_name: str, role: str, task_id: str, prompt: str,
    model: str | None, effort: str | None = None, tier: str = "light", conversation_id: str | None = None,
) -> list[str]:
    m, eff = _resolve_model_effort(model, effort, tier)
    if conversation_id:
        return [agy_bin, "-r", conversation_id, "-p", _build_prompt(proj_name, role, task_id, prompt, resumed=True), "--model", m, "--effort", eff]
    return [agy_bin, "-p", _build_prompt(proj_name, role, task_id, prompt, resumed=False), "--model", m, "--effort", eff, "--project", proj_name]

def _blocked_reply(project: str, role: str) -> dict[str, Any]:
    msg = f"Max hop depth ({MAX_HOP_DEPTH}) reached; refusing recursive dispatch."
    return {"status": "BLOCKED", "project": project, "role": role, "summary": msg, "ref": None, "receipt": f"[❌ BLOCKED | {project}:{role}] {msg}"}

def dispatch_call(
    project: str, role: str, prompt: str, task_id: str = "adhoc", model: str | None = None,
    effort: str | None = None, tier: str = "light", timeout: int = DEFAULT_TIMEOUT_SEC,
    workspace_root: pathlib.Path = DEFAULT_WORKSPACE_ROOT, runs_dir: pathlib.Path | None = None, agy_bin: str = "agy",
    conversation_id: str | None = None, new_session: bool = False,
) -> dict[str, Any]:
    depth = _current_depth()
    if depth >= MAX_HOP_DEPTH:
        return _blocked_reply(project, role)
    proj = resolve_project(project, workspace_root=workspace_root)
    proj_dir = pathlib.Path(proj["dir"])
    state_base = runs_dir or (proj_dir / DEFAULT_RUNS_DIR)
    cid, busy = conversations.pick_conversation(proj, role, agy_bin, conversation_id, new_session, state_base=state_base)
    if busy:
        return busy
    before_ids = {c["id"] for c in conversations.list_conversations(agy_bin=agy_bin)} if not cid else set()
    cmd = _build_cmd(agy_bin, proj["name"], role, task_id, prompt, model, effort, tier, cid)
    env = dict(os.environ, **{DEPTH_ENV_VAR: str(depth + 1), "PYTHONDONTWRITEBYTECODE": "1"})
    with temporary_plugins(agy_bin, proj.get("plugins") or [], active=(task_id != "batch")):
        try:
            proc = subprocess.run(cmd, cwd=str(proj_dir), env=env, text=True, capture_output=True, timeout=timeout, check=False)
            raw_out = (proc.stdout or "") + (f"\n[STDERR]\n{proc.stderr}" if proc.stderr else "")
            if _is_rate_limited(proc.stdout or "", proc.stderr or ""):
                status, summary = "RATE_LIMITED", "HTTP 429 rate limit hit (fail-fast, 0 retries)."
            elif proc.returncode == 0:
                status, summary = "DONE", _summarize_output(proc.stdout or "")
            else:
                status, summary = "FAILED", _summarize_output(proc.stderr or proc.stdout or f"exit={proc.returncode}")
        except subprocess.TimeoutExpired as exc:
            status, raw_out, summary = "TIMEOUT", f"Timeout after {timeout}s: {exc}", f"Timed out after {timeout}s (fail-fast)."
    if not cid and status == "DONE":
        cid = conversations.record_new_conversation(state_base, role, before_ids, agy_bin=agy_bin)
    art = save_artifact(task_id, f"{role}-{int(time.time())}", raw_out, base_dir=state_base)
    append_step(task_id, step=depth + 1, action=f"dispatch:{proj['id']}:{role}", status=status.lower(), ref=art["ref"], note=summary, base_dir=state_base)
    icon = {"DONE": "✅", "RATE_LIMITED": "⏳", "TIMEOUT": "⏱️"}.get(status, "❌")
    return {"status": status, "project": proj["id"], "role": role, "conversation_id": cid, "summary": summary, "ref": art["ref"], "receipt": f"[{icon} {status} | {proj['id']}:{role} | {task_id}] {summary} (ref: {art['ref']})"}


def dispatch_batch(
    jobs: list[dict[str, Any]], max_workers: int = DEFAULT_MAX_WORKERS,
    workspace_root: pathlib.Path = DEFAULT_WORKSPACE_ROOT, runs_dir: pathlib.Path | None = None, agy_bin: str = "agy",
) -> list[dict[str, Any]]:
    capped = max(1, min(max_workers, DEFAULT_MAX_WORKERS))
    def _run_one(job: dict[str, Any]) -> dict[str, Any]:
        return dispatch_call(
            project=str(job["project"]), role=str(job["role"]), prompt=str(job["prompt"]),
            task_id=str(job.get("task_id", "batch")), model=job.get("model"),
            effort=job.get("effort"), tier=str(job.get("tier", "light")),
            timeout=int(job.get("timeout", DEFAULT_TIMEOUT_SEC)),
            workspace_root=workspace_root, runs_dir=runs_dir, agy_bin=agy_bin,
            conversation_id=job.get("conversation_id"), new_session=bool(job.get("new_session", False)),
        )
    with ThreadPoolExecutor(max_workers=capped) as pool:
        return list(pool.map(_run_one, jobs))


def dispatch_async(
    project: str, role: str, prompt: str, task_id: str = "async", model: str | None = None,
    effort: str | None = None, tier: str = "light", workspace_root: pathlib.Path = DEFAULT_WORKSPACE_ROOT,
    runs_dir: pathlib.Path | None = None, agy_bin: str = "agy",
    conversation_id: str | None = None, new_session: bool = False,
) -> dict[str, Any]:
    depth = _current_depth()
    if depth >= MAX_HOP_DEPTH:
        return _blocked_reply(project, role)
    proj = resolve_project(project, workspace_root=workspace_root)
    cid, busy = conversations.pick_conversation(proj, role, agy_bin, conversation_id, new_session)
    if busy:
        return busy
    proj_dir = pathlib.Path(proj["dir"])
    state_base = runs_dir or (proj_dir / DEFAULT_RUNS_DIR)
    out_dir = state_base / task_id / "artifacts"
    out_dir.mkdir(parents=True, exist_ok=True)
    log_file = out_dir / f"{role}-async.txt"
    cmd = _build_cmd(agy_bin, proj["name"], role, task_id, prompt, model, effort, tier, cid)
    env = dict(os.environ, **{DEPTH_ENV_VAR: str(depth + 1), "PYTHONDONTWRITEBYTECODE": "1"})
    with log_file.open("w", encoding="utf-8") as fp:
        proc = subprocess.Popen(cmd, cwd=str(proj_dir), env=env, stdout=fp, stderr=subprocess.STDOUT, start_new_session=True)
    ref = f"{task_id}/artifacts/{log_file.name}"
    append_step(task_id, step=depth + 1, action=f"async:{proj['id']}:{role}", status="queued", ref=ref, note=f"pid={proc.pid}", base_dir=state_base)
    return {"status": "QUEUED", "pid": proc.pid, "conversation_id": cid, "ref": ref, "receipt": f"[⏳ QUEUED | {proj['id']}:{role} | {task_id}] pid={proc.pid} (ref: {ref})"}
