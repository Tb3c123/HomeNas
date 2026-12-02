# Hướng dẫn Cài đặt & Sử dụng Đa Dự Án (`HomeNas v2.4.2+`)

Tài liệu này giúp bất kỳ ai clone repo về có thể cài đặt, cấu hình bảo mật và vận hành mượt mà hệ thống `HomeNas` cùng các dự án con.

## 1. Cấu hình `.env` An toàn (Không bao giờ commit `.env`)
1. Tạo tệp cấu hình từ mẫu:
   ```bash
   cp platform/.env.example platform/.env
   ```
2. Điền các giá trị thật vào `platform/.env`:
   - `KANBOARD_API_TOKEN`: Lấy tại Kanboard UI (`Settings -> API`).
   - `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID`: Token từ `@BotFather` và Chat ID của riêng bạn.
   - `RADARR_API_KEY`, `SONARR_API_KEY`, `BAZARR_API_KEY`, `QBIT_PASS`: Khóa từ các dịch vụ media trên NAS (nếu dùng `dept-media`).
   - `GITHUB_PERSONAL_ACCESS_TOKEN`: Tùy chọn nếu bật `mcp-github` cho dự án Dev.
3. Kiểm tra `.gitignore` luôn chứa `.env` và `*.env.local` trước khi commit.

## 2. Khởi chạy Stack & Bootstrap Kanboard
```bash
./platform/compose.sh up -d
docker exec homenas-watchdog python3 -m shared.tools.kanboard_client.bootstrap
python3 -m shared.tools.project_loader.bootstrap_workspace
```
- Mở các phiên `agy` với tên chuẩn để `agy_dispatch` tự nhận diện:
  `[HomeNas] Main`, `[HomeNas] Dept-NasOps`, `[HomeNas] Dept-Media`, `[HomeNas] Liam - Tech Secretary`.

## 3. Gọi chéo giữa Phòng ban & Dự án (`agy_dispatch`)
Các vai trò tự động gọi nhau không cần PO copy-paste prompt:
```bash
# Liệt kê các dự án đã đăng ký qua project.yaml
python3 shared/tools/agy_dispatch/cli.py list-projects

# Gọi chéo và đẩy thẳng vào đúng tab UI đang mở (-r <conversation_id>)
python3 shared/tools/agy_dispatch/cli.py call \
  --project homenas-manager --role lead --tier light \
  --prompt "Đồng bộ trạng thái mới từ dept-media và lưu memory."
```
- **Lưu ý hiển thị trên Antigravity Remote Control UI:** `agy_dispatch` tự gắn `-r <id>` để ghi đúng vào conversation đang mở trên daemon; khi muốn xem bong bóng chat mới ngay ở tab đích, chỉ cần **chuyển sang tab khác rồi bấm quay lại** (hoặc F5 trình duyệt).
- **Giới hạn an toàn:** Mặc định `gemini-4-hydrogen` (`low`/`medium`), `AGY_DISPATCH_DEPTH <= 2`, `0` retry khi gặp `429`.

## 4. Tạo & Đóng gói Dự án Phần mềm Mới (Project Factory + CasaOS)
- Trong `[HomeNas] Main`, nhắn *"Khởi động dự án `<TenDuAn>` — `<Mô tả>`"* hoặc chạy:
  ```bash
  docker exec homenas-watchdog python3 -m shared.tools.project_loader.scaffold \
    --name "<TenDuAn>" --summary "<MoTa>"
  ```
- Dự án mới tự động kế thừa `/mnt/disk1/Workspace/shared/templates/DEV_TEAM_RULES.md` (11 Micro-Agents, 81 Dev Skills, Design-Preview Gate, Promote-to-Package, Clean-Code Gate).
- Khi deploy lên CasaOS, dùng **chuẩn 2 tệp** (`docker-compose.yml` để build + `casaos-compose.yml` không có `build:`):
  ```bash
  python3 shared/tools/project_loader/casaos_apply.py \
    --app <app-slug> --file /mnt/disk1/Workspace/<app-slug>/casaos-compose.yml --wait 10
  ```

## 5. Kiểm chuẩn 0-Token trước khi Push
```bash
PYTHONDONTWRITEBYTECODE=1 python3 shared/tools/guardrails/pre_tool_guard.py --audit-repo .
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p "test_*.py"
```
