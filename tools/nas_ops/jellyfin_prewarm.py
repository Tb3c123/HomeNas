#!/usr/bin/env python3
"""Gentle single-threaded Jellyfin SSD image cache pre-warmer (Movies & TV Shows)."""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any

DEFAULT_URL = "http://192.168.1.204:8096"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"


def authenticate(base_url: str, user: str, password: str) -> tuple[str, str]:
    headers = {
        "Content-Type": "application/json",
        "User-Agent": UA,
        "Authorization": 'MediaBrowser Client="Prewarm", Device="NAS", DeviceId="nas-prewarm", Version="1.0"',
    }
    body = json.dumps({"Username": user, "Pw": password}).encode("utf-8")
    req = urllib.request.Request(f"{base_url}/Users/AuthenticateByName", data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data["AccessToken"]), str(data["User"]["Id"])


def fetch_items(base_url: str, uid: str, token: str, item_types: str) -> list[dict[str, Any]]:
    url = (
        f"{base_url}/Users/{uid}/Items?IncludeItemTypes={item_types}"
        "&Recursive=true&Fields=ImageTags&EnableTotalRecordCount=false"
    )
    req = urllib.request.Request(url, headers={"Authorization": f'MediaBrowser Token="{token}"', "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8")).get("Items", [])


def warm_url(url: str, token: str) -> tuple[bool, float]:
    headers = {
        "Authorization": f'MediaBrowser Token="{token}"',
        "User-Agent": UA,
        "Accept": "image/webp,image/apng,image/*,*/*;q=0.8",
    }
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as resp:
            resp.read()
            return True, (time.perf_counter() - t0) * 1000.0
    except (urllib.error.URLError, TimeoutError, OSError):
        return False, (time.perf_counter() - t0) * 1000.0


def build_targets(base_url: str, items: list[dict[str, Any]]) -> list[str]:
    urls: list[str] = []
    for item in items:
        iid = item.get("Id")
        itype = item.get("Type", "")
        tags = item.get("ImageTags") or {}
        if not iid:
            continue
        if "Primary" in tags:
            tag = tags["Primary"]
            if itype == "Episode":
                urls.append(f"{base_url}/Items/{iid}/Images/Primary?fillWidth=400&quality=90&tag={tag}")
            else:
                urls.append(f"{base_url}/Items/{iid}/Images/Primary?fillHeight=360&fillWidth=240&quality=90&tag={tag}")
        if "Logo" in tags and itype in ("Movie", "Series"):
            urls.append(f"{base_url}/Items/{iid}/Images/Logo?maxWidth=400&quality=90&tag={tags['Logo']}")
    return urls


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pre-warm Jellyfin SSD image cache")
    parser.add_argument("--url", default=os.environ.get("JELLYFIN_URL", DEFAULT_URL))
    parser.add_argument("--user", default=os.environ.get("JELLYFIN_USER", "tb3c"))
    parser.add_argument("--delay", type=float, default=0.05, help="Delay between requests (seconds)")
    args = parser.parse_args(argv)
    password = os.environ.get("JELLYFIN_PASS", "")
    if not password:
        print("ERROR: JELLYFIN_PASS env var is required.", file=sys.stderr)
        return 2
    base = args.url.rstrip("/")
    token, uid = authenticate(base, args.user, password)
    items = fetch_items(base, uid, token, "Movie,Series,Season,Episode")
    urls = build_targets(base, items)
    ok = fail = 0
    started = time.perf_counter()
    print(f"[prewarm] Found {len(items)} items -> {len(urls)} images to pre-warm on SSD /cache...", flush=True)
    for idx, url in enumerate(urls, 1):
        success, ms = warm_url(url, token)
        ok += int(success)
        fail += int(not success)
        if idx % 50 == 0 or idx == len(urls):
            print(f"[prewarm] Progress {idx}/{len(urls)} (ok={ok}, fail={fail}, last={ms:.0f}ms)", flush=True)
        if args.delay > 0:
            time.sleep(args.delay)
    print(f"[prewarm] Done in {time.perf_counter() - started:.1f}s: ok={ok}, fail={fail}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
