"""Repo-wide & Workspace-wide SKILL.md Auditor + Optional NVIDIA SkillEvaluator Tier 1."""

import pathlib
import shutil
import subprocess
from typing import Any

SKIP_AUDIT_DIRS = {".git", "__pycache__", ".pytest_cache", ".ruff_cache", "data", "node_modules", ".state", "logs"}


def find_all_skills(root: pathlib.Path) -> list[pathlib.Path]:
    found: list[pathlib.Path] = []
    for p in sorted(root.rglob("SKILL.md")):
        if p.is_symlink() or any(part in SKIP_AUDIT_DIRS for part in p.parts):
            continue
        found.append(p)
    return found


def is_canonical_skill_path(skill_md: pathlib.Path, root: pathlib.Path) -> bool:
    try:
        rel_parts = skill_md.resolve().relative_to(root.resolve()).parts
    except ValueError:
        rel_parts = skill_md.parts
    return "skills" in rel_parts or "dev_skills" in rel_parts


def run_skillevaluator_tier1(skill_dir: pathlib.Path, evaluator_bin: str = "skillevaluator", timeout: int = 30) -> list[str]:
    exe = evaluator_bin if pathlib.Path(evaluator_bin).is_file() else shutil.which(evaluator_bin)
    if not exe:
        return []
    try:
        proc = subprocess.run(
            [str(exe), "validate", str(skill_dir), "--tiers", "1"],
            text=True, capture_output=True, timeout=timeout, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [f"{skill_dir}: skillevaluator failed: {exc}"]
    if proc.returncode == 0:
        return []
    detail = (proc.stderr or proc.stdout or f"exit={proc.returncode}").strip().splitlines()
    return [f"{skill_dir}: SkillEvaluator Tier 1 failed — {' | '.join(detail[:3])}"]


def audit_skills_tree(
    root: pathlib.Path, run_evaluator: bool = True, evaluator_bin: str = "skillevaluator",
) -> dict[str, Any]:
    skills = find_all_skills(root)
    stray: list[str] = []
    errors: list[str] = []
    has_eval = bool(run_evaluator and (pathlib.Path(evaluator_bin).is_file() or shutil.which(evaluator_bin)))
    for smd in skills:
        if not is_canonical_skill_path(smd, root):
            msg = f"{smd}: Stray SKILL.md outside canonical 'skills/' directory."
            stray.append(str(smd))
            errors.append(msg)
        if has_eval:
            errors.extend(run_skillevaluator_tier1(smd.parent, evaluator_bin=evaluator_bin))
    return {"total": len(skills), "stray": stray, "errors": errors, "evaluator_used": has_eval}
