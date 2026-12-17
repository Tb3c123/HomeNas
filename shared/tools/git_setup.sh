#!/usr/bin/env bash
# Gắn git credential dùng chung cho mọi repo trong Workspace.
# Chạy lại sau khi thêm repo mới hoặc tạo lại container.
set -euo pipefail
WS=/mnt/disk1/Workspace
CFG="$WS/shared/git/gitconfig"
[ -f "$CFG" ] || { echo "Thiếu $CFG" >&2; exit 1; }
for dir in "$WS"/*/; do
    [ -e "$dir.git" ] || continue
    git -C "$dir" config --local --replace-all include.path "$CFG" "^$CFG\$"
    echo "OK $dir"
done
# Repo mới trong Workspace (mất khi tạo lại container)
git config --global "includeIf.gitdir:$WS/.path" "$CFG"
