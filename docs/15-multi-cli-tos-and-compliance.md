# Multi-CLI Terms of Service & Compliance (`agy`, `claude`, `codex`)

> *Last Verified:* `2026-12-10` · *TTL:* `30 ngày` (Giám sát tự động bởi `doctor.py` & `.github/workflows/cli-tos-freshness.yml`).

## 1. Nguyên tắc Chung Tuyệt đối (Cả 3 CLI)
1. **Chỉ chạy Binary Chính chủ Nguyên bản:** `agy`, `claude`, `codex` phải được đăng nhập trực tiếp qua luồng chính thức (`agy`, `claude auth login`, `codex login`) hoặc API key riêng hợp lệ.
2. **Cấm Trích xuất / Proxy OAuth Token:** Tuyệt đối KHÔNG đọc, sao chép, truyền hay dựng HTTP relay cho OAuth token (`antigravity-oauth-token`, `CLAUDE_CODE_OAUTH_TOKEN`, `~/.codex/auth.json`).
3. **Cấm Lách Giới hạn Gói:** Không xoay vòng nhiều tài khoản để né quota; khi gặp `429 / rate limit` phải fail-fast (0 retry) hoặc chuyển sang CLI khác hợp lệ.

## 2. Quy định Riêng Từng Nhà cung cấp
- **Google Antigravity (`agy` — Pro):** Tuân thủ Google ToS; điều phối đệ quy tối đa `AGY_DISPATCH_DEPTH <= 2`; không chạy loop vô hạn. Tài liệu: https://antigravity.google/docs
- **Anthropic Claude Code (`claude` — Pro):** Dùng CLI chính chủ `claude -p`; giữ `.mcp.json` tối giản và chạy `PreToolUse` guard qua `.claude/settings.json`. Tài liệu: https://docs.anthropic.com/en/docs/claude-code
- **OpenAI Codex CLI (`codex` — Free / Plus / API):**
  - Tài liệu OpenAI quy định gói **ChatGPT Free** chỉ dùng được Codex trong **Desktop App**; chạy `codex exec` trên CLI yêu cầu **ChatGPT Plus+** hoặc **`OPENAI_API_KEY` / `CODEX_API_KEY`**.
  - Luôn chạy với `--sandbox workspace-write` (và `approval_policy` trong `.codex/config.toml`). Tài liệu: https://developers.openai.com/codex/cli

## 3. Quy trình Cập nhật Khi Có Cảnh báo Freshness (`> 30 ngày` hoặc Drift Flag)
1. Chạy `python3 -m shared.tools.cli_dispatch.freshness` xem flag nào thay đổi.
2. Đối chiếu `<cli> --help` và trang Docs/ToS chính thức ở trên; cập nhật `docs/14`, `docs/15`, `shared/templates/cli_contracts.json` (`last_verified`), rồi push `main`.
