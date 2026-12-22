"""Hook chỉ chặn force push thật, không chặn nhầm cờ của lệnh khác cùng dòng."""

import unittest

from shared.tools.guardrails.pre_tool_guard import check_command_safety

BLOCKED = [
    "git push --force",
    "git push origin main --force",
    "git push --force-with-lease origin main",
    "git push -f",
    "git push -f; ls",
    "git push -uf origin main",
    "cd app && git push origin main -f && echo xong",
    "git push origin main 2>&1 -f",
    "git push origin main \\\n  --force",
    "git push origin $(git branch | head -1) -f",
    'git push origin "$(git branch | head -1)" --force',
    'git push -o "a;b" -f',
    'bash -c "git push origin main -f"',
    "git push origin main && git push origin dev --force",
]
ALLOWED = [
    "git push origin main",
    "git push origin main && docker ps --format '{{.Names}}'",
    "git push origin main; rm -f /tmp/x",
    "git push origin main 2>&1 | grep -f mau.txt",
    "git push origin main\nrm -f /tmp/x",
    "rm -f /tmp/x && git push origin main",
    "git push origin feature-f",
    "git push --follow-tags origin main",
]


class ForcePushGuardTests(unittest.TestCase):
    def test_blocks_real_force_push(self) -> None:
        for cmd in BLOCKED:
            with self.subTest(cmd=cmd):
                self.assertTrue(check_command_safety(cmd))

    def test_allows_flags_of_other_commands(self) -> None:
        for cmd in ALLOWED:
            with self.subTest(cmd=cmd):
                self.assertEqual(check_command_safety(cmd), [])


if __name__ == "__main__":
    unittest.main()
