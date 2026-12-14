"""Full-text retrieval over the private projection. All results link to a stable source."""

from __future__ import annotations

import argparse
import json
import re
from datetime import date, datetime
from datetime import time as dtime

from common import MODEL, TZ, day, digest, getmeta, sequence, short
from distill import FLOWS, current_records, documents


def date_value(s):
    try:
        return int(datetime.combine(date.fromisoformat(s), dtime(), TZ).timestamp())
    except ValueError:
        raise argparse.ArgumentTypeError("日期格式为 YYYY-MM-DD")


def positive(n):
    n = int(n)
    if n < 1:
        raise argparse.ArgumentTypeError("请填写正整数")
    return n


def details(t, valid_ids=()):
    acts = sequence(json.loads(t["events"]), True)
    memory = None
    if "extracted" in t.keys() and t["extracted"] and t["tid"] in valid_ids:
        memory = json.loads(t["extracted"])
    return {
        "session": t["sid"],
        "turn": t["tid"],
        "seq": t["seq"],
        "project": t["project"],
        "archived": bool(t["archived"]),
        "date": day(t["at"]),
        "status": t["status"],
        "title": t["title"],
        "user": t["user"],
        "answer": t["answer"],
        "actions": acts,
        "source": "codex://threads/" + t["sid"],
        "insight": memory,
    }


def reference(sid, seq):
    return f"{sid.replace('-', '')[:12]}@{seq}"


def parse_ref(c, s):
    prefix, _, num = s.partition("@")
    value = prefix.strip().replace("-", "")
    if not re.fullmatch(r"(?i)[a-f0-9]{5,32}", value):
        raise ValueError("请使用至少五位的会话标识，可加 @轮次序号。")
    rows = c.execute(
        "SELECT sid FROM threads WHERE active AND replace(sid,'-','') LIKE ?", (value + "%",)
    ).fetchall()
    if not rows:
        raise ValueError("未找到该会话。")
    if len(rows) > 1:
        raise ValueError("会话标识前缀重复，请使用更长的标识。")
    if num and (not num.isdigit() or not 0 < int(num) < 1000000):
        raise ValueError("轮次序号应为正整数。")
    return rows[0][0], int(num) if num else None


def fragment(text, needle, width=150):
    s = " ".join(text.split())
    if not needle:
        return short(s, width)
    pos = s.lower().find(needle.lower())
    if pos < 0:
        return short(s, width)
    start = max(0, pos - width // 4)
    return ("…" if start else "") + s[start : start + width] + ("…" if start + width < len(s) else "")


def search_memories(c, query, project, archived, after, before, limit, flow, session, page):
    """Return one up-to-date result per task, filtered by the matching evidence turns."""
    sid, seq = parse_ref(c, session) if session else (None, None)
    hits = []
    for t in documents(c):
        if flow and t["flow"] != flow:
            continue
        if sid and t["sid"] != sid:
            continue
        if project and project.casefold() not in t["project"].casefold():
            continue
        row = next(
            (
                r
                for r in t["turns"]
                if (seq is None or r["seq"] == seq)
                and (not archived or r["archived"])
                and (after is None or r["at"] >= after)
                and (before is None or r["at"] < before + 86400)
            ),
            None,
        )
        if not row:
            continue
        text = " · ".join(
            s for s in [FLOWS[t["flow"]], t["goal"], t["correction"], t["result"], t["lesson"]] if s
        )
        if query.casefold() not in text.casefold():
            continue
        hits.append(
            (
                row["at"],
                dict(
                    ref=reference(row["sid"], row["seq"]),
                    date=day(row["at"]),
                    project=t["project"],
                    title=row["title"],
                    match="insight",
                    text=fragment(text, query),
                    source="codex://threads/" + row["sid"],
                    turn=row["tid"],
                    archived=bool(row["archived"]),
                ),
            )
        )
    hits.sort(key=lambda t: (-t[0], t[1]["ref"]))
    return [h for _, h in hits[(page - 1) * limit : page * limit]]


def search_titles(c, query, project, archived, after, before, limit, flow, session, page):
    """Each main thread appears exactly once, even when all of its turns are inherited."""
    sid, _ = parse_ref(c, session) if session else (None, None)
    relevant = {t["sid"] for t in documents(c) if t["flow"] == flow} if flow else None
    hits = []
    for t in c.execute(
        "SELECT sid,created,title,project,archived FROM threads WHERE active ORDER BY created DESC,sid"
    ):
        if sid and t["sid"] != sid:
            continue
        if relevant is not None and t["sid"] not in relevant:
            continue
        if archived and not t["archived"]:
            continue
        if project and project.casefold() not in t["project"].casefold():
            continue
        if after is not None and (t["created"] or 0) < after:
            continue
        if before is not None and (t["created"] or 0) >= before + 86400:
            continue
        if query.casefold() not in t["title"].casefold():
            continue
        hits.append(
            dict(
                ref=t["sid"].replace("-", "")[:12],
                date=day(t["created"]),
                project=t["project"],
                title=t["title"],
                match="title",
                text=t["title"] or "无标题",
                source="codex://threads/" + t["sid"],
                turn=None,
                archived=bool(t["archived"]),
            )
        )
    return hits[(page - 1) * limit : page * limit]


def search(
    c,
    query="",
    *,
    project=None,
    role="all",
    archived=False,
    after=None,
    before=None,
    limit=15,
    flow=None,
    session=None,
    page=1,
):
    if flow and flow not in FLOWS:
        raise ValueError("未知工作流，可用 flows 列出名称。")
    if role == "insight":
        return search_memories(c, query.strip(), project, archived, after, before, limit, flow, session, page)
    if role == "title":
        return search_titles(c, query.strip(), project, archived, after, before, limit, flow, session, page)
    filters = ["h.active=1", "t.nmsg>0"]
    params = []
    # A direct session selection retains its inherited turns. Global search suppresses duplicate turn ids.
    if session:
        sid, seq = parse_ref(c, session)
        filters.append("t.sid=?")
        params.append(sid)
        if seq:
            filters.append("t.seq=?")
            params.append(seq)
    else:
        filters.append("t.rowid IN (SELECT rowid FROM unique_turns)")
    if project:
        filters.append("instr(lower(h.project),lower(?))>0")
        params.append(project)
    if archived:
        filters.append("h.archived=1")
    if after is not None:
        filters.append("t.at>=?")
        params.append(after)
    if before is not None:
        filters.append("t.at<?")
        params.append(before + 86400)
    joins = ""
    if flow:
        valid_ids = {(row["sid"], row["tid"]) for row, ok in current_records(c) if ok}
        c.create_function("is_current", 2, lambda s, t: int((s, t) in valid_ids), deterministic=True)
        joins += " JOIN extraction e ON e.sid=t.sid AND e.tid=t.tid"
        filters.append("json_extract(e.result,'$.flow')=?")
        filters.append("is_current(t.sid,t.tid)")
        params.append(flow)
    query = query.strip()
    if query:
        roles = {
            "all": ["user", "answer", "actions"],
            "user": ["user"],
            "answer": ["answer"],
            "action": ["actions"],
        }
        cols = roles[role]
        joins += " JOIN search ON search.rowid=t.rowid"
        if len(query) >= 3 and "\x00" not in query:
            filters.append("search MATCH ?")
            escaped = query.replace('"', '""')
            params.append("{" + " ".join(cols) + '} : "' + escaped + '"')
        else:
            filters.append(
                "(" + " OR ".join("instr(lower(search." + col + "),lower(?))>0" for col in cols) + ")"
            )
            params.extend(query for _ in cols)
    params.extend([limit, (page - 1) * limit])
    sql = (
        """SELECT t.*,h.project,h.title,h.archived FROM turns t JOIN threads h ON t.sid=h.sid
           """
        + joins
        + " WHERE "
        + " AND ".join(filters)
        + " ORDER BY t.at DESC,t.seq DESC,t.sid LIMIT ? OFFSET ?"
    )
    matches = []
    for t in c.execute(sql, params):
        d = details(t)
        opts = {
            "user": d["user"],
            "answer": d["answer"],
            "action": " ".join(d["actions"]).replace("git.", "git "),
        }
        match = (
            role if role != "all" else next((k for k, v in opts.items() if query.lower() in v.lower()), "user")
        )
        matches.append(
            {
                "ref": reference(t["sid"], t["seq"]),
                "date": d["date"],
                "project": d["project"],
                "title": d["title"],
                "match": match,
                "text": fragment(opts[match], query),
                "source": d["source"],
                "turn": d["turn"],
                "archived": d["archived"],
            }
        )
    return matches


def show(c, ref, context=0):
    sid, seq = parse_ref(c, ref)
    sql = """SELECT t.*,h.project,h.title,h.archived,e.hash oldhash,e.result extracted
             FROM turns t JOIN threads h ON h.sid=t.sid
             LEFT JOIN extraction e ON e.sid=t.sid AND e.tid=t.tid
             WHERE t.sid=?"""
    args = [sid]
    if seq:
        sql += " AND t.seq BETWEEN ? AND ?"
        args.extend((seq - context, seq + context))
    valid_ids = {r["tid"] for r, ok in current_records(c) if ok and r["sid"] == sid}
    results = [details(r, valid_ids) for r in c.execute(sql + " ORDER BY seq", args)]
    if seq and not any(v["seq"] == seq for v in results):
        raise ValueError("未找到这轮会话。")
    return results


def print_show(results, preview=0):
    if not results:
        print("会话中没有可读的对话。")
        return
    d = results[0]
    print(f"{d['project']}  ·  {d['title']}\n{d['source']}")
    shown = set()
    for t in results:
        print("\n" + reference(t["session"], t["seq"]) + "  " + t["date"] + "  " + t["status"])
        tip = t["insight"]
        if tip and tip["group"] not in shown:
            shown.add(tip["group"])
            print(
                "归纳　"
                + " · ".join(s for s in (tip["goal"], tip["result"], tip["correction"], tip["lesson"]) if s)
            )

        def text(s):
            return short(s, preview) if preview else s

        print("用户\n" + text(t["user"] or "（无文本）"))
        if t["actions"]:
            print("操作\n" + text(" → ".join(t["actions"])))
        print("答复\n" + text(t["answer"] or "（没有可读答复）"))


def print_search(results):
    if not results:
        print("没有匹配项。可缩短关键词或取消筛选条件。")
        return
    for r in results:
        who = {"answer": "答复", "user": "请求", "action": "操作", "insight": "归纳", "title": "会话"}[
            r["match"]
        ]
        print(f"{r['ref']}   {r['date']}  {r['project']}   {who}" + ("  已归档" if r["archived"] else ""))
        print("  " + r["text"] + "\n")
    print(r"用 python insights.py show 会话标识@轮次 --context 1 查看上下文。")


def browse(c):
    """Local-only interactive search. Treat all text literally, never pass it to a shell."""
    if not c.execute("SELECT 1 FROM threads WHERE active LIMIT 1").fetchone():
        raise ValueError("未找到本机索引，请先运行 scan。")
    print("Codex 历史检索　·　仅查询本机索引")
    print("输入关键词查正文，/经验 关键词 查归纳，/标题 关键词 查会话。单独输入 /标题 列出全部会话。")
    print("输入序号打开结果，按标题查询时显示会话的前两轮。")
    print("输入 + 查看下一页，- 查看上一页，/返回 重看本页，/退出 结束。")
    page = 1
    query = role = None
    results = []
    while True:
        try:
            word = input("\n查找 > ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if word in ("/退出", "/q"):
            return
        if not word:
            continue
        if len(word) < 3 and word.isascii() and word.isdigit() and 1 <= int(word) <= len(results):
            choice = results[int(word) - 1]
            records = show(c, choice["ref"])
            print_show(records[:2] if role == "title" else records, preview=1400)
            print("摘要最多显示 1,400 字。可用 show 命令查看完整脱敏文本。")
            continue
        if word in ("+", "-", "/返回"):
            if query is None:
                continue
            page = max(1, page + (1 if word == "+" else -1 if word == "-" else 0))
        else:
            command, _, body = word.partition(" ")
            role = {"/经验": "insight", "/标题": "title"}.get(command, "all")
            query = body.strip() if role != "all" else word.removeprefix("/原文 ")
            page = 1
        results = search(c, query, role=role, limit=8, page=page)
        print(
            f"第 {page} 页　" + {"title": "会话标题", "insight": "任务与经验", "all": "请求、答复和操作"}[role]
        )
        if not results:
            print("本页无结果。可更换关键词或输入 - 返回。")
        for i, item in enumerate(results, 1):
            print(f"{i}   {item['ref']}   {item['date']}   {item['project']}")
            print("    " + item["text"])


def status(c):
    snap = getmeta(c, "scan", {})
    threads = c.execute("SELECT * FROM threads WHERE active=1").fetchall()
    aud = [json.loads(t["audit"]) for t in threads]
    first = getmeta(c, "baseline", {})
    current = {t["sid"] for t in threads}
    original = set(first.get("ids", []))
    coverage = {
        "count": len(original),
        "covered": len(original & current),
        "new": len(current - original) if original else 0,
        "missing": sorted(original - current),
        "sha256": first.get("sha256"),
        "valid": first.get("sha256") == digest(sorted(original)),
        "date": day(first.get("scanned")),
    }
    data = {
        "date": day(snap.get("scanned")),
        "snapshot": snap,
        "baseline": coverage,
        "threads": len(threads),
        "archived": sum(t["archived"] for t in threads),
        "appRead": sum(int(a["appRead"]) for a in aud),
        "mismatches": sum(int(a["mismatch"]) for a in aud),
        "errors": sum(int(bool(a["errors"])) for a in aud),
        "sourcePages": len({i for t in threads for i in json.loads(t["segments"])}),
        "combined": sum(a["selected"] for a in aud),
    }
    aggr = dict(
        c.execute("""SELECT count(DISTINCT t.sid) useful,count(*) turns,sum(t.nmsg) messages,
      sum(t.status='inProgress') pending,count(distinct project) projects,min(t.at) start,max(t.at) end
      FROM unique_turns t WHERE nmsg>0""").fetchone()
    )
    data.update({k: v or 0 for k, v in aggr.items()})
    data["duplicateMessages"] = data["combined"] - data["messages"]
    data["processed"] = 0
    keys = set()
    for r, valid in current_records(c):
        if valid:
            data["processed"] += 1
            keys.add(json.loads(r["extracted"])["group"])
    data["tasks"] = len(keys)
    data["remaining"] = max(0, data["turns"] - data["processed"] - data["pending"])
    data["model"] = MODEL
    data["batches"] = [
        dict(r)
        for r in c.execute("""SELECT stage,count(*) batches,
              sum(json_extract(usage,'$.input_tokens')) inputs,sum(json_extract(usage,'$.output_tokens')) outputs
              FROM cache GROUP BY stage ORDER BY stage""")
    ]
    return data


def print_status(x):
    print(f"本机历史  {day(x['start'])} 至 {day(x['end'])}")
    print(
        f"主会话 {x['threads']}，归档 {x['archived']}，有独立输入的会话 {x['useful']}，项目标签 {x['projects']}"
    )
    b = x["baseline"]
    if b["count"]:
        print(f"初始标识覆盖 {b['covered']}/{b['count']}，新增 {b['new']}，未找到 {len(b['missing'])}")
    print(f"App Server 读到 {x['appRead']}，与本机记录存在差异 {x['mismatches']}，读取异常 {x['errors']}")
    print(f"去重 {x['duplicateMessages']} 条，保留用户消息 {x['messages']}，含输入的轮次 {x['turns']}")
    print(f"已归纳 {x['processed']} 轮为 {x['tasks']} 个任务，待处理 {x['remaining']}，进行中 {x['pending']}")
    for stage in x["batches"]:
        print(f"  {stage['stage']}   {stage['batches']} 批   输入 {stage['inputs']}   输出 {stage['outputs']}")


def variants(c, word="", project=None, limit=20, handle=None):
    rows = []
    for q in c.execute("""SELECT v.*,h.project FROM variants v JOIN threads h ON h.sid=v.sid
                            WHERE h.active ORDER BY v.fid DESC"""):
        if project and project.casefold() not in q["project"].casefold():
            continue
        if handle and not q["fid"].replace("-", "").startswith(handle.replace("-", "").lower()):
            continue
        for t in json.loads(q["content"]):
            text = t["user"] + "\n" + t["answer"]
            if word.casefold() not in text.casefold():
                continue
            if not t["nmsg"] and not handle:
                continue
            entry = dict(
                segment=q["fid"],
                session=q["sid"],
                project=q["project"],
                date=day(t["at"]),
                status=t["status"],
                text=fragment(text, word, 200),
            )
            if handle:
                entry.update(
                    user=t["user"], answer=t["answer"], turn=t["tid"], actions=sequence(t["events"], True)
                )
            rows.append(entry)
    return rows[:limit]
