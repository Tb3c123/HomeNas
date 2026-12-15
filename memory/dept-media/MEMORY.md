# Tier 2 Memory: `dept-media` (Max 100 Lines)

## Pinned Facts
- [PINNED] Both `/mnt/disk1/Media` and `/mnt/disk2/Media` use identical 1:1 folder structure (`Movies/{Cinema,Asian,Vietnamese}`, `TVShows/{International,K-Drama,C-Drama,Vietnamese,Reality_Shows}`, `.downloads/{radarr,sonarr}`). No `4K_UHD` folder.
- [PINNED] Movies balance across `disk1`/`disk2` by free space; TVShows pin all seasons of a series to a single disk.
- [PINNED] Sub-First rule: verify Vietnamese subtitle release match before downloading. Sequential queue (`MAX_ACTIVE_DOWNLOADS=1`), check speed every 25% ETA (clamp 3-20m).

## Learned Observations
- [2026-11-19] Always check `/tmp/homenas_thermal_state.json` (`thermal_paused`) before treating a 0 KB/s torrent as stalled.
- [2026-11-20] Bazarr TV series auto-sub requires serie_default_profile=1 (Vietnamese) and minimum_score=70 (default 90 rejects valid 86-87 Vietnamese WEB-DL subs for BluRay encodes); opensubtitlescom free quota is 20 downloads/day.
- [2026-11-20] Do not enable BSPlayer provider in Bazarr — it causes errors and was intentionally removed; use SubDL, Subsource, Subf2m, YIFY Subtitles, and OpenSubtitles.com instead.
- [2026-11-21] Before starting any download plan, ALWAYS report estimated total size (GB), target quality/resolution per package, and projected disk1 vs disk2 free-space balance for PO review.
- [2026-11-29] Khi disk2 đã tháo vật lý, media stack có thể giữ danh mục cũ bằng bind disk2 tới thư mục rỗng chỉ đọc, tạm ngừng theo dõi các series disk2 và tắt lịch Scan Media Library của Jellyfin. Trước khi bật lại media, kiểm tra Watchdog có chế độ một ổ, vì disk2 disconnected có thể kích hoạt pause.
- [2026-12-02] Media stack mounts /mnt/disk1/Media:/data/disk1 and /mnt/disk2/Media:/data/disk2 across qbittorrent (port 8086, rest schedule 19:00-23:00), radarr, sonarr ({Series TitleYear}), bazarr; jellyfin uses /media/disk1 and /media/disk2.
