#!/usr/bin/env python3
"""CLI for Cross-Role & Cross-Project Antigravity Dispatcher (list-projects | call | batch)."""

import argparse
import json
import pathlib
import sys

_REPO_ROOT = str(pathlib.Path(__file__).resolve().parents[3])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from shared.tools.agy_dispatch.registry import DEFAULT_WORKSPACE_ROOT, discover_projects
from shared.tools.agy_dispatch.runner import (
    DEFAULT_MAX_WORKERS,
    DEFAULT_TIMEOUT_SEC,
    dispatch_async,
    dispatch_batch,
    dispatch_call,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agy-dispatch", description="HomeNas Multi-Project agy -p Dispatcher")
    parser.add_argument("--workspace-root", default=str(DEFAULT_WORKSPACE_ROOT))
    parser.add_argument("--agy-bin", default="agy")
    parser.add_argument("--json", action="store_true", dest="as_json")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list-projects")

    p_call = sub.add_parser("call")
    p_call.add_argument("--project", required=True)
    p_call.add_argument("--role", required=True)
    p_call.add_argument("--prompt", required=True)
    p_call.add_argument("--task-id", default="adhoc")
    p_call.add_argument("--model", default=None)
    p_call.add_argument("--effort", choices=["low", "medium"], default=None)
    p_call.add_argument("--tier", choices=["light", "balanced", "deep", "carbon"], default="light")
    p_call.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SEC)
    p_call.add_argument("--conversation-id", default=None)
    p_call.add_argument("--new-session", action="store_true")
    p_call.add_argument("--backend", choices=["auto", "agy", "claude", "codex"], default="agy")
    p_call.add_argument("--async", action="store_true", dest="run_async")

    p_batch = sub.add_parser("batch")
    p_batch.add_argument("--jobs-file", required=True, help="JSON list of {project, role, prompt, task_id?, model?, effort?, tier?, backend?}")
    p_batch.add_argument("--max-workers", type=int, default=DEFAULT_MAX_WORKERS)

    args = parser.parse_args(argv)
    ws = pathlib.Path(args.workspace_root)
    if args.cmd == "list-projects":
        projs = discover_projects(ws)
        print(json.dumps(projs, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "call":
        fn = dispatch_async if args.run_async else dispatch_call
        kwargs = {
            "project": args.project, "role": args.role, "prompt": args.prompt, "task_id": args.task_id,
            "model": args.model, "effort": args.effort, "tier": args.tier, "workspace_root": ws, "agy_bin": args.agy_bin,
            "conversation_id": args.conversation_id, "new_session": args.new_session, "backend": args.backend,
        }
        if not args.run_async:
            kwargs["timeout"] = args.timeout
        res = fn(**kwargs)
        print(json.dumps(res, ensure_ascii=False) if args.as_json else res["receipt"])
        return 0 if res.get("status") in {"DONE", "QUEUED"} else 1

    jobs = json.loads(pathlib.Path(args.jobs_file).read_text(encoding="utf-8"))
    results = dispatch_batch(jobs, max_workers=args.max_workers, workspace_root=ws, agy_bin=args.agy_bin)
    if args.as_json:
        print(json.dumps(results, ensure_ascii=False))
    else:
        print("\n".join(r["receipt"] for r in results))
    return 0 if all(r.get("status") == "DONE" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
