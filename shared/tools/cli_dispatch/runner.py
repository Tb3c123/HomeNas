"""Ephemeral & Resumable Multi-CLI Runner (agy | claude | codex) with Stage Routing & 429 Failover."""

import os
import pathlib
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from shared.tools.cli_dispatch import adapters, cascade_bridge, conversations, session_report, task_guard
from shared.tools.cli_dispatch.plugins import temporary_plugins
from shared.tools.cli_dispatch.registry import DEFAULT_WORKSPACE_ROOT, resolve_project
from shared.tools.run_state.store import DEFAULT_RUNS_DIR, append_step, save_artifact

DEPTH_ENV_VAR = "AGY_DISPATCH_DEPTH"
MAX_HOP_DEPTH = 2
DEFAULT_TIMEOUT_SEC = 180
DEFAULT_MAX_WORKERS = 2

def _current_depth(env: dict[str, str] | None = None) -> int:
    try:
        return int((env if env is not None else os.environ).get(DEPTH_ENV_VAR, "0"))
    except ValueError:
        return 0
def _summarize_output(raw: str, max_lines: int = 3) -> str:
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    return " | ".join(lines[:max_lines])[:240] if lines else "(no output)"
def _is_rate_limited(stdout: str, stderr: str) -> bool:
    return any(k in f"{stdout}\n{stderr}".lower() for k in ("429", "rate limit", "resource_exhausted"))
def _blocked_reply(project: str, role: str) -> dict[str, Any]:
    msg = f"Max hop depth ({MAX_HOP_DEPTH}) reached; refusing recursive dispatch."
    return {"status": "BLOCKED", "project": project, "role": role, "summary": msg, "ref": None, "receipt": f"[❌ BLOCKED | {project}:{role}] {msg}"}
def _run_once(
    backend: str, bin_path: str, proj: dict[str, Any], proj_dir: pathlib.Path, state_base: pathlib.Path,
    role: str, task_id: str, prompt: str, model: str | None, effort: str | None, tier: str,
    timeout: int, depth: int, conversation_id: str | None, new_session: bool, stage: str | None = None,
) -> dict[str, Any]:
    cid, busy = (None, None)
    if backend == "agy":
        cid, busy = conversations.pick_conversation(proj, role, bin_path, conversation_id, new_session, state_base=state_base)
    elif not new_session and conversation_id:
        cid = conversation_id
    if busy:
        return busy
    goal = task_guard.read_project_goal(proj_dir)
    ctx = adapters.build_review_context(proj_dir) if (stage == "review" and backend == "codex") else ""
    effective_prompt = (f"🎯 Goal: {goal}\n\n" if goal else "") + prompt.strip() + (f"\n\n{ctx}" if ctx else "")
    status = "FALLBACK"
    if cascade_bridge.should_use_cascade(backend):
        status, raw_out, summary = cascade_bridge.dispatch_via_cascade(
            backend, role, effective_prompt, model, proj_dir,
            workspace_id=proj["id"], cid=cid, timeout=timeout,
        )
    if status == "FALLBACK":
        is_new_proj = backend == "agy" and not cid and not new_session and conversations.needs_new_project(proj, agy_bin=bin_path, state_base=state_base)
        before_ids = {c["id"] for c in conversations.list_conversations(agy_bin=bin_path)} if (backend == "agy" and not cid) else set()
        cmd = adapters.build_backend_cmd(backend, bin_path, proj["name"], role, task_id, effective_prompt, model, effort, tier, cid, new_project=is_new_proj)
        env = dict(os.environ, **{DEPTH_ENV_VAR: str(depth + 1), "PYTHONDONTWRITEBYTECODE": "1"})
        with temporary_plugins(bin_path, proj.get("plugins") or [], active=(backend == "agy" and task_id != "batch")):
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
        if backend == "agy" and not cid:
            cid = session_report.record_new(state_base, proj, role, before_ids, agy_bin=bin_path)
    art = save_artifact(task_id, f"{backend}-{role}-{int(time.time())}", raw_out, base_dir=state_base)
    append_step(task_id, step=depth + 1, action=f"dispatch:{backend}:{proj['id']}:{role}", status=status.lower(), ref=art["ref"], note=summary, base_dir=state_base)
    icon = {"DONE": "✅", "BUSY": "⏳", "RATE_LIMITED": "⏳", "TIMEOUT": "⏱️"}.get(status, "❌")
    return {"status": status, "backend": backend, "project": proj["id"], "role": role, "conversation_id": cid, "summary": summary, "ref": art["ref"], "receipt": f"[{icon} {status} | {proj['id']}:{role} | {task_id}] {summary} (ref: {art['ref']})"}

def dispatch_call(
    project: str, role: str, prompt: str, task_id: str = "adhoc", model: str | None = None,
    effort: str | None = None, tier: str = "light", timeout: int = DEFAULT_TIMEOUT_SEC,
    workspace_root: pathlib.Path = DEFAULT_WORKSPACE_ROOT, runs_dir: pathlib.Path | None = None, agy_bin: str = "agy",
    conversation_id: str | None = None, new_session: bool = False,
    backend: str = "agy", backend_bins: dict[str, str] | None = None, stage: str | None = None,
) -> dict[str, Any]:
    depth = _current_depth()
    if depth >= MAX_HOP_DEPTH:
        return _blocked_reply(project, role)
    proj = resolve_project(project, workspace_root=workspace_root)
    proj_dir = pathlib.Path(proj["dir"])
    state_base = runs_dir or (proj_dir / DEFAULT_RUNS_DIR)
    budget = task_guard.check_and_consume_budget(state_base)
    if not budget["allowed"]:
        msg = f"Daily budget cap reached ({budget['count']}/{budget['limit']})."
        return {"status": "PAUSED", "project": proj["id"], "role": role, "summary": msg, "ref": None, "receipt": f"[⛔ PAUSED | {proj['id']}:{role}] {msg}"}
    with task_guard.task_checkout(state_base, task_id, role) as lock_err:
        if lock_err:
            return {"status": "BUSY", "project": proj["id"], "role": role, "summary": lock_err, "ref": None, "receipt": f"[⏳ BUSY | {proj['id']}:{role}] {lock_err}"}
        last_res: dict[str, Any] = {}
        for b_name, b_path in adapters.resolve_backend_candidates(backend, agy_bin=agy_bin, backend_bins=backend_bins, stage=stage):
            last_res = _run_once(b_name, b_path, proj, proj_dir, state_base, role, task_id, prompt, model, effort, tier, timeout, depth, conversation_id, new_session, stage=stage)
            if last_res["status"] != "RATE_LIMITED":
                return last_res
        return last_res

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
            backend=str(job.get("backend", "agy")), stage=job.get("stage"),
        )
    with ThreadPoolExecutor(max_workers=capped) as pool:
        return list(pool.map(_run_one, jobs))

def dispatch_async(
    project: str, role: str, prompt: str, task_id: str = "async", model: str | None = None,
    effort: str | None = None, tier: str = "light", workspace_root: pathlib.Path = DEFAULT_WORKSPACE_ROOT,
    runs_dir: pathlib.Path | None = None, agy_bin: str = "agy",
    conversation_id: str | None = None, new_session: bool = False, backend: str = "agy", stage: str | None = None,
) -> dict[str, Any]:
    depth = _current_depth()
    if depth >= MAX_HOP_DEPTH:
        return _blocked_reply(project, role)
    proj = resolve_project(project, workspace_root=workspace_root)
    b_name, b_path = adapters.resolve_backend_candidates(backend, agy_bin=agy_bin, stage=stage)[0]
    proj_dir = pathlib.Path(proj["dir"])
    state_base = runs_dir or (proj_dir / DEFAULT_RUNS_DIR)
    cid, busy = conversations.pick_conversation(proj, role, b_path, conversation_id, new_session, state_base=state_base) if b_name == "agy" else (conversation_id, None)
    if busy:
        return busy
    out_dir = state_base / task_id / "artifacts"
    out_dir.mkdir(parents=True, exist_ok=True)
    log_file = out_dir / f"{b_name}-{role}-async.txt"
    cmd = adapters.build_backend_cmd(b_name, b_path, proj["name"], role, task_id, prompt, model, effort, tier, cid)
    if b_name == "agy" and not cid:
        cmd = session_report.wrap_cmd(cmd, state_base, proj, role, {c["id"] for c in conversations.list_conversations(agy_bin=b_path)}, b_path)
    env = dict(os.environ, **{DEPTH_ENV_VAR: str(depth + 1), "PYTHONDONTWRITEBYTECODE": "1"})
    with log_file.open("w", encoding="utf-8") as fp:
        proc = subprocess.Popen(cmd, cwd=str(proj_dir), env=env, stdout=fp, stderr=subprocess.STDOUT, start_new_session=True)
    ref = f"{task_id}/artifacts/{log_file.name}"
    append_step(task_id, step=depth + 1, action=f"async:{b_name}:{proj['id']}:{role}", status="queued", ref=ref, note=f"pid={proc.pid}", base_dir=state_base)
    return {"status": "QUEUED", "backend": b_name, "pid": proc.pid, "conversation_id": cid, "ref": ref, "receipt": f"[⏳ QUEUED | {proj['id']}:{role} | {task_id}] pid={proc.pid} (ref: {ref})"}
