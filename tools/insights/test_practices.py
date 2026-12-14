"""Public synthetic fixtures. No access to a user profile or cloud service."""
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import practices as p


def tasks(count):
    return [dict(flow="git", at=1788242885 + i * 86400, sid=f"s{i}", group=f"task{i}", project=f"p{i%2}",
                 goal="提交本轮", correction="", result="已提交", kind="method", lesson="核对源和目标",
                 turns=[dict(seq=i)]) for i in range(count)]


def card(**values):
    return dict(dict(situation="推送", action="核对版本", proof="远端提交相同", limit="只查时不推",
                     stage="release", kind="practice", support=[1, 2, 3], exceptions=[]), **values)


class Recheck(unittest.TestCase):
    def test_packets_exact_coverage_and_last_partial(self):
        data = tasks(161)
        batches = list(p.packets(data[::-1]))
        self.assertEqual([len(rows) for _, rows in batches], [80, 80, 1])
        self.assertEqual([item for group, _ in batches for item in group], data)
        self.assertEqual(batches[-1][1][0][0], 1)
        with self.assertRaises(ValueError):
            list(p.packets(data, 0))

    def test_missing_or_wrong_references(self):
        _, rows = next(p.packets(tasks(4)))
        for bad in [card(support=[]), card(support=[-1]), card(support=[True]), card(exceptions=[3]),
                    card(exceptions=[5]), card(kind="correction"), card(kind="pitfall"), card(proof="")]:
            with self.assertRaises(ValueError):
                p.verify_cards({"cards": [bad]}, rows)
        p.verify_cards({"cards": [card()]}, rows)

    def test_project_and_counter_scope(self):
        data = tasks(4)
        self.assertEqual(p.summarize(card(), data)["scope"], "跨项目候选")
        self.assertIn("反例", p.summarize(card(exceptions=[4]), data)["scope"])
        for item in data:
            item["project"] = "same"
        self.assertEqual(p.summarize(card(), data)["scope"], "局部候选")
        self.assertEqual(p.summarize(card(), data)["evidence"][1]["turns"], [1])

    def test_preview_and_incomplete_snapshot(self):
        status = dict(processed=4, threads=4, remaining=1, pending=0, errors=0, baseline={"missing": 0})
        with patch.object(p, "infer") as model, patch.object(p, "report") as report, \
                patch.object(p, "documents", return_value=tasks(4)), patch.object(p, "status", return_value=status), \
                redirect_stdout(io.StringIO()):
            p.analyze_all(None, Path("."), preview=True)
            with self.assertRaises(ValueError):
                p.analyze_all(None, Path("."), preview=False)
            model.assert_not_called()
            report.assert_not_called()
