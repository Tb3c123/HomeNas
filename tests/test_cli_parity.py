"""Ba CLI phải nhận cùng một hướng dẫn và cùng một cách đọc qBittorrent."""

import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

from tools.media_ops.inspector_cli import summarize_downloads

SHARED = pathlib.Path(__file__).resolve().parents[1] / "shared"


class CliParityTests(unittest.TestCase):
    def test_downloads_summary(self) -> None:
        info = summarize_downloads([
            {"name": "A", "state": "downloading", "progress": 0.5, "dlspeed": 2048, "num_seeds": 3, "eta": 60},
            {"name": "B", "state": "queuedDL"},
        ])
        self.assertEqual((info["total"], info["states"]), (2, {"downloading": 1, "queuedDL": 1}))
        self.assertEqual([(t["name"], t["progress_pct"], t["speed_kib_s"]) for t in info["active"]], [("A", 50.0, 2)])
        self.assertFalse(summarize_downloads(None)["ok"])

    def test_sync_links_all_three_and_keeps_own_files(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            root = pathlib.Path(tmp)
            (root / "ws/shared/templates").mkdir(parents=True)
            src = root / "ws/shared/templates/GLOBAL_CLI_INSTRUCTIONS.md"
            shutil.copy(SHARED / "templates" / src.name, src)
            env = {"PATH": os.environ["PATH"], "HOME": tmp, "CASCADE_WORKSPACE_ROOT": str(root / "ws")}
            run = lambda: subprocess.run(["bash", str(SHARED / "tools/sync_cli_env.sh")], env=env, capture_output=True, text=True, check=False)  # noqa: E731
            for _ in range(2):
                self.assertEqual(run().returncode, 0)
            links = [root / p for p in (".claude/CLAUDE.md", ".codex/AGENTS.md", ".gemini/GEMINI.md")]
            self.assertTrue(all(p.resolve() == src.resolve() for p in links))
            links[1].unlink()
            links[1].write_text("riêng", encoding="utf-8")
            self.assertEqual(run().returncode, 1)
            self.assertEqual(links[1].read_text(encoding="utf-8"), "riêng")


if __name__ == "__main__":
    unittest.main()
