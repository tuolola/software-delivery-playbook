"""Run an explicitly supplied local test command and retain only scoped JUnit facts."""

from __future__ import annotations

import hashlib
import re
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from checkpoints import (encode, fingerprint, inside, load_plan, need, read_object,
                         snapshot, write_receipt)

FORMAT = "playbook-junit-v1"
REPORTS = "reports/verification"
MARKER = "{junit}"
CASE = re.compile(r"(?<![A-Za-z0-9])A[0-9]{2,}(?![A-Za-z0-9])", re.I)
LIMIT = 8 * 1024 * 1024
NOTES = {
    "running": "测试已开始，尚无结束报告。先查运行状态再重试。",
    "passed": "本机命令成功，报告中指定用例均已执行且无失败或跳过。",
    "exit": "测试命令返回非零退出码。核对本轮失败输出。",
    "missing": "本轮没有生成可读取的独立 JUnit 报告。",
    "invalid": "测试报告未通过格式、大小或用例数量检查。",
    "incomplete": "本轮有失败、跳过或缺失的指定用例，请核对报告。",
    "timeout": "本轮测试超时，先核对残留进程和已发生的写入。",
    "startup": "本轮命令无法启动，请核对可执行文件和运行环境。",
    "changed": "执行期间计划或源码发生变化，本轮不能计为通过。",
}


def parse_report(path: Path, codes: list[str]) -> dict:
    """Reject empty, ambiguous or partial runs. Never copy arbitrary output into receipts."""
    need(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= LIMIT, "报告缺失或过大")
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    need(len(raw) <= LIMIT and "<!DOCTYPE" not in text.upper() and "<!ENTITY" not in text.upper(),
         "报告含不支持的 XML 声明")
    root = ET.fromstring(text)
    need(root.tag in {"testsuite", "testsuites"}, "只接受 JUnit testsuite 或 testsuites")
    tests = list(root.iter("testcase"))
    need(tests and all(t.get("name", "").strip() for t in tests), "报告无命名测试")
    counts = {code: 0 for code in codes}
    errors = skipped = 0
    for suite in (*root.iter("testsuites"), *root.iter("testsuite")):
        if "tests" in suite.attrib:
            need(int(suite.get("tests")) == sum(1 for _ in suite.iter("testcase")), "测试总数与明细不符")
        for flag in ("errors", "failures", "skipped", "disabled"):
            if int(suite.get(flag, "0")) != 0:
                errors += 1
    for test in tests:
        names = {match.upper() for match in CASE.findall(test.get("name"))}
        need(len(names) <= 1, "每个测试名称只能绑定一个用例编号")
        status = test.get("status", "").lower()
        outcome = test.get("result", "").lower()
        if (status not in {"", "passed", "run", "success", "completed"}
                or outcome not in {"", "passed", "success", "completed"}):
            errors += 1
        if test.find("skipped") is not None:
            skipped += 1
        if test.find("error") is not None or test.find("failure") is not None:
            errors += 1
        for name in names & counts.keys():
            counts[name] += 1
    return dict(tests=len(tests), matched=counts, clean=not (errors or skipped),
                junit_sha256=hashlib.sha256(raw).hexdigest())


def accepted(report: dict, codes: list[str]) -> bool:
    matches = report.get("matched")
    total = report.get("tests")
    return (type(report.get("exit")) is int and report["exit"] == 0 and report.get("clean") is True
            and isinstance(matches, dict) and set(matches) == set(codes)
            and all(type(n) is int and n > 0 for n in matches.values())
            and type(total) is int and total >= sum(matches.values())
            and bool(re.fullmatch("[a-f0-9]{64}", str(report.get("junit_sha256")))))


def has_run(base: Path, row: dict) -> bool:
    """A consistency check, never a signature or a claim about assertion quality."""
    if row.get("runner") != FORMAT or row["environment"] != "local" or row["result"] != "pass":
        return False
    if not re.fullmatch(REPORTS + r"/[0-9]{19}\.json", row["proof"]):
        return False
    report = read_object(inside(base, row["proof"]))
    return (report.get("format") == FORMAT and report.get("outcome") == "passed"
            and report.get("snapshot") == row["snapshot"] and report.get("version") == row["version"]
            and report.get("codes") == row["codes"] and accepted(report, row["codes"]))


def save_run(base: Path, initial: dict, outcome: str, facts: dict) -> Path:
    """Append, including a start record so a cancelled rerun cannot leave an older pass current."""
    report = dict(initial, format=FORMAT, outcome=outcome, **facts)
    relative = f"{REPORTS}/{time.time_ns()}.json"
    path = inside(base, relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as file:
        file.write(encode(report))
    result = "pass" if outcome == "passed" else "fail"
    if outcome in ("running", "timeout", "startup", "changed"):
        result = "blocked"
    row = dict(initial, runner=FORMAT, result=result, environment="local", note=NOTES[outcome],
               proof=relative, digest=fingerprint(path))
    write_receipt(base, row)
    return path


def execute(base: Path, command: list[str], codes: list[str], timeout: int):
    """Only caller-supplied arguments are executed, never strings read from project files."""
    facts = {}
    with tempfile.TemporaryDirectory(prefix="playbook-junit-") as tmp:
        path = Path(tmp) / "current.xml"
        args = [part.replace(MARKER, str(path)) for part in command]
        try:
            proc = subprocess.run(args, cwd=base, shell=False, timeout=timeout, check=False,
                                  stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return "timeout", facts
        except OSError:
            return "startup", facts
        facts["exit"] = proc.returncode
        if not path.is_file():
            return ("exit" if proc.returncode else "missing"), facts
        try:
            facts.update(parse_report(path, codes))
        except (ET.ParseError, ValueError, OSError, LookupError):
            return "invalid", facts
    if proc.returncode:
        return "exit", facts
    return ("passed" if accepted(facts, codes) else "incomplete"), facts


def verify(base, codes, command, timeout, apply, *, announce=print):
    plan, cases = load_plan(base)
    need(codes and set(codes) <= cases.keys() and len(codes) == len(set(codes)), "只可验证不重复的已知用例")
    need(plan["source"] and all(a for _, a in cases.values()), "先补齐源码路径和验收断言")
    need(command and command[0] and MARKER not in command[0]
         and sum(p.count(MARKER) for p in command) == 1, "请在 -- 后传入已核实的测试命令和一个 {junit} 输出占位符")
    need(1 <= timeout <= 7200, "超时范围为 1 至 7200 秒")
    reports = inside(base, REPORTS)
    for name in plan["source"]:
        source = inside(base, name)
        need(not reports.is_relative_to(source) and not source.is_relative_to(reports),
             "请将 reports/verification 排除在源码范围之外")
    initial = dict(version=plan["version"], snapshot=snapshot(base, plan), codes=list(codes))
    if not apply:
        announce(f"仅预览。将在目标项目运行指定的本机命令，核对 {', '.join(codes)}。未运行、未写入。")
        return 0
    save_run(base, initial, "running", {})
    outcome, facts = execute(base, command, codes, timeout)
    try:
        after = snapshot(base, load_plan(base)[0])
    except (ValueError, OSError):
        after = None
    if after != initial["snapshot"]:
        outcome = "changed"
    path = save_run(base, initial, outcome, facts)
    announce(f"{NOTES[outcome]} {path.relative_to(base).as_posix()}")
    return int(outcome != "passed")
