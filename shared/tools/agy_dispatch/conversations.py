"""Resolve existing Antigravity UI conversations via `agy conversations list`."""

import pathlib
import re
import subprocess
from typing import Any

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
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if proc.returncode != 0:
        return []
    return parse_conversations_list(proc.stdout or "")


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


def resolve_conversation(
    proj: dict[str, Any], role: str, agy_bin: str = "agy"
) -> dict[str, str] | None:
    proj_keys = _project_aliases(proj)
    role_key = role.strip().lower()
    role_keys = set(ROLE_ALIASES.get(role_key, (role_key,)))
    for conv in list_conversations(agy_bin=agy_bin):
        tm = _TITLE_RE.match(conv["title"].lower())
        if tm and tm.group(1).strip() in proj_keys and tm.group(2).strip() in role_keys:
            return conv
    return None


def pick_conversation(
    proj: dict[str, Any], role: str, agy_bin: str, conversation_id: str | None, new_session: bool,
) -> tuple[str | None, dict[str, Any] | None]:
    if new_session:
        return None, None
    if conversation_id:
        return conversation_id, None
    conv = resolve_conversation(proj, role, agy_bin=agy_bin)
    if conv and conv.get("status") not in ("idle", ""):
        msg = f"Conversation '{conv['title']}' is {conv['status']}."
        return None, {"status": "BUSY", "project": proj["id"], "role": role, "summary": msg, "ref": None, "receipt": f"[⏳ BUSY | {proj['id']}:{role}] {msg}"}
    return (conv["id"], None) if conv else (None, None)
