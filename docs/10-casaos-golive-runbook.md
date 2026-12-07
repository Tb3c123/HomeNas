# 10. CasaOS Go-Live Runbook & Multi-Project Operations Guide

## 1. Khởi tạo Cấu hình & Mirror 1:1 trên Morefine N6
1. **Tạo file `.env` từ mẫu:**
   ```bash
   cp platform/.env.example platform/.env
   chmod 600 platform/.env
   ```
   Cập nhật `DISK1_BY_ID` (WD Gold 10TB), `DISK2_BY_ID` (WD Purple Pro 10TB) từ `ls -la /dev/disk/by-id/`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` và `KANBOARD_API_TOKEN`.
2. **Đồng bộ cây thư mục Mirror 1:1 trên `disk1` & `disk2` (đã loại bỏ `4K_UHD`):**
   ```bash
   python3 -m tools.media_ops.inspector_cli init-mirror --disk1 /mnt/disk1 --disk2 /mnt/disk2
   ```

## 2. Triển khai Stack Docker & Khởi tạo Nhân sự trên CasaOS
> Xem hướng dẫn cài đặt chi tiết từ A→Z (bao gồm Wizard chọn nhân sự `Main-First`) tại [`docs/13-quickstart-and-multi-project.md`](13-quickstart-and-multi-project.md).

1. Khởi chạy Shared Platform (`kanboard`, `docker-proxy`, `homenas-watchdog`):
   ```bash
   ./platform/compose.sh up -d --build
   python3 -m shared.tools.project_loader.bootstrap_workspace
   python3 -m shared.tools.project_loader.setup_home
   ```
2. Kết nối container `antigravity-cli` vào mạng `agy-net`:
   ```bash
   docker network connect agy-net antigravity-cli
   ```
3. Kích hoạt chốt chặn 0-token (`PreToolUse` hook):
   Copy `platform/hooks/hooks.json` vào `/DATA/AppData/antigravity-cli/gemini/config/hooks.json`.

## 3. Cấu hình `/automation` Đánh giá Nhiệt độ Cuối tuần (Qua Remote Control)
Trong `antigravity-cli` (hoặc Remote Control UI), đăng ký Automation chạy Chủ nhật 20:15:
- **Schedule:** `CRON_TZ=Asia/Ho_Chi_Minh 15 20 * * 0`
- **Prompt:** `Sử dụng skill weekly-thermal-review của dept-nas-ops để đọc file logs/thermal/weekly-*.md mới nhất, nhận xét xu hướng nhiệt độ 2 ổ HDD Acasis & CPU N200, cập nhật thẻ weekly-review trên Kanboard và in Inline Receipt.`

## 4. Cắm thêm Dự án Mới (Zero-Infra Duplication)
1. Tạo Project mới trên Kanboard Web UI (`:8085`), lấy `kanboard_project_id` (VD: `2`).
2. Tạo thư mục `/mnt/disk1/Workspace/<NewProject>/` kèm file `project.yaml` khai báo `kanboard_project_id: 2`.
3. Mọi công cụ (`kanboard-client --project-id 2`, `USER.md`, `pre_tool_guard.py`) tự động hoạt động ngay mà không cần dựng thêm container mới.

## 5. Lệnh Kiểm tra Sức khỏe & Tuân thủ Toàn Dự án
```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -v -s tests
PYTHONDONTWRITEBYTECODE=1 python3 shared/tools/guardrails/pre_tool_guard.py --audit-repo .
```

## 6. Kích hoạt Chế độ "Safe-Turbo" trên `antigravity-cli` (Chạy mượt không cần canh)
Áp dụng cấu hình `agentMode: "accept-edits"`, `toolPermission: "always-proceed"`, `artifactReviewPolicy: "always-proceed"` kèm danh sách `permissions.deny`/`ask` (gộp an toàn, không mất cấu hình cũ):
```bash
# Chạy bên trong container antigravity-cli:
python3 /mnt/disk1/Workspace/HomeNas/platform/agy-config/apply_safe_turbo.py

# Hoặc chạy trực tiếp trên host Debian:
sudo python3 /mnt/disk1/Workspace/HomeNas/platform/agy-config/apply_safe_turbo.py \
  /DATA/AppData/antigravity-cli/gemini/antigravity-cli/settings.json
```
Sau khi áp dụng, khởi chạy lại phiên `agy` (hoặc bấm `Shift+Tab` chuyển nhanh sang `accept-edits`), kiểm tra bằng `/config` và `/permissions`.

## 7. Dọn Menu Telegram & Giữ Kết nối `agy remote-control` (`home-nas`)
- Khi `homenas-watchdog` khởi động, nó tự gọi `deleteMyCommands` + `setMyCommands` xóa sạch lệnh thừa cũ, chỉ giữ đúng 4 lệnh: `/status`, `/reconnect`, `/digest`, `/help` (khóa cứng `TELEGRAM_CHAT_ID`).
- Chạy vòng lặp giữ kết nối `remote_keeper.sh` trong container `antigravity-cli` (an toàn, giữ `EXEC: 0`):
```bash
chmod +x /mnt/disk1/Workspace/HomeNas/platform/agy-config/remote_keeper.sh
nohup /mnt/disk1/Workspace/HomeNas/platform/agy-config/remote_keeper.sh > /tmp/remote_keeper.log 2>&1 &
```
