"""Check completeness and referential integrity without disclosing private text."""

from __future__ import annotations

import json
import re
from urllib.parse import unquote

from common import REPORT, SENSITIVE, digest, getmeta
from curate import load_briefs, prepare
from distill import documents
from lookup import status
from notes import revision
from signals import rule_list
from workflows import load_cards

LINK = re.compile(r"\]\(([^)\n]+)\)")


def check_links(base):
    targets = {}
    failed = []
    count = 0
    files = list(base.rglob("*.md"))
    for p in files:
        text = p.read_text(encoding="utf8")
        for v in LINK.findall(text):
            count += 1
            if v.startswith("codex://threads/") and re.fullmatch(r"codex://threads/[0-9a-f-]{36}", v):
                continue
            rel, _, anchor = v.partition("#")
            target = (p.parent / unquote(rel)).resolve() if rel else p.resolve()
            if not target.is_relative_to(base.resolve()):
                failed.append(p.name)
                continue
            if target not in targets:
                targets[target] = (
                    None
                    if not target.is_file()
                    else set(re.findall(r'<a id="([^"]+)"></a>', target.read_text(encoding="utf8")))
                )
            if targets[target] is None or (anchor and anchor not in targets[target]):
                failed.append(p.name)
    return len(files), count, failed


def check(c, require_complete=False, *, links=True):
    info = status(c)
    issues = []
    notices = []

    def expect(ok, msg):
        if not ok:
            issues.append(msg)

    def scalar(query):
        return c.execute(query).fetchone()[0]

    expect(scalar("PRAGMA quick_check") == "ok", "SQLite 数据页校验失败")
    expect(not c.execute("PRAGMA foreign_key_check").fetchall(), "数据关联缺失")
    expect(info["threads"] > 0, "没有活动会话")
    expect(
        scalar("SELECT count(DISTINCT substr(replace(sid,'-',''),1,12)) FROM threads WHERE active")
        == info["threads"],
        "存在短标识冲突，请使用完整标识或扩大短标识位数",
    )
    expect(info["threads"] == info["snapshot"].get("union"), "来源清单与本地索引条数不符")
    b = info["baseline"]
    if b["count"]:
        expect(b["valid"], "初始会话标识清单摘要不符")
        expect(not b["missing"], "当前快照缺少初始会话，请运行 status --json 核对标识")
    elif require_complete:
        issues.append("尚无完整 App Server 初始核对记录")
    expect(not info["errors"] and not info["snapshot"].get("issues"), "读取有告警，核查覆盖报告")
    expect(not info["snapshot"].get("variantReadErrors"), "旧片段存在读取异常")
    expect(scalar("SELECT count(*) FROM turns") == scalar("SELECT count(*) FROM search"), "全文索引数量不符")
    expect(
        not scalar("SELECT count(*) FROM turns t LEFT JOIN search s ON s.rowid=t.rowid WHERE s.rowid IS NULL"),
        "全文索引缺失",
    )
    if require_complete:
        for name, sql in [
            ("会话", "SELECT title,project FROM threads"),
            ("索引", "SELECT user,answer FROM turns"),
            ("旧片段", "SELECT content FROM variants"),
            ("归纳", "SELECT result FROM cache"),
        ]:
            flagged = sum(any(SENSITIVE.search(text) for text in r) for r in c.execute(sql))
            expect(not flagged, f"{name}有 {flagged} 条疑似敏感记录，需在本机核对")
    selected = set()
    for r in c.execute("SELECT t.ids FROM turns t JOIN threads h ON t.sid=h.sid WHERE h.active"):
        selected.update(json.loads(r[0]))
    unique = set()
    for r in c.execute("SELECT ids FROM unique_turns"):
        unique.update(json.loads(r[0]))
    expect(unique == selected and len(unique) == info["messages"], "用户消息有遗漏或重复")
    seen = set()
    tasks = documents(c)
    for task in tasks:
        for row in task["turns"]:
            if row["tid"] in seen:
                issues.append("任务解释重复")
            seen.add(row["tid"])
    expect(len(seen) == info["processed"], "归纳任务与轮次数不一致")
    if info["remaining"]:
        (issues if require_complete else notices).append(f"待归纳 {info['remaining']} 轮")
    if require_complete:
        expect(info["appRead"] == info["threads"], "部分主会话尚未使用 App Server 核对")
        expect(not info["snapshot"].get("skippedUnlinked"), "仍有未匹配的日志片段")
        expect(not info["snapshot"].get("offline"), "严格核对请先运行一次联网模式的 scan")
        rules, pending = rule_list(c)
        expect(not pending, f"还有 {pending} 条偏好候选待确认")
        briefs = load_briefs(c, tasks)
        expect(len(briefs) == len(prepare(tasks)), "部分项目复盘缺失或已过时")
        cards, missing = load_cards(c, tasks)
        expect(not missing, "部分工作流尚未按当前历史复核")
    if info["pending"]:
        notices.append(f"尚在进行 {info['pending']} 轮，留待下次更新")
    if not info["snapshot"].get("server"):
        notices.append("本次未使用 App Server")
    if info["snapshot"].get("skippedUnlinked"):
        notices.append("有无法关联到本机主会话的片段")
    v = info["snapshot"].get("variantFiles")
    if v is not None:
        expect(v == scalar("SELECT count(*) FROM variants"), "非当前片段清单不符")
    counts = {
        "threads": info["threads"],
        "baselineCovered": b["covered"],
        "baselineTotal": b["count"],
        "archived": info["archived"],
        "ongoing": info["pending"],
        "messages": len(unique),
        "processed": info["processed"],
    }
    if require_complete:
        counts.update(preferences=len(rules), briefs=len(briefs), workflows=len(cards), tasks=len(tasks))
    if links:
        n, count, broken = check_links(REPORT)
        counts.update(pages=n, links=count, broken=len(broken))
        expect(n >= info["threads"] + 9, "尚未生成全部报告页")
        expected = {r[0] + ".md" for r in c.execute("SELECT sid FROM threads WHERE active")}
        expect(not expected - {p.name for p in (REPORT / "evidence").glob("*.md")}, "有主会话缺少证据页")
        expect(not broken, "至少一处笔记链接或锚点失效 " + ", ".join(sorted(set(broken))[:4]))
        flagged = sum(bool(SENSITIVE.search(p.read_text(encoding="utf8"))) for p in REPORT.rglob("*.md"))
        counts["flaggedPages"] = flagged
        expect(not flagged, "笔记存在疑似敏感字段，需要本地复查")
        manifest_file = REPORT / "manifest.json"
        if require_complete:
            try:
                manifest = json.loads(manifest_file.read_text(encoding="utf8"))
                expect(manifest["revision"] == revision(c), "快照已变化，请用 notes 更新笔记")
                current = {
                    p.relative_to(REPORT).as_posix(): digest(p.read_text(encoding="utf8"))
                    for p in REPORT.rglob("*.md")
                }
                changed = sum(current.get(p) != h for p, h in manifest["pages"].items())
                expect(not changed, f"{changed} 页内容与生成时不一致，请保留个人批注后再检查")
                extras = set(current) - set(manifest["pages"])
                if extras:
                    notices.append(f"笔记目录另有 {len(extras)} 份旧文件或个人笔记")
            except (OSError, ValueError, KeyError, AttributeError, TypeError):
                issues.append("笔记摘要清单不可用，请运行 notes")
    return dict(ok=not issues, counts=counts, errors=issues, notes=notices)
