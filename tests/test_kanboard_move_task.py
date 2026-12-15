"""Unit Tests for KanboardService.move_task swimlane preservation and CLI --swimlane-id."""

import pathlib
import tempfile
import unittest
from typing import Any
from unittest.mock import patch

from shared.tools.kanboard_client import cli
from shared.tools.kanboard_client.digest_state import DigestStateStore
from shared.tools.kanboard_client.rpc_client import KanboardClient, KanboardRPCError
from shared.tools.kanboard_client.service import KanboardService


class MoveRecordingClient(KanboardClient):
    def __init__(self, fallback_path: pathlib.Path, task_map: dict[int, Any] | None = None) -> None:
        super().__init__(url="http://mock/jsonrpc.php", token="tok", fallback_path=fallback_path)
        self.task_map = task_map or {}
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.fail_get_task = False

    def call(self, method: str, params: dict[str, Any] | None = None) -> Any:
        params = params or {}
        self.calls.append((method, params))
        if method == "getColumns":
            return [{"id": 2, "title": "Ready"}, {"id": 4, "title": "Done"}]
        if method == "getAllSwimlanes":
            return [{"id": 1, "name": "Main"}, {"id": 4, "name": "Dev Studio"}]
        if method == "getTask":
            if self.fail_get_task:
                raise KanboardRPCError("getTask failed")
            return self.task_map.get(int(params["task_id"]))
        if method == "moveTaskPosition":
            return True
        return None


class KanboardMoveTaskTests(unittest.TestCase):
    def _make_service(self, tmp: str, task_map: dict[int, Any] | None = None) -> tuple[KanboardService, MoveRecordingClient]:
        tpath = pathlib.Path(tmp)
        client = MoveRecordingClient(tpath / "fallback.jsonl", task_map=task_map)
        svc = KanboardService(client=client, digest_store=DigestStateStore(tpath / "digest.json"), project_id=1)
        return svc, client

    def test_move_task_preserves_current_swimlane_when_none(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            svc, client = self._make_service(tmp, {5: {"id": 5, "swimlane_id": "4"}})
            res = svc.move_task(5, column="Done")
            self.assertEqual(res, "MOVED #5 -> col:Done")
            move_calls = [p for m, p in client.calls if m == "moveTaskPosition"]
            self.assertEqual(len(move_calls), 1)
            self.assertEqual(move_calls[0]["swimlane_id"], 4)
            self.assertEqual(move_calls[0]["column_id"], 4)

    def test_move_task_falls_back_to_lane_1_when_get_task_fails_or_missing(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            svc, client = self._make_service(tmp, {})
            client.fail_get_task = True
            svc.move_task(9, column_id=4)
            move_calls = [p for m, p in client.calls if m == "moveTaskPosition"]
            self.assertEqual(move_calls[-1]["swimlane_id"], 1)

            client.fail_get_task = False
            svc.move_task(10, column_id=4)
            move_calls = [p for m, p in client.calls if m == "moveTaskPosition"]
            self.assertEqual(move_calls[-1]["swimlane_id"], 1)

    def test_move_task_uses_explicit_swimlane_without_get_task(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            svc, client = self._make_service(tmp, {5: {"id": 5, "swimlane_id": 4}})
            svc.move_task(5, column="Done", swimlane_id=2)
            self.assertNotIn("getTask", [m for m, _ in client.calls])
            move_calls = [p for m, p in client.calls if m == "moveTaskPosition"]
            self.assertEqual(move_calls[0]["swimlane_id"], 2)

    def test_cli_move_parses_and_forwards_swimlane_id(self) -> None:
        parser = cli.build_parser()
        args_default = parser.parse_args(["move", "5", "--col", "Done"])
        self.assertIsNone(args_default.swimlane_id)

        args_explicit = parser.parse_args(["move", "5", "--col", "Done", "--swimlane-id", "4"])
        self.assertEqual(args_explicit.swimlane_id, 4)

        with patch.object(cli, "KanboardService") as mock_cls:
            mock_cls.return_value.move_task.return_value = "MOVED #5 -> col:Done"
            rc = cli.main(["move", "5", "--col", "Done", "--swimlane-id", "4"])
            self.assertEqual(rc, 0)
            mock_cls.return_value.move_task.assert_called_once_with(
                5, column_id=None, swimlane_id=4, column="Done"
            )


if __name__ == "__main__":
    unittest.main()
