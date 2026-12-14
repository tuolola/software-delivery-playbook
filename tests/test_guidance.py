"""Check the new entry, read-only routing and the distinction between reports and real runs."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import checkpoints as cp  # noqa: E402
import delivery  # noqa: E402
import guidance  # noqa: E402
import install  # noqa: E402
import verification  # noqa: E402


class Guided(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name).resolve() / "课程 目录"
        self.base.mkdir()
        self.context = self.base / cp.CONTEXT
        self.plan = self.context / "PLAN.json"
        self.source = self.base / "course.py"
        self.proof = self.base / "notes.md"
        self.adopt = ["adopt", "--profile", "site", "--idea", "让访客按类型查找课程"]

    def cli(self, name, *flags):
        data = io.StringIO()
        with redirect_stdout(data):
            code = delivery.main([name, str(self.base), *flags])
        return code, data.getvalue()

    def current(self, phase="preview"):
        code, text = self.cli("next", "--phase", phase, "--json")
        self.assertEqual(code, 0)
        return json.loads(text)

    def setup_product(self):
        self.cli(*self.adopt, "--apply")
        self.source.write_text("def select(value): return value.lower()\n", encoding="utf8")
        self.proof.write_text("用于测试记录的合成观察", encoding="utf8")
        plan = cp.read_object(self.plan)
        plan["source"] = ["course.py"]
        plan["requirements"][0]["cases"] = [
            dict(id="A01", assertion="输入 CLAY 返回 clay"),
            dict(id="A02", assertion="直接回车显示全部课程，键盘焦点可见", method="review")]
        self.plan.write_bytes(cp.encode(plan))

    def record(self, *codes, result="pass", env="local"):
        row = cp.prepare(self.base, codes, result, env, "notes.md", "合成记录，只验证检查器规则")
        cp.write_receipt(self.base, row)

    def stages(self):
        self.record(*[code for code in cp.STAGES if code not in ("13", "14", "15")])

    def verify(self, xml, *, extra="", codes=("A01",), apply=True):
        # Synthetic reports separately exercise parser and runner failure paths.
        code = ("from pathlib import Path\nimport sys\n"
                f"Path(sys.argv[1]).write_text({xml!r}, encoding='utf8')\n" + extra)
        flags = ["--for", *codes] + (["--apply"] if apply else [])
        return self.cli("verify", *flags, "--", sys.executable, "-B", "-c", code, "{junit}")[0]

    def xml(self, name="test_A01_catalog", body=""):
        return f'<testsuite tests="1"><testcase name="{name}">{body}</testcase></testsuite>'

    def test_installed_guides_match_canonical_sources(self):
        args = install.args_for_install(["--project", str(self.base), "--skill", "product-delivery"])
        install.apply(install.preview(args))
        dest = self.base / ".agents/skills/product-delivery"
        self.assertEqual(len(install.GUIDES), 6)
        for name in install.GUIDES:
            self.assertEqual((ROOT / name).read_bytes(), (dest / name).read_bytes())
        self.assertFalse((self.base / "AGENTS.md").exists())
        self.assertTrue(all(i.state == "相同" for i in install.preview(args)))
        (dest / "workflows/recovery.md").write_text("custom", encoding="utf8")
        self.assertEqual(sum(i.state == "冲突" for i in install.preview(args)), 1)

    def test_other_skill_does_not_add_coordinator(self):
        args = install.args_for_install(["--project", str(self.base), "--skill", "quality-verification"])
        install.apply(install.preview(args))
        self.assertFalse((self.base / ".agents/skills/product-delivery").exists())

    def test_adopt_existing_preserves_files(self):
        self.context.mkdir(parents=True)
        files = [self.base / "AGENTS.md", self.context / "NOW.md", self.source, self.base / "README.md"]
        for path in files:
            path.write_bytes(b"keep")
        self.assertEqual(self.current()["state"], "start")
        self.assertEqual(self.cli(*self.adopt)[0], 0)
        self.assertFalse(self.plan.exists())
        self.cli(*self.adopt, "--apply")
        self.assertEqual(self.current()["state"], "plan")
        self.assertTrue(all(p.read_bytes() == b"keep" for p in files))
        self.assertFalse((self.base / ".agents").exists())
        self.assertTrue((self.context / "TASKS.md").exists())
        previous = self.plan.read_bytes()
        with self.assertRaisesRegex(ValueError, "已有"):
            self.cli(*self.adopt, "--apply")
        self.assertEqual(self.plan.read_bytes(), previous)

    def test_adopt_bad_target_fails_before_writing(self):
        (self.context / "NOW.md").mkdir(parents=True)
        with self.assertRaises(ValueError):
            self.cli(*self.adopt, "--apply")
        self.assertFalse(self.plan.exists())
        self.assertFalse((self.context / "TASKS.md").exists())

    def test_next_and_verify_preview_are_read_only(self):
        self.setup_product()
        before = sorted(p for p in self.base.rglob("*"))
        self.assertEqual(self.current()["next"]["code"], "01")
        self.assertEqual(self.verify(self.xml(), extra="Path('created').touch()", apply=False), 0)
        self.assertEqual(before, sorted(p for p in self.base.rglob("*")))
        self.assertFalse((self.base / "created").exists())

    def test_structural_pass_is_not_execution(self):
        self.setup_product()
        self.stages()
        self.record("A01", "A02")
        self.assertEqual(self.cli("check", "--phase", "preview")[0], 0)
        self.assertEqual(self.cli("check", "--phase", "preview", "--strict")[0], 1)
        row = self.current()
        self.assertEqual((row["state"], row["next"]["status"]), ("verify", "unverified"))
        self.assertIn("A02", row["review"])
        self.assertFalse(row["executed"])
        self.assertEqual(self.verify(self.xml()), 0)
        self.assertEqual(self.cli("check", "--phase", "preview", "--strict")[0], 0)
        self.assertEqual(self.current()["state"], "review")
        self.assertEqual(self.current("live")["state"], "review_release")
        self.assertEqual(self.current("live")["next"]["code"], "13")
        self.assertEqual(self.current()["executed"], ["A01"])

    def test_reported_live_incident_has_priority_without_retrying(self):
        self.setup_product()
        self.record("13", result="fail", env="production")
        row = self.current("live")
        self.assertEqual(row["state"], "investigate_live")
        self.assertEqual(row["next"]["code"], "13")
        self.assertIn("只读", row["next"]["action"])
        self.assertEqual(self.current("preview")["next"]["code"], "01")

    def test_bad_runner_missing_report_and_timeout(self):
        self.setup_product()
        command = ["verify", "--for", "A01", "--apply", "--"]
        self.assertEqual(self.cli(*command, sys.executable, "-B", "-c", "pass", "{junit}")[0], 1)
        self.assertEqual(self.current()["next"]["status"], "fail")
        self.assertEqual(self.cli(*command, str(self.base / "non-existent-command"), "{junit}")[0], 1)
        self.assertIn("无法启动", self.current()["blocked"][0]["reason"])
        timeout = verification.subprocess.TimeoutExpired(cmd="test", timeout=1)
        with patch.object(verification.subprocess, "run", side_effect=timeout):
            self.assertEqual(self.verify(self.xml()), 1)
        self.assertIn("超时", self.current()["blocked"][0]["reason"])

    def test_simulation_and_stale_proof_remain_visible(self):
        self.setup_product()
        self.stages()
        self.verify(self.xml())
        self.record("A02", env="simulated")
        self.assertEqual(self.current()["next"]["status"], "simulated")
        self.record("A02")
        self.assertEqual(self.current()["state"], "review")
        report = sorted((self.base / verification.REPORTS).glob("*.json"))[-1]
        report.write_text("{}", encoding="utf8")
        self.assertEqual(self.current()["next"]["status"], "stale")
        self.assertEqual(self.current()["executed"], [])

    def test_failure_overrides_pass_and_blocked_does_not_stop_independent_work(self):
        self.setup_product()
        self.verify(self.xml())
        self.assertEqual(self.verify(self.xml(body="<failure/>")), 1)
        row = self.current()
        self.assertEqual((row["state"], row["next"]["code"]), ("repair", "A01"))
        self.record("01", result="blocked")
        self.record("A01", result="blocked")
        row = self.current()
        self.assertEqual(row["next"]["code"], "02")
        self.assertEqual([x["code"] for x in row["blocked"]], ["01", "A01"])
        self.stages()
        self.record("A02")
        self.assertEqual(self.current("live")["state"], "waiting")

    def test_interrupted_run_invalidates_old_pass(self):
        self.setup_product()
        self.verify(self.xml())
        with patch.object(verification, "execute", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.verify(self.xml())
        row = self.current()
        self.assertEqual(row["executed"], [])
        self.assertEqual(row["blocked"][0]["code"], "A01")
        self.assertIn("尚无结束", row["blocked"][0]["reason"])

    def test_no_command_from_plan_or_without_placeholder(self):
        self.setup_product()
        plan = cp.read_object(self.plan)
        plan["command"] = [sys.executable, "-c", "open('created', 'w').close()"]
        self.plan.write_bytes(cp.encode(plan))
        with self.assertRaises(ValueError):
            self.cli("verify", "--for", "A01", "--apply")
        with self.assertRaises(ValueError):
            self.cli("verify", "--for", "A01", "--apply", "--", *plan["command"])
        with self.assertRaises(ValueError):
            self.verify(self.xml(), codes=["13"])
        self.assertFalse((self.base / "created").exists())
        self.assertFalse((self.context / "receipts").exists())

    def test_invalid_reports_and_missing_codes_never_pass(self):
        self.setup_product()
        for xml in ("", "<html/>", "not xml", "<testsuite/>", self.xml("A010"), self.xml("tA01"),
                    self.xml("A01_A02"), self.xml().replace('<testcase ', '<testcase result="skipped" '),
                    self.xml(body="<skipped/>"), self.xml(body="<error/>"),
                    self.xml().replace('tests="1"', 'tests="2"'), self.xml().replace("tests=", "failures="),
                    "<!DOCTYPE testsuite>" + self.xml()):
            with self.subTest(xml=xml):
                self.assertEqual(self.verify(xml), 1)
                self.assertFalse(self.current()["executed"])
        self.assertEqual(self.verify(self.xml(), codes=["A01", "A02"]), 1)
        self.assertEqual(self.verify(self.xml(), extra="sys.exit(7)"), 1)

    def test_no_raw_command_or_output_in_records(self):
        self.setup_product()
        self.assertEqual(self.verify(self.xml(body="<system-out>local-output-sentinel</system-out>"),
                                     extra="unused = 'local-command-sentinel'"), 0)
        for folder in (self.context / "receipts", self.base / verification.REPORTS):
            for report in folder.glob("*.json"):
                self.assertNotIn("sentinel", report.read_text("utf8"))

    def test_code_or_plan_changed_during_and_after(self):
        self.setup_product()
        self.assertEqual(self.verify(self.xml(), extra="Path('course.py').write_bytes(b'changed')"), 1)
        self.assertFalse(self.current()["executed"])
        self.assertEqual(self.verify(self.xml()), 0)
        self.assertEqual(self.current()["executed"], ["A01"])
        plan = cp.read_object(self.plan)
        plan["version"] = "next-2"
        self.plan.write_bytes(cp.encode(plan))
        self.assertFalse(self.current()["executed"])
        self.source.unlink()
        self.assertIn("course.py", self.current()["next"]["action"])

    def test_untrusted_evidence_cannot_be_promoted(self):
        self.setup_product()
        self.stages()
        row = cp.prepare(self.base, ["A01"], "pass", "local", "notes.md", "手工登记无法冒充执行")
        row["runner"] = verification.FORMAT
        cp.write_receipt(self.base, row)
        self.assertEqual(self.current()["next"]["status"], "unverified")
        plan = cp.read_object(self.plan)
        plan["requirements"][0]["cases"][0]["method"] = "pretend"
        self.plan.write_bytes(cp.encode(plan))
        with self.assertRaises(ValueError):
            self.current()
