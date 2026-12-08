"""Unit tests for repo-wide SKILL.md audit (stray skill detection + SkillEvaluator Tier 1 hook)."""

import pathlib
import stat
import tempfile
import unittest

from shared.tools.guardrails.skill_audit import audit_skills_tree


class SkillAuditTests(unittest.TestCase):
    def test_detects_stray_skill_outside_skills_dir_and_runs_evaluator(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            root = pathlib.Path(tmp)
            good = root / "skills" / "dept-dev" / "good-skill" / "SKILL.md"
            good.parent.mkdir(parents=True)
            good.write_text("---\nname: good-skill\ndescription: ok\n---\n", encoding="utf-8")

            stray = root / ".agents" / "rogue-skill" / "SKILL.md"
            stray.parent.mkdir(parents=True)
            stray.write_text("---\nname: rogue-skill\ndescription: stray\n---\n", encoding="utf-8")

            fake_eval = root / "fake_skilleval.py"
            fake_eval.write_text(
                "#!/usr/bin/env python3\nimport sys\n"
                "if 'rogue-skill' in sys.argv[2]:\n    print('SEC001'); sys.exit(1)\n",
                encoding="utf-8",
            )
            fake_eval.chmod(fake_eval.stat().st_mode | stat.S_IEXEC)

            res = audit_skills_tree(root, run_evaluator=True, evaluator_bin=str(fake_eval))
            self.assertEqual(res["total"], 2)
            self.assertTrue(res["evaluator_used"])
            self.assertEqual(len(res["stray"]), 1)
            self.assertIn("rogue-skill", res["stray"][0])
            self.assertTrue(any("SkillEvaluator Tier 1 failed" in e for e in res["errors"]))

    def test_clean_repo_passes_without_evaluator(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            root = pathlib.Path(tmp)
            good = root / "skills" / "good" / "SKILL.md"
            good.parent.mkdir(parents=True)
            good.write_text("---\nname: good\ndescription: ok\n---\n", encoding="utf-8")

            res = audit_skills_tree(root, run_evaluator=True, evaluator_bin="/nonexistent-skilleval")
            self.assertEqual(res["total"], 1)
            self.assertFalse(res["evaluator_used"])
            self.assertEqual(res["errors"], [])


if __name__ == "__main__":
    unittest.main()
