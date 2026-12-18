#!/usr/bin/env python3
"""Unified 3-CLI Bridge Generator (Antigravity + Claude Code + Codex CLI).

Sinh lại tệp CLI của dự án từ kit. `--check` chỉ liệt kê tệp lệch, không ghi gì.
"""

import argparse
import json
import os
import pathlib
import sys
from typing import Any

_REPO_ROOT = str(pathlib.Path(__file__).resolve().parents[3])
if _REPO_ROOT not in sys.path:  # gọi thẳng script (vd từ Cascade) mà không cần PYTHONPATH
    sys.path.insert(0, _REPO_ROOT)

from shared.tools.project_loader.cli_templates import (  # noqa: E402
    CORE_RULE, MCP_CATALOG, SHARED, VERIFY_WORKFLOW, _build_mcp_servers, _render_codex_toml,
)
from shared.tools.project_loader.loader import load_project_manifest  # noqa: E402

__all__ = ["CORE_RULE", "MCP_CATALOG", "VERIFY_WORKFLOW", "ensure_cli_bridge", "sync_workspace"]
CORE_CODER = (
    "# Core Coder (Claude)\nDòng 1: `🎭 Role: dev-backend|dev-frontend (<project>) | 🧩 Skills: <skills|none>` + dòng trống.\n"
    "Đọc `.ai/PLAN.html`, giữ mọi file `<= 150` dòng, chạy lint/test với `/tmp` cache, báo `STATUS | FILES | CHECK`.\n"
)


def _link_ok(link_path: pathlib.Path, target: str) -> bool:
    """Đã đúng: liên kết trỏ đúng đích, hoặc là thư mục/tệp thật (không ghi đè)."""
    if link_path.is_symlink():
        return os.readlink(link_path) == target
    return link_path.exists()


def _ensure_symlink(link_path: pathlib.Path, target: str) -> None:
    link_path.parent.mkdir(parents=True, exist_ok=True)
    if _link_ok(link_path, target):
        return
    if link_path.is_symlink():
        link_path.unlink()
    link_path.symlink_to(target)


def _local_skill_links(proj_dir: pathlib.Path, agents_skills_dir: pathlib.Path) -> dict[pathlib.Path, str]:
    local_skills = proj_dir / "skills"
    if not local_skills.is_dir():
        return {}
    links: dict[pathlib.Path, str] = {}
    for skill_md in sorted(local_skills.rglob("SKILL.md")):
        if skill_md.is_symlink() or "dept-dev" in skill_md.parts:
            continue
        links[agents_skills_dir / skill_md.parent.name] = os.path.relpath(skill_md.parent, agents_skills_dir)
    return links


def planned(proj_dir: pathlib.Path, plugins: list[str]) -> tuple[dict[pathlib.Path, str], dict[pathlib.Path, str]]:
    """Nội dung mọi tệp và liên kết mà dự án phải có."""
    agents = proj_dir / ".agents"
    triage_tpl = pathlib.Path(__file__).resolve().parents[2] / "templates" / "TRIAGE_WORKFLOW.md"
    triage_txt = triage_tpl.read_text(encoding="utf-8") if triage_tpl.is_file() else "# Idea & Bug Triage Gate\n- Idea: `.ai/ASSESS.md` (`GO|NEEDS-CLARIFICATION|KILL`).\n- Bug: reproduce first, verdict `VERIFIED|PARTIAL|FAILED`.\n"
    guard = f"{SHARED}/tools/guardrails/pre_tool_guard.py"
    claude_perms = {"allow": ["Bash(git status*)", "Bash(git diff*)", "Bash(python3 -m unittest*)", "Bash(python3 -m pytest*)", "Bash(python3 *memory_manager*)", "Bash(ruff check*)", "Bash(PYTHONDONTWRITEBYTECODE=1*)"], "deny": ["Bash(rm -rf /*)", "Bash(git push --force*)", "Bash(git reset --hard*)"]}
    claude_settings = {"permissions": claude_perms, "hooks": {"PreToolUse": [{"matcher": "Bash|Edit|Write", "hooks": [{"type": "command", "command": f"[ ! -f {guard} ] || python3 {guard}"}]}]}}
    files = {
        agents / "rules" / "core-guardrails.md": CORE_RULE,
        agents / "workflows" / "verify.md": VERIFY_WORKFLOW,
        agents / "workflows" / "triage.md": triage_txt,
        proj_dir / ".claude" / "settings.json": json.dumps(claude_settings, indent=2) + "\n",
        proj_dir / ".claude" / "agents" / "core-coder.md": CORE_CODER,
        proj_dir / ".mcp.json": json.dumps({"mcpServers": _build_mcp_servers(plugins, target_cli="claude")}, indent=2) + "\n",
        proj_dir / ".codex" / "config.toml": _render_codex_toml(_build_mcp_servers(plugins, target_cli="codex")),
    }
    for wrapper in ("CLAUDE.md", "GEMINI.md"):  # chỉ tạo khi chưa có, không ghi đè bản riêng của dự án
        if not (proj_dir / wrapper).exists():
            files[proj_dir / wrapper] = "@AGENTS.md\n"
    links = _local_skill_links(proj_dir, agents / "skills")
    for cli_dir, cmds_name in ((".agent", "workflows"), (".claude", "commands")):
        links[proj_dir / cli_dir / "rules"] = "../.agents/rules"
        links[proj_dir / cli_dir / "skills"] = "../.agents/skills"
        links[proj_dir / cli_dir / cmds_name] = "../.agents/workflows"
    return files, links


def ensure_cli_bridge(proj_dir: pathlib.Path, plugins: list[str] | None = None, check: bool = False) -> dict[str, Any]:
    proj_dir = proj_dir.resolve()
    manifest_path = proj_dir / "project.yaml"
    if plugins is None and manifest_path.is_file():
        plugins = load_project_manifest(manifest_path).get("plugins", [])
    plugins = plugins or []
    files, links = planned(proj_dir, plugins)
    changed = [p for p, body in files.items() if not p.is_file() or p.read_text(encoding="utf-8") != body]
    changed += [p for p, target in links.items() if not _link_ok(p, target)]
    gi = proj_dir / ".gitignore"
    gi_text = gi.read_text(encoding="utf-8") if gi.is_file() else ""
    if ".ai/" not in gi_text.splitlines():
        changed.append(gi)
    report = {"project_dir": str(proj_dir), "changed": sorted(str(p.relative_to(proj_dir)) for p in changed)}
    if check:
        return report
    for path, body in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    (proj_dir / ".agents" / "skills").mkdir(parents=True, exist_ok=True)
    for path, target in links.items():
        _ensure_symlink(path, target)
    if gi in changed:
        gi.write_text((gi_text.rstrip() + "\n.ai/\n").lstrip("\n"), encoding="utf-8")
    skills_dir = proj_dir / ".agents" / "skills"
    return {**report, "linked_skills": sorted(p.name for p in links if p.parent == skills_dir),
            "mcp_servers": sorted(_build_mcp_servers(plugins, "claude")), "codex_mcp": sorted(_build_mcp_servers(plugins, "codex"))}


def project_dirs(workspace_root: pathlib.Path) -> list[pathlib.Path]:
    """Mọi dự án: mã Cascade ở cascade/app trước, rồi các thư mục có project.yaml; bỏ liên kết trùng."""
    if not workspace_root.is_dir():
        return []
    seen: set[pathlib.Path] = set()
    out: list[pathlib.Path] = []
    for entry in [workspace_root / "cascade" / "app", *sorted(workspace_root.iterdir())]:
        if not entry.is_dir() or not (entry / "project.yaml").is_file() or entry.resolve() in seen:
            continue
        seen.add(entry.resolve())
        out.append(entry)
    return out


def sync_workspace(workspace_root: pathlib.Path, check: bool = False) -> list[dict[str, Any]]:
    return [ensure_cli_bridge(p, check=check) for p in project_dirs(workspace_root)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cli-bridge", description="Sync 3-CLI bridge (.agents, .claude, .codex, .mcp.json)")
    parser.add_argument("--project-dir", default=".")
    parser.add_argument("--sync-all")
    parser.add_argument("--check", action="store_true", help="chỉ liệt kê tệp lệch, không ghi")
    args = parser.parse_args(argv)
    if args.sync_all:
        out: Any = sync_workspace(pathlib.Path(args.sync_all), check=args.check)
    else:
        out = ensure_cli_bridge(pathlib.Path(args.project_dir), check=args.check)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
