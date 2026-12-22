"""Read-only disk hot-plug detector: reports added/removed/mounted/unmounted data disks (never mounts or formats)."""

import json
import os
import pathlib
import sys
from typing import Any

DEFAULT_STATE = pathlib.Path("/tmp/disk_hotplug_state.json")  # RAM (tmpfs): no SSD writes
DEFAULT_BY_ID = pathlib.Path("/dev/disk/by-id")
MOUNT_CANDIDATES = ("/host-mnt/disk2", "/mnt/disk2")  # /host-mnt = ro,rslave view of host /mnt
ID_PREFIXES = ("ata-", "usb-", "scsi-")


def list_data_disks(by_id: pathlib.Path = DEFAULT_BY_ID, disk1_dev: str = "") -> dict[str, str]:
    """Return {by-id name: real device} for whole-disk entries, excluding disk1."""
    if not by_id.is_dir():
        return {}
    ex_real = os.path.realpath(disk1_dev) if disk1_dev else ""
    found: dict[str, str] = {}
    for p in sorted(by_id.iterdir()):
        if not p.name.startswith(ID_PREFIXES) or "-part" in p.name:
            continue
        real = os.path.realpath(str(p))
        if real != ex_real:
            found[p.name] = real
    return found


def is_disk2_mounted(candidates: tuple[str, ...] = MOUNT_CANDIDATES) -> bool:
    return any(os.path.ismount(c) for c in candidates)


def take_snapshot(by_id: pathlib.Path = DEFAULT_BY_ID, disk1_dev: str = "", mounted: bool | None = None) -> dict[str, Any]:
    return {
        "disks": list_data_disks(by_id, disk1_dev),
        "mounted": is_disk2_mounted() if mounted is None else mounted,
    }


def diff_snapshots(prev: dict[str, Any] | None, cur: dict[str, Any]) -> list[str]:
    """Pure function: events between two snapshots (first run only flags present-but-unmounted disks)."""
    cur_disks = set(cur["disks"])
    if prev is None:
        return [f"ADDED_UNMOUNTED {n}" for n in sorted(cur_disks)] if not cur["mounted"] else []
    prev_disks = set(prev.get("disks", {}))
    events: list[str] = []
    state = "MOUNTED" if cur["mounted"] else "UNMOUNTED"
    events += [f"ADDED_{state} {n}" for n in sorted(cur_disks - prev_disks)]
    events += [f"REMOVED {n}" for n in sorted(prev_disks - cur_disks)]
    if not events and bool(prev.get("mounted")) != cur["mounted"]:  # REMOVED/ADDED already cover the mount change
        events.append(state)
    return events


def format_alert(event: str) -> str:
    kind, _, name = event.partition(" ")
    if kind == "ADDED_UNMOUNTED":
        return (f"💽 [NAS NEW DISK] Phát hiện ổ mới `{name}` nhưng CHƯA mount. Hệ thống KHÔNG tự mount/format. "
                "Bạn tự kiểm tra (`lsblk -f`), mount vào `/mnt/disk2`, rồi báo Marcus để bật giám sát & cân bằng.")
    if kind == "ADDED_MOUNTED":
        return f"💽 [NAS NEW DISK] Ổ mới `{name}` đã mount tại `/mnt/disk2`. Cần dựng cấu trúc mirror (`init-mirror`) trước khi dùng."
    if kind == "REMOVED":
        return f"⚠️ [NAS DISK REMOVED] Ổ `{name}` đã biến mất. Mọi tác vụ tải sẽ chỉ dùng disk1."
    if kind == "MOUNTED":
        return "💽 [NAS DISK2] `/mnt/disk2` vừa được mount. Cần dựng cấu trúc mirror (`init-mirror`) trước khi dùng."
    return "⚠️ [NAS DISK2] `/mnt/disk2` vừa bị unmount. Mọi tác vụ tải sẽ chỉ dùng disk1."


def check(state_file: pathlib.Path = DEFAULT_STATE, by_id: pathlib.Path = DEFAULT_BY_ID,
          disk1_dev: str | None = None, mounted: bool | None = None) -> list[str]:
    """Compare against the saved snapshot, persist the new one, return alert messages."""
    dev = os.environ.get("DISK1_BY_ID", "") if disk1_dev is None else disk1_dev
    cur = take_snapshot(by_id, dev, mounted)
    prev: dict[str, Any] | None = None
    if state_file.is_file():
        try:
            prev = json.loads(state_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            prev = None
    try:
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps(cur), encoding="utf-8")
    except OSError:
        pass
    return [format_alert(e) for e in diff_snapshots(prev, cur)]


def safe_check() -> list[str]:
    """Daemon-safe wrapper: a hotplug failure must never break the thermal cycle."""
    try:
        return check()
    except Exception as exc:  # noqa: BLE001 - vòng watchdog không được chết
        print(f"[homenas-watchdog] Hotplug check error: {exc}", file=sys.stderr, flush=True)
        return []
