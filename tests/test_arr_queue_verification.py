"""Healer chỉ xóa torrent mồ côi khi đã đọc trọn hàng đợi của cả Radarr và Sonarr."""

import io
import json
import os
import pathlib
import tempfile
import unittest
import urllib.error
from typing import Any
from unittest import mock

from tools.media_ops.arr_queue import ArrUnverifiedError, arr_blocklist_and_replace
from tools.media_ops.dead_torrent_healer import DeadTorrentHealer

ENV = {"RADARR_URL": "http://radarr", "RADARR_API_KEY": "k", "SONARR_URL": "http://sonarr", "SONARR_API_KEY": "k"}


class FakeResp(io.BytesIO):
    status = 200


def fake_urlopen(queues: dict[str, Any], removed: list[str]) -> Any:
    def _open(req: Any, timeout: int = 0) -> FakeResp:
        if req.get_method() == "DELETE":
            removed.append(req.full_url)
            return FakeResp()
        body = queues[req.host]
        if isinstance(body, Exception):
            raise body
        return FakeResp(json.dumps(body).encode())
    return _open


def queue(*hashes: str, total: int | None = None) -> dict[str, Any]:
    return {"totalRecords": len(hashes) if total is None else total, "records": [{"id": i, "downloadId": h} for i, h in enumerate(hashes, 1)]}


class ArrQueueVerificationTests(unittest.TestCase):
    def call(self, radarr: Any, sonarr: Any, env: dict[str, str] | None = None) -> tuple[str | None, list[str]]:
        removed: list[str] = []
        opener = fake_urlopen({"radarr": radarr, "sonarr": sonarr}, removed)
        with mock.patch.dict(os.environ, {**ENV, **(env or {})}), mock.patch("urllib.request.urlopen", opener):
            return arr_blocklist_and_replace("abc"), removed

    def test_not_found_only_when_both_queues_fully_read(self) -> None:
        self.assertEqual(self.call(queue("X"), queue("Y")), (None, []))

    def test_found_in_sonarr_even_if_radarr_is_down(self) -> None:
        label, removed = self.call(urllib.error.URLError("down"), queue("Y", "ABC"))
        self.assertEqual(label, "Sonarr")
        self.assertIn("/queue/2?", removed[0])

    def test_unverified_when_down_truncated_malformed_or_unconfigured(self) -> None:
        down = urllib.error.URLError("down")
        for radarr, sonarr, env in ((down, queue(), {}), (queue(), down, {}), (queue(), queue("Y", total=283), {}), (queue(), {}, {}), (queue(), queue(), {"SONARR_API_KEY": ""})):
            with self.subTest(radarr=radarr, sonarr=sonarr, env=env), self.assertRaises(ArrUnverifiedError):
                self.call(radarr, sonarr, env)

    def test_healer_keeps_torrent_then_deletes_after_arr_recovers(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            thermal = pathlib.Path(tmp) / "thermal.json"
            thermal.write_text(json.dumps({"thermal_paused": False}), encoding="utf-8")
            torrent = {"hash": "abc", "name": "Orphan", "state": "metaDL", "progress": 0.0, "num_seeds": 0}
            deleted: list[str] = []
            replacer = mock.Mock(side_effect=[ArrUnverifiedError("Sonarr"), ArrUnverifiedError("Sonarr"), None])
            healer = DeadTorrentHealer(
                state_file=pathlib.Path(tmp) / "healer.json", thermal_state_file=thermal, qbit_fetcher=lambda: [torrent],
                reannouncer=lambda h: True, arr_replacer=replacer, qbit_deleter=lambda h: deleted.append(h) or True,
            )
            healer.run_heal_cycle(now_ts=1000)
            healer.run_heal_cycle(now_ts=2300)
            self.assertIn("[MEDIA UNVERIFIED]", healer.run_heal_cycle(now_ts=3000)[0])
            self.assertEqual(healer.run_heal_cycle(now_ts=3200), [])
            self.assertEqual(deleted, [])
            self.assertIn("[MEDIA META-CLEANUP]", healer.run_heal_cycle(now_ts=3400)[0])
            self.assertEqual(deleted, ["abc"])


if __name__ == "__main__":
    unittest.main()
