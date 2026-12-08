#!/usr/bin/env python3
"""0-Token Upstream Skill Syncer: auto-updates verbatim skills (with security gate) & alerts on curated ones."""

import argparse
import hashlib
import json
import pathlib
import sys
import urllib.request
from collections.abc import Callable
from typing import Any

from shared.tools.guardrails.skill_audit import run_skillevaluator_tier1
from shared.tools.skill_curator.fetcher import audit_skill_content


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _default_get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=15) as resp:
        return resp.read().decode("utf-8")


def sync_upstream_skills(
    skills_dir: pathlib.Path = pathlib.Path("shared/dev_skills"),
    http_getter: Callable[[str], str] | None = None,
    dry_run: bool = False,
    evaluator_bin: str = "skillevaluator",
) -> dict[str, Any]:
    manifest_path = skills_dir / "SOURCES.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries: dict[str, dict[str, str]] = manifest.get("skills", {})
    getter = http_getter or _default_get
    results: list[dict[str, str]] = []
    manifest_dirty = False

    for name, meta in sorted(entries.items()):
        mode = meta.get("mode", "curated")
        url = meta["url"]
        skill_md = skills_dir / name / "SKILL.md"
        try:
            remote_txt = getter(url)
        except (OSError, ValueError) as exc:
            results.append({"skill": name, "status": "ERROR", "detail": str(exc)})
            continue

        remote_hash = _sha256(remote_txt)
        if mode == "curated":
            prev_hash = meta.get("upstream_sha256")
            if not prev_hash:
                meta["upstream_sha256"] = remote_hash
                manifest_dirty = True
                results.append({"skill": name, "status": "SEEDED", "detail": "Recorded baseline upstream hash (curated)."})
            elif prev_hash == remote_hash:
                results.append({"skill": name, "status": "UNCHANGED", "detail": "Curated baseline matches upstream."})
            else:
                results.append({"skill": name, "status": "UPSTREAM_CHANGED", "detail": "Review upstream diff manually (curated)."})
            continue

        local_txt = skill_md.read_text(encoding="utf-8") if skill_md.is_file() else ""
        if _sha256(local_txt) == remote_hash:
            results.append({"skill": name, "status": "UNCHANGED", "detail": "Matches upstream."})
            continue

        issues = audit_skill_content(remote_txt)
        if issues:
            results.append({"skill": name, "status": "BLOCKED", "detail": "; ".join(issues)})
            continue

        if dry_run:
            results.append({"skill": name, "status": "WOULD_UPDATE", "detail": "Passed security gate (dry-run)."})
            continue

        skill_md.parent.mkdir(parents=True, exist_ok=True)
        skill_md.write_text(remote_txt, encoding="utf-8")
        eval_errs = run_skillevaluator_tier1(skill_md.parent, evaluator_bin=evaluator_bin)
        if eval_errs:
            if local_txt:
                skill_md.write_text(local_txt, encoding="utf-8")
            results.append({"skill": name, "status": "BLOCKED", "detail": "; ".join(eval_errs)})
        else:
            results.append({"skill": name, "status": "UPDATED", "detail": f"Updated ({len(remote_txt.splitlines())} lines)."})

    if manifest_dirty and not dry_run:
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"results": results}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="skill-sync", description="Sync external SKILL.md files safely from SOURCES.json")
    p.add_argument("--skills-dir", default="shared/dev_skills")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)
    out = sync_upstream_skills(pathlib.Path(args.skills_dir), dry_run=args.dry_run)
    if args.as_json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        for r in out["results"]:
            print(f"[{r['status']}] {r['skill']}: {r['detail']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
