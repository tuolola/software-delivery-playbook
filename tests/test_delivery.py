"""Exercise the actual scaffold and versioned evidence ledger, including stale results."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import checkpoints as cp  # noqa: E402
import delivery  # noqa: E402
import eval_routing  # noqa: E402
import profiles  # noqa: E402


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve() / "预约 演练"
        self.plan = self.base / "docs/context/PLAN.json"
        self.proof = self.base / "proof.md"

    def run_tool(self, task, *extra):
        with redirect_stdout(io.StringIO()):
            return delivery.main([task, str(self.base), *extra])

    def setup_demo(self):
        self.run_tool("new", "--profile", "booking", "--apply")
        self.proof.write_text("synthetic check, nothing published", encoding="utf8")
        return cp.load_plan(self.base)

    def save(self, *codes, env="local", result="pass", proof="proof.md"):
        return self.run_tool("record", "--for", *codes, "--environment", env,
                             "--proof", proof, "--result", result, "--note", "仅用于测试证据归档规则", "--apply")

    def complete(self):
        _, cases = self.setup_demo()
        self.save(*(f"{i:02}" for i in range(1, 11)), "16", *cases)
        self.assertEqual(self.run_tool("check", "--phase", "preview"), 0)
        self.assertEqual(self.run_tool("check", "--phase", "package"), 1)

    def test_preview_every_profile(self):
        for profile in profiles.PROFILES:
            flags = ["--profile", profile] + ([] if profile == "booking" else ["--idea", "测试项目"])
            self.assertEqual(self.run_tool("new", *flags), 0)
            self.assertFalse(self.base.exists())

    def test_blank_and_duplicate_destinations(self):
        with self.assertRaises(ValueError):
            self.run_tool("new", "--profile", "admin", "--apply")
        self.assertFalse(self.base.exists())
        self.run_tool("new", "--profile", "admin", "--idea", "核对商品库存", "--apply")
        for file in ("START.md", "README.md", "docs/context/PLAN.json"):
            self.assertIn("核对商品库存", (self.base / file).read_text("utf8"))
        self.assertEqual(self.run_tool("check", "--phase", "preview"), 1)
        with self.assertRaises(ValueError):
            self.run_tool("new", "--profile", "booking", "--apply")
        self.assertFalse((self.base / "studio").exists())

    def test_scaffold_contents(self):
        plan, cases = self.setup_demo()
        self.assertEqual(len(list((self.base / ".agents/skills").glob("*/SKILL.md"))), 15)
        self.assertTrue((self.base / "studio/server.py").is_file())
        self.assertTrue((self.base / "docs/context/TASKS.md").is_file())
        self.assertFalse((self.base / ".codex").exists())
        self.assertIn("product-delivery", (self.base / "AGENTS.md").read_text("utf8"))
        self.assertEqual(len(cases), 8)
        self.assertEqual(len(plan["requirements"]), 4)
        self.assertEqual(len(cp.audit(self.base, "preview")[2]), 19)
        self.assertEqual(self.run_tool("check", "--phase", "live"), 1)

    def test_no_result_without_explicit_apply(self):
        self.setup_demo()
        self.run_tool("record", "--for", "03", "--environment", "local", "--proof", "proof.md",
                      "--result", "pass", "--note", "仅用于回归测试")
        self.assertFalse((self.plan.parent / "receipts").exists())

    def test_never_promote_demo_or_fake_skip(self):
        self.complete()
        for env in cp.ENVIRONMENTS:
            with self.assertRaises(ValueError):
                self.save("13", env=env)
        with self.assertRaises(ValueError):
            self.save("A08", result="skip")
        with self.assertRaises(ValueError):
            self.save("10", result="skip")
        self.save("04", result="skip")
        self.assertFalse(cp.audit(self.base, "preview")[2])

    def test_changes_invalidate_old_results(self):
        self.complete()
        self.proof.write_text("modified", encoding="utf8")
        self.assertEqual(len(cp.audit(self.base, "preview")[2]), 19)
        self.save("02")
        self.assertEqual(len(cp.audit(self.base, "preview")[2]), 18)
        (self.base / "studio/public/app.js").write_text("changed", encoding="utf8")
        self.assertEqual(len(cp.audit(self.base, "preview")[2]), 19)
        self.save("02")
        plan = json.loads(self.plan.read_text("utf8"))
        plan["version"] = "studio-2"
        self.plan.write_bytes(cp.encode(plan))
        self.assertEqual(len(cp.audit(self.base, "preview")[2]), 19)

    def test_failure_after_pass_wins(self):
        self.complete()
        self.save("A07", result="fail")
        errors = cp.audit(self.base, "preview")[2]
        self.assertEqual(len(errors), 1)
        self.assertIn("A07 R03", errors[0])
        self.save("A07")
        self.assertFalse(cp.audit(self.base, "preview")[2])
        self.proof.unlink()
        self.assertTrue(cp.audit(self.base, "preview")[2])

    def test_unsafe_and_invalid_proofs(self):
        self.setup_demo()
        for file in ("../outside.txt", "/tmp/file", "private/proof.md", "unknown", ".env", "docs/context/PLAN.json"):
            with self.subTest(file=file), self.assertRaises(ValueError):
                self.save("09", proof=file)
        for codes in (("02", "02"), ("99",), ("A09",)):
            with self.assertRaises(ValueError):
                self.save(*codes)
        plan, _ = cp.load_plan(self.base)
        plan["requirements"][0]["cases"][1]["id"] = "A01"
        self.plan.write_bytes(cp.encode(plan))
        with self.assertRaises(ValueError):
            cp.audit(self.base, "preview")

    def test_non_demo_requires_production_evidence(self):
        self.run_tool("new", "--profile", "sdk", "--idea", "验证发布入口", "--apply")
        self.proof.write_text("synthetic only", encoding="utf8")
        plan, _ = cp.load_plan(self.base)
        plan["source"] = ["src"]
        plan["requirements"][0]["cases"][0]["assertion"] = "导入成功"
        self.plan.write_bytes(cp.encode(plan))
        with self.assertRaises(ValueError):
            self.save("09")
        (self.base / "src").mkdir()
        (self.base / "src/code.js").write_text("export const x = 1", encoding="utf8")
        self.save(*[k for k in cp.STAGES if k not in ("13", "14")], "A01")
        self.assertEqual(self.run_tool("check", "--phase", "ready"), 0)
        self.assertEqual(self.run_tool("check", "--phase", "live"), 1)
        with self.assertRaises(ValueError):
            self.save("13", env="staging")
        self.save("13", env="production")
        self.assertEqual(self.run_tool("check", "--phase", "live"), 0)
        self.assertEqual(self.run_tool("check", "--phase", "operate"), 1)


class Routing(unittest.TestCase):
    def test_blind_questions_and_negative_scoring(self):
        descriptions, sample = eval_routing.materials()
        self.assertEqual((len(descriptions), len(sample)), (15, 45))
        case = dict(skill="chosen", scenario="negative", expected="hidden expected",
                    effect="remote", prompt="independent question")
        prompt, _ = eval_routing.request({"chosen": "some description"}, [case])
        self.assertNotIn(case["expected"], prompt)
        self.assertNotIn("negative", prompt)
        response = {"results": [dict(i=1, skill="none", effect="local")]}
        result = eval_routing.score([case], response)
        self.assertEqual((result["route"], result["effect"]), (1, 0))
        response["results"][0]["skill"] = "chosen"
        self.assertEqual(eval_routing.score([case], response)["route"], 0)
        with self.assertRaises(ValueError):
            eval_routing.score([case], {"results": []})
