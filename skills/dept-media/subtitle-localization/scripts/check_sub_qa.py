#!/usr/bin/env python3
"""Zero-token QA checker for SRT subtitles (CPS, line length, line count, duration)."""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Any

TIME_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})")
TAG_RE = re.compile(r"<[^>]+>|\{[^}]+\}")


def _to_ms(h: str, m: str, s: str, ms: str) -> int:
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(ms)


def parse_srt(text: str) -> list[dict[str, Any]]:
    blocks = re.split(r"\r?\n\r?\n+", text.strip())
    cues: list[dict[str, Any]] = []
    for block in blocks:
        lines = [ln.rstrip("\r") for ln in block.splitlines()]
        if len(lines) < 2:
            continue
        ts_idx = 1 if lines[0].strip().isdigit() else 0
        if ts_idx >= len(lines):
            continue
        match = TIME_RE.match(lines[ts_idx].strip())
        if not match:
            continue
        g = match.groups()
        start_ms = _to_ms(g[0], g[1], g[2], g[3])
        end_ms = _to_ms(g[4], g[5], g[6], g[7])
        cue_id = lines[0].strip() if ts_idx == 1 else str(len(cues) + 1)
        payload = [TAG_RE.sub("", ln).strip() for ln in lines[ts_idx + 1 :] if ln.strip()]
        cues.append({"id": cue_id, "start_ms": start_ms, "end_ms": end_ms, "lines": payload})
    return cues


def check_cues(
    cues: list[dict[str, Any]],
    max_cps: float = 20.0,
    max_line_len: int = 42,
    max_lines: int = 2,
    min_ms: int = 833,
    max_ms: int = 7000,
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    prev_end = -1
    for cue in cues:
        cid, start_ms, end_ms, lines = cue["id"], cue["start_ms"], cue["end_ms"], cue["lines"]
        dur_ms = end_ms - start_ms
        if dur_ms <= 0 or start_ms < prev_end:
            issues.append({"cue": cid, "code": "TIME_ORDER", "detail": f"{start_ms}->{end_ms} (prev_end={prev_end})"})
        prev_end = max(prev_end, end_ms)
        if dur_ms > 0 and (dur_ms < min_ms or dur_ms > max_ms):
            issues.append({"cue": cid, "code": "BAD_DURATION", "detail": f"{dur_ms}ms"})
        if len(lines) > max_lines:
            issues.append({"cue": cid, "code": "TOO_MANY_LINES", "detail": f"{len(lines)} lines"})
        for ln in lines:
            if len(ln) > max_line_len:
                issues.append({"cue": cid, "code": "LINE_TOO_LONG", "detail": f"{len(ln)} chars"})
        if dur_ms > 0:
            char_count = sum(len(ln) for ln in lines)
            cps = char_count / (dur_ms / 1000.0)
            if cps > max_cps:
                issues.append({"cue": cid, "code": "CPS_HIGH", "detail": f"{cps:.1f} cps"})
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check SRT subtitle QA metrics (Subtitle Edit profile).")
    parser.add_argument("srt_file", help="Path to .srt file")
    parser.add_argument("--max-cps", type=float, default=20.0)
    parser.add_argument("--max-line-len", type=int, default=42)
    parser.add_argument("--max-lines", type=int, default=2)
    parser.add_argument("--min-ms", type=int, default=833)
    parser.add_argument("--max-ms", type=int, default=7000)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    path = pathlib.Path(args.srt_file)
    if not path.is_file():
        print(f"ERROR: file not found: {path}", file=sys.stderr)
        return 2
    cues = parse_srt(path.read_text(encoding="utf-8-sig"))
    issues = check_cues(cues, args.max_cps, args.max_line_len, args.max_lines, args.min_ms, args.max_ms)
    summary = {"file": str(path), "cues": len(cues), "issues": len(issues), "details": issues}
    if args.as_json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"[QA] {path.name}: {len(cues)} cues, {len(issues)} issue(s)")
        for item in issues[:20]:
            print(f"  - Cue {item['cue']}: {item['code']} ({item['detail']})")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
