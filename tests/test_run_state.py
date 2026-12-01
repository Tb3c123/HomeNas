"""Unit Tests for State-to-Disk, Replay Log (run.jsonl) & 10-Step Checkpoint/Reset."""

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

from shared.tools.run_state import (
    append_step,
    load_resume,
    read_artifact,
    save_artifact,
    save_checkpoint,
)

RUN_STATE_CLI = pathlib.Path(__file__).resolve().parents[1] / "shared" / "tools" / "run_state" / "cli.py"


class RunStateTests(unittest.TestCase):
    def test_state_to_disk_artifact_offload_and_path_escape_guard(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            base = pathlib.Path(tmp)
            meta = save_artifact("task-42", "pytest-log", "line1\nline2\nline3\n", base_dir=base)
            self.assertEqual(meta["ref"], "task-42/artifacts/pytest-log.txt")
            self.assertEqual(meta["lines"], 3)
            self.assertEqual(read_artifact(meta["ref"], base_dir=base), "line1\nline2\nline3\n")
            with self.assertRaises(ValueError):
                read_artifact("../../etc/passwd", base_dir=base)

    def test_checkpoint_every_10_steps_and_replay_resume_after_crash(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            base = pathlib.Path(tmp)
            for idx in range(1, 11):
                entry = append_step("sprint-9", idx, f"step-{idx}", base_dir=base)
                self.assertEqual(entry["checkpoint_due"], idx == 10)

            ckpt = save_checkpoint(
                "sprint-9",
                summary="Steps 1-10 done.\nAPI contract & DB schema verified.",
                next_step=11,
                pending=["Implement UI", "Run E2E"],
                refs=["sprint-9/artifacts/test.txt"],
                recap_model="flash",
                base_dir=base,
            )
            self.assertEqual(ckpt["next_step"], 11)
            self.assertEqual(ckpt["recap_model"], "flash")
            self.assertTrue((base / "sprint-9" / "checkpoint.md").is_file())

            append_step("sprint-9", 11, "build-ui", ref="sprint-9/artifacts/ui.txt", base_dir=base)
            resumed = load_resume("sprint-9", base_dir=base)
            self.assertEqual(len(resumed["steps_since_checkpoint"]), 1)
            self.assertEqual(resumed["steps_since_checkpoint"][0]["action"], "build-ui")
            self.assertEqual(resumed["resume_from_step"], 12)

    def test_cli_works_without_pythonpath(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            proc = subprocess.run(
                [sys.executable, str(RUN_STATE_CLI), "--base-dir", tmp, "step", "--run-id", "r1", "--step", "10", "--action", "lint"],
                text=True,
                capture_output=True,
                check=True,
            )
            out = json.loads(proc.stdout)
            self.assertTrue(out["checkpoint_due"])


if __name__ == "__main__":
    unittest.main()
