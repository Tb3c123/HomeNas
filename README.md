# HomeNas — Smart Home AI Orchestrator (Antigravity CLI + Kanboard + CasaOS)

Hệ thống điều phối và tự động hóa Home NAS (**Linux/Debian + Docker + CasaOS**) trên **Antigravity CLI (`agy`)**, thiết kế theo mô hình **Main-First**: cài đặt tối thiểu với nhân sự chủ chốt **`Main` (`director`)**, sau đó hỏi và tự động mở rộng thêm phòng ban/dự án theo nhu cầu thực tế.

## Bắt đầu nhanh (4 Bước — Từ A→Z)
1. **Chuẩn bị môi trường:** Cài Docker, Python 3.12+ và `agy` (Antigravity CLI).
2. **Cấu hình bí mật cục bộ (không commit `.env`):**
   ```bash
   cp platform/.env.example platform/.env
   chmod 600 platform/.env
   # Điền KANBOARD_API_TOKEN, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID...
   ```
3. **Khởi chạy nền tảng & chạy Trình cài đặt Nhân sự (`setup_home`):**
   ```bash
   ./platform/compose.sh up -d
   python3 -m shared.tools.project_loader.bootstrap_workspace
   python3 -m shared.tools.project_loader.setup_home
   ```
   - Wizard mặc định luôn tạo **`Main` (`director`)** + **`Sentinel` (`watchdog`)**, rồi hỏi bạn muốn bật thêm phòng ban nào (`dept-nas-ops`, `dept-media`, `tech-secretary`, hoặc tự thêm phòng ban riêng như `dept-iot`).
   - Sau này cần mở rộng thêm nhân sự bất cứ lúc nào: `python3 -m shared.tools.project_loader.setup_home --add-role <slug> --display-name "<Tên>"`.
4. **Mở tab trên `agy` UI & kiểm chuẩn:**
   Mở tab **`[HomeNas] Main`** (và các tab phòng ban bạn đã chọn), rồi kiểm tra 0-token:
   ```bash
   PYTHONDONTWRITEBYTECODE=1 python3 shared/tools/guardrails/pre_tool_guard.py --audit-repo .
   PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p "test_*.py"
   ```

👉 Xem hướng dẫn chi tiết từng bước (cả Docker, mở rộng nhân sự, gọi chéo `cli_dispatch`, tạo dự án con & sửa lỗi thường gặp) tại **[`docs/13-quickstart-and-multi-project.md`](docs/13-quickstart-and-multi-project.md)**.

## Kiến trúc Cốt lõi (`v2.5.0`)
- **Main-First & Mở rộng Linh hoạt:** Luôn khởi đầu gọn nhẹ chỉ với `[HomeNas] Main`; các phòng ban (`Dept-NasOps`, `Dept-Media`, `Liam`, hoặc phòng ban tùy chỉnh) và các dự án phần mềm độc lập (11 Micro-Agents qua `scaffold.py`) được mở rộng tự động khi cần.
- **Tự động gọi chéo & Điều phối 3-CLI (`cli_dispatch` + `cli_bridge`):** Hỗ trợ cả `agy`, `claude`, `codex` qua `shared/tools/cli_dispatch/cli.py` (`--stage plan|code|review|ui`, failover `429`, Codex diff `<= 250` dòng) và chia sẻ `.agents/`, `.claude/`, `.codex/`, `.mcp.json` theo `targets` từng CLI.
- **Kho 105 Dev Skills & 5 MCP Plugins:** Lazy Load qua `shared/dev_skills/CATALOG.md` (tuyển chọn từ `obra/superpowers`, `mattpocock/skills`, `ponytail`, `code-simplifier`, `design-md-system`, `unslop`, `google/skills`...) + kiểm tra ToS/Freshness 30 ngày (`doctor.py`).
- **0-Token Guardrails:** Trần cứng **≤ 150 dòng/file**, Promote-to-Package (≤ 10 file/thư mục), `run_state` checkpoint mỗi 10 bước & Auto-Rollover chống tràn context.

## Bản đồ Tài liệu (`docs/`)
| Nhóm | Tài liệu | Nội dung chính |
| :--- | :--- | :--- |
| **Cài đặt A→Z** | **[`docs/13-quickstart-and-multi-project.md`](docs/13-quickstart-and-multi-project.md)** | **Hướng dẫn cài đặt đầy đủ từ đầu, Wizard nhân sự, `cli_dispatch` & Project Factory** |
| **Go-Live CasaOS** | [`docs/10-casaos-golive-runbook.md`](docs/10-casaos-golive-runbook.md) | Triển khai trên CasaOS, Safe-Turbo, `/automation` & Telegram |
| **Tải phim** | [`docs/12-direct-download-guide.md`](docs/12-direct-download-guide.md) | Tải phim Google Drive, Fshare VIP & TeraBox qua Elena |
| **Thiết kế Hệ thống** | [`docs/01`..`09`](docs/) & [`docs/departments/`](docs/departments/) | Tầm nhìn, Hermes Memory, Kiến trúc 2 tầng, Spec kỹ thuật & Guardrails |
| **Bảo mật** | [`docs/11-backlog-security-hardening.md`](docs/11-backlog-security-hardening.md) | Threat Model & hướng dẫn khóa cứng bảo mật |

Xem lịch sử phiên bản tại [`CHANGELOG.md`](CHANGELOG.md).
