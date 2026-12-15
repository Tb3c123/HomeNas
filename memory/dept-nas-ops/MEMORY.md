# Tier 2 Memory: `dept-nas-ops` (Max 100 Lines)

## Pinned Facts
- [PINNED] Dual 10TB HDDs (`sda` WD Gold `/mnt/disk1`, `sdb` WD Purple Pro `/mnt/disk2`) run in Acasis USB dock; poll with `smartctl -n standby -d sat` every 3 minutes.
- [PINNED] HDD `< 60C` normal; `60-64C > 15m` warning; `>= 65C` or `>= 60C > 45m` or `(HDD >= 60C + CPU overload)` triggers immediate pause of `STOPPABLE_CONTAINERS`.
- [PINNED] Never stop `adguard-home` (LAN DNS) or `kanboard`.

## Learned Observations
- [2026-11-19] Initialized RAM-buffered thermal logging (`/tmp/thermal_samples_today.jsonl`) with single daily SSD flush at 23:55.
- [2026-11-20] Container `antigravity-cli` lacks remote-control auto-start after NAS reboot and had 0/102 WebRTC upgrades behind Docker bridge NAT (`172.21.0.2`) + Safari.
- [2026-11-20] Prepared single-shot `platform/agy-config/entrypoint-remote.sh` + `antigravity-cli.docker-compose.yml` (`network_mode: host`, no infinite retry on 429/auth); apply via host SSH only.
- [2026-11-20] Fixed `grep -qi "active"` false-positive matching `"inactive"` in `entrypoint-remote.sh`: check `/proc/*/cmdline` directly, clean stale PID, cap recovery to 3x backoff (0 retry on 429/auth), and persist `/root/.local/bin`.
- [2026-11-20] Upgraded to 5-layer `platform/agy-config/remote_watchdog.py` (RAM `/tmp` state, 30s poll: dead PID, WebChannel stuck >60s, ISP drop/recover, silent freeze >10m, reboot; 0 retry on 429/auth + Kanboard alert).
- [2026-11-20] Reverted `antigravity-cli` from `network_mode: host` (26 `br-*`/`veth*` interfaces caused ICE candidate storm & `503` hangs) back to Docker bridge (`7681:7681`); scoped `DISCONN_RE` strictly to `remote_control_v2.go` and wired 3s `.state/reconnect_remote.flag` into `remote_watchdog.py`.
- [2026-11-21] Never check raw 'STANDBY in stdout.upper()' on smartctl -n standby -j (matches argv['-n','standby'] causing max_hdd_c=0.0C); never kill live agy PID on WebChannel drops (preserves in-memory timers while remote_control_v2 reconnects in-place).
- [2026-11-21] Acasis 2x10TB HDD idle baseline is 56-57C; set HDD_RECOVERY_C=58C (6m cool) with auto-unpause for jellyfin/radarr/sonarr/bazarr, and use soft qBittorrent API throttling (2.5MB/s alt limit) instead of docker pause.
- [2026-11-21] Jellyfin 1.5GiB RAM cap caused 64k+ cgroup memory.max hits & 128MiB SSD swap; updated to --memory 4g --memory-reservation 1g and disabled on-the-fly EnableSubtitleExtraction (enabled throttling & segment deletion).
- [2026-11-22] Optimized qBittorrent queue & USB HDD I/O via API: dont_count_slow_torrents=true (500 KiB/s, 90s timer), max_active_downloads=1, max_active_torrents=4, async_io_threads=4, checking_memory_use=128MiB.
- [2026-11-23] Fixed qBittorrent 7.0 GiB anon RAM bloat (libtorrent v2 mmap): set disk_io_type=1 (POSIX), disk_cache=128, disk_cache_ttl=30, file_pool_size=40 (kept disk_io_write_mode=1) and mem_limit=2g in media-stack compose.
- [2026-11-23] Optimized Jellyfin for Cloudflare remote playback (no Tailscale/CF rules): RemoteClientBitrateLimit=8Mbps (LAN 192.168.1.0/24 unlimited), ParallelImageEncodingLimit=2, disabled IntroSkipper AutoDetect/heavy scans (stopped 300s ffmpeg timeouts), TMDb MaxCast=6/MaxCrew=2, MediaBar MaxItems=5/Preload=1.
- [2026-11-29] Khi Acasis dùng chung cổng USB và lỗi disk2 kéo theo journal ext4 disk1 bị hủy, tắt NAS để tách vật lý disk2, boot giữ disk1 offline, xác nhận không còn mount trong namespace rồi chạy e2fsck. Task #35 xác minh disk1 clean và Kanboard healthy sau khi tách ổ.
- [2026-12-02] [2026-12-01] Added RequiresMountsFor=/mnt/disk1 /mnt/disk2 + After=mnt-disk1.mount mnt-disk2.mount in /etc/systemd/system/docker.service.d/override.conf so Docker waits for USB HDD mounts (~180s) and avoids NVMe stub binds; drop /mnt/disk2 if disk2 is removed for RMA.
