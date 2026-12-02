"""Disk-backed State Artifacts, Append-Only Replay Log, and 10-Step Checkpointing."""

import json
import pathlib
import re
import time
from typing import Any

DEFAULT_RUNS_DIR = pathlib.Path(".state/runs")
CHECKPOINT_INTERVAL = 10
_SAFE_SLUG_RE = re.compile(r"[^A-Za-z0-9_.-]+")


def _safe_id(raw: str) -> str:
    cleaned = _SAFE_SLUG_RE.sub("-", raw.strip()).strip("-")
    return cleaned or "default-run"


def _run_dir(run_id: str, base_dir: pathlib.Path = DEFAULT_RUNS_DIR) -> pathlib.Path:
    return base_dir / _safe_id(run_id)


def save_artifact(
    run_id: str,
    name: str,
    content: str,
    base_dir: pathlib.Path = DEFAULT_RUNS_DIR,
) -> dict[str, Any]:
    rdir = _run_dir(run_id, base_dir)
    adir = rdir / "artifacts"
    adir.mkdir(parents=True, exist_ok=True)
    fname = f"{_safe_id(name)}.txt"
    target = adir / fname
    target.write_text(content, encoding="utf-8")
    ref = f"{_safe_id(run_id)}/artifacts/{fname}"
    return {"ref": ref, "lines": len(content.splitlines()), "bytes": len(content.encode("utf-8"))}


def read_artifact(ref: str, base_dir: pathlib.Path = DEFAULT_RUNS_DIR) -> str:
    base = base_dir.resolve()
    target = (base / ref).resolve()
    if not target.is_relative_to(base):
        raise ValueError(f"Blocked path escape: {ref}")
    if not target.is_file():
        raise FileNotFoundError(f"Artifact not found: {ref}")
    return target.read_text(encoding="utf-8")


def append_step(
    run_id: str,
    step: int,
    action: str,
    status: str = "ok",
    ref: str | None = None,
    note: str = "",
    base_dir: pathlib.Path = DEFAULT_RUNS_DIR,
) -> dict[str, Any]:
    rdir = _run_dir(run_id, base_dir)
    rdir.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": int(time.time()),
        "step": step,
        "action": action.strip(),
        "status": status.strip(),
        "ref": ref,
        "note": note.strip(),
    }
    log_path = rdir / "run.jsonl"
    with log_path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(entry, ensure_ascii=False) + "\n")
    entry["checkpoint_due"] = step > 0 and (step % CHECKPOINT_INTERVAL == 0)
    return entry


def save_checkpoint(
    run_id: str,
    summary: str,
    next_step: int,
    pending: list[str] | None = None,
    refs: list[str] | None = None,
    recap_model: str = "gemini-4-hydrogen",
    base_dir: pathlib.Path = DEFAULT_RUNS_DIR,
) -> dict[str, Any]:
    rdir = _run_dir(run_id, base_dir)
    rdir.mkdir(parents=True, exist_ok=True)
    summary_lines = [ln.strip() for ln in summary.strip().splitlines() if ln.strip()][:20]
    payload = {
        "ts": int(time.time()),
        "run_id": _safe_id(run_id),
        "next_step": next_step,
        "recap_model": recap_model,
        "summary": summary_lines,
        "pending": (pending or [])[:10],
        "refs": (refs or [])[:10],
    }
    (rdir / "checkpoint.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_lines = [f"# Checkpoint: {payload['run_id']} (Next Step: {next_step})", "", "## Summary"]
    md_lines.extend(f"- {ln}" for ln in summary_lines)
    if payload["pending"]:
        md_lines.extend(["", "## Pending"])
        md_lines.extend(f"- {p}" for p in payload["pending"])
    if payload["refs"]:
        md_lines.extend(["", "## Artifact Refs"])
        md_lines.extend(f"- `{r}`" for r in payload["refs"])
    (rdir / "checkpoint.md").write_text("\n".join(md_lines[:40]) + "\n", encoding="utf-8")
    return payload


def load_resume(run_id: str, base_dir: pathlib.Path = DEFAULT_RUNS_DIR) -> dict[str, Any]:
    rdir = _run_dir(run_id, base_dir)
    ckpt_file = rdir / "checkpoint.json"
    ckpt = json.loads(ckpt_file.read_text(encoding="utf-8")) if ckpt_file.exists() else None
    ckpt_step = int(ckpt["next_step"]) - 1 if ckpt else 0

    log_path = rdir / "run.jsonl"
    replay_steps: list[dict[str, Any]] = []
    if log_path.exists():
        for raw in log_path.read_text(encoding="utf-8").splitlines():
            if not raw.strip():
                continue
            item = json.loads(raw)
            if int(item.get("step", 0)) > ckpt_step:
                replay_steps.append(item)
    last_step = replay_steps[-1]["step"] if replay_steps else ckpt_step
    return {
        "run_id": _safe_id(run_id),
        "checkpoint": ckpt,
        "steps_since_checkpoint": replay_steps,
        "resume_from_step": last_step + 1,
    }
