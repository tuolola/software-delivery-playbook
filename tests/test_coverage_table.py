"""Verify conservative aggregation across evidence, entries and versions."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import coverage_table as matrix  # noqa: E402


class EvidenceCounts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.table = Path(tmp.name) / "test.csv"
        with (ROOT / "templates/verification/checklist.csv").open(encoding="utf8", newline="") as handle:
            self.rows = list(csv.DictReader(handle))

    def summary(self):
        with self.table.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=matrix.FIELDS)
            writer.writeheader()
            writer.writerows(self.rows)
        return matrix.summarize(self.table)

    def test_pending_is_not_success(self):
        data = self.summary()
        self.assertEqual([data[key]["total"] for key in ("requirements", "entries", "actions")], [4, 3, 8])
        self.assertEqual(data["actions"]["counts"], {"待核实": 8})

    def test_failed_action_blocks_shared_entry(self):
        for row in self.rows:
            row.update(status="通过", version="test-1", actual="已完成", evidence="file.md", reason="")
        self.rows[0].update(status="失败", reason="超出预期值")
        summary = self.summary()
        self.assertEqual(summary["entries"]["counts"], {"失败": 1, "通过": 2})
        self.assertEqual(summary["requirements"]["status"]["R01"], "失败")
        self.rows[0]["status"] = "跳过"
        self.assertEqual(self.summary()["entries"]["status"]["E01"], "待核实")

    def test_invalid_rows(self):
        self.rows[0].update(status="通过")
        with self.assertRaises(ValueError):
            self.summary()
        self.rows[0].update(version="old", actual="已验证", evidence="file.md")
        self.rows[1].update(status="通过", version="current", actual="已验证", evidence="file.md")
        with self.assertRaises(ValueError):
            self.summary()
        self.rows[0].update(version="current", action_id="A02")
        with self.assertRaises(ValueError):
            self.summary()
