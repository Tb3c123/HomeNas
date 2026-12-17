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
    "mcp-context7": {"targets": ("agy", "claude", "codex"), "command": "npx", "args": ["-y", "@upstash/context7-mcp"]},
    "mcp-github": {"targets": ("agy", "claude", "codex"), "command": "npx", "args": ["-y", "@modelcontextprotocol/server-github"]},
    "mcp-sqlite-ro": {"targets": ("agy", "claude", "codex"), "command": "python3", "args": ["/mnt/disk1/Workspace/shared/tools/mcp_servers/sqlite_ro_mcp.py"]},
    "mcp-playwright": {"targets": ("agy", "claude", "codex"), "command": "npx", "args": ["@playwright/mcp@latest", "--headless"]},
    "mcp-code-graph-rag": {"targets": ("agy", "claude", "codex"), "command": "code-graph-rag-mcp", "args": [], "env": {"SQLITE_GRAPH_PATH": "/mnt/disk1/Workspace/.cache/cgr/graph.sqlite"}},
    "mcp-stitch": {"targets": ("agy", "claude", "codex"), "type": "http", "url": "https://stitch.googleapis.com/mcp", "headers": {"X-Goog-Api-Key": "${STITCH_API_KEY}"}},
    "agy-fast": {"targets": ("agy",)},
    "conductor": {"targets": ("agy",)},
}
CORE_RULE = (
    "# Core Guardrails (3-CLI Shared)\n\n"
    "- Dòng 1 mỗi lượt BẮT BUỘC đứng riêng: `🎭 Role: <role> (<project>) | 🧩 Skills: <skill | none>` rồi xuống 1 dòng trống.\n"
    "- Mọi file code/docs/test/script `<= 150` dòng (chống lách `;`).\n"
    "- Lazy-Load 107 skills qua `/mnt/disk1/Workspace/shared/dev_skills/CATALOG.md` (chỉ mở 1-2 skill cần dùng).\n"
    "- **Triage Gate (`.agents/workflows/triage.md`):** Dự án/tính năng mới phải chốt `.ai/ASSESS.md` (`GO`) trước `.ai/PLAN.html`; sửa lỗi phải tái hiện trước và chốt `VERIFIED|PARTIAL|FAILED`.\n"
    "- **HTML Artifact:** Plan/Report mặc định là HTML tự chứa tại `.ai/PLAN.html`, `.ai/REPORT.html`, `.ai/artifacts/*.html` (không Markdown). Đọc skill `html-report` trước khi viết, chạy `check.py`, rồi nhắc đường dẫn trong chat để Cascade tự mở ở tab phải.\n"
    "- Phân công 3-CLI: `agy`=Plan/UI (`.ai/PLAN.html`), `claude`=Core Code, `codex`=Review (`git diff <= 250` dòng → `.ai/REVIEW.md`, cấm đọc full repo).\n"
    "- Luôn cập nhật cột & comment `<= 5` dòng lên Kanboard (`--author dept-dev`) khi bắt đầu, sửa đổi hoặc xong task.\n"
    "- **Memory 3-CLI (`memory_manager`):** Đọc `USER.md` + `./memory/*/MEMORY.md` (hoặc `./memory/MEMORY.md`). CẤM dùng auto-memory riêng (`~/.claude/...`); khi nhớ quy tắc mới BẮT BUỘC gọi `python3 /mnt/disk1/Workspace/shared/tools/memory_manager/cli.py add --dept <dept|slug> --fact \"...\"` và in badge `💾 Memory [...]`.\n"
    "- **Cascade-Aware:** Khi có `CASCADE_INTERNAL_URL`, ưu tiên MCP `delegate_to_cli` (hoặc `cli_dispatch`) để stream `SubAgentCard`; cấm tự spawn `agy -p` tạo conversation mồ côi.\n"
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

def _build_mcp_servers(plugins: list[str], target_cli: str = "claude") -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for p in plugins:
        spec = MCP_CATALOG.get(p)
        if not spec or target_cli not in spec.get("targets", ()) or ("command" not in spec and "url" not in spec):
            continue
        if "url" in spec:
            out[p] = {"type": "http", "url": spec["url"], **({"headers": dict(spec["headers"])} if spec.get("headers") else {})}
        else:
            out[p] = {"command": spec["command"], "args": spec.get("args", []), **({"env": dict(spec["env"])} if spec.get("env") else {})}
    return out

def _render_codex_toml(mcp_servers: dict[str, dict[str, Any]]) -> str:
    lines = ['sandbox_mode = "workspace-write"', 'approval_policy = "on-failure"', ""]
    for name, cfg in mcp_servers.items():
        if "url" in cfg:
            lines.extend([f'[mcp_servers."{name}"]', f'url = "{cfg["url"]}"', ""])
            continue
        args_str = ", ".join(f'"{a}"' for a in cfg.get("args", []))
        lines.extend([f'[mcp_servers."{name}"]', f'command = "{cfg["command"]}"', f"args = [{args_str}]"])
        if cfg.get("env"):
            lines.append("env = { " + ", ".join(f'{k} = "{v}"' for k, v in cfg["env"].items()) + " }")
        lines.append("")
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
    triage_tpl = pathlib.Path(__file__).resolve().parents[2] / "templates" / "TRIAGE_WORKFLOW.md"
    triage_txt = triage_tpl.read_text(encoding="utf-8") if triage_tpl.is_file() else "# Idea & Bug Triage Gate\n- Idea: `.ai/ASSESS.md` (`GO|NEEDS-CLARIFICATION|KILL`).\n- Bug: reproduce first, verdict `VERIFIED|PARTIAL|FAILED`.\n"
    (agents / "workflows" / "triage.md").write_text(triage_txt, encoding="utf-8")
    linked_skills = _sync_local_skills(proj_dir, agents / "skills")
    for cli_dir, cmds_name in ((".agent", "workflows"), (".claude", "commands")):
        base = proj_dir / cli_dir
        _ensure_symlink(base / "rules", "../.agents/rules")
        _ensure_symlink(base / "skills", "../.agents/skills")
        _ensure_symlink(base / cmds_name, "../.agents/workflows")

    guard_cmd = "[ ! -f {0} ] || python3 {0}".format("/mnt/disk1/Workspace/shared/tools/guardrails/pre_tool_guard.py")
    claude_perms = {"allow": ["Bash(git status*)", "Bash(git diff*)", "Bash(python3 -m unittest*)", "Bash(python3 -m pytest*)", "Bash(python3 *memory_manager*)", "Bash(ruff check*)", "Bash(PYTHONDONTWRITEBYTECODE=1*)"], "deny": ["Bash(rm -rf /*)", "Bash(git push --force*)", "Bash(git reset --hard*)"]}
    claude_settings = {"permissions": claude_perms, "hooks": {"PreToolUse": [{"matcher": "Bash|Edit|Write", "hooks": [{"type": "command", "command": guard_cmd}]}]}}
    (proj_dir / ".claude" / "settings.json").write_text(json.dumps(claude_settings, indent=2) + "\n", encoding="utf-8")
    agents_sub = proj_dir / ".claude" / "agents"
    agents_sub.mkdir(parents=True, exist_ok=True)
    (agents_sub / "core-coder.md").write_text("# Core Coder (Claude)\nDòng 1: `🎭 Role: dev-backend|dev-frontend (<project>) | 🧩 Skills: <skills|none>` + dòng trống.\nĐọc `.ai/PLAN.html`, giữ mọi file `<= 150` dòng, chạy lint/test với `/tmp` cache, báo `STATUS | FILES | CHECK`.\n", encoding="utf-8")

    claude_mcp = _build_mcp_servers(active_plugins, target_cli="claude")
    codex_mcp = _build_mcp_servers(active_plugins, target_cli="codex")
    (proj_dir / ".mcp.json").write_text(json.dumps({"mcpServers": claude_mcp}, indent=2) + "\n", encoding="utf-8")
    codex_dir = proj_dir / ".codex"
    codex_dir.mkdir(parents=True, exist_ok=True)
    (codex_dir / "config.toml").write_text(_render_codex_toml(codex_mcp), encoding="utf-8")

    gi = proj_dir / ".gitignore"
    gi_text = gi.read_text(encoding="utf-8") if gi.is_file() else ""
    if ".ai/" not in gi_text.splitlines():
        gi.write_text((gi_text.rstrip() + "\n.ai/\n").lstrip("\n"), encoding="utf-8")
    return {"project_dir": str(proj_dir), "linked_skills": linked_skills, "mcp_servers": sorted(claude_mcp), "codex_mcp": sorted(codex_mcp)}
def sync_workspace(workspace_root: pathlib.Path) -> list[dict[str, Any]]:
    if not workspace_root.is_dir():
        return []
    return [ensure_cli_bridge(e) for e in sorted(workspace_root.iterdir()) if e.is_dir() and (e / "project.yaml").is_file()]
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cli-bridge", description="Sync 3-CLI bridge (.agents, .claude, .codex, .mcp.json)")
    parser.add_argument("--project-dir", default=".")
    parser.add_argument("--sync-all")
    args = parser.parse_args(argv)
    out = sync_workspace(pathlib.Path(args.sync_all)) if args.sync_all else ensure_cli_bridge(pathlib.Path(args.project_dir))
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0
if __name__ == "__main__":
    sys.exit(main())
