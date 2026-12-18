"""Unit tests for the unified 3-CLI bridge and Claude PreToolUse guard support."""

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

from shared.tools.project_loader.cli_bridge import ensure_cli_bridge, project_dirs


class CliBridgeTests(unittest.TestCase):
    def test_creates_symlinks_without_dumping_dev_skills(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            pdir = pathlib.Path(tmp) / "DemoApp"
            (pdir / "skills" / "demo-skill").mkdir(parents=True)
            (pdir / "skills" / "demo-skill" / "SKILL.md").write_text("---\nname: demo-skill\n---\n", encoding="utf-8")
            (pdir / "project.yaml").write_text('project:\n  id: demoapp\n  plugins: ["agy-fast"]\n', encoding="utf-8")

            res = ensure_cli_bridge(pdir)
            self.assertEqual(res["linked_skills"], ["demo-skill"])
            self.assertEqual(res["mcp_servers"], [])
            self.assertEqual((pdir / "CLAUDE.md").read_text(encoding="utf-8").strip(), "@AGENTS.md")
            self.assertEqual((pdir / "GEMINI.md").read_text(encoding="utf-8").strip(), "@AGENTS.md")
            self.assertTrue((pdir / ".agent" / "skills").is_symlink())
            self.assertTrue((pdir / ".claude" / "commands").is_symlink())
            self.assertEqual(json.loads((pdir / ".mcp.json").read_text(encoding="utf-8")), {"mcpServers": {}})
            settings = json.loads((pdir / ".claude" / "settings.json").read_text(encoding="utf-8"))
            self.assertIn("Bash(python3 *memory_manager*)", settings["permissions"]["allow"])
            self.assertIn("🎭 Role:", (pdir / ".claude" / "agents" / "core-coder.md").read_text(encoding="utf-8"))
            guard_txt = (pdir / ".agents" / "rules" / "core-guardrails.md").read_text(encoding="utf-8")
            self.assertIn("🎭 Role:", guard_txt)
            self.assertIn("memory_manager", guard_txt)
            self.assertIn("Triage Gate", guard_txt)
            self.assertIn("GO", (pdir / ".agents" / "workflows" / "triage.md").read_text(encoding="utf-8"))
            self.assertIn('sandbox_mode = "workspace-write"', (pdir / ".codex" / "config.toml").read_text(encoding="utf-8"))

    def test_syncs_declared_mcp_plugins_from_manifest(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            pdir = pathlib.Path(tmp) / "McpApp"
            pdir.mkdir(parents=True)
            (pdir / "project.yaml").write_text(
                'project:\n  id: mcpapp\n  plugins: ["mcp-github", "mcp-code-graph-rag", "mcp-stitch", "agy-fast"]\n',
                encoding="utf-8",
            )

            res = ensure_cli_bridge(pdir)
            self.assertEqual(res["mcp_servers"], ["mcp-code-graph-rag", "mcp-github", "mcp-stitch"])
            self.assertEqual(res["codex_mcp"], ["mcp-code-graph-rag", "mcp-github", "mcp-stitch"])
            mcp = json.loads((pdir / ".mcp.json").read_text(encoding="utf-8"))
            self.assertIn("mcp-github", mcp["mcpServers"])
            self.assertEqual(mcp["mcpServers"]["mcp-stitch"]["type"], "http")
            self.assertNotIn("agy-fast", mcp["mcpServers"])
            self.assertIn("SQLITE_GRAPH_PATH", mcp["mcpServers"]["mcp-code-graph-rag"]["env"])
            toml = (pdir / ".codex" / "config.toml").read_text(encoding="utf-8")
            self.assertIn('[mcp_servers."mcp-github"]', toml)
            self.assertIn('url = "https://stitch.googleapis.com/mcp"', toml)
            self.assertIn("SQLITE_GRAPH_PATH", toml)

    def test_check_reports_drift_without_writing(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            pdir = pathlib.Path(tmp) / "OldApp"
            (pdir / ".agents" / "rules").mkdir(parents=True)
            (pdir / "project.yaml").write_text("project:\n  id: oldapp\n", encoding="utf-8")
            (pdir / "CLAUDE.md").write_text("riêng của dự án\n", encoding="utf-8")
            old_rule = pdir / ".agents" / "rules" / "core-guardrails.md"
            old_rule.write_text("luật cũ: PLAN.md\n", encoding="utf-8")
            res = ensure_cli_bridge(pdir, check=True)
            self.assertIn(".agents/rules/core-guardrails.md", res["changed"])
            self.assertIn("GEMINI.md", res["changed"])
            self.assertNotIn("CLAUDE.md", res["changed"], "không ghi đè CLAUDE.md riêng")
            self.assertEqual(old_rule.read_text(encoding="utf-8"), "luật cũ: PLAN.md\n", "--check không được ghi")
            self.assertFalse((pdir / ".claude").exists())
            ensure_cli_bridge(pdir)
            self.assertIn("PLAN.html", old_rule.read_text(encoding="utf-8"))
            self.assertEqual((pdir / "CLAUDE.md").read_text(encoding="utf-8"), "riêng của dự án\n")
            self.assertEqual(ensure_cli_bridge(pdir, check=True)["changed"], [], "đồng bộ xong thì hết lệch")

    def test_project_dirs_includes_app_and_skips_alias(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            ws = pathlib.Path(tmp)
            for d in ("cascade/app", "Beta", "NoManifest"):
                (ws / d).mkdir(parents=True)
            (ws / "cascade" / "app" / "project.yaml").write_text("project:\n  id: cascade\n", encoding="utf-8")
            (ws / "Beta" / "project.yaml").write_text("project:\n  id: beta\n", encoding="utf-8")
            (ws / "Cascade").symlink_to("cascade/app")
            self.assertEqual(project_dirs(ws), [ws / "cascade" / "app", ws / "Beta"])

    def test_pre_tool_guard_accepts_claude_tool_input_payload(self) -> None:
        guard = pathlib.Path(__file__).resolve().parents[1] / "shared" / "tools" / "guardrails" / "pre_tool_guard.py"
        payload = json.dumps({"tool_input": {"command": "docker stop kanboard"}})
        proc = subprocess.run([sys.executable, str(guard)], input=payload, text=True, capture_output=True, check=False)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("kanboard", proc.stderr)


if __name__ == "__main__":
    unittest.main()
