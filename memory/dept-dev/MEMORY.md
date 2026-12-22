# Tier 2 Memory: `dept-dev` (Max 100 Lines)

## Pinned Facts
- [PINNED] Full 11 Micro-Agent Product Team (`dev-pm-lead`, `dev-ba`, `dev-ux-ui`, `dev-architect`, `dev-backend`, `dev-frontend`, `dev-refactor`, `dev-qa-tester`, `dev-security-reviewer`, `dev-devops`, `dev-docs-curator`).
- [PINNED] Strict project-wide `<= 150 lines/file` cap enforced by `shared/tools/guardrails/pre_tool_guard.py`.
- [PINNED] Inter-agent ping-pong capped at `MAX_RETRY_LOOPS=2`; all test/lint caches must use `/tmp` (RAM).

## Learned Observations
- [2026-11-19] Avoid naming local packages `platform` to prevent shadowing Python stdlib `platform`; place shared tools under `shared/tools/` and `tools/`.
- [2026-11-22] Giữ nguyên mô hình điều phối v1.6.1 hiện tại (không chế thêm cơ chế Handshake); chờ Google Antigravity mở chính thức tính năng Multi-Tab Handshake / Peer-Tab Wakeup trong UI mới phát triển tiếp.
- [2026-11-23] Chuẩn đóng gói CasaOS Native App (cấm Legacy App): luôn tách 2 file docker-compose.yml (build) + casaos-compose.yml (0 build:, đủ x-casaos:) và đăng ký qua casaos_apply.py / Host Keeper.
- [2026-12-02] Sau khi push thay doi len origin/main tu phien dev-refactor (VM ngoai), LUON xuat kem 1 Prompt copy 1 cham thong bao [HomeNas] Main chay git pull cap nhat tren NAS.
- [2026-12-08] Dong huong dan 'Dan vao khung [...]:' PHAI nam BEN NGOAI phia tren khoi code block de bam nut Copy chi copy dung noi dung prompt.
- [2026-12-15] Mọi skill tải từ GitHub/nguồn ngoài bắt buộc ghi nhận vào shared/dev_skills/SOURCES.json (qua fetcher.py hoặc thủ công) để sync.py --dry-run theo dõi outdated.
- [2026-12-22] ruff --fix (F401) xóa import mà file khác lấy lại (re-export), làm backend stochastic-matrix-lab không khởi động được. Sau khi chạy ruff --fix phải import thử mọi 'from <gói> import tên' trong repo và chạy test, không chỉ xem ruff báo 0 lỗi.
