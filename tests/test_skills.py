from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class SkillDistributionTests(unittest.TestCase):
    def test_skill_has_portable_frontmatter_and_no_placeholders(self) -> None:
        content = (ROOT / "skills/publishing-assurance/SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(content.startswith("---\nname: publishing-assurance\n"))
        self.assertIn("description:", content)
        self.assertNotIn("TODO", content)

    def test_vendor_manifests_target_same_mcp_endpoint(self) -> None:
        endpoint = "https://bigfivekiller.online/mcp/pubassure"
        gemini = json.loads((ROOT / "gemini-extension.json").read_text(encoding="utf-8"))
        claude = json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))
        openai = (ROOT / "skills/publishing-assurance/agents/openai.yaml").read_text(
            encoding="utf-8"
        )
        self.assertEqual(
            gemini["mcpServers"]["publishing-assurance"]["httpUrl"], endpoint
        )
        self.assertEqual(gemini["name"], ROOT.name)
        self.assertEqual(claude["mcpServers"]["publishing-assurance"]["url"], endpoint)
        self.assertIn(endpoint, openai)

    def test_installer_copies_canonical_skill(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            completed = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts/install_agent_skill.py"),
                    "codex",
                    "--destination",
                    directory,
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            installed = Path(directory) / "publishing-assurance/SKILL.md"
            self.assertEqual(
                installed.read_bytes(),
                (ROOT / "skills/publishing-assurance/SKILL.md").read_bytes(),
            )


if __name__ == "__main__":
    unittest.main()
