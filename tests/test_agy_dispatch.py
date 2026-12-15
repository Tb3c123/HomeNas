"""Unit Tests for Cross-Role & Cross-Project agy_dispatch (registry, depth, 429, batch, async)."""

import os
import pathlib
import stat
import tempfile
import time
import unittest
from unittest.mock import patch

from shared.tools.cli_dispatch import DEPTH_ENV_VAR, cascade_bridge, discover_projects, dispatch_async, dispatch_batch, dispatch_call
from shared.tools.run_state import read_artifact


def _make_fake_agy(tmp_dir: pathlib.Path) -> str:
    script = tmp_dir / "fake_agy.py"
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import os, pathlib, sys\n"
        "prompt = sys.argv[2] if len(sys.argv) > 2 else ''\n"
        "if 'TRIGGER_429' in prompt:\n"
        "    sys.stderr.write('HTTP 429 RESOURCE_EXHAUSTED\\n')\n"
        "    sys.exit(1)\n"
        "cwd = pathlib.Path.cwd().name\n"
        "depth = os.environ.get('AGY_DISPATCH_DEPTH', '0')\n"
        "args = ' '.join(sys.argv[3:])\n"
        "print(f'OK from {cwd} depth={depth} {args}')\n"
        "print('Second detail line')\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


def _seed_workspace(ws: pathlib.Path) -> None:
    for slug, pid, name in [("HomeNas", 1, "HomeNas Operations"), ("HomeManager", 2, "HomeManager")]:
        pdir = ws / slug
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "project.yaml").write_text(
            f'project:\n  id: {slug.lower()}\n  name: "{name}"\n  kanboard_project_id: {pid}\n',
            encoding="utf-8",
        )


class AgyDispatchTests(unittest.TestCase):
    def setUp(self) -> None:
        patch.object(cascade_bridge, "should_use_cascade", return_value=False).start()
        self.addCleanup(patch.stopall)
    def test_discover_projects_and_cross_project_call_offloads_to_run_state(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            ws = pathlib.Path(tmp)
            _seed_workspace(ws)
            fake_agy = _make_fake_agy(ws)

            projs = discover_projects(ws)
            self.assertEqual(set(projs.keys()), {"homenas", "homemanager"})

            with patch.dict(os.environ):
                os.environ.pop(DEPTH_ENV_VAR, None)
                res = dispatch_call("homemanager", "dev-refactor", "Audit module X", task_id="t9", workspace_root=ws, agy_bin=fake_agy)
            self.assertEqual(res["status"], "DONE")
            self.assertIn("OK from HomeManager depth=1 --model gemini-4-hydrogen --effort low", res["summary"])
            self.assertIn("homemanager:dev-refactor", res["receipt"])
            full = read_artifact(res["ref"], base_dir=ws / "HomeManager" / ".state" / "runs")
            self.assertIn("Second detail line", full)

            capped = dispatch_call("homemanager", "dev-refactor", "Deep check", effort="high", tier="deep", workspace_root=ws, agy_bin=fake_agy)
            self.assertIn("--model gemini-4-neon --effort medium", capped["summary"])
            carbon = dispatch_call("homemanager", "dev-architect", "Arch", tier="carbon", workspace_root=ws, agy_bin=fake_agy)
            self.assertIn("--model gemini-4-carbon --effort medium", carbon["summary"])

    def test_depth_guard_blocks_recursive_loops_and_429_fails_fast(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            ws = pathlib.Path(tmp)
            _seed_workspace(ws)
            fake_agy = _make_fake_agy(ws)

            with patch.dict(os.environ, {DEPTH_ENV_VAR: "2"}):
                blocked = dispatch_call("homenas", "dept-nas-ops", "Check temp", workspace_root=ws, agy_bin=fake_agy)
                self.assertEqual(blocked["status"], "BLOCKED")

            limited = dispatch_call("homenas", "dept-media", "TRIGGER_429", task_id="t429", workspace_root=ws, agy_bin=fake_agy)
            self.assertEqual(limited["status"], "RATE_LIMITED")
            self.assertIn("⏳ RATE_LIMITED", limited["receipt"])

    def test_parallel_batch_and_async_fire_and_forget(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            ws = pathlib.Path(tmp)
            _seed_workspace(ws)
            fake_agy = _make_fake_agy(ws)

            jobs = [
                {"project": "homenas", "role": "dept-nas-ops", "prompt": "Check SMART", "task_id": "b1"},
                {"project": "homemanager", "role": "dev-qa-tester", "prompt": "Run lint", "task_id": "b1"},
            ]
            batch_res = dispatch_batch(jobs, max_workers=2, workspace_root=ws, agy_bin=fake_agy)
            self.assertEqual([r["status"] for r in batch_res], ["DONE", "DONE"])

            queued = dispatch_async("homenas", "dept-media", "Scan queue", task_id="a1", workspace_root=ws, agy_bin=fake_agy)
            self.assertEqual(queued["status"], "QUEUED")
            log_path = ws / "HomeNas" / ".state" / "runs" / queued["ref"]
            for _ in range(20):
                if log_path.exists() and log_path.read_text(encoding="utf-8").strip():
                    break
                time.sleep(0.05)
            self.assertIn("OK from HomeNas", log_path.read_text(encoding="utf-8"))

    def test_resumes_existing_ui_conversation_and_guards_busy(self) -> None:
        from shared.tools.cli_dispatch.conversations import parse_conversations_list

        sample = (
            "ID                                    SIZE      MODIFIED          STATUS  TITLE\n"
            "7d30a6ae-0fb3-4706-9cc1-a1849f0ed69b  1.5 MB    2026-12-02 06:51  idle    [HomeManager] Lead\n"
            "d4f49beb-f68e-4081-afb8-04d6a5b07f50  1.0 MB    2026-12-02 07:13  running [HomeNas] Dept-Media\n"
        )
        rows = parse_conversations_list(sample)
        self.assertEqual(len(rows), 2)
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            ws = pathlib.Path(tmp)
            _seed_workspace(ws)
            fake_agy = ws / "fake_conv_agy.py"
            fake_agy.write_text(
                "#!/usr/bin/env python3\nimport sys\n"
                "if sys.argv[1:3] == ['conversations', 'list']:\n"
                f"    print({sample!r}); sys.exit(0)\n"
                "print('ARGS=' + ' '.join(sys.argv[1:]))\n",
                encoding="utf-8",
            )
            fake_agy.chmod(fake_agy.stat().st_mode | stat.S_IEXEC)
            res = dispatch_call("homemanager", "lead", "Sync status", workspace_root=ws, agy_bin=str(fake_agy))
            self.assertEqual(res["status"], "DONE")
            self.assertEqual(res["conversation_id"], "7d30a6ae-0fb3-4706-9cc1-a1849f0ed69b")
            self.assertIn("-r 7d30a6ae-0fb3-4706-9cc1-a1849f0ed69b -p", res["summary"])
            self.assertNotIn("Vai trò:", res["summary"])
            self.assertNotIn("Task: adhoc", res["summary"])
            busy = dispatch_call("homenas", "dept-media", "Check queue", workspace_root=ws, agy_bin=str(fake_agy))
            self.assertEqual(busy["status"], "BUSY")
            fresh = dispatch_call("homemanager", "lead", "Fresh", new_session=True, workspace_root=ws, agy_bin=str(fake_agy))
            self.assertNotIn("-r ", fresh["summary"])
            full_fresh = read_artifact(fresh["ref"], base_dir=ws / "HomeManager" / ".state" / "runs")
            self.assertIn("--project HomeManager", full_fresh)


if __name__ == "__main__":
    unittest.main()
