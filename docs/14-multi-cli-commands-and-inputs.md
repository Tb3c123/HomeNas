# Multi-CLI Commands & Input Contract (`agy`, `claude`, `codex`)

> *Last Verified:* `2026-12-10` (Khớp với `shared/templates/cli_contracts.json`, kiểm tra 0-token qua `python3 -m shared.tools.cli_dispatch.freshness`).

## 1. Antigravity CLI (`agy` — Gói Pro)
- **Tạo phiên / Project mới:** `agy -p "<prompt>" --model gemini-4-hydrogen --effort low --new-project`
- **Gắn Project có sẵn:** `agy -p "<prompt>" --model <model> --effort <low|medium> --project "<Project Name>"`
- **Tiếp tục đúng Conversation UI:** `agy -r <conversation_id> -p "<prompt>" --model <model> --effort <low|medium>`
- **Quản lý phiên:** `agy conversations list` | `agy plugin list --json` | `agy --help`
- **Input/Context:** Đọc `AGENTS.md`, `GEMINI.md`, `.agent/{rules,skills,workflows}`; không dùng `--effort high|xhigh`.

## 2. Claude Code CLI (`claude` — Gói Pro)
- **Chạy non-interactive:** `claude -p "<prompt>" [--model <model>]`
- **Tiếp tục phiên:** `claude -p --resume <session_id> "<prompt>"`
- **Kiểm tra auth & help:** `claude auth status` | `claude --help`
- **Input/Context:** Tự đọc `CLAUDE.md` (`@AGENTS.md`), `.claude/{rules,skills,commands,settings.json}` (`PreToolUse` hook gọi `pre_tool_guard.py`), và `.mcp.json`.

## 3. OpenAI Codex CLI (`codex` — Gói Free / API Key)
- **Chạy non-interactive (bắt buộc sandbox):** `codex exec --sandbox workspace-write "<prompt>" [--model <model>]`
- **Tiếp tục phiên:** `codex exec resume <session_id> "<prompt>"`
- **Kiểm tra auth & help:** `codex login status` | `codex exec --help`
- **Input/Context:** Đọc `AGENTS.md` và `.codex/config.toml`; chỉ cấp `git diff` (`<= 250` dòng, lọc lockfile) + tóm tắt `.ai/PLAN.md` (`<= 40` dòng).

## 4. Điều phối & Tương thích MCP/Plugin (`cli_dispatch` + `cli_bridge`)
- `python3 -m shared.tools.cli_dispatch.cli call --project <slug> --role <role> --stage <plan|code|review|ui> --prompt "..."`
- Cờ `--backend {auto,agy,claude,codex}` cho phép ép backend hoặc failover `429` tự động.
- **Ma trận `targets` từng CLI:** `mcp-sqlite-ro`, `mcp-github`, `mcp-context7`, `mcp-playwright`, `mcp-code-graph-rag`, `mcp-stitch` (HTTP) hỗ trợ `("agy", "claude", "codex")`; `agy-fast`, `conductor` chỉ hỗ trợ `("agy",)`. Mọi MCP/Plugin mới ưu tiên tương thích cả 3 CLI.
