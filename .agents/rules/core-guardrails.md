# Core Guardrails (3-CLI Shared)

- Mọi file code/docs/test/script `<= 150` dòng (chống lách `;`).
- Lazy-Load 104 skills qua `/mnt/disk1/Workspace/shared/skills/dept-dev/CATALOG.md` (chỉ mở 1-2 skill cần dùng).
- Đẩy cache test/lint/build vào `/tmp` (`PYTHONDONTWRITEBYTECODE=1`, `/tmp/.ruff_cache`, `/tmp/.pytest_cache`).
- Tuân thủ ToS Multi-CLI: chỉ gọi binary chính chủ (`agy`, `claude`, `codex`), không proxy/extract OAuth token.
