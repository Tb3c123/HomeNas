#!/usr/bin/env bash
set -u

TTYD_PORT="${TTYD_PORT:-7682}"
exec ttyd -W -p "${TTYD_PORT}" bash
