"""Unit tests for Multi-CLI adapters (agy | claude | codex) and 429 auto-failover."""

import pathlib
import stat
import tempfile
import unittest

from shared.tools.agy_dispatch import dispatch_call
from shared.tools.agy_dispatch.adapters import build_backend_cmd


class MultiCliDispatchTests(unittest.TestCase):
    def test_builds_claude_and_codex_commands(self) -> None:
        c_cmd = build_backend_cmd("claude", "claude", "OmniChat", "lead", "t1", "Hi", conversation_id="s1")
        self.assertEqual(c_cmd[:4], ["claude", "-p", "--resume", "s1"])

        x_new = build_backend_cmd("codex", "codex", "OmniChat", "lead", "t1", "Hi")
        self.assertEqual(x_new[:3], ["codex", "exec", "--sandbox"])
        self.assertEqual(x_new[3], "workspace-write")

        x_res = build_backend_cmd("codex", "codex", "OmniChat", "lead", "t1", "Hi", conversation_id="cx1")
        self.assertEqual(x_res[:4], ["codex", "exec", "resume", "cx1"])

    def test_auto_backend_fails_over_from_429_agy_to_claude(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            ws = pathlib.Path(tmp)
            pdir = ws / "OmniChat"
            pdir.mkdir(parents=True)
            (pdir / "project.yaml").write_text('project:\n  id: omnichat\n  name: "OmniChat"\n  kanboard_project_id: 6\n', encoding="utf-8")

            fake_agy = ws / "fake_agy.py"
            fake_agy.write_text("#!/usr/bin/env python3\nimport sys\nsys.stderr.write('429 RESOURCE_EXHAUSTED\\n'); sys.exit(1)\n", encoding="utf-8")
            fake_claude = ws / "fake_claude.py"
            fake_claude.write_text("#!/usr/bin/env python3\nprint('OK from claude')\n", encoding="utf-8")
            for f in (fake_agy, fake_claude):
                f.chmod(f.stat().st_mode | stat.S_IEXEC)

            res = dispatch_call(
                "omnichat", "lead", "Review", workspace_root=ws, backend="auto",
                backend_bins={"agy": str(fake_agy), "claude": str(fake_claude), "codex": "/nonexistent"},
            )
            self.assertEqual(res["status"], "DONE")
            self.assertEqual(res["backend"], "claude")
            self.assertIn("OK from claude", res["summary"])

    def test_new_project_flag_only_on_first_agy_dispatch(self) -> None:
        first = build_backend_cmd("agy", "agy", "OmniChat", "lead", "t1", "Hi", new_project=True)
        self.assertIn("--new-project", first)
        self.assertNotIn("--project", first)

        follow = build_backend_cmd("agy", "agy", "OmniChat", "lead", "t2", "Hi", new_project=False)
        self.assertIn("--project", follow)
        self.assertNotIn("--new-project", follow)


if __name__ == "__main__":
    unittest.main()
