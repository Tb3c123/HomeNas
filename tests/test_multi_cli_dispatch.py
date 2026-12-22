"""Unit tests for Multi-CLI adapters, stage routing, Codex diff cap, freshness & shim."""

import datetime as dt
import pathlib
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from shared.tools.cli_dispatch import cascade_bridge, dispatch_call
from shared.tools.cli_dispatch.adapters import build_backend_cmd, build_review_context
from shared.tools.cli_dispatch.freshness import check_cli_flags, check_tos_ttl


class MultiCliDispatchTests(unittest.TestCase):
    def test_builds_claude_and_codex_commands(self) -> None:
        c_cmd = build_backend_cmd("claude", "claude", "OmniChat", "lead", "42", "Hi", conversation_id="s1")
        self.assertEqual(c_cmd[:4], ["claude", "-p", "--resume", "s1"])
        self.assertIn("Kanboard #42", c_cmd[-1])
        self.assertIn("🎭 Role: lead (OmniChat)", c_cmd[-1])
        self.assertIn("Caveman Worker Mode", c_cmd[-1])
        x_new = build_backend_cmd("codex", "codex", "OmniChat", "lead", "t1", "Hi")
        self.assertEqual(x_new[:4], ["codex", "exec", "--sandbox", "workspace-write"])
        x_res = build_backend_cmd("codex", "codex", "OmniChat", "lead", "t1", "Hi", conversation_id="cx1")
        self.assertEqual(x_res[:4], ["codex", "exec", "resume", "cx1"])

    @patch.object(cascade_bridge, "should_use_cascade", new=lambda *_a, **_k: False)
    def test_stage_routing_and_429_failover(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            ws = pathlib.Path(tmp)
            pdir = ws / "OmniChat"
            pdir.mkdir(parents=True)
            (pdir / "project.yaml").write_text('project:\n  id: omnichat\n  name: "OmniChat"\n  kanboard_project_id: 6\n', encoding="utf-8")

            fake_agy = ws / "fake_agy.py"
            fake_agy.write_text("#!/usr/bin/env python3\nimport sys\nsys.stderr.write('429 RESOURCE_EXHAUSTED\\n'); sys.exit(1)\n", encoding="utf-8")
            fake_claude = ws / "fake_claude.py"
            fake_claude.write_text("#!/usr/bin/env python3\nprint('OK from claude')\n", encoding="utf-8")
            fake_codex = ws / "fake_codex.py"
            fake_codex.write_text("#!/usr/bin/env python3\nimport sys\nprint('REVIEW:' + str(len(sys.argv[-1].splitlines())))\n", encoding="utf-8")
            for f in (fake_agy, fake_claude, fake_codex):
                f.chmod(f.stat().st_mode | stat.S_IEXEC)

            bins = {"agy": str(fake_agy), "claude": str(fake_claude), "codex": str(fake_codex)}
            res_auto = dispatch_call("omnichat", "lead", "Review", workspace_root=ws, backend="auto", backend_bins=bins)
            self.assertEqual((res_auto["status"], res_auto["backend"]), ("DONE", "claude"))

            res_code = dispatch_call("omnichat", "lead", "Impl", workspace_root=ws, stage="code", backend_bins=bins)
            self.assertEqual((res_code["status"], res_code["backend"]), ("DONE", "claude"))

            res_rev = dispatch_call("omnichat", "lead", "Diff", workspace_root=ws, stage="review", backend_bins=bins)
            self.assertEqual((res_rev["status"], res_rev["backend"]), ("DONE", "codex"))

    def test_review_context_caps_diff_and_plan(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            repo = pathlib.Path(tmp)
            subprocess.run(["git", "init"], cwd=str(repo), capture_output=True, check=True)
            subprocess.run(["git", "config", "user.email", "t@t.local"], cwd=str(repo), capture_output=True, check=True)
            subprocess.run(["git", "config", "user.name", "T"], cwd=str(repo), capture_output=True, check=True)
            (repo / ".ai").mkdir()
            (repo / ".ai" / "PLAN.md").write_text("\n".join(f"L{i}" for i in range(60)), encoding="utf-8")
            (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
            subprocess.run(["git", "add", "app.py"], cwd=str(repo), capture_output=True, check=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=str(repo), capture_output=True, check=True)
            (repo / "app.py").write_text("\n".join(f"x_{i} = {i}" for i in range(300)), encoding="utf-8")

            ctx = build_review_context(repo, max_diff_lines=50)
            self.assertIn("TRUNCATED:", ctx)
            self.assertNotIn("L45", ctx)

    def test_freshness_ttl_and_flag_drift(self) -> None:
        contracts = {"last_verified": "2026-01-01", "ttl_days": 30, "clis": {"agy": {"help_cmd": ["--help"], "required_flags": ["--missing-flag"]}}}
        self.assertTrue(check_tos_ttl(contracts, today=dt.date(2026, 3, 1))["stale"])
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            fake = pathlib.Path(tmp) / "agy.py"
            fake.write_text("#!/usr/bin/env python3\nprint('-p --project')\n", encoding="utf-8")
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            warns = check_cli_flags(contracts, bins={"agy": str(fake)})
            self.assertEqual(len(warns), 1)
            self.assertIn("--missing-flag", warns[0])

    def test_new_project_flag_only_on_first_agy_dispatch(self) -> None:
        first = build_backend_cmd("agy", "agy", "OmniChat", "lead", "t1", "Hi", new_project=True)
        self.assertIn("--new-project", first)
        follow = build_backend_cmd("agy", "agy", "OmniChat", "lead", "t2", "Hi", new_project=False)
        self.assertIn("--project", follow)

    def test_cascade_http_bridge_for_claude_and_codex(self) -> None:
        import http.server
        import json
        import os
        import threading

        received: list[tuple[str, dict[str, object]]] = []

        class _Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                received.append((self.headers.get("X-Internal-Token", ""), body))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"text": "SubAgentCard OK"}).encode("utf-8"))

            def log_message(self, format: str, *args: object) -> None:
                return

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
                ws = pathlib.Path(tmp)
                pdir = ws / "OmniChat"
                pdir.mkdir(parents=True)
                (pdir / "project.yaml").write_text('project:\n  id: omnichat\n  name: "OmniChat"\n', encoding="utf-8")
                url = f"http://127.0.0.1:{srv.server_address[1]}/internal/dispatch"
                with patch.dict(os.environ, {"CASCADE_INTERNAL_URL": url, "CASCADE_INTERNAL_TOKEN": "sec-123", "CASCADE_THREAD_ID": "th-9"}):
                    res = dispatch_call("omnichat", "dev-backend", "Build API", workspace_root=ws, backend="claude")
                self.assertEqual(res["status"], "DONE")
                self.assertIn("SubAgentCard OK", res["summary"])
                self.assertEqual(received[0][0], "sec-123")
                self.assertEqual(received[0][1]["cli"], "claude")
                self.assertEqual(received[0][1]["thread_id"], "th-9")
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
