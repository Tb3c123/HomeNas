#!/usr/bin/env bash
set -u

TTYD_PORT="${TTYD_PORT:-7681}"
WATCHDOG="/mnt/disk1/Workspace/HomeNas/platform/agy-config/remote_watchdog.py"

# Wait briefly for host network/DNS after NAS reboot (bounded 10s)
for _ in 1 2 3 4 5; do
  if getent hosts jetski-webchannel.googleapis.com >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

# Start 5-layer ToS-safe watchdog in background (RAM state in /tmp)
if command -v python3 >/dev/null 2>&1 && [ -f "${WATCHDOG}" ]; then
  PYTHONDONTWRITEBYTECODE=1 python3 "${WATCHDOG}" &
else
  echo "[entrypoint] WARN: python3 or ${WATCHDOG} missing; skipping watchdog."
fi

exec ttyd -W -p "${TTYD_PORT}" bash
