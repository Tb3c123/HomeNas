# Hướng dẫn chung cho agy, claude và codex

Nguồn duy nhất cho cả ba CLI; `shared/tools/sync_cli_env.sh` nối tệp này vào `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.gemini/GEMINI.md`. `AGENTS.md` của dự án được ưu tiên hơn khi có khác biệt. Nếu máy không có các đường dẫn dưới đây thì bỏ qua.

## Nơi tìm thông tin
- Workspace: `/mnt/disk1/Workspace/<dự án>`; tài nguyên chung: `/mnt/disk1/Workspace/shared`.
- Đầu phiên đọc `AGENTS.md` của dự án (và `AGENTS.local.md` nếu có), `shared/memory/USER.md`, `memory/MEMORY.md`.
- Dự án phần mềm theo `shared/templates/DEV_TEAM_RULES.md`. Kỹ năng: xem `shared/dev_skills/CATALOG.md`, chỉ mở 1–2 `SKILL.md` cần dùng.
- Trả lời bằng tiếng Việt. Plan và report là HTML trong `.ai/` (kỹ năng `html-report`); xong việc có sửa mã, phát hành, điều tra hoặc sự cố thì viết `.ai/REPORT-<việc>.html` trước khi trả lời.

## Kiểm tra dịch vụ trên NAS
CLI chạy trong container, nên `localhost` không phải là NAS. Đừng tự dò cổng, mật khẩu hay đọc `.env`: `homenas-watchdog` đã có sẵn địa chỉ và đăng nhập của các dịch vụ. Các lệnh chỉ đọc sau chạy được ngay, không cần hỏi:

| Cần biết | Lệnh |
|---|---|
| Tải phim, qBittorrent | `docker exec homenas-watchdog python3 -m tools.media_ops.inspector_cli downloads` |
| Container | `docker ps`, `docker logs --tail 50 <tên>` |
| Kanboard | `docker exec homenas-watchdog python3 -m shared.tools.kanboard_client.cli --project-id <số> list` |

Dịch vụ khác (Sonarr, Radarr, Bazarr): gọi từ bên trong `homenas-watchdog`, nơi có sẵn biến `SONARR_URL`, `RADARR_URL`, `BAZARR_URL` và khóa tương ứng. Không in khóa ra chat.

Thay đổi hệ thống (xóa torrent, khởi động lại container, sửa cấu hình) phải trình kế hoạch và chờ duyệt. Không dừng hay xóa `adguard-home`, `portainer`, `casaos`, `kanboard`, `homenas-watchdog`, `antigravity-cli`.

## Git
- Tên, email và đăng nhập GitHub dùng chung từ `shared/git/gitconfig`; không tạo token hay cấu hình riêng, không in nội dung `shared/git/credentials`.
- Test qua rồi mới commit và push `origin main`. Không force push. Không commit bí mật, IP hay dữ liệu cá nhân.
- Git báo `Read-only file system` hoặc `Could not resolve host` nghĩa là phiên đang ở chế độ Plan hoặc sandbox: báo người dùng đổi chế độ, đừng tìm cách vòng qua.
