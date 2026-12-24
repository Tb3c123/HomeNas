#!/usr/bin/env python3
"""Kiểm tra một báo cáo HTML chạy được trong iframe sandbox của Cascade. Dùng: check.py <tệp> [--publish]"""

import pathlib
import re
import sys
from html.parser import HTMLParser

MAX_BYTES, MAX_LINES = 200_000, 1500  # Cascade cắt tệp ở 256 KB / 1500 dòng
FETCHING = {"script": "src", "link": "href", "img": "src", "iframe": "src", "source": "src", "video": "src", "audio": "src", "image": "href", "use": "href"}
BLOCKED_JS = re.compile(r"\b(localStorage|sessionStorage|indexedDB|XMLHttpRequest|WebSocket|EventSource|sendBeacon|fetch\s*\(|document\.cookie|import\s*\()")
CSS_FETCH = re.compile(r"@import|url\(\s*['\"]?(?!data:|#)", re.IGNORECASE)
PRIVATE = {
    "địa chỉ email": re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", re.IGNORECASE),
    "địa chỉ IP": re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    "đường dẫn của máy": re.compile(r"/(?:mnt|DATA|home|root|Users)/\w"),
    "khóa bí mật": re.compile(r"\b(?:sk-|ghp_|github_pat_|AIza|AKIA)[\w-]{10,}"),
}


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.errors: list[str] = []
        self.tags: list[str] = []
        self.code: list[str] = []
        self.lang = self.viewport = False
        self._raw = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: v or "" for k, v in attrs}
        self.tags.append(f"{tag}.{a.get('class', '')}")
        self._raw = tag if tag in ("script", "style") else ""
        self.lang = self.lang or (tag == "html" and bool(a.get("lang")))
        self.viewport = self.viewport or (tag == "meta" and a.get("name") == "viewport")
        target = a.get(FETCHING.get(tag, ""), "")
        local_img = (
            tag == "img" and target and "://" not in target
            and not target.startswith(("/", ".."))
            and target.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"))
        )
        if target and not target.startswith(("data:", "#")) and not local_img:
            self.errors.append(f"<{tag}> tải tệp ngoài: {target[:80]}")
        if tag == "a" and a.get("href", "").startswith("#"):
            self.errors.append("liên kết '#...' không chạy trong iframe srcdoc; dùng nút gọi scrollIntoView()")
        self.code += [v for k, v in a.items() if k == "style" or k.startswith("on")]

    def handle_data(self, data: str) -> None:
        if self._raw:
            self.code.append(data)

    def handle_endtag(self, tag: str) -> None:
        self._raw = ""


def structure(text: str) -> list[str]:
    """Chuỗi thẻ và class, dùng để so hai mẫu có giống bố cục không."""
    page = _Page()
    page.feed(text)
    return page.tags


def check(text: str, publish: bool = False) -> list[str]:
    """Trả về danh sách lỗi; rỗng là đạt. `publish`: thêm kiểm tra dữ liệu riêng vì HomeNas là repo công khai."""
    page = _Page()
    page.feed(text)
    code = "\n".join(page.code)
    errors = list(dict.fromkeys(page.errors))
    names = [t.split(".", 1)[0] for t in page.tags]
    if len(text.encode()) > MAX_BYTES or len(text.splitlines()) > MAX_LINES:
        errors.append(f"quá dài: tối đa {MAX_BYTES // 1000} KB và {MAX_LINES} dòng")
    if CSS_FETCH.search(code):
        errors.append("CSS tải tệp ngoài (@import hoặc url)")
    errors += [f"dùng {m} (không chạy hoặc bị cấm trong sandbox)" for m in sorted(set(BLOCKED_JS.findall(code)))]
    if "prefers-color-scheme" not in code and "light-dark(" not in code:
        errors.append("thiếu chế độ sáng/tối (prefers-color-scheme hoặc light-dark())")
    for ok, msg in ((page.lang, "thiếu <html lang>"), (page.viewport, "thiếu meta viewport"), ("title" in names, "thiếu <title>"), (names.count("h1") == 1, "cần đúng một <h1>")):
        if not ok:
            errors.append(msg)
    if publish:
        errors += [f"còn {label}: thay bằng dữ liệu giả" for label, rx in PRIVATE.items() if rx.search(text)]
    return errors


def main(argv: list[str]) -> int:
    files = [a for a in argv if not a.startswith("--")]
    if not files:
        print(__doc__)
        return 2
    failed = 0
    for name in files:
        errors = check(pathlib.Path(name).read_text(encoding="utf-8"), "--publish" in argv)
        print(f"{'LỖI' if errors else 'ĐẠT'} {name}", *(f"  - {e}" for e in errors), sep="\n")
        failed += bool(errors)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
