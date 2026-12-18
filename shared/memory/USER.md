# Tier 1: Product Owner Profile & Immutable Rules (USER.md)

## 1. Platform Context
- **Cấu hình máy:** đọc `shared/memory/HOST.md` (chỉ có trên máy, không commit; mẫu ở `HOST.example.md`).
- **Protected Containers (NEVER stop/pause/rm):** `adguard-home`, `portainer`, `casaos`, `kanboard`, `homenas-watchdog`, `antigravity-cli`.

## 2. Mandatory Operating Rules
- **ToS & Quota:** 100% Antigravity ToS-safe; use Fire-and-Forget + Inline Receipt (`1-2 lines`) + Unread Digest.
- **Low-Wear Storage:** Minimize SSD writes (use `/tmp` RAM for caches & daily thermal buffer; single flush at 23:55). Respect HDD `standby`.
- **Media Preferences:** Sub-First (Vietnamese subtitle matched to release group is mandatory). Movies: 2K/4K best-value quality/size (no rigid GB cap), fallback 1080p. TVShows: 1080p clean (`WEB-DL`/`BluRay`), no `TVRip`/`HDTV`, all seasons on 1 disk. Sequential download (`MAX_ACTIVE_DOWNLOADS=1`).
- **Project-Wide Line Cap:** Every file in any project MUST be `<= 150 lines` (except auto-generated lockfiles).
- [2026-12-02] [2026-12-02] Auto-pull origin/main: Khi được báo có commit mới trên origin/main của HomeNas, director tự thực hiện git pull/merge --ff-only (stash/pop nếu cần) mà không cần hỏi Action Plan chờ PO duyệt.
- [2026-12-15] Auto-push: khi /verify xanh (audit 150 dòng + test) và đã commit, tự động git push origin main, không hỏi lại PO. Không đưa file .bak/.env* chứa secret vào commit, không force push; nếu test fail thì KHÔNG push, báo lại PO.
- [2026-12-16] [PO] Mỗi khi wrap-up (mọi dự án, mọi CLI): phải kết thúc bằng một prompt trong khối mã, dán được ngay vào chat mới, gồm bối cảnh, hiện trạng, việc còn lại, tệp cần đọc và ràng buộc.
