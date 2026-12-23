"""Kiểm tra suggest.py: chống lặp mẫu và màu, lọc theo loại việc, thư mục rỗng."""

import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from suggest import PALETTE, SNIPPET_FILE, SNIPPETS, TEMPLATES, main, read_meta, suggest


class SuggestTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)

    def _report(self, name: str, tpl: str, accent: str, mtime: int) -> None:
        path = self.dir / name
        path.write_text(f"<!doctype html>\n<!-- report-meta: tpl={tpl} accent={accent} -->\n", encoding="utf-8")
        os.utime(path, (mtime, mtime))

    def test_empty_or_missing_dir_uses_kind_default(self) -> None:
        for folder in (self.dir, self.dir / "khong-co"):
            for kind, order in TEMPLATES.items():
                result = suggest(folder, kind)
                self.assertEqual([result["template"]["id"], result["backup"]["id"]], order[:2], kind)
                self.assertEqual(result["recent"], [])

    def test_skips_previous_template_and_accent(self) -> None:
        self._report("REPORT-a.html", "before_after", PALETTE["violet"], 100)
        result = suggest(self.dir, "release")
        self.assertEqual(result["template"]["id"], "scorecard")
        self.assertNotIn("before_after", (result["template"]["id"], result["backup"]["id"]))
        self.assertNotEqual(result["accent"]["name"], "violet")

    def test_only_three_newest_count(self) -> None:
        self._report("REPORT-old.html", "timeline", PALETTE["rose"], 100)
        for i, tpl in enumerate(("story", "progress", "dashboard")):
            self._report(f"PLAN-{i}.html", tpl, PALETTE["blue"], 200 + i)
        result = suggest(self.dir, "bug")
        self.assertEqual(result["template"]["id"], "timeline")
        self.assertEqual(result["accent"]["hex"], PALETTE["rose"])
        self.assertEqual([r["file"] for r in result["recent"]], ["PLAN-2.html", "PLAN-1.html", "PLAN-0.html"])

    def test_guesses_old_report_without_meta(self) -> None:
        text = '<style>a{color:#2B7DE9}b{color:#2b7de9;background:#eeeeee}</style><ol class="steps">'
        self.assertEqual(read_meta(text), ("stages", "#2b7de9"))
        self.assertEqual(read_meta("<p>trống</p>"), (None, None))
        (self.dir / "PLAN.html").write_text(text, encoding="utf-8")
        result = suggest(self.dir, "plan")
        self.assertEqual(result["template"]["id"], "decision")
        self.assertNotEqual(result["accent"]["name"], "blue")

    def test_every_snippet_exists(self) -> None:
        text = SNIPPET_FILE.read_text(encoding="utf-8")
        for name in {n for names in SNIPPETS.values() for n in names}:
            self.assertIn(f"\n## {name}\n", text)

    def test_cli_json(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["--dir", str(self.dir), "--kind", "perf", "--json"]), 0)
        self.assertEqual(json.loads(out.getvalue())["template"]["id"], "dashboard")


if __name__ == "__main__":
    unittest.main()
