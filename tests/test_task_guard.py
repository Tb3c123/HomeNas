"""Unit tests for Paperclip-inspired atomic task lock, daily budget cap & goal ancestry."""

import pathlib
import tempfile
import unittest

from shared.tools.cli_dispatch.task_guard import (
    check_and_consume_budget,
    read_project_goal,
    task_checkout,
)


class TaskGuardTests(unittest.TestCase):
    def test_task_guard_lock_budget_and_goal_ancestry(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            pdir = pathlib.Path(tmp)
            (pdir / ".ai").mkdir()
            (pdir / ".ai" / "PLAN.md").write_text("# PLAN: Build Unified Chat\n", encoding="utf-8")
            self.assertEqual(read_project_goal(pdir), "PLAN: Build Unified Chat")

            sb = pdir / ".state" / "runs"
            self.assertTrue(check_and_consume_budget(sb, limit=1)["allowed"])
            self.assertFalse(check_and_consume_budget(sb, limit=1)["allowed"])
            with task_checkout(sb, "77", "dev-backend") as err1:
                self.assertIsNone(err1)
                with task_checkout(sb, "77", "dev-frontend") as err2:
                    self.assertIn("locked", err2 or "")


if __name__ == "__main__":
    unittest.main()
