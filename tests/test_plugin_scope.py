"""Unit tests for project.yaml plugins parsing and temporary_plugins scoping in agy_dispatch."""

import pathlib
import stat
import tempfile
import unittest
from unittest.mock import patch

from shared.tools.cli_dispatch import cascade_bridge, dispatch_call
from shared.tools.project_loader.loader import load_project_manifest


class PluginScopeTests(unittest.TestCase):
    def setUp(self) -> None:
        patch.object(cascade_bridge, "should_use_cascade", return_value=False).start()
        self.addCleanup(patch.stopall)

    def test_dispatch_temporarily_enables_and_disables_project_plugins(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            ws = pathlib.Path(tmp)
            pdir = ws / "MatrixLab"
            pdir.mkdir(parents=True)
            (pdir / "project.yaml").write_text(
                'project:\n  id: matrixlab\n  name: "MatrixLab"\n  kanboard_project_id: 3\n'
                '  plugins: ["mcp-playwright", "mcp-github"]\n',
                encoding="utf-8",
            )
            manifest = load_project_manifest(pdir / "project.yaml")
            self.assertEqual(manifest["plugins"], ["mcp-playwright", "mcp-github"])

            log_file = ws / "plugin_events.log"
            fake_agy = ws / "fake_plugin_agy.py"
            fake_agy.write_text(
                "#!/usr/bin/env python3\nimport json, pathlib, sys\n"
                f"log = pathlib.Path({str(log_file)!r})\n"
                "def rec(msg):\n    log.write_text((log.read_text() if log.exists() else '') + msg + '\\n')\n"
                "if sys.argv[1:3] == ['conversations', 'list']:\n    sys.exit(0)\n"
                "if sys.argv[1:4] == ['plugin', 'list', '--json']:\n"
                "    print(json.dumps([{'name': 'mcp-github', 'enabled': True}])); sys.exit(0)\n"
                "if sys.argv[1:3] == ['plugin', 'enable']:\n"
                "    rec('ENABLE:' + sys.argv[3]); sys.exit(0)\n"
                "if sys.argv[1:3] == ['plugin', 'disable']:\n"
                "    rec('DISABLE:' + sys.argv[3]); sys.exit(0)\n"
                "rec('RUN')\nprint('OK')\n",
                encoding="utf-8",
            )
            fake_agy.chmod(fake_agy.stat().st_mode | stat.S_IEXEC)

            res = dispatch_call("matrixlab", "lead", "Check UI", workspace_root=ws, agy_bin=str(fake_agy))
            self.assertEqual(res["status"], "DONE")
            events = log_file.read_text(encoding="utf-8").splitlines()
            self.assertEqual(events, ["ENABLE:mcp-playwright", "RUN", "DISABLE:mcp-playwright"])


if __name__ == "__main__":
    unittest.main()
