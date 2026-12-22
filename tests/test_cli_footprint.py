"""Tests for CLI footprint split and dry-run-first pruning."""

import os
import pathlib
import tempfile
import time
import unittest

from shared.tools.project_loader.cli_footprint import (
    prunable_paths,
    prune,
    stale_entries,
)


def _touch(path: pathlib.Path, age_days: float, size: int = 1024) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    ts = time.time() - age_days * 86400
    for node in [path, *path.parents][: len(path.parts)]:
        if node.exists() and node.is_relative_to(path.parents[0]):
            os.utime(node, (ts, ts))


class CliFootprintTests(unittest.TestCase):
    def test_prune_is_dry_run_by_default_and_only_touches_stale(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            home = pathlib.Path(tmp)
            brain = home / ".gemini" / "antigravity-cli" / "brain"
            _touch(brain / "old" / "a.txt", 60)
            _touch(brain / "fresh" / "b.txt", 1)
            _touch(home / ".codex" / "packages" / "bin", 90)
            _touch(home / ".codex" / "auth.json", 90)
            self.assertEqual([e.name for e in stale_entries(home)], ["old"])
            dry = prune(home)
            self.assertFalse(dry["apply"])
            self.assertEqual(dry["count"], 1)
            self.assertTrue((brain / "old").exists())
            done = prune(home, apply=True)
            self.assertEqual(done["count"], 1)
            self.assertFalse((brain / "old").exists())
            self.assertTrue((brain / "fresh").exists())
            self.assertTrue((home / ".codex" / "packages" / "bin").exists())
            self.assertTrue((home / ".codex" / "auth.json").exists())

    def test_prunable_paths_exclude_installed_dirs(self) -> None:
        paths = {str(p) for p in prunable_paths(pathlib.Path("/h"), pathlib.Path("/r"))}
        self.assertNotIn("/h/.codex/packages", paths)
        self.assertNotIn("/h/.codex/auth.json", paths)
        self.assertIn("/h/.gemini/antigravity-cli/brain", paths)


if __name__ == "__main__":
    unittest.main()
