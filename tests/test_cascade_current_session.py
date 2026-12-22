"""Bộ giao việc hỏi Cascade phiên đang dùng trước khi tìm theo tiêu đề."""

import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from shared.tools.cli_dispatch import cascade_bridge, conversations

PROJ = {"id": "homenas", "name": "HomeNas", "dir": "/tmp/HomeNas"}
OLD = {"id": "old-1", "status": "idle", "title": "[HomeNas] Main"}


class CurrentSessionTests(unittest.TestCase):
    def pick(self, reply: bytes) -> tuple:
        seen: list[tuple[str, dict[str, list[str]], str | None]] = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                url = urlparse(self.path)
                seen.append((url.path, parse_qs(url.query), self.headers.get("X-Internal-Token")))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(reply)

            def log_message(self, format: str, *args: object) -> None:
                pass

        srv = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        env = {
            "CASCADE_INTERNAL_URL": f"http://127.0.0.1:{srv.server_address[1]}/internal/delegate",
            "CASCADE_INTERNAL_TOKEN": "sec-1", "CASCADE_THREAD_ID": "th-me",
        }
        with patch.dict("os.environ", env), patch.object(conversations, "list_conversations", return_value=[OLD]):
            res = conversations.pick_conversation(PROJ, "main", "agy", None, False)
        self.assertEqual(seen[0][0], "/internal/sessions/current")
        self.assertEqual(seen[0][1], {"workspace_id": ["homenas"], "role": ["main"], "cli": ["agy"], "exclude": ["th-me"]})
        self.assertEqual(seen[0][2], "sec-1")
        return res

    def test_uses_the_session_cascade_reports_not_the_old_title(self) -> None:
        body = json.dumps({"found": True, "native_id": "new-1", "title": "T", "running": False}).encode()
        self.assertEqual(self.pick(body), ("new-1", None))

    def test_thread_without_native_session_opens_a_new_one(self) -> None:
        body = json.dumps({"found": True, "native_id": None, "title": "T", "running": False}).encode()
        self.assertEqual(self.pick(body), (None, None))

    def test_running_thread_is_busy(self) -> None:
        cid, busy = self.pick(json.dumps({"found": True, "native_id": "n", "title": "T", "running": True}).encode())
        self.assertIsNone(cid)
        self.assertEqual(busy["status"], "BUSY")

    def test_falls_back_to_title_without_thread_or_with_older_cascade(self) -> None:
        self.assertEqual(self.pick(b'{"found": false}'), ("old-1", None))
        self.assertEqual(self.pick(b"<!doctype html>"), ("old-1", None))

    def test_falls_back_when_cascade_is_down_or_absent(self) -> None:
        with patch.object(conversations, "list_conversations", return_value=[OLD]):
            with patch.object(cascade_bridge, "should_use_cascade", return_value=False):
                self.assertEqual(conversations.pick_conversation(PROJ, "main", "agy", None, False), ("old-1", None))
            down = {"CASCADE_INTERNAL_URL": "http://127.0.0.1:9/internal/delegate", "CASCADE_INTERNAL_TOKEN": "x"}
            with patch.dict("os.environ", down):
                self.assertEqual(conversations.pick_conversation(PROJ, "main", "agy", None, False), ("old-1", None))


if __name__ == "__main__":
    unittest.main()
