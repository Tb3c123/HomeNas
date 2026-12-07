"""Unit tests for Main-first HomeNas setup_home wizard and dynamic role expansion."""

import pathlib
import tempfile
import unittest

from shared.tools.project_loader.loader import load_project_manifest
from shared.tools.project_loader.setup_home import main as setup_main


class _FakeKanboard:
    def __init__(self) -> None:
        self.users: list[str] = []
        self.lanes: list[str] = ["Default swimlane"]

    def call(self, method: str, params: dict | None = None):
        p = params or {}
        if method == "getAllProjects":
            return [{"id": 1, "name": "HomeNas Operations"}]
        if method == "getUserByName":
            return {"id": 10, "name": p["username"]} if p["username"] in self.users else None
        if method == "createUser":
            self.users.append(p["username"])
            return len(self.users) + 10
        if method == "getColumns":
            return [{"id": i, "title": t} for i, t in enumerate(["Backlog", "Ready", "In Progress", "Waiting Review", "Done"], 1)]
        if method == "getAllSwimlanes":
            return [{"id": i, "name": n} for i, n in enumerate(self.lanes, 1)]
        if method == "updateSwimlane":
            self.lanes[0] = p["name"]
            return True
        if method == "addSwimlane":
            self.lanes.append(p["name"])
            return len(self.lanes)
        return True


def _seed_root(root: pathlib.Path) -> None:
    (root / "project.yaml").write_text(
        'project:\n  id: homenas\n  name: "HomeNas Operations"\n  kanboard_project_id: 1\n'
        'departments:\n  director:\n    swimlane: "Director / General"\n    allowed_tools: ["kanboard-client"]\n',
        encoding="utf-8",
    )


class SetupHomeTests(unittest.TestCase):
    def test_minimal_and_expand_roles(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            root = pathlib.Path(tmp)
            _seed_root(root)
            self.assertEqual(setup_main(["--root", str(root), "--minimal", "--skip-kanboard"]), 0)
            m1 = load_project_manifest(root / "project.yaml")
            self.assertEqual(list(m1["departments"].keys()), ["director"])

            self.assertEqual(setup_main(["--root", str(root), "--add-role", "dept-iot", "--display-name", "IoT Ops", "--skip-kanboard"]), 0)
            m2 = load_project_manifest(root / "project.yaml")
            self.assertIn("dept-iot", m2["departments"])
            self.assertTrue((root / "memory" / "dept-iot" / "MEMORY.md").is_file())

    def test_bootstrap_board_only_creates_core_plus_selected(self) -> None:
        from shared.tools.kanboard_client.bootstrap import (
            PRESET_ROLES,
            bootstrap_homenas_board,
        )

        kb = _FakeKanboard()
        u, d, sw = PRESET_ROLES["dept-media"]
        bootstrap_homenas_board(client=kb, roles=[(u, d, sw)])
        self.assertEqual(kb.users, ["director", "watchdog", "dept-media"])
        self.assertEqual(kb.lanes, ["Director / General", "Media & Download"])


if __name__ == "__main__":
    unittest.main()
