#!/usr/bin/env python3
"""Unified 3-CLI Bridge Generator (Antigravity + Claude Code + Codex CLI)."""

import argparse
import json
import os
import pathlib
import sys
from typing import Any

from shared.tools.project_loader.loader import load_project_manifest

MCP_CATALOG: dict[str, dict[str, Any]] = {
    "mcp-context7": {"command": "npx", "args": ["-y", "@upstash/context7-mcp"]},
    "mcp-github": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-github"]},
    "mcp-sqlite-ro": {"command": "python3", "args": ["/mnt/disk1/Workspace/shared/tools/mcp_servers/sqlite_ro_mcp.py"]},
    "mcp-playwright": {"command": "npx", "args": ["@playwright/mcp@latest", "--headless"]},
    "mcp-code-graph-rag": {"command": "code-graph-rag-mcp", "args": []},
}

CORE_RULE = (
    "# Core Guardrails (3-CLI Shared)\n\n"
    "- Mọi file code/docs/test/script `<= 150` dòng (chống lách `;`).\n"
    "- Lazy-Load 104 skills qua `/mnt/disk1/Workspace/shared/dev_skills/CATALOG.md` (chỉ mở 1-2 skill cần dùng).\n"
    "- Đẩy cache test/lint/build vào `/tmp` (`PYTHONDONTWRITEBYTECODE=1`, `/tmp/.ruff_cache`, `/tmp/.pytest_cache`).\n"
    "- Tuân thủ ToS Multi-CLI: chỉ gọi binary chính chủ (`agy`, `claude`, `codex`), không proxy/extract OAuth token.\n"
)

VERIFY_WORKFLOW = (
    "# Verify Project\n\n"
    "1. `PYTHONDONTWRITEBYTECODE=1 python3 /mnt/disk1/Workspace/shared/tools/guardrails/pre_tool_guard.py --audit-repo .`\n"
    "2. `ruff check --cache-dir /tmp/.ruff_cache .`\n"
    "3. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p \"test_*.py\"`\n"
)


def _ensure_symlink(link_path: pathlib.Path, target: str) -> None:
    link_path.parent.mkdir(parents=True, exist_ok=True)
    if link_path.is_symlink():
        if os.readlink(link_path) == target:
            return
        link_path.unlink()
    elif link_path.exists():
        return
    link_path.symlink_to(target)


def _sync_local_skills(proj_dir: pathlib.Path, agents_skills_dir: pathlib.Path) -> list[str]:
    agents_skills_dir.mkdir(parents=True, exist_ok=True)
    local_skills = proj_dir / "skills"
    linked: list[str] = []
    if not local_skills.is_dir():
        return linked
    for skill_md in sorted(local_skills.rglob("SKILL.md")):
        if skill_md.is_symlink() or "dept-dev" in skill_md.parts:
            continue
        skill_dir = skill_md.parent
        rel_target = pathlib.Path(os.path.relpath(skill_dir, agents_skills_dir))
        _ensure_symlink(agents_skills_dir / skill_dir.name, str(rel_target))
        linked.append(skill_dir.name)
    return linked


def _build_mcp_servers(plugins: list[str]) -> dict[str, dict[str, Any]]:
    return {p: MCP_CATALOG[p] for p in plugins if p in MCP_CATALOG}


def _render_codex_toml(mcp_servers: dict[str, dict[str, Any]]) -> str:
    lines = ['sandbox_mode = "workspace-write"', 'approval_policy = "on-failure"', ""]
    for name, cfg in mcp_servers.items():
        args_str = ", ".join(f'"{a}"' for a in cfg.get("args", []))
        lines.extend([f'[mcp_servers."{name}"]', f'command = "{cfg["command"]}"', f"args = [{args_str}]", ""])
    return "\n".join(lines)


def ensure_cli_bridge(proj_dir: pathlib.Path, plugins: list[str] | None = None) -> dict[str, Any]:
    proj_dir = proj_dir.resolve()
    manifest_path = proj_dir / "project.yaml"
    if plugins is None and manifest_path.is_file():
        plugins = load_project_manifest(manifest_path).get("plugins", [])
    active_plugins = plugins or []

    for wrapper in ("CLAUDE.md", "GEMINI.md"):
        wp = proj_dir / wrapper
        if not wp.exists():
            wp.write_text("@AGENTS.md\n", encoding="utf-8")

    agents = proj_dir / ".agents"
    (agents / "rules").mkdir(parents=True, exist_ok=True)
    (agents / "workflows").mkdir(parents=True, exist_ok=True)
    (agents / "rules" / "core-guardrails.md").write_text(CORE_RULE, encoding="utf-8")
    (agents / "workflows" / "verify.md").write_text(VERIFY_WORKFLOW, encoding="utf-8")
    linked_skills = _sync_local_skills(proj_dir, agents / "skills")

    for cli_dir, cmds_name in ((".agent", "workflows"), (".claude", "commands")):
        base = proj_dir / cli_dir
        _ensure_symlink(base / "rules", "../.agents/rules")
        _ensure_symlink(base / "skills", "../.agents/skills")
        _ensure_symlink(base / cmds_name, "../.agents/workflows")

    guard_cmd = "python3 /mnt/disk1/Workspace/shared/tools/guardrails/pre_tool_guard.py"
    claude_settings = {
        "hooks": {
            "PreToolUse": [
                {"matcher": "Bash|Edit|Write", "hooks": [{"type": "command", "command": guard_cmd}]}
            ]
        }
    }
    (proj_dir / ".claude" / "settings.json").write_text(json.dumps(claude_settings, indent=2) + "\n", encoding="utf-8")

    mcp_servers = _build_mcp_servers(active_plugins)
    (proj_dir / ".mcp.json").write_text(json.dumps({"mcpServers": mcp_servers}, indent=2) + "\n", encoding="utf-8")

    codex_dir = proj_dir / ".codex"
    codex_dir.mkdir(parents=True, exist_ok=True)
    (codex_dir / "config.toml").write_text(_render_codex_toml(mcp_servers), encoding="utf-8")

    gi = proj_dir / ".gitignore"
    gi_text = gi.read_text(encoding="utf-8") if gi.is_file() else ""
    if ".ai/" not in gi_text.splitlines():
        gi.write_text((gi_text.rstrip() + "\n.ai/\n").lstrip("\n"), encoding="utf-8")
    return {"project_dir": str(proj_dir), "linked_skills": linked_skills, "mcp_servers": sorted(mcp_servers)}


def sync_workspace(workspace_root: pathlib.Path) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    if not workspace_root.is_dir():
        return results
    for entry in sorted(workspace_root.iterdir()):
        if entry.is_dir() and (entry / "project.yaml").is_file():
            results.append(ensure_cli_bridge(entry))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cli-bridge", description="Sync 3-CLI bridge (.agents, .claude, .codex, .mcp.json)")
    parser.add_argument("--project-dir", default=".", help="Target project directory")
    parser.add_argument("--sync-all", help="Sync all projects with project.yaml under workspace root")
    args = parser.parse_args(argv)
    out = sync_workspace(pathlib.Path(args.sync_all)) if args.sync_all else ensure_cli_bridge(pathlib.Path(args.project_dir))
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
