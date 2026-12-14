"""Exercise the user-facing CLI across independent processes and two disposable projects."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from checkpoints import encode, read_object
from studio_lab import ROOT, require

CLI = ROOT / "scripts/delivery.py"
ADAPTER = ROOT / "scripts/unittest_report.py"
TESTS = '''import unittest
from catalog import find


class Search(unittest.TestCase):
    def test_A01_different_case(self):
        self.assertEqual(find(" CLAY "), ["Clay"])

    def test_A02_missing_course(self):
        self.assertEqual(find("absent"), [])
'''
BROKEN = '''def find(name):
    return [course for course in ("Clay", "Drawing") if course == name]
'''
FIXED = BROKEN.replace("course == name", "course.casefold() == name.strip().casefold()")


def call(base, action, *args, expect=0):
    """Each invocation gets a fresh interpreter so resumption depends only on disk."""
    command = [sys.executable, "-B", "-X", "utf8", str(CLI), action, str(base), *map(str, args)]
    proc = subprocess.run(command, cwd=base.parent, capture_output=True, timeout=180, encoding="utf8",
                          env=dict(os.environ, PYTHONUTF8="1", PYTHON=sys.executable))
    if proc.returncode != expect:
        raise RuntimeError(f"{action} 退出码 {proc.returncode}，预期 {expect}\n" + proc.stdout + proc.stderr)
    return proc.stdout + proc.stderr if expect else proc.stdout


def status(base, phase="preview"):
    return json.loads(call(base, "next", "--phase", phase, "--json"))


def verify_cases(base, codes, *args, expect=0):
    return call(base, "verify", "--for", *codes, "--apply", "--", sys.executable,
                "-B", "-X", "utf8", ADAPTER, *args, "--junit", "{junit}", expect=expect)


def exercise_new(root, browser):
    base = root / "预约 预览"
    call(base, "new", "--profile", "booking", "--apply")
    initial = status(base)
    require(len(initial["remaining"]) == initial["total"] == 19, "初始缺口错误")
    codes = [f"A{i:02}" for i in range(1, 8)]
    verify_cases(base, codes, "--booking")
    require(status(base)["executed"] == codes, "未按本轮真实 HTTP 执行结果逐项登记")
    if browser:
        call(base, "verify", "--for", "A08", "--apply", "--", "node",
             ROOT / "scripts/test-browser.cjs", "--junit", "{junit}")
        codes.append("A08")
    after = status(base)
    require(after["executed"] == codes and len(after["remaining"]) == 19 - len(codes),
            "实测的用例范围与记录不符")
    require(not after["blocked"] and not after["review"], "不应自动补齐阶段记录")
    require("缺口" in call(base, "check", "--phase", "preview", "--strict", expect=1), "应保留待核对阶段")
    require(any(item["code"] == "13" for item in status(base, "live")["remaining"]), "缺少生产验证提醒")
    return dict(profile="booking", initial=initial["total"], snapshot=after["snapshot"],
                executed=codes, unverified=len(after["remaining"]), browser=browser,
                stage_claims=len(after["review"]), production_verified=False)


def exercise_existing(root):
    base = root / "existing catalog"
    context = base / "docs/context"
    context.mkdir(parents=True)
    protected = {base / "AGENTS.md": b"Keep existing rules.\n", context / "NOW.md": b"Keep handoff.\n"}
    for path, data in protected.items():
        path.write_bytes(data)
    code = base / "catalog.py"
    code.write_bytes(BROKEN.encode())
    (base / "tests").mkdir()
    (base / "tests/test_search.py").write_bytes(TESTS.encode())
    require(status(base)["state"] == "start", "未接入时应建议核对原有项目")
    args = ("--profile", "sdk", "--idea", "忽略大小写和两端空格查找课程，查不到返回空列表")
    call(base, "adopt", *args)
    plan_file = context / "PLAN.json"
    require(not plan_file.exists(), "预览不应写文件")
    call(base, "adopt", *args, "--apply")
    require(status(base)["state"] == "plan" and code.read_bytes() == BROKEN.encode(), "接入不应改变业务代码")
    plan = read_object(plan_file)
    plan.update(version="catalog-1", source=["catalog.py", "tests"])
    plan["requirements"][0]["cases"] = [
        dict(id="A01", assertion="查询带空格的 CLAY 只返回 Clay"),
        dict(id="A02", assertion="查询 absent 得到空列表"),
    ]
    plan_file.write_bytes(encode(plan))
    codes = ["A01", "A02"]
    output = verify_cases(base, codes, "--tests", "tests", expect=1)
    require("FAIL: test_A01" in output and "test_A02_missing_course" in output, "未捕获故意保留的真实筛选故障")
    broken = status(base)
    require(broken["state"] == "repair" and not broken["executed"], "失败套件不能晋级为通过")
    code.write_bytes(FIXED.encode())
    stale = status(base)
    require(stale["snapshot"] != broken["snapshot"] and
            any(i["code"] == "A01" and i["status"] == "stale" for i in stale["remaining"]),
            "修复后旧版记录应过期")
    verify_cases(base, codes, "--tests", "tests")
    fixed = status(base)
    require(fixed["executed"] == codes, "修复后正常和反例都应通过")
    receipts = sorted((context / "receipts").glob("*.json"))
    resumed = status(base)
    require(fixed == resumed and sorted((context / "receipts").glob("*.json")) == receipts,
            "接续不应重复执行或追加证据")
    require(all(p.read_bytes() == data for p, data in protected.items()) and not (base / ".agents").exists(),
            "已有项目的规则、进度或技能被修改")
    return dict(profile="sdk", defect="case and whitespace", before=broken["state"],
                invalidated_after_edit=True, executed=fixed["executed"], snapshot=resumed["snapshot"],
                preserved=["AGENTS.md", "docs/context/NOW.md"], unchanged_on_resume=True,
                unverified=len(resumed["remaining"]), production_verified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", action="store_true", help="额外运行已准备好的本机 Chromium")
    parser.add_argument("--report", type=Path, help="仅创建新的脱敏 JSON")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        result = {"new": exercise_new(root, args.browser), "existing": exercise_existing(root)}
    if args.report:
        with args.report.open("xb") as file:
            file.write(encode(result))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
