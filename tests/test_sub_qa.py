"""Unit tests for skills/dept-media/subtitle-localization/scripts/check_sub_qa.py."""

import importlib.util
import pathlib
import tempfile
import unittest

SCRIPT = (
    pathlib.Path(__file__).resolve().parents[1]
    / "skills"
    / "dept-media"
    / "subtitle-localization"
    / "scripts"
    / "check_sub_qa.py"
)


def _load_mod():
    spec = importlib.util.spec_from_file_location("check_sub_qa", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SubQaTests(unittest.TestCase):
    def test_valid_srt_passes_zero_issues(self) -> None:
        mod = _load_mod()
        srt = (
            "1\n00:00:01,000 --> 00:00:04,000\nChào bạn, hôm nay thế nào?\n\n"
            "2\n00:00:04,500 --> 00:00:07,500\nTôi ổn.\nCảm ơn bạn đã hỏi thăm.\n"
        )
        cues = mod.parse_srt(srt)
        self.assertEqual(len(cues), 2)
        self.assertEqual(mod.check_cues(cues), [])

    def test_detects_cps_line_len_lines_duration_and_order(self) -> None:
        mod = _load_mod()
        srt = (
            "1\n00:00:01,000 --> 00:00:01,500\nCâu này cực kỳ dài để kiểm tra tốc độ đọc và giới hạn ký tự trên một dòng\n"
            "Dòng 2\nDòng 3\n\n"
            "2\n00:00:01,200 --> 00:00:09,000\n<i>OK</i>\n"
        )
        issues = mod.check_cues(mod.parse_srt(srt))
        codes = {i["code"] for i in issues}
        self.assertTrue({"CPS_HIGH", "LINE_TOO_LONG", "TOO_MANY_LINES", "BAD_DURATION", "TIME_ORDER"}.issubset(codes))

    def test_cli_exit_codes(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            p = pathlib.Path(tmp) / "ok.srt"
            p.write_text("1\n00:00:01,000 --> 00:00:03,000\nXin chào.\n", encoding="utf-8")
            self.assertEqual(mod.main([str(p), "--json"]), 0)
            p_bad = pathlib.Path(tmp) / "bad.srt"
            p_bad.write_text("1\n00:00:01,000 --> 00:00:01,200\nRất dài rất nhanh để vượt ngưỡng CPS\n", encoding="utf-8")
            self.assertEqual(mod.main([str(p_bad)]), 1)


if __name__ == "__main__":
    unittest.main()
