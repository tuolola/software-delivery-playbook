"""Check that inspection cannot start the CLI or ingest the developer's sessions."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Privacy(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.index = self.home / "index"

    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(ROOT / "tools/insights/insights.py"), *args],
            env=dict(os.environ, CODEX_HOME=str(self.home / "empty"), CODEX_SQLITE_HOME=str(self.home),
                     INSIGHTS_DATA=str(self.index), PATH=""),
            cwd=self.home, capture_output=True, encoding="utf8", check=False,
        )

    def test_cloud_requires_explicit_opt_in_before_any_scan(self):
        for command in ("analyze", "update"):
            result = self.invoke(command)
            self.assertEqual(result.returncode, 2)
            self.assertIn("--allow-cloud", result.stderr)
            self.assertFalse(self.index.exists())

    def test_help_and_queries_do_not_create_an_index(self):
        self.assertEqual(self.invoke("--help").returncode, 0)
        for args in (["status"], ["search", "sample"], ["analyze", "--preview"]):
            result = self.invoke(*args)
            self.assertEqual(result.returncode, 2)
            self.assertIn("尚无本机索引", result.stderr)
            self.assertFalse(self.index.exists())

    def test_repository_is_not_a_private_storage_location(self):
        self.index = ROOT / "private"
        result = self.invoke("status")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("仓库以外", result.stderr)


if __name__ == "__main__":
    unittest.main()
