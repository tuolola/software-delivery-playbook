"""Versioned evidence checks. A receipt records a human or tool claim, never a permission."""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

from install import check_path
from profiles import PROFILES

STAGES = {
    "01": "验证想法", "02": "产品定义", "03": "技术选型", "04": "交互设计",
    "05": "系统架构", "06": "工程初始化", "07": "功能实现", "08": "审查",
    "09": "测试验收", "10": "安全隐私", "11": "打包", "12": "基础设施",
    "13": "正式发布", "14": "运营复盘", "15": "迭代", "16": "接续与交接"
}
PHASES = {"preview": 10, "package": 11, "ready": 12, "live": 13, "operate": 15}
ENVIRONMENTS = ("local", "simulated", "staging", "production")
RESULTS = ("pass", "fail", "blocked", "skip")
CONTEXT = "docs/context"
EXCLUDE = {".git", ".venv", ".agents", ".codex", "node_modules", "__pycache__", ".pytest_cache",
           ".cache", "private", "sessions", "auth.json", "receipts", ".ssh", ".aws"}
EXCLUDE_EXT = {".log", ".sqlite", ".sqlite3", ".db", ".pem", ".pfx", ".key", ".pyc", ".jsonl"}


def need(condition, text):
    if not condition:
        raise ValueError(text)


def encode(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def excluded(path):
    return (path.name.lower() in EXCLUDE or path.name.lower().startswith(".env")
            or path.suffix.lower() in EXCLUDE_EXT)


def inside(base: Path, relative: str) -> Path:
    """Only literal, project-relative paths, no symlinks or parent traversals."""
    need(isinstance(relative, str) and relative and "\\" not in relative and ":" not in relative
         and all(s not in {"", ".", ".."} for s in relative.split("/")), "请使用项目内的相对文件名和正斜线")
    need(not any(excluded(Path(s)) for s in relative.split("/")), "不能选择私有、缓存或收据路径")
    path = base / relative
    check_path(path)
    need(path.resolve().is_relative_to(base.resolve()), "路径超出项目")
    return path


def read_object(path):
    obj = json.loads(path.read_text(encoding="utf8"))
    need(isinstance(obj, dict), "应为 JSON 对象")
    return obj


def load_plan(base):
    plan = read_object(inside(base, CONTEXT + "/PLAN.json"))
    need(isinstance(plan.get("version"), str) and re.fullmatch(r"[\w.+-]{1,80}", plan["version"]), "版本号无效")
    need(isinstance(plan.get("profile"), str) and plan["profile"] in PROFILES, "未知项目类型")
    need(isinstance(plan.get("source"), list) and all(isinstance(s, str) for s in plan["source"]),
         "source 应列出源码与锁文件相对路径")
    reqs = plan.get("requirements")
    need(isinstance(reqs, list) and reqs, "至少要有一项需求")
    cases, seen = {}, set()
    for req in reqs:
        need(isinstance(req, dict) and re.fullmatch("R[0-9]{2,}", str(req.get("id")))
             and req["id"] not in seen, "需求编号错误或重复")
        seen.add(req["id"])
        need(isinstance(req.get("promise"), str) and req["promise"].strip(), "需求承诺不能为空")
        need(isinstance(req.get("cases"), list) and req["cases"], req["id"] + " 缺少用例")
        for case in req["cases"]:
            need(isinstance(case, dict) and re.fullmatch("A[0-9]{2,}", str(case.get("id")))
                 and case["id"] not in cases, "用例编号错误或重复")
            need(isinstance(case.get("assertion"), str), "用例必须有 assertion 字段")
            need(case.get("method", "test") in ("test", "review"), "用例 method 仅可为 test 或 review")
            cases[case["id"]] = (req["id"], case["assertion"].strip())
    return plan, cases


def fingerprint(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def leaves(path):
    check_path(path)
    if path.is_dir():
        for child in sorted(path.iterdir()):
            if not excluded(child):
                yield from leaves(child)
    elif path.is_file():
        yield path
    else:
        raise ValueError("指定源码不存在或并非常规文件 " + path.name)


def snapshot(base, plan):
    files = {}
    for name in plan["source"]:
        root = inside(base, name)
        members = list(leaves(root))
        need(members, "源码目录没有可核对的文件 " + name)
        for path in members:
            files[path.relative_to(base).as_posix()] = fingerprint(path)
    return hashlib.sha256(encode([plan, files])).hexdigest()


def proof_digest(base, proof):
    path = inside(base, proof)
    need(path.is_file() and path.stat().st_size > 0, "缺少非空证据文件 " + proof)
    need(path.suffix.lower() in {".md", ".txt", ".csv", ".json", ".png", ".xml", ".html"},
         "证据请使用脱敏的报告或截图")
    need(path.resolve() != (base / CONTEXT / "PLAN.json").resolve(), "计划不能作为实际结果")
    if path.suffix.lower() == ".png":
        with path.open("rb") as handle:
            need(handle.read(8) == b"\x89PNG\r\n\x1a\n", "无效截图")
    else:
        text = path.read_text(encoding="utf-8-sig")
        need(text.strip(), "证据内容为空")
        if path.suffix.lower() == ".json":
            need(json.loads(text), "空白 JSON 不能作为证据")
    return fingerprint(path)


def prepare(base, codes, result, environment, proof, note):
    plan, cases = load_plan(base)
    need(codes and len(codes) == len(set(codes)), "必须给出不重复的阶段或用例编号")
    need(all(k in STAGES or k in cases for k in codes), "未知阶段或用例编号")
    need(result in RESULTS and environment in ENVIRONMENTS, "未知证据类型")
    need(isinstance(note, str) and 6 <= len(note.strip()) <= 500, "请写清观察到的结果或限制，6 至 500 个字符")
    if result == "skip":
        need(set(codes) <= {"01", "04"}, "仅允许为已有需求或无界面产品解释省略 01、04 的原因")
    if result == "pass":
        need(plan["source"] and all(assertion for _, assertion in cases.values()), "先补齐源码路径和验收断言")
        if set(codes) & {"13", "14"}:
            need(environment == "production" and plan["profile"] != "booking", "发布与运营须有真实生产证据")
    return {"version": plan["version"], "snapshot": snapshot(base, plan), "codes": list(codes),
            "result": result, "environment": environment, "proof": proof,
            "digest": proof_digest(base, proof), "note": note.strip()}


def write_receipt(base, row):
    folder = base / CONTEXT / "receipts"
    check_path(folder)
    folder.mkdir(exist_ok=True)
    target = folder / (str(time.time_ns()) + ".json")
    with target.open("xb") as file:
        file.write(encode(row))
    return target


def inspect_evidence(base, phase):
    """Return the latest state per goal, retaining weak evidence for the stricter review."""
    plan, cases = load_plan(base)
    digest = snapshot(base, plan)
    folder = base / CONTEXT / "receipts"
    check_path(folder)
    latest = {}
    for path in sorted(folder.glob("*.json")):
        check_path(path)
        need(re.fullmatch("[0-9]{19}", path.stem), "收据文件名异常")
        row = read_object(path)
        need(isinstance(row.get("codes"), list) and row["codes"]
             and all(isinstance(code, str) for code in row["codes"])
             and row.get("result") in RESULTS and row.get("environment") in ENVIRONMENTS
             and isinstance(row.get("note"), str) and 6 <= len(row["note"].strip()) <= 500
             and isinstance(row.get("proof"), str) and row.get("version"), "收据字段不完整")
        for code in row["codes"]:
            latest[code] = row
    goals = {k: title for k, title in STAGES.items() if int(k) <= PHASES[phase] or k == "16"}
    goals.update({key: req + " " + assertion for key, (req, assertion) in cases.items()})
    entries = {}
    for code, label in goals.items():
        row = latest.get(code)
        status = "stale"
        if code in cases and not cases[code][1]:
            status, reason = "blank", "验收断言为空"
        elif not row:
            status, reason = "missing", "无证据"
        elif row["version"] != plan["version"] or row.get("snapshot") != digest:
            reason = "版本、计划或源码已变"
        elif row["result"] not in {"pass", "skip"}:
            status, reason = row["result"], row["result"] + " " + row["note"]
        elif row["result"] == "skip" and code not in ("01", "04"):
            reason = "不允许跳过"
        elif code in ("13", "14") and (row["environment"] != "production" or plan["profile"] == "booking"):
            reason = "缺真实生产证据"
        else:
            try:
                if proof_digest(base, row["proof"]) == row.get("digest"):
                    status, reason = row["result"], ""
                else:
                    reason = "证据文件内容已变"
            except (ValueError, OSError) as error:
                reason = str(error)
        entries[code] = dict(label=label, status=status, reason=reason, receipt=row)
    return plan, digest, entries


def summarize(plan, entries):
    issues = [] if plan["source"] else ["未指定源码路径"]
    for code, item in entries.items():
        if item["reason"]:
            issues.append(f"{code} {item['label']}　{item['reason']}")
    return plan["version"], len(entries), issues


def audit(base, phase):
    plan, _, entries = inspect_evidence(base, phase)
    return summarize(plan, entries)
