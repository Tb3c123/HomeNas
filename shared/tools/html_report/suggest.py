#!/usr/bin/env python3
"""Gợi ý mẫu, màu và snippet khác 3 báo cáo gần nhất. Dùng: suggest.py --dir .ai --kind release [--json]"""

import argparse
import colorsys
import json
import pathlib
import re
import sys

INDEX = pathlib.Path(__file__).resolve().parents[2] / "templates" / "html_report" / "INDEX.json"
SNIPPET_FILE = INDEX.parent / "snippets" / "charts.md"
RECENT, NEAR_HUE = 3, 28
META = re.compile(r"<!--\s*report-meta:\s*tpl=([\w-]+)\s+accent=(#[0-9a-fA-F]{6})\b")
HEX = re.compile(r"#[0-9a-fA-F]{6}\b")
PALETTE = {"teal": "#0d9488", "violet": "#7c3aed", "rose": "#e11d48", "amber": "#d97706", "blue": "#2563eb", "green": "#15803d", "magenta": "#c026d3"}
# Thứ tự ưu tiên theo loại việc; đủ dài để vẫn còn 2 mẫu sau khi loại 3 mẫu vừa dùng.
TEMPLATES = {
    "release": ["before_after", "scorecard", "progress", "dashboard", "story"],
    "bug": ["timeline", "story", "before_after", "scorecard", "progress"],
    "plan": ["stages", "decision", "before_after", "progress", "story"],
    "audit": ["scorecard", "dashboard", "story", "decision", "timeline"],
    "perf": ["dashboard", "before_after", "scorecard", "progress", "story"],
    "general": ["progress", "story", "decision", "dashboard", "before_after"],
}
SNIPPETS = {"release": ["compare", "bar"], "bug": ["timeline", "compare"], "plan": ["timeline", "donut"],
            "audit": ["bar", "donut"], "perf": ["sparkline", "bar"], "general": ["donut", "sparkline"]}
# Dấu hiệu đoán mẫu của báo cáo cũ chưa có report-meta; xét theo thứ tự.
CLUES = [("stages", r'class="steps"'), ("dashboard", r"class=\"(?:kpi|donut)\b"), ("timeline", r"class=\"(?:tl|timeline)\b"),
         ("scorecard", r"class=\"(?:score|meter)\b"), ("before_after", r"class=\"(?:ba|cmp|pair)\b")]


def _hue(color: str) -> float | None:
    """Góc màu (độ); None nếu gần xám, quá tối hoặc quá nhạt nên không phải accent."""
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, lightness, s = colorsys.rgb_to_hls(r, g, b)
    return h * 360 if s >= 0.45 and 0.2 <= lightness <= 0.75 else None


def _near(a: str, b: str) -> bool:
    x, y = _hue(a), _hue(b)
    return x is not None and y is not None and min(abs(x - y), 360 - abs(x - y)) <= NEAR_HUE


def read_meta(text: str) -> tuple[str | None, str | None]:
    """(tpl, accent) từ comment đầu tệp; thiếu thì đoán qua class và màu đậm xuất hiện nhiều nhất."""
    found = META.search(text[:2000])
    if found:
        return found[1], found[2].lower()
    tpl = next((name for name, rx in CLUES if re.search(rx, text)), None)
    colors = [c.lower() for c in HEX.findall(text) if _hue(c) is not None]
    return tpl, max(colors, key=colors.count) if colors else None


def recent(folder: pathlib.Path) -> list[dict]:
    files = [p for pattern in ("REPORT*.html", "PLAN*.html") for p in folder.glob(pattern) if p.is_file()]
    newest = sorted(files, key=lambda p: (p.stat().st_mtime, p.name), reverse=True)[:RECENT]
    rows = []
    for path in newest:
        tpl, accent = read_meta(path.read_text(encoding="utf-8", errors="replace"))
        rows.append({"file": path.name, "tpl": tpl, "accent": accent})
    return rows


def suggest(folder: pathlib.Path, kind: str, index: pathlib.Path = INDEX) -> dict:
    rows = recent(folder)
    library = {r["id"]: r for r in json.loads(index.read_text(encoding="utf-8"))["templates"]}
    used_tpl = {r["tpl"] for r in rows if r["tpl"]}
    used_color = [r["accent"] for r in rows if r["accent"]]
    order = dict.fromkeys([*TEMPLATES[kind], *library])
    main, backup = [t for t in order if t in library and t not in used_tpl][:2]
    free = [(n, c) for n, c in PALETTE.items() if not any(_near(c, u) for u in used_color)]
    # Ưu tiên màu sẵn có của mẫu chính; 3 màu đã dùng không thể phủ hết 7 màu cách nhau xa.
    own = META.search((index.parent / library[main]["file"]).read_text(encoding="utf-8")[:2000])
    name, color = next(((n, c) for n, c in free if own and c == own[2].lower()), free[0] if free else next(iter(PALETTE.items())))
    path = {t: str(index.parent / library[t]["file"]) for t in (main, backup)}
    return {"kind": kind, "template": {"id": main, "path": path[main]}, "backup": {"id": backup, "path": path[backup]},
            "accent": {"name": name, "hex": color}, "snippets": SNIPPETS[kind], "snippet_file": str(SNIPPET_FILE),
            "meta": f"<!-- report-meta: tpl={main} accent={color} -->", "recent": rows}


def render(result: dict) -> str:
    seen = [f"{r['file']} ({r['tpl'] or '?'}, {r['accent'] or '?'})" for r in result["recent"]]
    return "\n".join([
        f"Vừa dùng: {'; '.join(seen) or 'chưa có báo cáo nào'}",
        f"Mẫu chính: {result['template']['id']} → {result['template']['path']}",
        f"Dự phòng: {result['backup']['id']} → {result['backup']['path']}",
        f"Màu accent: {result['accent']['name']} {result['accent']['hex']}",
        f"Snippet: {', '.join(result['snippets'])} (mục cùng tên trong {result['snippet_file']})",
        f"Gắn đầu tệp: {result['meta']}",
    ])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=pathlib.Path, required=True)
    parser.add_argument("--kind", choices=sorted(TEMPLATES), default="general")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = suggest(args.dir, args.kind)
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else render(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
