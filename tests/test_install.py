"""Installation checks. All destination paths live under a test-only home."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import install  # noqa: E402


class Installation(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name).resolve()
        self.home = self.base / "临时 user"
        self.rules = self.home / ".codex" / "AGENTS.md"
        self.skills = self.home / ".agents" / "skills"

    def invoke(self, *args, target=None, code=0):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(ROOT / "scripts/install.py"),
             *(target or ["--home", str(self.home)]), *args],
            env=dict(os.environ, CODEX_HOME=str(self.base / "do-not-touch")),
            cwd=self.base, capture_output=True, encoding="utf8", check=False,
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertFalse((self.base / "do-not-touch").exists())
        return result.stdout

    def test_default_preview_creates_nothing(self):
        self.assertIn("仅预览", self.invoke())
        self.assertIn("仅预览", self.invoke("--dry-run"))
        self.assertFalse(self.home.exists())

    def test_idempotent_complete_install(self):
        self.invoke("--apply")
        self.assertEqual(self.rules.read_bytes(), (ROOT / "global/AGENTS.md").read_bytes())
        self.assertEqual(len(list(self.skills.glob("*/SKILL.md"))), 15)
        for path in (ROOT / "skills").rglob("*"):
            if path.is_file() and path.suffix in {".md", ".yaml"}:
                self.assertEqual(path.read_bytes(), (self.skills / path.relative_to(ROOT / "skills")).read_bytes())
        self.assertIn("新增 0 个文件", self.invoke("--apply"))
        self.assertFalse((self.home / ".codex/config.toml").exists())

    def test_project_and_specific_skill(self):
        self.home.mkdir()
        self.invoke("--skill", "product-delivery", "--apply", target=["--project", str(self.home)])
        self.assertTrue((self.skills / "product-delivery/references/architecture.md").is_file())
        self.assertEqual(len(list(self.skills.glob("*/SKILL.md"))), 1)
        self.assertFalse((self.home / "AGENTS.md").exists())
        self.assertFalse(self.rules.exists())
        self.invoke("--rules-only", "--apply", target=["--project", str(self.home)])
        self.assertTrue((self.home / "AGENTS.md").is_file())

    def test_existing_rules_preserved(self):
        self.rules.parent.mkdir(parents=True)
        self.rules.write_text("自有内容", encoding="utf8")
        self.invoke("--apply", code=2)
        self.assertFalse(self.skills.exists())
        self.invoke("--skills-only", "--apply")
        self.assertEqual(self.rules.read_text("utf8"), "自有内容")
        self.assertTrue(self.skills.exists())

    def test_conflict_blocks_whole_batch(self):
        conflict = self.skills / "release-and-verify/SKILL.md"
        conflict.parent.mkdir(parents=True)
        conflict.write_bytes(b"custom")
        self.invoke("--apply", code=2)
        self.assertFalse(self.rules.exists())
        self.assertEqual(conflict.read_bytes(), b"custom")
        self.assertFalse((self.skills / "branch-integration-check").exists())

    def test_reject_unknown_name_and_missing_directory(self):
        self.invoke("--skill", "../bad", "--apply", code=2)
        self.invoke("--apply", target=["--project", str(self.home)], code=2)
        self.assertFalse(self.home.exists())

    def test_redirects_are_not_followed(self):
        other = self.base / "other"
        other.mkdir()
        try:
            self.home.symlink_to(other, target_is_directory=True)
        except OSError:
            self.skipTest("Link creation is not available")
        self.invoke("--apply", code=2)
        self.assertEqual(list(other.iterdir()), [])

    def test_late_conflict_does_not_overwrite(self):
        plan = install.preview(install.args_for_install(["--home", str(self.home)]))
        late = plan[2].destination
        late.parent.mkdir(parents=True)
        late.write_bytes(b"concurrent")
        with self.assertRaises(FileExistsError):
            install.apply(plan)
        self.assertFalse(self.rules.exists())
        self.assertEqual(late.read_bytes(), b"concurrent")
        self.assertFalse(plan[1].destination.exists())

    def test_custom_codex_home_affects_rules_only(self):
        custom = self.base / "separate"
        with patch.dict(os.environ, CODEX_HOME=str(custom)), patch.object(Path, "home", return_value=self.home):
            self.assertEqual(install.destinations(install.args_for_install([])),
                             (custom / "AGENTS.md", self.skills))


if __name__ == "__main__":
    unittest.main()
