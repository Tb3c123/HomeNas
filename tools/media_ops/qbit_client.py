"""qBittorrent WebUI helpers dùng chung (đăng nhập cookie, đọc danh sách torrent, gọi POST)."""

import http.cookiejar
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


def _login(base: str, user: str | None, password: str | None, timeout: int) -> urllib.request.OpenerDirector:
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    u, p = (user if user is not None else os.environ.get("QBIT_USER", "admin")), (password if password is not None else os.environ.get("QBIT_PASS", ""))
    if p and p != "replace_with_qbit_password":
        opener.open(urllib.request.Request(f"{base}/api/v2/auth/login", data=urllib.parse.urlencode({"username": u, "password": p}).encode()), timeout=timeout)
    return opener


def fetch_qbit_torrents(qbit_url: str | None = None, user: str | None = None, password: str | None = None, timeout: int = 4) -> list[dict[str, Any]] | None:
    base = (qbit_url or os.environ.get("QBIT_URL", "")).rstrip("/")
    if not base:
        return None
    try:
        with _login(base, user, password, timeout).open(urllib.request.Request(f"{base}/api/v2/torrents/info"), timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return None


def qbit_post(calls: list[tuple[str, dict[str, str]]], qbit_url: str | None = None, timeout: int = 4) -> bool:
    base = (qbit_url or os.environ.get("QBIT_URL", "")).rstrip("/")
    if not base:
        return False
    try:
        opener, status = _login(base, None, None, timeout), 0
        for path, payload in calls:
            with opener.open(urllib.request.Request(f"{base}{path}", data=urllib.parse.urlencode(payload).encode()), timeout=timeout) as r:
                status = r.status
        return status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False
