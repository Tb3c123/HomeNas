"""Ghi lại hội thoại agy mà bộ giao việc vừa mở và báo cho Cascade, để không ai mở thêm cái thứ hai."""

import json
import os
import pathlib
import subprocess
import sys
import urllib.request
from collections.abc import Mapping
from typing import Any

from shared.tools.cli_dispatch import cascade_bridge, conversations

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
POLL_SEC = 3.0
_BOOT = "import sys; sys.path.insert(0, sys.argv.pop(1)); from shared.tools.cli_dispatch.session_report import main; sys.exit(main(sys.argv[1:]))"


def report_session(
    workspace_id: str, role: str, native_id: str, env: Mapping[str, str] | None = None, timeout: int = 5,
) -> dict[str, Any] | None:
    """None = Cascade không chạy, hoặc là bản cũ chưa có API này; bộ giao việc cứ làm như trước."""
    if not cascade_bridge.should_use_cascade("agy", env):
        return None
    ep = cascade_bridge.resolve_cascade_endpoint(env)
    if ep is None:
        return None
    url, token = ep
    src = env if env is not None else os.environ
    body = {"workspace_id": workspace_id, "role": role, "cli": "agy", "native_id": native_id, "exclude": src.get("CASCADE_THREAD_ID") or ""}
    req = urllib.request.Request(
        f"{url.split('/internal/')[0]}/internal/sessions/report", data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Internal-Token": token}, method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def find_new(proj: dict[str, Any], role: str, before_ids: set[str], agy_bin: str = "agy") -> str | None:
    """Chỉ nhận hội thoại mang đúng tiêu đề của lần giao này; chat khác có thể mở hội thoại cùng lúc."""
    mark = f"`{role}` ({proj['name']})".lower()
    for conv in conversations.list_conversations(agy_bin=agy_bin):
        if conv["id"] not in before_ids and mark in conv["title"].lower():
            return conv["id"]
    return None


def record_new(
    state_base: pathlib.Path | None, proj: dict[str, Any], role: str, before_ids: set[str], agy_bin: str = "agy",
) -> str | None:
    cid = find_new(proj, role, before_ids, agy_bin)
    if cid:
        conversations.save_conversation_id(state_base, role, cid)
        report_session(proj["id"], role, cid)
    return cid


def wrap_cmd(
    cmd: list[str], state_base: pathlib.Path, proj: dict[str, Any], role: str, before_ids: set[str], agy_bin: str,
) -> list[str]:
    """Bọc lệnh chạy nền: tiến trình gọi đã thoát từ lâu khi agy xong, nên phần bọc tự ghi mã và báo."""
    meta = {"state_base": str(state_base), "proj": {"id": proj["id"], "name": proj["name"]}, "role": role, "before": sorted(before_ids), "agy_bin": agy_bin}
    return [sys.executable, "-c", _BOOT, str(REPO_ROOT), json.dumps(meta), *cmd]


def main(argv: list[str]) -> int:
    meta = json.loads(argv[0])
    state_base, before = pathlib.Path(meta["state_base"]), set(meta["before"])
    proc = subprocess.Popen(argv[1:])
    saved = False
    while True:
        try:
            code = proc.wait(timeout=POLL_SEC)
            break
        except subprocess.TimeoutExpired:
            # Lưu mã sớm để lần giao kế tiếp thấy hội thoại đang bận, không mở cái mới.
            if not saved and (cid := find_new(meta["proj"], meta["role"], before, meta["agy_bin"])):
                conversations.save_conversation_id(state_base, meta["role"], cid)
                saved = True
    # Báo Cascade khi agy đã xong, để chat không ghi vào hội thoại còn đang chạy.
    record_new(state_base, meta["proj"], meta["role"], before, meta["agy_bin"])
    return code
