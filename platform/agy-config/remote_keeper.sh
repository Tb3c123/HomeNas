#!/usr/bin/env bash
# Wrapper for 5-layer remote_watchdog.py (prevents duplicate pkill loop conflicts)
set -u

WATCHDOG="/mnt/disk1/Workspace/HomeNas/platform/agy-config/remote_watchdog.py"
STATE_DIR="/mnt/disk1/Workspace/HomeNas/.state"
FLAG_FILE="${STATE_DIR}/reconnect_remote.flag"

mkdir -p "${STATE_DIR}"

if [ "${1:-}" = "--reconnect" ]; then
  date +%s > "${FLAG_FILE}"
  echo "[remote_keeper] Queued ${FLAG_FILE} for remote_watchdog.py (<= 3s)."
  exit 0
fi

for p in /proc/[0-9]*/cmdline; do
  [ -r "$p" ] || continue
  if tr '\0' ' ' < "$p" 2>/dev/null | grep -q "remote_watchdog.py"; then
    echo "[remote_keeper] remote_watchdog.py is already active; delegating supervision."
    exit 0
  fi
done

exec env PYTHONDONTWRITEBYTECODE=1 python3 "${WATCHDOG}"
