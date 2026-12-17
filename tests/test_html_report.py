"""Kiểm tra thư viện mẫu báo cáo HTML: bộ kiểm tra, thêm mẫu và đồng bộ nguồn ngoài."""

import json
import pathlib
import shutil
import tempfile
import unittest

from shared.tools.html_report.check import check
from shared.tools.html_report.library import LIB, add, clean_css, entries, sync

GOOD = (LIB / "own" / "decision.html").read_text(encoding="utf-8")


class HtmlReportTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.lib, self.cache = self.root / "lib", self.root / "cache"
        shutil.copytree(LIB, self.lib)

    def _file(self, text: str) -> pathlib.Path:
        path = self.root / "new.html"
        path.write_text(text, encoding="utf-8")
        return path

    def test_shipped_templates_pass(self) -> None:
        rows = json.loads((LIB / "INDEX.json").read_text(encoding="utf-8"))["templates"]
        self.assertEqual({r["file"] for r in rows}, {f"own/{p.name}" for p in (LIB / "own").glob("*.html")})
        for row in rows:
            text = (LIB / row["file"]).read_text(encoding="utf-8")
            self.assertEqual(check(text, publish=True), [], row["id"])
            self.assertLessEqual(len(text.splitlines()), 150)

    def test_rejects_what_breaks_in_the_sandbox(self) -> None:
        for bad in ('<script src="https://x.test/a.js"></script>', '<img src="http://x.test/a.png">', "<style>a{background:url(//x.test/a)}</style>",
                    "<script>localStorage.setItem('a', 1)</script>", '<p onclick="fetch(\'/api\')">a</p>', '<a href="#muc">a</a>'):
            self.assertEqual(len(check(GOOD.replace("</main>", bad + "</main>"))), 1, bad)
        self.assertTrue(check("<p>trống</p>"))
        self.assertEqual(check(GOOD.replace("</main>", '<a href="https://x.test">a</a></main>')), [])

    def test_private_data_only_blocks_publishing(self) -> None:
        for secret in ("a@b.vn", "10.0.0.5", "/mnt/disk1/x"):
            text = GOOD.replace("</main>", f"<p>{secret}</p></main>")
            self.assertEqual(check(text), [])
            self.assertEqual(len(check(text, publish=True)), 1, secret)

    def test_add_accepts_new_layout_and_refuses_lookalikes(self) -> None:
        self.assertIn("bố cục giống", add(self._file(GOOD), "copy", "k", "u", lib=self.lib)[0])
        self.assertIn("đã có mẫu", add(self._file(GOOD), "decision", "k", "u", lib=self.lib)[0])
        self.assertTrue(add(self._file(GOOD), "../thoat", "k", "u", lib=self.lib))
        head = GOOD.split("<main>")[0]
        fresh = head + "<h1>Mới</h1>" + "<section class='x'><h2>a</h2><dl><dt>b</dt><dd>c</dd></dl></section>" * 9 + "</body></html>"
        self.assertEqual(add(self._file(fresh), "fresh", "k", "u", lib=self.lib), [])
        self.assertIn("fresh", {r["id"] for r in entries(self.lib, self.cache)})

    def test_sync_cleans_css_and_keeps_old_copy_on_failure(self) -> None:
        css = "@import 'x.css';@font-face{src:url(a.woff)}/* c */p{color:red;background:url(http://x.test/a)}</style><script>1</script>@media (prefers-color-scheme: dark){p{color:blue}}"
        self.assertNotRegex(clean_css(css), r"url\(|@import|@font-face|<")
        self.assertEqual({r["status"] for r in sync(self.lib, self.cache, lambda _: css)}, {"MỚI"})
        self.assertEqual({r["status"] for r in sync(self.lib, self.cache, lambda _: css)}, {"KHÔNG ĐỔI"})
        self.assertEqual({r["status"] for r in sync(self.lib, self.cache, lambda _: css + "b{top:0}")}, {"CẬP NHẬT"})

        def offline(_: str) -> str:
            raise OSError("mất mạng")

        self.assertEqual({r["status"] for r in sync(self.lib, self.cache, offline)}, {"LỖI"})
        self.assertIn("tufte", {r["id"] for r in entries(self.lib, self.cache)})

    def test_sync_refuses_unlisted_license(self) -> None:
        src = self.lib / "SOURCES.json"
        src.write_text(src.read_text(encoding="utf-8").replace('"MIT"', '"GPL-3.0"'), encoding="utf-8")
        self.assertEqual({r["status"] for r in sync(self.lib, self.cache, lambda _: "")}, {"LỖI"})


if __name__ == "__main__":
    unittest.main()
