"""Tìm torrent trong hàng đợi Radarr/Sonarr, gỡ và blocklist để tự tìm bản thay thế."""

import json
import os
import urllib.error
import urllib.request


class ArrUnverifiedError(Exception):
    """Không đọc được trọn hàng đợi Radarr/Sonarr nên chưa kết luận được torrent có thuộc về chúng hay không."""


def arr_blocklist_and_replace(torrent_hash: str, timeout: int = 6) -> str | None:
    """Trả tên dịch vụ đã gỡ torrent, hoặc None khi cả hai hàng đợi đều đọc đủ và không có torrent này."""
    target, unverified = torrent_hash.strip().upper(), []
    for label, env_u, env_k in (("Radarr", "RADARR_URL", "RADARR_API_KEY"), ("Sonarr", "SONARR_URL", "SONARR_API_KEY")):
        base, key = os.environ.get(env_u, "").rstrip("/"), os.environ.get(env_k, "")
        if not base or not key or key.startswith("replace_with_"):
            unverified.append(label)
            continue
        headers = {"X-Api-Key": key}
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{base}/api/v3/queue?page=1&pageSize=5000", headers=headers), timeout=timeout) as resp:
                queue = json.loads(resp.read().decode("utf-8"))
            records = queue["records"]
            for item in records:
                if str(item.get("downloadId") or "").strip().upper() == target and item.get("id") is not None:
                    del_url = f"{base}/api/v3/queue/{item['id']}?removeFromClient=true&blocklist=true&skipRedownload=false"
                    with urllib.request.urlopen(urllib.request.Request(del_url, headers=headers, method="DELETE"), timeout=timeout) as dresp:
                        if dresp.status in (200, 202, 204):
                            return label
                    unverified.append(label)
            if int(queue["totalRecords"]) > len(records):
                unverified.append(label)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, TypeError):
            unverified.append(label)
    if unverified:
        raise ArrUnverifiedError(", ".join(dict.fromkeys(unverified)))
    return None
