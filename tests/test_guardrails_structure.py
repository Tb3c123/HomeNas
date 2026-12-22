"""Unit Tests for Structural Guardrails (Anti-Flat-Split, Dir Density Cap & Hook Stdin)."""

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

from shared.tools.guardrails.pre_tool_guard import (
    MAX_CODE_FILES_PER_DIR,
    audit_repository,
    check_file_compliance,
)

GUARD_SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "shared" / "tools" / "guardrails" / "pre_tool_guard.py"


class StructuralGuardrailsTests(unittest.TestCase):
    def test_blocks_sloppy_flat_split_filenames(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            bad = pathlib.Path(tmp) / "billing_part2.py"
            bad.write_text("x = 1\n", encoding="utf-8")
            errs = check_file_compliance(bad)
            self.assertTrue(any("Anti-flat-split" in e for e in errs))

            good = pathlib.Path(tmp) / "billing_service.py"
            good.write_text("x = 1\n", encoding="utf-8")
            self.assertEqual(check_file_compliance(good), [])

    def test_enforces_max_code_files_per_dir_but_exempts_tests(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            root = pathlib.Path(tmp)
            src = root / "src"
            src.mkdir()
            for idx in range(MAX_CODE_FILES_PER_DIR + 1):
                (src / f"mod_{idx}.py").write_text("x = 1\n", encoding="utf-8")
            errs = audit_repository(root)
            self.assertTrue(any("exceeds" in e and "feature sub-packages" in e for e in errs))

            tests_dir = root / "tests"
            tests_dir.mkdir()
            for idx in range(MAX_CODE_FILES_PER_DIR + 3):
                (tests_dir / f"test_mod_{idx}.py").write_text("x = 1\n", encoding="utf-8")
            src_errs = [e for e in audit_repository(root) if "tests" in e]
            self.assertEqual(src_errs, [])

    def test_audit_skips_generated_dirs_but_not_source(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            root = pathlib.Path(tmp)
            for name in (".ai", ".cache", "src"):
                (root / name).mkdir()
                (root / name / "long.txt").write_text("x\n" * 151, encoding="utf-8")
            errs = audit_repository(root)
            self.assertEqual(len(errs), 1)
            self.assertIn("src/long.txt", errs[0])

    def test_hook_stdin_blocks_bad_split_filename(self) -> None:
        payload = json.dumps({"TargetFile": "/tmp/app/orders_helpers2.py", "CodeContent": "x = 1\n"})
        proc = subprocess.run(
            [sys.executable, str(GUARD_SCRIPT)],
            input=payload,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Anti-flat-split", proc.stderr)


if __name__ == "__main__":
    unittest.main()
