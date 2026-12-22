#!/usr/bin/env python3
"""CLI for State-to-Disk Artifacts, Replay Log (run.jsonl) & 10-Step Checkpoint/Resume."""

import argparse
import json
import pathlib
import sys

_REPO_ROOT = str(pathlib.Path(__file__).resolve().parents[3])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from shared.tools.run_state.store import (
    DEFAULT_RUNS_DIR,
    append_step,
    load_resume,
    read_artifact,
    save_artifact,
    save_checkpoint,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="run-state", description="HomeNas State-to-Disk & Replay CLI")
    parser.add_argument("--base-dir", default=str(DEFAULT_RUNS_DIR))
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_art = sub.add_parser("artifact")
    p_art.add_argument("--run-id", required=True)
    p_art.add_argument("--name", required=True)
    p_art.add_argument("--file", default=None, help="Read content from file (default: stdin)")

    p_read = sub.add_parser("read")
    p_read.add_argument("--ref", required=True)

    p_step = sub.add_parser("step")
    p_step.add_argument("--run-id", required=True)
    p_step.add_argument("--step", type=int, required=True)
    p_step.add_argument("--action", required=True)
    p_step.add_argument("--status", default="ok")
    p_step.add_argument("--ref", default=None)
    p_step.add_argument("--note", default="")

    p_ckpt = sub.add_parser("checkpoint")
    p_ckpt.add_argument("--run-id", required=True)
    p_ckpt.add_argument("--next-step", type=int, required=True)
    p_ckpt.add_argument("--summary", required=True)
    p_ckpt.add_argument("--pending", nargs="*", default=[])
    p_ckpt.add_argument("--refs", nargs="*", default=[])
    p_ckpt.add_argument("--recap-model", default="gemini-4-hydrogen")

    p_res = sub.add_parser("resume")
    p_res.add_argument("--run-id", required=True)

    args = parser.parse_args(argv)
    base = pathlib.Path(args.base_dir)
    if args.cmd == "artifact":
        text = pathlib.Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
        out = save_artifact(args.run_id, args.name, text, base_dir=base)
    elif args.cmd == "read":
        print(read_artifact(args.ref, base_dir=base), end="")
        return 0
    elif args.cmd == "step":
        out = append_step(args.run_id, args.step, args.action, args.status, args.ref, args.note, base_dir=base)
    elif args.cmd == "checkpoint":
        out = save_checkpoint(
            args.run_id, args.summary, args.next_step, args.pending, args.refs, args.recap_model, base_dir=base,
        )
    else:
        out = load_resume(args.run_id, base_dir=base)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
