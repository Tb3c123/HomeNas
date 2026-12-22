"""Resolve existing Antigravity UI conversations via `agy conversations list`."""

import json
import pathlib
import re
import subprocess
from typing import Any

from shared.tools.cli_dispatch import cascade_bridge

_ROW_RE = re.compile(
    r"^([0-9a-fA-F-]{8,})\s+\S+\s+\S+\s+\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}\s+(\S+)\s+(.+)$"
)
_TITLE_RE = re.compile(r"^\[([^\]]+)\]\s*(.+)$")

ROLE_ALIASES: dict[str, tuple[str, ...]] = {
    "director": ("main", "director"),
    "main": ("main", "director"),
    "dept-media": ("dept-media", "media"),
    "dept-nas-ops": ("dept-nasops", "dept-nas-ops", "nasops", "nas-ops"),
    "tech-secretary": ("tech-secretary", "liam - tech secretary", "liam", "dept-dev"),
    "dept-dev": ("tech-secretary", "liam - tech secretary", "liam", "dept-dev"),
    "lead": ("lead", "dev-pm-lead"),
    "dev-pm-lead": ("lead", "dev-pm-lead"),
}


def parse_conversations_list(output: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for line in output.splitlines():
        m = _ROW_RE.match(line.strip())
        if m:
            rows.append({"id": m.group(1), "status": m.group(2).lower(), "title": m.group(3).strip()})
    return rows


def list_conversations(agy_bin: str = "agy", timeout: int = 10) -> list[dict[str, str]]:
    try:
        proc = subprocess.run(
            [agy_bin, "conversations", "list"],
            text=True, capture_output=True, timeout=timeout, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    return parse_conversations_list(proc.stdout or "") if proc.returncode == 0 else []


def _project_aliases(proj: dict[str, Any]) -> set[str]:
    aliases = {
        str(proj.get("id", "")).strip().lower(),
        str(proj.get("name", "")).strip().lower(),
        pathlib.Path(str(proj.get("dir", ""))).name.strip().lower(),
    }
    aliases.update(a.replace("homenas-manager", "homemanager") for a in list(aliases) if "homenas-manager" in a)
    aliases.update(a.replace("homenas manager", "homemanager") for a in list(aliases) if "homenas manager" in a)
    aliases.discard("")
    return aliases


def _load_map(state_base: pathlib.Path | None) -> dict[str, str]:
    if not state_base:
        return {}
    p = state_base / "conversations.json"
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_conversation_id(state_base: pathlib.Path | None, role: str, cid: str) -> None:
    if not state_base or not cid:
        return
    state_base.mkdir(parents=True, exist_ok=True)
    data = _load_map(state_base)
    data[role.strip().lower()] = cid
    (state_base / "conversations.json").write_text(json.dumps(data, indent=2), encoding="utf-8")


def record_new_conversation(
    state_base: pathlib.Path | None, role: str, before_ids: set[str], agy_bin: str = "agy",
) -> str | None:
    for conv in list_conversations(agy_bin=agy_bin):
        if conv["id"] not in before_ids:
            save_conversation_id(state_base, role, conv["id"])
            return conv["id"]
    return None


def resolve_conversation(
    proj: dict[str, Any], role: str, agy_bin: str = "agy", state_base: pathlib.Path | None = None,
) -> dict[str, str] | None:
    convs = list_conversations(agy_bin=agy_bin)
    proj_keys = _project_aliases(proj)
    role_key = role.strip().lower()
    role_keys = set(ROLE_ALIASES.get(role_key, (role_key,)))
    for conv in convs:
        tm = _TITLE_RE.match(conv["title"].lower())
        if tm and tm.group(1).strip() in proj_keys and tm.group(2).strip() in role_keys:
            return conv
    saved_id = _load_map(state_base).get(role_key)
    return next((c for c in convs if c["id"] == saved_id), None) if saved_id else None


def _busy(proj: dict[str, Any], role: str, msg: str) -> dict[str, Any]:
    return {"status": "BUSY", "project": proj["id"], "role": role, "summary": msg, "ref": None, "receipt": f"[⏳ BUSY | {proj['id']}:{role}] {msg}"}


def pick_conversation(
    proj: dict[str, Any], role: str, agy_bin: str, conversation_id: str | None,
    new_session: bool, state_base: pathlib.Path | None = None,
) -> tuple[str | None, dict[str, Any] | None]:
    if new_session:
        return None, None
    if conversation_id:
        return conversation_id, None
    # Cascade biết chat nào đang dùng; tìm theo tiêu đề có thể trúng hội thoại cũ đã Wrap-up.
    current = cascade_bridge.current_session("agy", role, proj["id"])
    if current:
        if current.get("running"):
            return None, _busy(proj, role, f"Chat Cascade '{current.get('title')}' đang chạy.")
        return current.get("native_id"), None
    conv = resolve_conversation(proj, role, agy_bin=agy_bin, state_base=state_base)
    if conv and conv.get("status") not in ("idle", ""):
        return None, _busy(proj, role, f"Conversation '{conv['title']}' is {conv['status']}.")
    return (conv["id"], None) if conv else (None, None)


def needs_new_project(
    proj: dict[str, Any], agy_bin: str = "agy", state_base: pathlib.Path | None = None,
) -> bool:
    if _load_map(state_base):
        return False
    proj_keys = _project_aliases(proj)
    for conv in list_conversations(agy_bin=agy_bin):
        tm = _TITLE_RE.match(conv["title"].lower())
        if tm and tm.group(1).strip() in proj_keys:
            return False
    return True

