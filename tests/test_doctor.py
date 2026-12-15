"""Unit tests for HomeNas 0-token harness doctor."""

import pathlib
import stat
import tempfile
import unittest
from unittest.mock import patch

from shared.tools.project_loader.doctor import run_doctor


class DoctorTests(unittest.TestCase):
    def test_doctor_detects_heavy_global_plugin_and_missing_shared_link(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            ws = pathlib.Path(tmp)
            repo = ws / "HomeNas"
            (repo / "skills" / "director").mkdir(parents=True)
            (repo / "skills" / "director" / "SKILL.md").write_text("---\nname: d\ndescription: x\n---\n", encoding="utf-8")

            fake_agy = ws / "fake_agy.py"
            fake_agy.write_text(
                "#!/usr/bin/env python3\nimport json, sys\n"
                "if sys.argv[1:4] == ['plugin', 'list', '--json']:\n"
                "    print(json.dumps([{'name': 'science', 'enabled': True}])); sys.exit(0)\n",
                encoding="utf-8",
            )
            fake_agy.chmod(fake_agy.stat().st_mode | stat.S_IEXEC)

            res = run_doctor(repo, ws, agy_bin=str(fake_agy), check_docker=False)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["warnings"])
            self.assertIn("science", joined)
            self.assertIn("Missing shared link", joined)

    def test_doctor_passes_clean_workspace_and_shared_link(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            ws = pathlib.Path(tmp)
            repo = ws / "HomeNas"
            (repo / "skills" / "director").mkdir(parents=True)
            (repo / "skills" / "director" / "SKILL.md").write_text("---\nname: d\ndescription: x\n---\n", encoding="utf-8")
            cat = ws / "shared" / "dev_skills" / "CATALOG.md"
            cat.parent.mkdir(parents=True)
            cat.write_text("# Catalog\n", encoding="utf-8")

            fake_home = ws / "home"
            fake_home.mkdir()
            with patch("pathlib.Path.home", return_value=fake_home):
                res = run_doctor(repo, ws, agy_bin="/nonexistent-agy", check_docker=False)
            names = {c["name"]: c["status"] for c in res["checks"]}
            self.assertEqual(names["workspace_shared_link"], "OK")
            self.assertEqual(names["stray_skills_audit"], "OK")
            self.assertEqual(names["global_plugins_hygiene"], "OK")
            self.assertEqual(names["cli_storage_footprint"], "OK")
            self.assertEqual(names["cli_contracts_freshness"], "OK")


if __name__ == "__main__":
    unittest.main()
