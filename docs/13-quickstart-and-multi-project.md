# Hướng dẫn Cài đặt & Mở rộng HomeNas từ A→Z (`v2.4.2+`)

Tài liệu này hướng dẫn đầy đủ cho người mới cài đặt `HomeNas` từ con số 0: **cài tối thiểu chỉ với nhân sự chủ chốt `Main`**, sau đó chọn hoặc mở rộng thêm phòng ban và dự án con bất cứ lúc nào.

---

## Bước 1 — Chuẩn bị Môi trường
- **Yêu cầu:** Linux/Debian (hoặc CasaOS), `Docker` + `Docker Compose`, `Python 3.12+`, và `agy` (Antigravity CLI đã đăng nhập).
- Clone repo vào thư mục workspace (khuyên dùng `/mnt/disk1/Workspace/HomeNas`):
  ```bash
  git clone https://github.com/Tb3c123/HomeNas.git /mnt/disk1/Workspace/HomeNas
  cd /mnt/disk1/Workspace/HomeNas
  ```

## Bước 2 — Cấu hình `.env` An toàn (Tuyệt đối không commit `.env`)
```bash
cp platform/.env.example platform/.env
chmod 600 platform/.env
```
Mở `platform/.env` và điền thông tin của bạn:
- **Bắt buộc:** `KANBOARD_API_TOKEN` (lấy trong Kanboard `Settings -> API` sau khi bật Docker ở Bước 3).
- **Nếu dùng Telegram Watchdog:** `TELEGRAM_BOT_TOKEN` (từ `@BotFather`) và `TELEGRAM_CHAT_ID` (ID cá nhân của bạn).
- **Nếu dùng phòng Media (`dept-media`):** `RADARR_API_KEY`, `SONARR_API_KEY`, `BAZARR_API_KEY`, `QBIT_PASS`.

## Bước 3 — Khởi chạy Docker Stack & Liên kết Workspace
```bash
./platform/compose.sh up -d
python3 -m shared.tools.project_loader.bootstrap_workspace
```
Lệnh thứ 2 tự tạo cầu nối `/mnt/disk1/Workspace/shared` để mọi dự án con dùng chung 89 Dev Skills & Guardrails mà không phụ thuộc đường dẫn `HomeNas`.

## Bước 4 — Cài đặt Nhân sự Ban đầu (`setup_home` — Main-First)
Chạy trình hướng dẫn cài đặt tương tác:
```bash
python3 -m shared.tools.project_loader.setup_home
```
- **Mặc định luôn có:** Nhân sự chủ chốt **`Main` (`director` — Alex)** để điều phối trung tâm (và `Sentinel` watchdog nếu bật Docker).
- **Wizard sẽ hỏi bạn:** Muốn bật thêm phòng ban nào trong Home không?
  - `1. dept-nas-ops` (Marcus — theo dõi nhiệt độ, SMART, Docker, Backup)
  - `2. dept-media` (Elena — tìm Sub Việt, tải phim Fshare/Drive/Arr, cân bằng disk)
  - `3. tech-secretary` (Liam — thư ký kỹ thuật sửa nhanh script hệ thống)
  - Hoặc tự nhập phòng ban riêng theo mẫu `slug:Tên:Swimlane` (VD: `dept-iot:IoT Ops:Smart Home`).
- **Cài nhanh không cần hỏi (CI/Script):**
  - Chỉ dùng `Main`: `python3 -m shared.tools.project_loader.setup_home --minimal`
  - Chọn sẵn phòng ban: `python3 -m shared.tools.project_loader.setup_home --roles dept-nas-ops,dept-media`

## Bước 5 — Mở rộng Thêm Nhân sự Bất cứ Lúc nào
Khi nhà bạn có thêm nhu cầu mới, chỉ cần chạy 1 lệnh (hoặc nhờ `Main` chạy giúp):
```bash
python3 -m shared.tools.project_loader.setup_home \
  --add-role dept-security --display-name "Camera & Security"
```
Tool tự động: (1) Tạo user & swimlane trên Kanboard, (2) Tạo `memory/<role>/MEMORY.md`, (3) Cập nhật `project.yaml`, (4) Báo tên tab `agy` mới cần mở.

## Bước 6 — Sử dụng Hàng ngày & Gọi chéo Đa Phòng ban (`cli_dispatch`)
1. Mở tab **`[HomeNas] Main`** trên Antigravity UI (và các tab phòng ban bạn đã bật, đặt tên đúng như Wizard in ra).
2. Khi các phòng ban/dự án cần nhắn hoặc giao việc cho nhau, hệ thống tự gọi:
   ```bash
   python3 shared/tools/cli_dispatch/cli.py call \
     --project homenas --role dept-media --tier light --prompt "<nội dung>"
   ```
   - `cli_dispatch` tự tra `agy conversations list` và dùng `-r <id>` đẩy thẳng vào đúng tab UI đang mở.
   - **Mẹo UI:** Nếu đang mở sẵn tab đích trên Remote Control, chỉ cần bấm đổi tab qua lại (hoặc F5) để thấy bong bóng chat mới.

## Bước 7 — Khởi tạo Dự án Phần mềm Độc lập (Project Factory)
Trong `[HomeNas] Main`, chỉ cần nhắn *"Khởi động dự án `<TenDuAn>` — `<Mô tả>`"* (hoặc chạy `scaffold.py`):
- Dự án mới tự kế thừa `DEV_TEAM_RULES.md` (11 Micro-Agents, 89 Dev Skills) và Lead AI tự đánh giá có cần bật plugin `obra/superpowers` hay không.
- Deploy lên CasaOS bằng chuẩn **2 tệp** (`docker-compose.yml` để build + `casaos-compose.yml` không có `build:`) qua `casaos_apply.py`.

## Bước 8 — Kiểm chuẩn & Xử lý Lỗi Thường gặp
```bash
PYTHONDONTWRITEBYTECODE=1 python3 shared/tools/guardrails/pre_tool_guard.py --audit-repo .
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p "test_*.py"
```
- **Kanboard báo lỗi kết nối khi chạy `setup_home`:** Kiểm tra container `kanboard` đã `Up` và `KANBOARD_API_TOKEN` trong `platform/.env` đã khớp chưa (có thể thêm `--skip-kanboard` để tạo file local trước).
- **Gặp `HTTP 429` khi chạy `cli_dispatch`:** Hệ thống fail-fast (`0` retry) để bảo vệ tài khoản; chờ vài phút hoặc giảm xuống `--tier light`.
