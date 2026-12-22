"""Hook chặn xóa đệ quy ổ gốc, không chặn thêm lệnh thường. Chỉ so chuỗi, không chạy lệnh nào."""

import json
import pathlib
import subprocess
import sys
import unittest

from shared.tools.guardrails.pre_tool_guard import check_command_safety

GUARD = pathlib.Path(__file__).resolve().parents[1] / "shared" / "tools" / "guardrails" / "pre_tool_guard.py"
BLOCKED = [
    "rm -rf /",
    "rm -rf / ",
    "rm -rf /*",
    "rm -rf //",
    'rm -rf "/"',
    'rm -rf "/"*',
    "rm -fr /",
    "rm -r -f /",
    "rm -Rf /",
    "rm --recursive --force /",
    "rm -rf --no-preserve-root /",
    "rm -rf -- /",
    "rm -rf build /",
    "sudo rm -rf /; ls",
    "cd /tmp && rm -rf / && echo xong",
    'bash -c "rm -rf /"',
    "echo $(rm -rf /)",
    "rm -rf /mnt",
    "rm -rf /DATA/AppData",
]
ALLOWED = [
    "rm -rf build",
    "rm -rf ./build/",
    "rm -rf build 2>/dev/null",
    "rm -rf build && ls /",
    "rm -rf build; du -sh /",
    "rm -rf build\nls /",
    "rm -f /tmp/x",
    "docker run --rm -w / alpine ls -r",
    "find / -name rm",
]


class RootRmGuardTests(unittest.TestCase):
    def test_blocks_recursive_rm_on_root(self) -> None:
        for cmd in BLOCKED:
            with self.subTest(cmd=cmd):
                self.assertTrue(check_command_safety(cmd))

    def test_allows_ordinary_commands(self) -> None:
        for cmd in ALLOWED:
            with self.subTest(cmd=cmd):
                self.assertEqual(check_command_safety(cmd), [])

    def test_hook_exits_2_for_claude_and_agy_payloads(self) -> None:
        for payload in ({"tool_input": {"command": "rm -rf /"}}, {"CommandLine": "rm -rf /"}):
            with self.subTest(payload=payload):
                res = subprocess.run(
                    [sys.executable, str(GUARD)], input=json.dumps(payload), capture_output=True, text=True, check=False
                )
                self.assertEqual(res.returncode, 2)


if __name__ == "__main__":
    unittest.main()
