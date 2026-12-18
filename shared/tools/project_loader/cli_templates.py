"""Mẫu nội dung cho cli_bridge: MCP, luật chung, workflow verify, cấu hình codex."""

import pathlib
from typing import Any


def _shared_dir() -> str:
    """Đường dẫn kit hiển thị trong luật: <Workspace>/shared nếu có, không thì thư mục shared thật."""
    real = pathlib.Path(__file__).resolve().parents[2]
    alias = real.parents[1] / "shared"
    return str(alias if alias.is_dir() and alias.resolve() == real else real)


SHARED = _shared_dir()
MCP_CATALOG: dict[str, dict[str, Any]] = {
    "mcp-context7": {"targets": ("agy", "claude", "codex"), "command": "npx", "args": ["-y", "@upstash/context7-mcp"]},
    "mcp-github": {"targets": ("agy", "claude", "codex"), "command": "npx", "args": ["-y", "@modelcontextprotocol/server-github"]},
    f"mcp-sqlite-ro": {"targets": ("agy", "claude", "codex"), "command": "python3", "args": [f"{SHARED}/tools/mcp_servers/sqlite_ro_mcp.py"]},
    "mcp-playwright": {"targets": ("agy", "claude", "codex"), "command": "npx", "args": ["@playwright/mcp@latest", "--headless"]},
    "mcp-code-graph-rag": {"targets": ("agy", "claude", "codex"), "command": "code-graph-rag-mcp", "args": [], "env": {"SQLITE_GRAPH_PATH": f"{SHARED.rsplit('/', 1)[0]}/.cache/cgr/graph.sqlite"}},
    "mcp-stitch": {"targets": ("agy", "claude", "codex"), "type": "http", "url": "https://stitch.googleapis.com/mcp", "headers": {"X-Goog-Api-Key": "${STITCH_API_KEY}"}},
    "agy-fast": {"targets": ("agy",)},
    "conductor": {"targets": ("agy",)},
}
CORE_RULE = (
    "# Core Guardrails (3-CLI Shared)\n\n"
    "- Dòng 1 mỗi lượt BẮT BUỘC đứng riêng: `🎭 Role: <role> (<project>) | 🧩 Skills: <skill | none>` rồi xuống 1 dòng trống.\n"
    "- Mọi file code/docs/test/script `<= 150` dòng (chống lách `;`).\n"
    f"- Lazy-Load 107 skills qua `{SHARED}/dev_skills/CATALOG.md` (chỉ mở 1-2 skill cần dùng).\n"
    "- **Triage Gate (`.agents/workflows/triage.md`):** Dự án/tính năng mới phải chốt `.ai/ASSESS.md` (`GO`) trước `.ai/PLAN.html`; sửa lỗi phải tái hiện trước và chốt `VERIFIED|PARTIAL|FAILED`.\n"
    "- **HTML Artifact:** Plan/Report mặc định là HTML tự chứa tại `.ai/PLAN.html`, `.ai/REPORT.html`, `.ai/artifacts/*.html` (không Markdown). Xong việc có sửa mã, phát hành, điều tra hoặc sự cố thì BẮT BUỘC viết `.ai/REPORT-<việc>.html` trước khi trả lời (hỏi đáp thì không cần). Đọc skill `html-report` trước khi viết, chạy `check.py`, rồi nhắc đường dẫn trong chat để Cascade tự mở ở tab phải.\n"
    "- Phân công 3-CLI: `agy`=Plan/UI (`.ai/PLAN.html`), `claude`=Core Code, `codex`=Review (`git diff <= 250` dòng → `.ai/REVIEW.md`, cấm đọc full repo).\n"
    "- Luôn cập nhật cột & comment `<= 5` dòng lên Kanboard (`--author dept-dev`) khi bắt đầu, sửa đổi hoặc xong task.\n"
    f"- **Memory 3-CLI (`memory_manager`):** Đọc `USER.md` + `./memory/*/MEMORY.md` (hoặc `./memory/MEMORY.md`). CẤM dùng auto-memory riêng (`~/.claude/...`); khi nhớ quy tắc mới BẮT BUỘC gọi `python3 {SHARED}/tools/memory_manager/cli.py add --dept <dept|slug> --fact \"...\"` và in badge `💾 Memory [...]`. MEMORY.md không tự nạp vào phiên: luật PO dùng lâu dài phải ghi thêm vào `AGENTS.local.md` (hoặc `AGENTS.md`) của dự án.\n"
    "- **Cascade-Aware:** Khi có `CASCADE_INTERNAL_URL`, ưu tiên MCP `delegate_to_cli` (hoặc `cli_dispatch`) để stream `SubAgentCard`; cấm tự spawn `agy -p` tạo conversation mồ côi.\n"
    "- Đẩy cache test/lint/build vào `/tmp` (`PYTHONDONTWRITEBYTECODE=1`, `/tmp/.ruff_cache`, `/tmp/.pytest_cache`).\n"
    "- Tuân thủ ToS Multi-CLI: chỉ gọi binary chính chủ (`agy`, `claude`, `codex`), không proxy/extract OAuth token.\n"
)
VERIFY_WORKFLOW = (
    "# Verify Project\n\n"
    f"1. `PYTHONDONTWRITEBYTECODE=1 python3 {SHARED}/tools/guardrails/pre_tool_guard.py --audit-repo .`\n"
    "2. `ruff check --cache-dir /tmp/.ruff_cache .`\n"
    "3. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p \"test_*.py\"`\n"
)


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
