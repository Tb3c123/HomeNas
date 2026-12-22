#!/usr/bin/env python3
"""Zero-Noise Media Inspector CLI for dept-media."""

import argparse
import collections
import json
import os
import pathlib
import sys

from tools.media_ops.arr_monitor import ACTIVE_DL_STATES, fetch_qbit_torrents
from tools.media_ops.direct_fetcher import plan_or_execute_direct_fetch
from tools.media_ops.disk_balancer import ensure_mirror_structure, select_target_disk


def summarize_downloads(torrents: list[dict] | None) -> dict:
    """Tóm tắt qBittorrent, chỉ đọc. `None` là không kết nối hoặc không đăng nhập được."""
    if torrents is None:
        return {"ok": False, "error": "Không đọc được qBittorrent: kiểm tra QBIT_URL/QBIT_USER/QBIT_PASS của homenas-watchdog."}
    active = [t for t in torrents if str(t.get("state", "")).lower() in ACTIVE_DL_STATES]
    return {
        "ok": True,
        "total": len(torrents),
        "states": dict(collections.Counter(t.get("state", "?") for t in torrents)),
        "active": [{"name": t.get("name"), "state": t.get("state"), "progress_pct": round(100 * t.get("progress", 0), 1),
                    "speed_kib_s": t.get("dlspeed", 0) // 1024, "seeds": t.get("num_seeds", 0), "eta_s": t.get("eta")} for t in active],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="media-inspector", description="HomeNas Media Inspector")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("downloads", help="Tình trạng tải của qBittorrent (chỉ đọc)")
    p_init = sub.add_parser("init-mirror")
    p_init.add_argument("--disk1", default="/mnt/disk1")
    p_init.add_argument("--disk2", default="/mnt/disk2")

    p_route = sub.add_parser("route")
    p_route.add_argument("--type", required=True, choices=["movie", "tv"])
    p_route.add_argument("--category", required=True)
    p_route.add_argument("--series", default=None)
    p_route.add_argument("--disk1", default="/mnt/disk1")
    p_route.add_argument("--disk2", default="/mnt/disk2")

    p_df = sub.add_parser("direct-fetch")
    p_df.add_argument("--url", required=True)
    p_df.add_argument("--title", required=True)
    p_df.add_argument("--type", default="movie", choices=["movie", "tv"])
    p_df.add_argument("--category", default="Cinema")
    p_df.add_argument("--season", type=int, default=1)
    p_df.add_argument("--filename", default=None)
    p_df.add_argument("--disk1", default="/mnt/disk1")
    p_df.add_argument("--disk2", default="/mnt/disk2")
    p_df.add_argument("--execute", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "downloads":
        info = summarize_downloads(fetch_qbit_torrents())
        print(json.dumps(info, ensure_ascii=False, separators=(",", ":")))
        return 0 if info["ok"] else 1
    if args.cmd == "init-mirror":
        roots = [pathlib.Path(args.disk1), pathlib.Path(args.disk2)]
        skipped = [str(r) for r in roots if not os.path.ismount(r)]
        created = ensure_mirror_structure([r for r in roots if str(r) not in skipped])
        print(json.dumps({"created_count": len(created), "created": created, "skipped_unmounted": skipped}, separators=(",", ":")))
    elif args.cmd == "route":
        info = select_target_disk(
            media_type=args.type,
            category=args.category,
            series_title=args.series,
            disk1_root=pathlib.Path(args.disk1),
            disk2_root=pathlib.Path(args.disk2),
        )
        print(json.dumps(info, separators=(",", ":")))
    elif args.cmd == "direct-fetch":
        res = plan_or_execute_direct_fetch(
            url=args.url,
            title=args.title,
            media_type=args.type,
            category=args.category,
            season=args.season,
            filename=args.filename,
            disk1_root=pathlib.Path(args.disk1),
            disk2_root=pathlib.Path(args.disk2),
            execute=args.execute,
        )
        print(json.dumps(res, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
