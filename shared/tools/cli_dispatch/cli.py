#!/usr/bin/env python3
"""CLI for Cross-Role & Cross-Project Multi-CLI Dispatcher (list-projects | call | batch)."""

import argparse
import json
import pathlib
import sys

from shared.tools.cli_dispatch.registry import DEFAULT_WORKSPACE_ROOT, discover_projects
from shared.tools.cli_dispatch.runner import (
    DEFAULT_MAX_WORKERS,
    DEFAULT_TIMEOUT_SEC,
    dispatch_async,
    dispatch_batch,
    dispatch_call,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cli-dispatch", description="Dispatch across agy, claude, and codex")
    parser.add_argument("--workspace-root", default=str(DEFAULT_WORKSPACE_ROOT))
    parser.add_argument("--agy-bin", default="agy")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list-projects")

    p_call = sub.add_parser("call")
    p_call.add_argument("--project", required=True)
    p_call.add_argument("--role", required=True)
    p_call.add_argument("--prompt", required=True)
    p_call.add_argument("--task-id", default="adhoc")
    p_call.add_argument("--tier", choices=["light", "balanced", "deep", "carbon"], default="light")
    p_call.add_argument("--model", default=None)
    p_call.add_argument("--effort", choices=["low", "medium"], default=None)
    p_call.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SEC)
    p_call.add_argument("--async", action="store_true", dest="as_async")
    p_call.add_argument("--conversation-id", default=None)
    p_call.add_argument("--new-session", action="store_true")
    p_call.add_argument("--backend", choices=["auto", "agy", "claude", "codex"], default="agy")
    p_call.add_argument("--stage", choices=["plan", "code", "review", "ui"], default=None)

    p_batch = sub.add_parser("batch")
    p_batch.add_argument("--jobs-file", required=True, help="JSON list of {project, role, prompt, task_id?, model?, effort?, tier?, backend?, stage?}")
    p_batch.add_argument("--max-workers", type=int, default=DEFAULT_MAX_WORKERS)

    args = parser.parse_args(argv)
    ws = pathlib.Path(args.workspace_root)
    if args.cmd == "list-projects":
        projs = discover_projects(ws)
        print(json.dumps(list(projs.values()), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "call":
        kw = {
            "project": args.project, "role": args.role, "prompt": args.prompt, "task_id": args.task_id,
            "model": args.model, "effort": args.effort, "tier": args.tier,
            "workspace_root": ws, "agy_bin": args.agy_bin,
            "conversation_id": args.conversation_id, "new_session": args.new_session,
            "backend": args.backend, "stage": args.stage,
        }
        res = dispatch_async(**kw) if args.as_async else dispatch_call(**kw, timeout=args.timeout)
        print(json.dumps(res, ensure_ascii=False))
        return 0 if res.get("status") in ("DONE", "QUEUED") else 1
    jobs = json.loads(pathlib.Path(args.jobs_file).read_text(encoding="utf-8"))
    results = dispatch_batch(jobs, max_workers=args.max_workers, workspace_root=ws, agy_bin=args.agy_bin)
    print(json.dumps(results, ensure_ascii=False))
    return 0 if all(r.get("status") == "DONE" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
