#!/usr/bin/env python3
"""Thư viện mẫu báo cáo HTML: list | add | sync. Mẫu qua kiểm tra tự động là được nhận, không chờ duyệt tay."""

import argparse
import datetime
import difflib
import hashlib
import json
import os
import pathlib
import re
import sys
import urllib.request
from collections.abc import Callable

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
from shared.tools.html_report.check import check, structure

LIB = pathlib.Path(__file__).resolve().parents[2] / "templates" / "html_report"
CACHE = pathlib.Path(os.environ.get("HTML_REPORT_CACHE") or "/mnt/disk1/Workspace/.cache/html_report")
LICENSES = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "CC0-1.0"}
MAX_SIMILAR, MAX_LINES = 0.9, 150
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def _load(path: pathlib.Path, key: str) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))[key] if path.is_file() else []


def _save(path: pathlib.Path, key: str, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({key: rows}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def entries(lib: pathlib.Path = LIB, cache: pathlib.Path = CACHE) -> list[dict]:
    """Gộp mẫu tự viết (trong Git) và mẫu ngoài (trong cache, không commit)."""
    rows = [{**r, "path": str(root / r["file"])} for root in (lib, cache) for r in _load(root / "INDEX.json", "templates")]
    return [r for r in rows if pathlib.Path(r["path"]).is_file()]


def add(src: pathlib.Path, tid: str, kind: str, use_when: str, lib: pathlib.Path = LIB, replace: bool = False) -> list[str]:
    """Nhận một báo cáo làm mẫu. Trả về lý do từ chối; rỗng là đã thêm."""
    text = src.read_text(encoding="utf-8")
    errors = check(text, publish=True)
    rows = _load(lib / "INDEX.json", "templates")
    if not SLUG.fullmatch(tid):
        errors.append("id chỉ gồm chữ thường, số và dấu gạch nối")
    if len(text.splitlines()) > MAX_LINES:
        errors.append(f"mẫu tối đa {MAX_LINES} dòng")
    if any(r["id"] == tid for r in rows) and not replace:
        errors.append(f"đã có mẫu '{tid}'; thêm --replace nếu muốn thay")
    shape = structure(text)
    for r in rows:
        other = structure((lib / r["file"]).read_text(encoding="utf-8")) if r["id"] != tid else []
        ratio = difflib.SequenceMatcher(None, shape, other, autojunk=False).ratio()
        if ratio > MAX_SIMILAR:
            errors.append(f"bố cục giống mẫu '{r['id']}' tới {ratio:.0%}: dùng lại mẫu đó, không cần thêm")
    if errors:
        return errors
    dest = lib / "own" / f"{tid}.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")
    row = {"id": tid, "kind": kind, "use_when": use_when, "file": f"own/{tid}.html", "added": datetime.date.today().isoformat()}
    _save(lib / "INDEX.json", "templates", sorted([r for r in rows if r["id"] != tid] + [row], key=lambda r: r["id"]))
    return []


def _get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=20) as resp:
        return resp.read(300_000).decode("utf-8")


def clean_css(css: str) -> str:
    """Bỏ chú thích, font và mọi thứ tải từ mạng; chặn CSS thoát khỏi thẻ <style>."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    css = re.sub(r"@import[^;]*;|@font-face\s*\{[^}]*\}", "", css, flags=re.IGNORECASE)
    css = re.sub(r"[\w-]+\s*:[^;{}]*url\(\s*['\"]?(?!data:|#)[^;{}]*;?", "", css, flags=re.IGNORECASE)
    return css.replace("<", "").strip()


def sync(lib: pathlib.Path = LIB, cache: pathlib.Path = CACHE, getter: Callable[[str], str] = _get) -> list[dict]:
    """Tải phong cách CSS ngoài, ghép vào trang mẫu chung. Nguồn lỗi thì giữ bản đang có."""
    sample = (lib / "sample.html").read_text(encoding="utf-8")
    kept, report = {r["id"]: r for r in _load(cache / "INDEX.json", "templates")}, []
    sources = _load(lib / "SOURCES.json", "sources")
    for s in sources:
        sid, errors, digest = s["id"], [], ""
        if not SLUG.fullmatch(sid) or s["license"] not in LICENSES or not s["css"].startswith("https://"):
            errors = ["id, license hoặc URL không hợp lệ"]
        else:
            try:
                raw = getter(s["css"])
                digest = hashlib.sha256((raw + sample).encode()).hexdigest()
                page = sample.replace("/*CSS*/", clean_css(raw)).replace("{{name}}", s["name"])
                errors = check(page)
            except (OSError, ValueError) as exc:
                errors = [str(exc)]
        if errors:
            report.append({"id": sid, "status": "LỖI", "detail": "; ".join(errors)})
            continue
        old = kept.get(sid, {}).get("sha256")
        report.append({"id": sid, "status": "KHÔNG ĐỔI" if old == digest else "CẬP NHẬT" if old else "MỚI"})
        dest = cache / "external" / f"{sid}.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page, encoding="utf-8")
        kept[sid] = {"id": sid, "kind": "style", "use_when": s["use_when"], "file": f"external/{sid}.html", "source": s["home"], "license": s["license"], "sha256": digest}
    wanted = {s["id"] for s in sources}
    _save(cache / "INDEX.json", "templates", [r for i, r in sorted(kept.items()) if i in wanted])
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="html-report", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    sub.add_parser("sync")
    p = sub.add_parser("add")
    p.add_argument("file", type=pathlib.Path)
    for opt in ("--id", "--kind", "--use-when"):
        p.add_argument(opt, required=True)
    p.add_argument("--replace", action="store_true")
    a = parser.parse_args(argv)
    if a.cmd == "add":
        errors = add(a.file, a.id, a.kind, a.use_when, replace=a.replace)
        print(f"TỪ CHỐI {a.id}" if errors else f"ĐÃ THÊM {a.id}", *(f"  - {e}" for e in errors), sep="\n")
        return 1 if errors else 0
    rows = sync() if a.cmd == "sync" else entries()
    for r in rows:
        print(" | ".join(str(r[k]) for k in ("id", "kind", "use_when", "path", "status", "detail") if k in r))
    return 1 if any(r.get("status") == "LỖI" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
