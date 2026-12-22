"""Bộ giao việc ghi mã hội thoại agy mới (cả chạy nền) và báo Cascade."""

import json
import pathlib
import stat
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from unittest.mock import patch

from shared.tools.cli_dispatch import dispatch_async, dispatch_call, session_report

FAKE = """#!/usr/bin/env python3
import pathlib, sys, time
db = pathlib.Path(__file__).with_name('convs')
rows = db.read_text() if db.exists() else ''
if sys.argv[1:3] == ['conversations', 'list']:
    print(rows); sys.exit(0)
n = rows.count('\\n') + 1
if '-r' not in sys.argv:
    title = sys.argv[2].splitlines()[0]
    line = '%08d-aaaa  1.0 MB  2026-12-22 08:12  idle  {}\\n'
    db.write_text(line.format('[khac] Chat mo cung luc') % (n + 50) + rows + line.format(title) % n)
print('ARGS ' + ' '.join(sys.argv[1:]))
sys.exit(1 if 'HONG' in ' '.join(sys.argv) else 0)
"""


class SessionReportTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(tmp.cleanup)
        self.ws = pathlib.Path(tmp.name)
        (self.ws / "Demo").mkdir()
        (self.ws / "Demo/project.yaml").write_text('project:\n  id: demo\n  name: "Demo"\n', encoding="utf-8")
        agy = self.ws / "agy.py"
        agy.write_text(FAKE, encoding="utf-8")
        agy.chmod(agy.stat().st_mode | stat.S_IEXEC)
        self.agy = str(agy)
        self.reports: list[dict[str, Any]] = []
        self.linked: str | None = None
        case = self

        class Handler(BaseHTTPRequestHandler):
            def reply(self, code: int, body: dict[str, Any]) -> None:
                self.send_response(code)
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

            def do_GET(self) -> None:
                self.reply(200, {"found": bool(case.linked), "native_id": case.linked, "running": False})

            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path != "/internal/sessions/report":
                    self.reply(400, {})  # như Cascade khi dự án chưa có chat cho agy
                    return
                case.reports.append(body)
                case.linked = body["native_id"]
                self.reply(200, {"linked": True})

            def log_message(self, format: str, *args: object) -> None:
                pass

        srv = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        env = patch.dict("os.environ", {
            "CASCADE_INTERNAL_URL": f"http://127.0.0.1:{srv.server_address[1]}/internal/delegate",
            "CASCADE_INTERNAL_TOKEN": "sec", "CASCADE_THREAD_ID": "th-me", "AGY_DISPATCH_DEPTH": "0",
        })
        env.start()
        self.addCleanup(env.stop)

    def saved(self) -> dict[str, str]:
        path = self.ws / "Demo/.state/runs/conversations.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

    def test_sync_dispatch_reports_its_own_conversation_and_reuses_it(self) -> None:
        res = dispatch_call("demo", "lead", "Khởi động", workspace_root=self.ws, agy_bin=self.agy)
        self.assertEqual((res["status"], res["conversation_id"]), ("DONE", "00000001-aaaa"))
        want = {"workspace_id": "demo", "role": "lead", "cli": "agy", "native_id": "00000001-aaaa", "exclude": "th-me"}
        self.assertEqual(self.reports, [want])
        again = dispatch_call("demo", "lead", "Tiếp", workspace_root=self.ws, agy_bin=self.agy)
        self.assertIn("-r 00000001-aaaa", self.last_args(again))
        self.assertEqual(len(self.reports), 1)

    def last_args(self, res: dict[str, Any]) -> str:
        return (self.ws / "Demo/.state/runs" / res["ref"]).read_text(encoding="utf-8")

    def test_failed_run_still_reports(self) -> None:
        res = dispatch_call("demo", "lead", "HONG", workspace_root=self.ws, agy_bin=self.agy)
        self.assertEqual((res["status"], len(self.reports)), ("FAILED", 1))

    def test_async_dispatch_reports_after_the_caller_returned(self) -> None:
        res = dispatch_async("demo", "lead", "Chạy nền", workspace_root=self.ws, agy_bin=self.agy)
        self.assertEqual(res["status"], "QUEUED")
        for _ in range(100):
            if self.reports:
                break
            time.sleep(0.1)
        self.assertEqual([r["native_id"] for r in self.reports], ["00000001-aaaa"])
        self.assertEqual(self.saved(), {"lead": "00000001-aaaa"})
        self.assertIn("ARGS", self.last_args(res))

    def test_older_or_absent_cascade_is_ignored(self) -> None:
        down = {"CASCADE_INTERNAL_URL": "http://127.0.0.1:9/internal/delegate", "CASCADE_INTERNAL_TOKEN": "x"}
        self.assertIsNone(session_report.report_session("demo", "lead", "id", env=down))
        with patch.dict("os.environ", down):
            res = dispatch_call("demo", "lead", "Khởi động", workspace_root=self.ws, agy_bin=self.agy)
        self.assertEqual(res["conversation_id"], "00000001-aaaa")
        self.assertEqual(self.saved(), {"lead": "00000001-aaaa"})


if __name__ == "__main__":
    unittest.main()
