"""Tests for read-only disk hot-plug detection and safe missing-disk2 behaviour."""

import json
import pathlib
import tempfile
import unittest

from tools.media_ops.disk_balancer import select_target_disk
from tools.nas_ops.disk_hotplug import check, diff_snapshots, list_data_disks


def _mk_by_id(root: pathlib.Path, names: list[str]) -> pathlib.Path:
    by_id = root / "by-id"
    by_id.mkdir()
    for i, n in enumerate(names):
        dev = root / f"dev{i}"
        dev.write_text("", encoding="utf-8")
        (by_id / n).symlink_to(dev)
    return by_id


class DiskHotplugTests(unittest.TestCase):
    def test_list_data_disks_excludes_disk1_and_partitions(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            root = pathlib.Path(tmp)
            by_id = _mk_by_id(root, ["ata-DISK1", "ata-DISK2", "ata-DISK2-part1", "nvme-SSD"])
            found = list_data_disks(by_id, str(by_id / "ata-DISK1"))
            self.assertEqual(list(found), ["ata-DISK2"])

    def test_diff_first_run_only_flags_unmounted_present_disk(self) -> None:
        self.assertEqual(diff_snapshots(None, {"disks": {}, "mounted": False}), [])
        self.assertEqual(diff_snapshots(None, {"disks": {"ata-X": "/dev/sdc"}, "mounted": True}), [])
        self.assertEqual(diff_snapshots(None, {"disks": {"ata-X": "/dev/sdc"}, "mounted": False}), ["ADDED_UNMOUNTED ata-X"])

    def test_diff_transitions(self) -> None:
        none = {"disks": {}, "mounted": False}
        plugged = {"disks": {"ata-X": "/dev/sdc"}, "mounted": False}
        mounted = {"disks": {"ata-X": "/dev/sdc"}, "mounted": True}
        self.assertEqual(diff_snapshots(none, plugged), ["ADDED_UNMOUNTED ata-X"])
        self.assertEqual(diff_snapshots(plugged, mounted), ["MOUNTED"])
        self.assertEqual(diff_snapshots(mounted, plugged), ["UNMOUNTED"])
        self.assertEqual(diff_snapshots(mounted, none), ["REMOVED ata-X"])
        self.assertEqual(diff_snapshots(plugged, plugged), [])

    def test_check_persists_state_and_alerts_once(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            root = pathlib.Path(tmp)
            state = root / "state.json"
            by_id = _mk_by_id(root, ["ata-DISK1"])
            self.assertEqual(check(state, by_id, str(by_id / "ata-DISK1"), mounted=False), [])
            dev = root / "devnew"
            dev.write_text("", encoding="utf-8")
            (by_id / "ata-NEW").symlink_to(dev)
            alerts = check(state, by_id, str(by_id / "ata-DISK1"), mounted=False)
            self.assertEqual(len(alerts), 1)
            self.assertIn("KHÔNG tự mount", alerts[0])
            self.assertEqual(check(state, by_id, str(by_id / "ata-DISK1"), mounted=False), [])
            self.assertIn("ata-NEW", json.loads(state.read_text(encoding="utf-8"))["disks"])

    def test_balancer_routes_to_disk1_when_disk2_missing(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            root = pathlib.Path(tmp)
            d1 = root / "disk1"
            d1.mkdir()
            for media, cat in (("movie", "Cinema"), ("tv", "K-Drama")):
                res = select_target_disk(media, cat, "Some Show", disk1_root=d1, disk2_root=root / "disk2")
                self.assertEqual(res["disk"], "disk1")


if __name__ == "__main__":
    unittest.main()
