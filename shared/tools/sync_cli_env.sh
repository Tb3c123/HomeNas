#!/usr/bin/env bash
# Nối hướng dẫn chung vào cả ba CLI và gắn cấu hình Git dùng chung. Chạy lại bao nhiêu lần cũng được.
set -euo pipefail
WS="${CASCADE_WORKSPACE_ROOT:-/mnt/disk1/Workspace}"
SRC="$WS/shared/templates/GLOBAL_CLI_INSTRUCTIONS.md"
[ -f "$SRC" ] || { echo "Thiếu $SRC" >&2; exit 1; }
status=0
link() {
    mkdir -p "$(dirname "$1")"
    if [ -e "$1" ] && [ ! -L "$1" ]; then
        echo "BỎ QUA $1: đã có tệp riêng, hãy tự gộp" >&2
        status=1
        return
    fi
    ln -sfn "$SRC" "$1"
    echo "OK $1"
}
link "${CLAUDE_HOME:-$HOME/.claude}/CLAUDE.md"
link "${CODEX_HOME:-$HOME/.codex}/AGENTS.md"
link "$HOME/.gemini/GEMINI.md"
if [ "$WS" = /mnt/disk1/Workspace ] && [ -f "$WS/shared/git/gitconfig" ]; then
    bash "$WS/shared/tools/git_setup.sh"
fi
# ruff dùng chung (file chạy độc lập tại shared/bin), cache ra /tmp
if [ -x "$WS/shared/bin/ruff" ]; then
    mkdir -p "$HOME/.local/bin"
    ln -sfn "$WS/shared/bin/ruff" "$HOME/.local/bin/ruff"
    echo "OK $HOME/.local/bin/ruff"
fi
exit "$status"
