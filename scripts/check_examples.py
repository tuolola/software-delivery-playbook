"""Verify evidence against the shipped sample and the authoritative list of cases."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import struct
import zlib

from checkpoints import STAGES, encode
from coverage_table import summarize
from profiles import BOOKING, make_plan
from studio_lab import MEMBERS, ROOT, SAMPLE, bundle_bytes, require

EVIDENCE = ROOT / "docs/evidence"
SHOTS = {"booking-desktop.png": 1280, "booking-mobile.png": 390, "booking-narrow.png": 320,
         "booking-confirmed.png": 390}


def check_shot(path):
    require(path.parent == EVIDENCE and path.name in SHOTS, "只允许已核对的演练截图")
    data = path.read_bytes()
    require(data.startswith(b"\x89PNG\r\n\x1a\n"), "截图格式错误")
    offset, tags = 8, []
    while offset + 12 <= len(data):
        length, name = struct.unpack_from(">I4s", data, offset)
        end = offset + 8 + length
        require(end + 4 <= len(data) and name in (b"IHDR", b"IDAT", b"IEND"),
                "截图包含额外元数据或缺少内容")
        require(zlib.crc32(data[offset + 4:end]) == struct.unpack_from(">I", data, end)[0], "截图校验错误")
        tags.append(name)
        offset = end + 4
    require(tags and tags[0] == b"IHDR" and tags[-1] == b"IEND" and b"IDAT" in tags
            and len(data) == offset, "截图不完整")
    width, height = struct.unpack_from(">II", data, 16)
    require(width == SHOTS[path.name] and 700 <= height <= 1800, "截图尺寸不符")


def check_booking():
    report = json.loads((EVIDENCE / "rehearsal.json").read_text("utf8"))
    browser = json.loads((EVIDENCE / "browser.json").read_text("utf8"))
    version = (SAMPLE / "VERSION").read_text("utf8").strip()
    require(hashlib.sha256(bundle_bytes(SAMPLE)).hexdigest() == report["sha256"],
            "样例已改变，请重新演练、复核截图和证据")
    require(report["version"] == browser["version"] == version, "演练版本漂移")
    require(report["scaffold"] == dict(initial_gaps=19, after_race=18, production_verified=False),
            "实际验收必须仅关闭已验证的用例")
    require(report["race"] == dict(visitors=12, accepted=1, full=11, restored=1), "库存竞争不符")
    require(report["rollback"]["version"] == version and report["rollback"]["new_write_preserved"]
            and report["rollback"]["retry_unchanged"] and report["rollback"]["cancellation_verified"],
            "回退证据不完整")
    require(browser["keyboardAt320"] and not browser["errors"] and browser["afterLoss"]["recoveredOriginal"]
            and browser["afterLoss"]["serverReceivedWrites"] == 1, "浏览器证据不完整")
    expected = {key: req for req, (_, cases) in BOOKING.items() for key in cases}
    for path in (ROOT / "templates/verification/checklist.csv", EVIDENCE / "booking.csv"):
        data = summarize(path)
        with path.open(encoding="utf8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        require({r["action_id"]: r["requirement"] for r in rows} == expected, "用例和需求映射不一致")
        if path.parent == EVIDENCE:
            require(data["version"] == version and data["actions"]["counts"] == {"通过": len(expected)},
                    "实测证据缺失")
            for row in rows:
                evidence = path.parent / row["evidence"]
                require(evidence.resolve().is_relative_to(EVIDENCE) and evidence.is_file(), "证据链接错误")
        else:
            require(data["actions"]["counts"] == {"待核实": len(expected)}, "模板不应包含已通过结果")
    acceptance = (ROOT / "templates/project/docs/product/ACCEPTANCE.md").read_text("utf8")
    for key, requirement in expected.items():
        require(f"| {key} | {requirement} |" in acceptance, "验收表缺映射 " + key)
    for file in ("docs/stages.md", "skills/product-delivery/SKILL.md"):
        text = (ROOT / file).read_text("utf8")
        for stage in STAGES:
            require(text.count(f"| {stage} ") == 1, file + " 缺阶段或重复 " + stage)


def check_guided():
    """Keep automatic execution, human assessments and external release claims distinct."""
    trial = json.loads((EVIDENCE / "guided.json").read_text("utf8"))
    fresh, existing = trial["new"], trial["existing"]
    preview = json.loads((EVIDENCE / "preview.json").read_text("utf8"))
    rows = (EVIDENCE / "guided-review.md").read_text("utf8")
    assessments = re.findall(r"^\| ([0-9]{2}) \| (自查|说明省略) \| (.+?) \|$", rows, re.M)
    raw = json.dumps(assessments, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    require(preview["assessment_sha256"] == hashlib.sha256(raw).hexdigest(), "阶段复核已改变，请重新核验")
    plan = make_plan("booking", "")
    files = {"studio/" + name: hashlib.sha256((SAMPLE / name).read_bytes()).hexdigest() for name in MEMBERS}
    digest = hashlib.sha256(encode([plan, files])).hexdigest()
    cases = sorted(key for _, cases in BOOKING.values() for key in cases)
    require(fresh["snapshot"] == digest == preview["snapshot"] and preview["version"] == plan["version"],
            "预览源码或计划已改变，需复核证据")
    require(fresh["initial"] == 19 and fresh["unverified"] == 11 and fresh["stage_claims"] == 0
            and fresh["browser"] and fresh["executed"] == preview["executed"] == cases,
            "自动化演练的覆盖边界不符")
    require(existing["before"] == "repair" and existing["invalidated_after_edit"]
            and existing["unchanged_on_resume"] and existing["executed"] == ["A01", "A02"]
            and existing["preserved"] == ["AGENTS.md", "docs/context/NOW.md"], "已有项目接续证据不完整")
    require(preview["assessment"] == [n for n, k, _ in assessments if k == "自查"]
            and preview["skipped_with_reason"] == ["01"] and len(assessments) == 11
            and preview["strict_gaps"] == 0 and preview["repeat_read_unchanged"]
            and preview["other_gaps"]["live"] == ["11", "12", "13"]
            and not any(p["production_verified"] for p in (preview, fresh, existing)), "预览不能替代正式上线")
