# HomeNas — Smart Home AI Orchestrator (Antigravity CLI + Kanboard + CasaOS)

Hệ thống điều phối và tự động hóa quản trị Home NAS (**Linux/Debian + Docker + CasaOS**) vận hành trên **Antigravity CLI (`agy`)**, tuân thủ tuyệt đối ToS (Section 6 — 12/2026), tối ưu quota token và tích hợp tự học Hermes 3 tầng.

## Bắt đầu nhanh (Quick Start — 5 Bước)
1. **Chuẩn bị môi trường:** Cài Docker, Python 3.12+ và `agy` (Antigravity CLI).
2. **Cấu hình bí mật cục bộ (không commit `.env`):**
   ```bash
   cp platform/.env.example platform/.env
   # Điền KANBOARD_API_TOKEN, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID và cấu hình *arr/disk của bạn
   ```
3. **Khởi chạy Shared Platform & Kanboard:**
   ```bash
   ./platform/compose.sh up -d
   docker exec homenas-watchdog python3 -m shared.tools.kanboard_client.bootstrap
   ```
4. **Thiết lập không gian `/Workspace/shared` & mở các phiên chuẩn:**
   ```bash
   python3 -m shared.tools.project_loader.bootstrap_workspace
   ```
   Mở các tab `agy` đặt tên chuẩn: `[HomeNas] Main` (`director`), `[HomeNas] Dept-NasOps`, `[HomeNas] Dept-Media`, `[HomeNas] Liam - Tech Secretary`.
5. **Kiểm tra hệ thống (0-Token):**
   ```bash
   PYTHONDONTWRITEBYTECODE=1 python3 shared/tools/guardrails/pre_tool_guard.py --audit-repo .
   PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p "test_*.py"
   ```
Xem hướng dẫn chi tiết từng bước tại **[`docs/13-quickstart-and-multi-project.md`](docs/13-quickstart-and-multi-project.md)**.

## Kiến trúc Cốt lõi (`v2.4.2+`)
- **2-Layer Multi-Project:** Tách biệt **Shared Platform Infra** (`kanboard`, `docker-proxy`, `homenas-watchdog`, `antigravity-cli`) và **Plug-and-Play Child Projects** (khởi tạo 1 lệnh qua `scaffold.py`, kế thừa Live-Link `/mnt/disk1/Workspace/shared/templates/DEV_TEAM_RULES.md`).
- **HomeNas Topology (`AGENTS.md`):** `Main` (`director` — Alex) + `Dept-NasOps` (Marcus) + `Dept-Media` (Elena) + `Liam` (Thư ký Kỹ thuật đơn lẻ). Đội **11 Micro-Agents** chỉ kích hoạt ở các dự án phần mềm độc lập.
- **Tự động gọi chéo đúng Tab UI (`agy_dispatch`):** Các phòng ban và dự án con mặc định tự gọi nhau qua `shared/tools/agy_dispatch/cli.py`, tự tra `agy conversations list` và đẩy thẳng vào đúng tab UI đang mở qua `-r <id> -p` (`gemini-4-hydrogen` mức `low`/`medium`, `AGY_DISPATCH_DEPTH <= 2`, 0 retry khi `429`).
- **0-Token Guardrails & Clean-Code Gate:** Trần cứng **≤ 150 dòng/file** (trừ `SKILL.md` nguồn ngoài & `DESIGN.md` ≤ 1000 dòng), luật **Promote-to-Package** (≤ 10 file/thư mục, cấm `*_part2`/`*_extra`), quét 0-token (`ruff`, `vulture`, `knip`, `biome`), `run_state` checkpoint mỗi 10 bước và Auto-Rollover chống tràn context.

## Bản đồ Tài liệu (`docs/`)

| Nhóm | Tài liệu | Nội dung chính |
| :--- | :--- | :--- |
| **Hướng dẫn Dùng** | **[`docs/13-quickstart-and-multi-project.md`](docs/13-quickstart-and-multi-project.md)** | **Quick Start cài đặt, `agy_dispatch`, Project Factory & CasaOS 2-file** |
| **Tải phim Trực tiếp** | **[`docs/12-direct-download-guide.md`](docs/12-direct-download-guide.md)** | **Tải phim Google Drive, Fshare VIP & TeraBox qua Elena** |
| **Phase 1 — Nền tảng** | [`docs/01-vision-and-constraints.md`](docs/01-vision-and-constraints.md) | Tầm nhìn, ràng buộc cứng ToS Antigravity & Kanboard |
| | [`docs/02-mvp-and-departments.md`](docs/02-mvp-and-departments.md) | Phạm vi MVP & cơ cấu Director + Phòng ban |
| | [`docs/03-learning-and-token-budget.md`](docs/03-learning-and-token-budget.md) | Tự học Hermes 3 tầng & kiểm soát quota token |
| **Phase 2 — Kiến trúc** | [`docs/04-information-architecture.md`](docs/04-information-architecture.md) | Kiến trúc 2 tầng Shared Infra + Multi-Project & Kanboard |
| | [`docs/05-user-flows.md`](docs/05-user-flows.md) | Luồng giao tiếp, Fire-and-Forget & thông báo `agy` UI |
| **Phase 3 — Kỹ thuật** | [`docs/06-technical-specs.md`](docs/06-technical-specs.md) | Docker Stack, schema `project.yaml` & `kanboard-client` |
| | [`docs/07-system-design-blueprint.md`](docs/07-system-design-blueprint.md) | Bản thiết kế tổng thể 4 lớp & Bảo mật 4 lớp |
| | [`docs/departments/01-dept-nas-ops.md`](docs/departments/01-dept-nas-ops.md) | NAS Ops: Nhiệt độ, SMART, Watchdog & Telegram Bot |
| | [`docs/departments/02-dept-media.md`](docs/departments/02-dept-media.md) | Media: Jellyfin/Arr, cân bằng `disk1`/`disk2`, Sub-First & ETA |
| | [`docs/departments/03-dept-dev.md`](docs/departments/03-dept-dev.md) | Dev Team: 11 Micro-Agents, luật ≤ 150 dòng & Skills |
| | [`docs/08-edge-cases-and-guardrails.md`](docs/08-edge-cases-and-guardrails.md) | Edge Cases, Loading States & Quota/ToS Guardrails |
| **Go-Live & Security** | [`docs/10-casaos-golive-runbook.md`](docs/10-casaos-golive-runbook.md) | Triển khai thực tế trên CasaOS & Multi-Project |
| | [`docs/11-backlog-security-hardening.md`](docs/11-backlog-security-hardening.md) | Bảo mật chuyên sâu & Red-Team Threat Model |

## Cấu trúc Mã nguồn & Công cụ (`v2.4.2+`)
- `platform/`: `docker-compose.yml` (`kanboard`, `docker-proxy`, `homenas-watchdog`), `.env.example`, `compose.sh`, `agy-config/` (`sync_mcp_plugins.py`, `casaos_apply_host_keeper.sh`).
- `shared/tools/agy_dispatch/`: Điều phối chéo role/project (`cli.py`, `registry.py`, `conversations.py`, `runner.py`) tự khớp conversation UI đang mở bằng `-r <id>`.
- `shared/tools/run_state/` & `guardrails/`: Lưu artifact dài xuống `.state/runs/`, checkpoint 10 bước, và `pre_tool_guard.py` (≤ 150 dòng/file, Promote-to-Package).
- `shared/tools/kanboard_client/`, `memory_manager/`, `project_loader/`: Kanboard JSON-RPC 2.0, Hermes Memory (`💾 Memory` + `ARCHIVE.jsonl`), `scaffold.py`, `casaos_apply.py`.
- `skills/dept-dev/`: **81 Dev Skills** (`CATALOG.md`, gồm `design-md-system`, `code-simplifier`, `ponytail`) + 5 MCP Plugins on-demand.
- `tools/nas_ops/` & `tools/media_ops/`: Watchdog nhiệt độ/SMART, Stateless Reconcile, Dead-Torrent Healer, Direct Fetcher (Fshare/Drive/TeraBox) & Telegram Bot (`/status`, `/reconnect`, `/digest`, `/help`).

Xem lịch sử phiên bản đầy đủ tại [`CHANGELOG.md`](CHANGELOG.md).
