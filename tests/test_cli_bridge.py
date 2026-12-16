"""Unit tests for the unified 3-CLI bridge and Claude PreToolUse guard support."""

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

from shared.tools.project_loader.cli_bridge import ensure_cli_bridge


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

    def test_pre_tool_guard_accepts_claude_tool_input_payload(self) -> None:
        guard = pathlib.Path(__file__).resolve().parents[1] / "shared" / "tools" / "guardrails" / "pre_tool_guard.py"
        payload = json.dumps({"tool_input": {"command": "docker stop kanboard"}})
        proc = subprocess.run([sys.executable, str(guard)], input=payload, text=True, capture_output=True, check=False)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("kanboard", proc.stderr)


if __name__ == "__main__":
    unittest.main()
