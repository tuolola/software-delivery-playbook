"""Write a portable Markdown library. Untrusted historical text is never used as a file name or link."""

from __future__ import annotations

import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from common import MODEL, REPORT, TZ, day, digest, dump, getmeta, out, write
from curate import load_briefs
from distill import FLOWS, documents
from lookup import reference, status
from patterns import chain_label, rank, samples, steps, task_sequences
from signals import rule_list
from workflows import load_cards

SKILLS = {
    "idea-validation": ("想法与市场假设验证", "research"),
    "product-specification": ("需求拆解与验收追踪", "plan"),
    "security-readiness": ("权限和隐私验收", "auth"),
    "product-operations": ("运营反馈与指标复核", "ops"),
    "git-publish-checked": ("Git 提交、推送与流水线", "git"),
    "branch-integration-check": ("Git 多分支合并与核对", "branch"),
    "package-delivery": ("构建、打包与交付", "build"),
    "open-source-fit": ("开源调研与适配性核对", "research"),
    "parity-audit": ("版本、接口与多端差异核对", "review"),
    "diagnose-with-evidence": ("故障复现与根因验证", "debug"),
    "codex-daily-report": ("按日期检索会话并起草日报", "docs"),
    "interface-change-review": ("界面查看、调整和验收", "ux"),
    "product-delivery": ("产品规划与完整交付", "plan"),
    "quality-verification": ("测试与质量验收", "test"),
    "release-and-verify": ("部署发布与线上核验", "deploy"),
}

HEAD = {
    "home": "00-总览.md",
    "flows": "01-工作流.md",
    "signals": "02-个人偏好.md",
    "projects": "03-项目知识.md",
    "lessons": "04-踩坑复盘.md",
    "skills": "05-技能索引.md",
    "audit": "06-覆盖与来源.md",
    "decisions": "07-项目决策.md",
    "manual": "08-工作流手册.md",
}
NAMES = {
    "home": "总览",
    "flows": "排行榜",
    "manual": "工作流手册",
    "signals": "个人偏好",
    "projects": "项目知识",
    "lessons": "踩坑复盘",
    "skills": "技能索引",
    "audit": "覆盖与来源",
    "decisions": "项目决策",
}
STATE = {
    "completed": "已结束",
    "failed": "失败",
    "interrupted": "中断",
    "inProgress": "进行中",
    "unknown": "未知",
}
TYPES = {"preference": "本次偏好", "decision": "决策", "pitfall": "踩坑", "method": "做法", "none": "任务"}
GAP = " · "


def safe(v, n=130):
    text = out(v, n)
    text = re.sub(r"[;；:：]+", "，", text)
    return re.sub(r"\s+", " ", text).strip().strip("，")


def label(v):
    return re.sub(r"[\x60#|\[\]()<>!_*\\]", lambda x: "\\" + x.group(), v)


def pfile(v):
    name = re.sub(r"[^A-Za-z0-9\u3400-\u9fff_-]+", "-", v).strip("-")[:38]
    return f"projects/{name or 'project'}-{digest(v)[:7]}.md"


def plink(v, base=""):
    return f"[{label(v)}]({base}{pfile(v)})"


def mark(t):
    return t["turns"][0] if "turns" in t.keys() else t


def key(t):
    r = mark(t)
    return reference(r["sid"], r["seq"])


def cite(t, base="", title=""):
    r = mark(t)
    return f"[{title or key(t)}]({base}evidence/{r['sid']}.md#r{r['seq']})"


def examples(rows, n=3, base=""):
    return GAP.join(cite(t, base) for t in samples(rows, n)) or "暂无"


def nav(current, base=""):
    return "　".join(
        f"[{name}]({base}{HEAD[k]})" if k != current else "**" + name + "**" for k, name in NAMES.items()
    )


def render(name, lines, base=""):
    text = "\n".join(lines).strip()
    write(REPORT / name, text)


def intro(k, title, desc):
    return [f"# {title}", "", nav(k), "", desc, ""]


def cluster_stats(rows):
    return len({t["sid"] for t in rows}), len({t["project"] for t in rows})


def trace_pages(c, tasks):
    by = defaultdict(list)
    for t in tasks:
        by[t["sid"]].append(t)
    items = defaultdict(list)
    canonical = {t["tid"]: t for t in c.execute("SELECT sid,tid,seq FROM unique_turns")}
    for v in c.execute("""SELECT t.sid,t.tid,t.seq,t.at,t.status,t.nmsg
             FROM turns t JOIN threads h ON t.sid=h.sid WHERE h.active=1 AND t.nmsg>0 ORDER BY t.seq"""):
        items[v["sid"]].append(v)
    for sub in c.execute("SELECT * FROM threads WHERE active ORDER BY created"):
        sid = sub["sid"]
        lines = [
            f"# {label(sub['project'])} · {day(sub['created'])}",
            "",
            f"[项目笔记](../{pfile(sub['project'])})　[全部会话](../{HEAD['audit']})　[总览](../{HEAD['home']})",
            "",
            f"[在本机 Codex 中打开](codex://threads/{sid})　`{sid}`",
            "",
            f"来源为 {sub['source']}，{'已归档' if sub['archived'] else '未归档'}。"
            "以下结果来自历史记录，不代表当前工作区状态。轮次已结束也不保证业务验收通过。",
            "",
            rf"本地查询可用 `python insights.py show {sid}`，或复制下方短标识查看指定轮次。",
            "",
        ]
        owner = {u["tid"]: t for t in by[sid] for u in t["turns"]}
        for u in items[sid]:
            lines.append(f'<a id="r{u["seq"]}"></a>')
            v = owner.get(u["tid"])
            r = canonical.get(u["tid"])
            if not v:
                action = (
                    f"继承自 {cite(r, '../')}"
                    if r and r["sid"] != sid
                    else "进行中，暂不归纳"
                    if u["status"] == "inProgress"
                    else "等待归纳"
                )
                lines.extend(["", f"- `{key(u)}`  {action}", ""])
            elif v["turns"][0]["tid"] == u["tid"]:
                end = v["turns"][-1]["seq"]
                span = f"{u['seq']}–{end}" if end != u["seq"] else str(end)
                lines.extend(
                    [
                        "",
                        f"## 第 {span} 轮 · {safe(v['goal'])}",
                        "",
                        f"{day(u['at'])}　{FLOWS[v['flow']]}　{TYPES[v['kind']]}",
                        "",
                        f"**历史结果**　{safe(v['result']) or '待核验'}",
                        "",
                    ]
                )
                if v["correction"]:
                    lines.extend([f"**补充条件**　{safe(v['correction'])}", ""])
                if v["lesson"]:
                    lines.extend([f"**可复用经验**　{safe(v['lesson'])}", ""])
                lines.extend(["| 本地短标识 | 轮次状态 | 输入条数 | 原始轮次 ID |", "|---|---|---:|---|"])
                for t in v["turns"]:
                    lines.append(
                        f"| `{key(t)}` | {STATE.get(t['status'], '未知')} | {t['nmsg']} | `{t['tid']}` |"
                    )
                lines.append("")
        if not items[sid]:
            lines += ["没有可读取的用户文字。"]
        render(f"evidence/{sid}.md", lines)


def coverage_page(c, x):
    snap = x["snapshot"]
    rows = c.execute("SELECT * FROM threads WHERE active=1 ORDER BY created DESC,sid").fetchall()
    by = {t["sid"]: t["n"] for t in c.execute("SELECT sid,sum(nmsg) n FROM unique_turns GROUP BY sid")}
    inherited = [v["sid"] for v in rows if not by.get(v["sid"])]
    continued = sum(len(json.loads(v["segments"])) > 1 for v in rows)
    matches = sum(
        1
        for v in rows
        if json.loads(v["audit"])["appRead"]
        and not json.loads(v["audit"])["mismatch"]
        and not json.loads(v["audit"])["errors"]
    )
    unlisted = sum(not v["listed"] for v in rows)
    audit = [v for v in rows if json.loads(v["audit"])["errors"]]
    when = (
        datetime.fromtimestamp(snap["scanned"], TZ).strftime("%Y-%m-%d %H:%M")
        if snap.get("scanned")
        else x["date"]
    )
    note = (
        f"扫描开始于 {when}，覆盖 {day(x['start'])} 至 {day(x['end'])}，共 {x['projects']} 个项目标签。"
        "时间按香港时间统计。只涉及本机 Codex，其他设备和未保存在本机的记录不在范围内。"
    )
    actions = "普通会话列表只用于发现记录。跨文件会话按选中的末段和继承边界拼接，并与 App Server 用户消息标识集合核对。"
    lines = intro("audit", "历史覆盖与来源", note)
    b = x["baseline"]
    if b["count"]:
        lines += [
            f"初次核对日为 {b['date']}。逐个比对会话标识后，原有 **{b['covered']}/{b['count']}** 个仍在本次快照，"
            f"新增 {b['new']} 个，未找到 {len(b['missing'])} 个。",
            "",
            f"初始标识清单的 SHA-256 为 `{b['sha256']}`。",
            "",
        ]
        if b["missing"]:
            lines += ["未找到的标识　" + GAP.join(b["missing"]), ""]
    if not snap.get("server"):
        lines += [
            "本次扫描没有连接 App Server。下表的接口读取量包括此前保留的核对结果，列表数只反映本次扫描。",
            "",
        ]
    checked = [json.loads(v["audit"]) for v in rows]
    if checked and all(a.get("logOnly") is not None for a in checked):
        lines += [
            f"逐会话比对输入标识，仅接口有 {sum(a['apiOnly'] for a in checked)} 条，仅关联日志有 {sum(a['logOnly'] for a in checked)} 条。"
            "这里包含多个会话继承同一消息产生的重复，最终消息数按去重结果统计。",
            "",
        ]
    lines.extend(
        [
            "| 核对项 | 本次结果 |",
            "|---|---|",
            f"| 主会话 | {x['threads']} 个标识，其中归档 {x['archived']} 个，含独立输入 {x['useful']} 个 |",
            f"| App Server | 列表 {snap.get('listed', 0)} 个，逐个读取 {x['appRead']} 个，列表外 {unlisted} 个 |",
            f"| 本地状态库 | {snap.get('state', 0)} 个主会话，排除 {snap.get('excluded', 0)} 个辅助或内部线程 |",
            f"| 物理文件 | {snap.get('compressed', 0)} 个压缩文件，{snap.get('plain', 0)} 个普通文件，归档目录含 {snap.get('archiveFiles', 0)} 个文件 |",
            f"| 主会话读取 | {x['sourcePages']} 个关联日志片段，{continued} 个跨文件会话 |",
            f"| 双源核对 | 输入标识集合相同 {matches} 个，有出入 {x['mismatches']} 个，见下方明细 |",
            f"| 用户消息 | 合并后 {x['combined']} 条，去掉继承重复 {x['duplicateMessages']} 条，最终 {x['messages']} 条 |",
            f"| 轮次 | 有用户输入 {x['turns']} 轮，已归纳 {x['processed']} 轮，待处理 {x['remaining']} 轮，进行中 {x['pending']} 轮 |",
            f"| 模型归纳 | {x['tasks']} 个任务，输出保留原会话与轮次引用 |",
            f"| 异常 | {x['errors']} 个会话存在读取告警，{len(snap.get('issues', []))} 个扫描告警 |",
            "",
            actions + " 同一轮被多个会话继承时，优先选择用户输入完整且已结束的版本，随后按最早创建的会话归属。"
            "重复请求发生在不同轮次时仍保留。用户消息量不等于工作耗时。",
            "",
            "项目标签优先采用仓库名称，其次采用工作目录名称。不同路径下的同名目录若无共同仓库标识，会加短后缀。"
            "同一路径切换到不同仓库名时分别统计。同路径同名仓库迁移所有者时可能归为同一项目。"
            "历史片段经过脱敏和截短。非文本输入不做图像识别，未发现有效证据的记录不作为既定事实。",
            "",
        ]
    )
    variant_messages = sum(
        t["nmsg"] for (row,) in c.execute("SELECT content FROM variants") for t in json.loads(row)
    )
    if snap.get("variantFiles"):
        lines += [
            "## 未被当前会话链选中的片段",
            "",
            f"另有 {snap['variantFiles']} 个旧片段属于上述主会话，含 {variant_messages} 条输入。"
            "它们没有纳入当前会话链、偏好和任务排名，也未交给模型。"
            r"如需查看，请用 `python insights.py variants` 单独检索。",
            "",
        ]
    if snap.get("skippedUnlinked") or snap.get("variantReadErrors"):
        lines += [
            f"未匹配到主会话的片段 {snap.get('skippedUnlinked', 0)} 个，读取失败 {snap.get('variantReadErrors', 0)} 个。",
            "",
        ]
    if inherited:
        lines += [
            "仅继承或无独立输入的会话　" + GAP.join(f"[{i[:8]}](evidence/{i}.md)" for i in inherited),
            "",
        ]
    if snap.get("issues"):
        lines += ["扫描告警　" + GAP.join(safe(v) for v in snap["issues"]), ""]
    if audit:
        lines += (
            ["读取告警", ""]
            + [
                f"- [{v['sid'][:8]}](evidence/{v['sid']}.md)　{safe(', '.join(json.loads(v['audit'])['errors']))}"
                for v in audit
            ]
            + [""]
        )
    lines += [
        "## 会话清单",
        "",
        "输入栏按去重后的归属统计。接口与日志两栏是去重前的用户消息标识数。",
        "",
        "| 日期 | 会话标识 | 项目 | 归档 | 列表 | 接口 | 日志 | 输入 | 使用来源 |",
        "|---|---|---|---|---|---:|---:|---:|---|",
    ]
    for v in rows:
        sid = v["sid"]
        b = json.loads(v["audit"])
        lines.append(
            f"| {day(v['created'])} | [{sid.replace('-', '')[:12]}](evidence/{sid}.md) | {label(v['project'])} | "
            f"{'是' if v['archived'] else '否'} | {'有' if v['listed'] else '无'} | {b['api']} | {b['raw']} | "
            f"{by.get(sid, 0)} | {v['source']} |"
        )
    render(HEAD["audit"], lines)


def flow_page(ranked, chains, transitions, cards):
    lines = intro(
        "flows",
        "高频任务和操作顺序",
        "按出现过该任务的独立会话数排名，同一会话内重复操作只计一次。一个会话可能涉及多类任务，各行不能相加。"
        "任务类型由模型根据用户意图判断，实际操作另行核验。",
    )
    lines.extend(
        [
            "## 哪些事最常重复",
            "",
            "| 名次 | 任务类别 | 独立会话 | 任务 | 项目标签 | 活跃天数 | 出现相关操作 | 用户补充或纠正 |",
            "|---:|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    pool = [d for d in ranked if d["flow"] != "other" and d["n"] >= 3]
    for i, d in enumerate(pool, 1):
        act = str(d["actions"]) if d["flow"] not in ("plan",) else "—"
        lines.append(
            f"| {i} | [{FLOWS[d['flow']]}](#f-{d['flow']}) | {d['n']} | {d['tasks']} | {d['projects']} | {d['days']} | {act} | {d['corrections']} |"
        )
    omit = sum(d["tasks"] for d in ranked if d not in pool)
    lines.extend(
        [
            "",
            f"另有 {omit} 个任务属于其他类别，或尚不足三个会话。"
            "“出现相关操作”统计有匹配工具记录的会话，无法据此直接判断成功。补充条件也可能来自正常的需求细化，不等于模型犯错。",
            "",
        ]
    )
    if transitions:
        lines += [
            '<a id="sequences"></a>',
            "",
            "## 同一个会话里，接下来常做什么",
            "",
            "在全部任务分类中查找相邻的两步和三步组合。相邻同类任务合为一步，遇到空缺、未知类别或仅有中断及失败的任务就断开。"
            "以下分别取独立会话数最多的八组和五组，至少三次独立会话。点击例证可逐步回看。"
            "先后出现只说明关联，不能据此推断执行权限。",
            "",
            "| 相邻任务 | 独立会话 | 出现次数 | 项目标签 | 例证 |",
            "|---|---:|---:|---:|---|",
        ]
        for size, limit in ((2, 8), (3, 5)):
            for row in [r for r in transitions if len(r["steps"]) == size][:limit]:
                chain = " → ".join(FLOWS[k] for k in row["steps"])
                refs = [
                    " → ".join(cite(t, title=str(i)) for i, t in enumerate(ex["parts"], 1))
                    for ex in row["examples"]
                ]
                lines.append(
                    f"| {chain} | {row['n']} | {row['occurrences']} | {row['projects']} | {GAP.join(refs)} |"
                )
        lines += ["", r"完整列表可用 `python insights.py flows --sequences` 查询。", ""]
    lines.extend(
        [
            "## 操作记录中反复出现的顺序",
            "",
            "下表独立于模型分类。只匹配同一轮里依次出现且状态成功的不同操作，中间允许穿插其他步骤。"
            "命令按名称归一化，复合命令只取整条的退出状态。测试、构建、远端操作等标签来自命令特征，仍需按具体证据验收。",
            "",
            "| 顺序 | 轮次 | 独立会话 | 项目标签 | 例证 |",
            "|---|---:|---:|---:|---|",
        ]
    )
    for seq, rs in chains:
        sessions, projects = cluster_stats(rs)
        lines.append(f"| {chain_label(seq)} | {len(rs)} | {sessions} | {projects} | {examples(rs, 2)} |")
    lines.extend(
        [
            "",
            "## 按任务回看",
            "",
            "每类展示若干不同工作区的样本。常见片段来自成功、可单独识别的连续操作，已合并连着执行的同类动作，并跳过普通查看命令。"
            "至少三个独立会话出现才列入。",
            "",
        ]
    )
    for d in pool:
        flow = d["flow"]
        lines += [
            f'<a id="f-{flow}"></a>',
            "",
            f"### {FLOWS[flow]}",
            "",
            rf"{d['n']} 个会话，{d['tasks']} 项任务。可运行 `python insights.py search --flow {flow}` 查找涉及的轮次。",
            "",
        ]
        if flow in cards:
            lines += [f"[复用流程　{safe(cards[flow]['title'])}]({HEAD['manual']}#procedure-{flow})", ""]
        related = [f"[{safe(title)}]({HEAD['skills']}#skill-{name})"
                   for name, (title, kind) in SKILLS.items() if kind == flow]
        if related:
            lines += ["相关技能　" + GAP.join(related), ""]
        if d["chain"]:
            lines += [
                "常见片段　" + GAP.join(f"{chain_label(seq)}（{n} 个会话）" for seq, n in d["chain"]),
                "",
            ]
        for item in samples(d["sources"]):
            desc = safe(item["goal"])
            note = safe(item["correction"] or item["lesson"] or item["result"])
            lines += [f"- {cite(item)}　{desc}" + (f"。{note}" if note else "")]
        lines += [""]
    render(HEAD["flows"], lines)


def signals_page(rules, pending, tasks):
    lines = intro(
        "signals",
        "个人偏好与使用条件",
        "这些是从用户原话整理出的条件性建议，只在同类情境中参考。本次请求的明确指示优先。"
        "尤其不能据此自动提交、推送、部署或扩大修改范围。",
    )
    lines += [
        "同一句话可以对应多个条件。先依据短语召回候选，再由模型排除反问、转述和不相关的技术背景。"
        "每一类至少需要三个会话，筛选范围为 2 到 800 字的用户输入，不含正在进行的轮次。",
        "",
        "置信度表示证据覆盖面，并非正确概率。至少三个项目标签、三天算跨项目。"
        "跨项目且覆盖至少十个会话和五天标为高，其他至少五个会话和三天标为中，其余待观察。",
        "",
    ]
    if pending:
        lines += [f"尚有 {pending} 条候选需要确认。", ""]
    for scope, title in (("跨项目", "跨项目重复出现"), ("局部", "只在部分工作区观察到")):
        items = [v for v in rules if v["scope"] == scope]
        if not items:
            continue
        lines += ["## " + title, ""]
        for v in items:
            lines += [
                f"### {v['title']}",
                "",
                f"**{v['level']}**　{v['sessions']} 个独立会话 · {v['projects']} 个项目标签 · {v['days']} 天 · {len(v['rows'])} 轮请求",
                "",
                v["advice"],
                "",
            ]
            if scope == "局部":
                lines += [
                    "出现范围　" + GAP.join(plink(k) for k in sorted({z["project"] for z in v["rows"]})),
                    "",
                ]
            lines += ["例证　" + examples(v["rows"], 4), ""]
    used = {r["tid"] for item in rules for r in item["rows"]}
    hints = [
        t
        for t in tasks
        if t["kind"] == "preference" and t["lesson"] and all(r["tid"] not in used for r in t["turns"])
    ]
    if hints:
        lines += [
            "## 只在当时适用的要求",
            "",
            f"另有 {len(hints)} 条任务摘记涉及具体偏好，其来源轮次未进入上述规则。"
            "每类选一个较近的例子，保留项目和原始情境。不要将单次要求自动推广到后续工作。",
            "",
            "| 日期与项目 | 任务 | 当时的要求 | 证据 |",
            "|---|---|---|---|",
        ]
        shown = set()
        for t in sorted(hints, key=lambda v: -v["at"]):
            if t["flow"] in shown:
                continue
            shown.add(t["flow"])
            lines.append(
                f"| {day(t['at'])} · {plink(t['project'])} | {safe(t['goal'])} | {safe(t['lesson'])} | {cite(t)} |"
            )
        lines.append("")
    lines += [
        "## 如何更新",
        "",
        "增量分析会再次核对新增表述。涉及版本、路径、上线权限和分支名时，请重新确认当前事实。"
        "未把这些条件自动写入任何全局指令文件。",
    ]
    render(HEAD["signals"], lines)


def project_pages(c, tasks, briefs):
    ss = defaultdict(list)
    for t in c.execute("SELECT * FROM threads WHERE active ORDER BY created DESC"):
        ss[t["project"]].append(t)
    by = defaultdict(list)
    for t in tasks:
        by[t["project"]].append(t)
    index = intro(
        "projects",
        "按项目查找经验",
        "仓库名优先，非仓库目录可能以工作区代号显示。项目笔记中的决策和配置都带有时间范围，沿用前请核实现状。"
        "每个项目的完整任务可从会话清单追溯。",
    )
    index += ["| 项目 | 主会话 | 任务 | 决策 | 踩坑 | 最近活动 |", "|---|---:|---:|---:|---:|---|"]
    ordered = sorted(ss, key=lambda p: (-len(ss[p]), p))
    for name in ordered:
        ls = ss[name]
        ts = sorted(by[name], key=lambda t: -t["at"])
        lookup = {t["group"]: t for t in ts}
        stats = Counter(t["kind"] for t in ts)
        last = day(max(t["updated"] or t["created"] for t in ls))
        index.append(
            f"| {plink(name)} | {len(ls)} | {len(ts)} | {stats['decision']} | {stats['pitfall']} | {last} |"
        )
        lines = [
            f"# {label(name)}",
            "",
            nav("projects", "../"),
            "",
            f"[全部项目](../{HEAD['projects']})　{len(ls)} 个主会话 · {len(ts)} 项历史任务 · 最近活动 {last}",
            "",
        ]
        if name in briefs:
            brief = briefs[name]
            lines += [safe(brief["brief"]), "", "## 下次接手时先核对", ""]
            for item in brief["cards"]:
                evidence = [lookup[g] for g in item["evidence"] if g in lookup]
                if not evidence:
                    continue
                lines += [
                    f"### {safe(item['topic'])}",
                    "",
                    safe(item["context"]),
                    "",
                    "**建议检查**　" + safe(item["check"]),
                    "",
                    "依据　" + GAP.join(cite(e, "../") for e in evidence),
                    "",
                ]
        if ts:
            common = Counter(t["flow"] for t in ts)
            lines += [
                "常见任务　" + GAP.join(f"{FLOWS[k]}（{n}）" for k, n in common.most_common(4)),
                "",
                "以下为当时的讨论与结果摘记，可能已经被后续方案替代。",
            ]
        for kind, title in [
            ("decision", "已记录的方案与约束"),
            ("pitfall", "问题与返工"),
            ("method", "可复用做法"),
            ("preference", "当时明确的偏好"),
        ]:
            subset = [t for t in ts if t["kind"] == kind and t["lesson"]]
            if not subset:
                continue
            lines += [
                "",
                f"## {title}",
                "",
                "| 日期与任务 | 经验或约束 | 当时结果 | 证据 |",
                "|---|---|---|---|",
            ]
            for t in subset:
                lines += [
                    f"| {day(t['at'])} · {safe(t['goal'])} | {safe(t['lesson'])} | {safe(t['result']) or '待核验'} | {cite(t, '../')} |"
                ]
        lines += ["", "## 会话来源", ""]
        for t in ls:
            archive = " · 归档" if t["archived"] else ""
            sid = t["sid"]
            title = safe(t["title"], 55) or "无标题"
            lines.append(
                f"- [{day(t['created'])} · {sid.replace('-', '')[:12]}](../evidence/{sid}.md)　{title}{archive}"
            )
        render(pfile(name), lines)
    render(HEAD["projects"], index)
    return ordered, ss


def collections_pages(tasks):
    for k, kind, title in (("lessons", "pitfall", "踩坑复盘"), ("decisions", "decision", "项目决策与取舍")):
        items = [t for t in tasks if t["kind"] == kind and t["lesson"]]
        by = defaultdict(list)
        for t in items:
            by[t["flow"]].append(t)
        lines = intro(
            k,
            title,
            f"共 {len(items)} 条带来源的历史记录，按任务类别归并，组内从近到远排列。"
            "问题描述、取舍和当时结果由模型根据历史片段提炼。决定是否沿用时，应再看原请求和当前项目版本。",
        )
        keys = sorted(by, key=lambda f: -len(by[f]))
        lines += ["　".join(f"[{FLOWS[f]} · {len(by[f])}](#{k}-{f})" for f in keys), ""]
        for f in keys:
            lines += [
                f'<a id="{k}-{f}"></a>',
                "",
                f"## {FLOWS[f]}",
                "",
                "| 时间与项目 | 任务 | "
                + ("已知问题或教训" if kind == "pitfall" else "当时的取舍")
                + " | 结果摘要 | 来源 |",
                "|---|---|---|---|---|",
            ]
            for t in sorted(by[f], key=lambda z: -z["at"]):
                lines += [
                    f"| {day(t['at'])} · {plink(t['project'])} | {safe(t['goal'])} | {safe(t['lesson'])} | {safe(t['result']) or '待核验'} | {cite(t)} |"
                ]
            lines.append("")
        render(HEAD[k], lines)


def skills_page(ranked):
    lines = intro(
        "skills", "从任务类型找到技能",
        "分类用于定位候选技能，具体使用时检查任务范围与技能说明。这里不执行原始历史请求。",
    )
    stats = {row["flow"]: row for row in ranked}
    for name, (title, flow) in SKILLS.items():
        lines.extend([f'<a id="skill-{name}"></a>', "", f"## {title}", "", f"技能名称　{name}", ""])
        if flow in stats and stats[flow]["n"] >= 3:
            lines.extend([f"相关类别出现于 {stats[flow]['n']} 个独立会话。[查看分类证据]({HEAD['flows']}#f-{flow})", ""])
        else:
            lines.extend(["可用独立会话不足三个，暂不列作高频证据。", ""])
    render(HEAD["skills"], lines)
    return len(SKILLS)


def workflow_page(cards, missing):
    lines = intro(
        "manual",
        "工作流手册",
        "这些步骤是从相似案例中提炼的建议。用前先确认当前需求、项目状态和授权范围。"
        "过去的操作不能代替本次授权，任何清单都不会自动执行。",
    )
    lines += [
        "从至少十个会话、三天出现过的任务类别中，每类抽取至多 22 个不同会话。"
        "优先覆盖不同项目和较近记录。为每类保留至多一个有三个以上独立会话支持的具体场景。"
        "引用证明类似目标曾出现过，步骤还包括对以往问题的预防建议。",
        "",
    ]
    if missing:
        lines += [f"尚有 {len(missing)} 类任务等待复核。", ""]
    keys = sorted(cards, key=lambda k: k != "git")
    if not keys:
        lines += ["目前还没有满足证据条件且已整理完成的工作流。"]
    for key in keys:
        item = cards[key]
        lines += [f"- [{safe(item['title'])}](#procedure-{key})　{FLOWS[key]}"]
    for key in keys:
        item = cards[key]
        scope, projects = cluster_stats(item["sources"])
        lines += [
            "",
            f'<a id="procedure-{key}"></a>',
            "",
            f"## {safe(item['title'])}",
            "",
            f"**适用情境**　{safe(item['when'])}",
            "",
            f"**准备材料**　{safe(item['inputs'])}",
            "",
        ]
        lines += [f"{n}. {safe(text)}" for n, text in enumerate(item["steps"], 1)]
        lines += [
            "",
            f"**验收方式**　{safe(item['acceptance'])}",
            "",
            f"**操作边界**　{safe(item['boundary'])}",
            "",
            f"例证来自 {scope} 个会话、{projects} 个项目标签。"
            + ("目前例证集中在同一项目，迁移前先核对差异。" if projects == 1 else ""),
            "",
            "| 日期与项目 | 当时的任务 | 证据 |",
            "|---|---|---|",
        ]
        for t in item["sources"]:
            lines.append(f"| {day(t['at'])} · {plink(t['project'])} | {safe(t['goal'])} | {cite(t)} |")
        links = [f"[查看同类任务统计]({HEAD['flows']}#f-{key})"]
        for name, (title, flow) in SKILLS.items():
            if flow == key:
                links.append(f"[{safe(title)}]({HEAD['skills']}#skill-{name})")
        lines += ["", GAP.join(links)]
    render(HEAD["manual"], lines)


def overview(x, ranked, signals, ordered, ss, summary, briefs, tasks, cards, transitions):
    count = summary
    shown = x["processed"]
    title = "我的 Codex 工作手册"
    lines = intro("home", title, f"{day(x['start'])} 到 {day(x['end'])}　·　{MODEL}　·　数据保存在本机")
    if x["remaining"]:
        lines += [f"> 阶段性结果。还有 {x['remaining']} 轮未归纳，当前排名可能变化。", ""]
    lines += [
        f"核对了 **{x['threads']} 个主会话**，去重后有 **{x['messages']:,} 条用户消息**。"
        f"从 {shown:,} 轮中整理出 **{len(tasks):,} 个任务**，提取了 {len(signals)} 项重复出现的使用条件。"
        + (f"另有 {x['pending']} 轮尚在进行，留待增量处理。" if x["pending"] else ""),
        "",
        "## 先看常做的事",
        "",
        "| 任务 | 独立会话 | 项目标签 | 用户补充过条件的会话 |",
        "|---|---:|---:|---:|",
    ]
    for d in [r for r in ranked if r["flow"] != "other" and r["n"] >= 3][:6]:
        lines.append(
            f"| [{FLOWS[d['flow']]}]({HEAD['flows']}#f-{d['flow']}) | {d['n']} | {d['projects']} | {d['corrections']} |"
        )
    lines += [
        "",
        f"[查看所有任务和命令顺序]({HEAD['flows']})　·　[复用 {len(cards)} 份工作流清单]({HEAD['manual']})　·　[查看 {count} 个技能入口]({HEAD['skills']})",
        "",
    ]
    if transitions:
        top = transitions[0]
        chain = " → ".join(FLOWS[key] for key in top["steps"])
        lines += [
            f"最常见的相邻任务是 **{chain}**，在 {top['n']} 个会话中出现。"
            f"[回看其他任务组合]({HEAD['flows']}#sequences)",
            "",
        ]
    if "git" in cards:
        lines += [
            f"Git 试点　[{safe(cards['git']['title'])}]({HEAD['manual']}#procedure-git)　·　"
            f"[查看 Git 技能入口]({HEAD['skills']}#skill-git-publish-checked)",
            "",
        ]
    if "docs" in cards:
        lines += [
            f"会话日报　[按日期归并工作、每点一句]({HEAD['skills']}#skill-codex-daily-report)　·　"
            f"[查看文档类工作流]({HEAD['manual']}#procedure-docs)",
            "",
        ]
    lines += ["## 下次协作时", ""]
    for item in signals[:5]:
        lines += [f"- **{item['title']}**　{item['advice']} {cite(item['rows'][-1], title='例证')}"]
    lines += [
        "",
        f"[偏好与适用范围]({HEAD['signals']})　·　[复查具体决策]({HEAD['decisions']})　·　[按任务查找踩坑记录]({HEAD['lessons']})",
        "",
        "## 返回常用项目",
        "",
    ]
    for p in ordered[:6]:
        suffix = safe(briefs.get(p, {}).get("brief", ""))
        lines.append(f"- {plink(p)}　{len(ss[p])} 个会话" + ("。" + suffix if suffix else ""))
    lines += [
        "",
        f"[全部项目]({HEAD['projects']})　·　[逐项核对会话覆盖情况]({HEAD['audit']})",
        "",
        "## 查找原始证据",
        "",
        "在工具目录内打开 PowerShell。短标识由会话前缀和轮次序号组成，便于查回脱敏的请求、答复和操作序列。",
        "",
        "~~~powershell",
        'python insights.py search "提交推送" --role user',
        'python insights.py search "git push" --role action',
        'python insights.py search "流水线" --role insight',
        'python insights.py search "打包" --limit 5',
    ]
    if tasks:
        lines.append("python insights.py show " + key(tasks[-1]) + " --context 1")
    lines += ["~~~", "", "笔记包含历史项目细节，适合个人使用。请把自己的批注保存在自动更新的 notes 目录之外。"]
    render(HEAD["home"], lines)


def revision(c):
    """Detect reports from a previous scan or a partially updated analysis."""
    tables = [
        "SELECT k,v FROM meta ORDER BY k",
        "SELECT sid,stamp,active,project,listed FROM threads ORDER BY sid",
        "SELECT sid,tid,hash,result FROM extraction ORDER BY sid,tid",
    ]
    if c.execute("SELECT 1 FROM sqlite_master WHERE name='signals'").fetchone():
        tables.append("SELECT hash,accepted FROM signals ORDER BY hash")
    values = []
    for statement in tables:
        rows = [tuple(r) for r in c.execute(statement)]
        if rows:
            values.append(digest(rows))
    return digest(values)


def save_manifest(c, projects):
    names = list(HEAD.values()) + [pfile(name) for name in projects]
    names.extend("evidence/" + r[0] + ".md" for r in c.execute("SELECT sid FROM threads WHERE active"))
    pages = {name: digest((REPORT / name).read_text(encoding="utf8")) for name in names}
    write(REPORT / "manifest.json", dump(dict(revision=revision(c), pages=pages)))


def generate(c):
    # Read an internally consistent snapshot while the next model batch is being saved.
    c.execute("BEGIN")
    try:
        x = status(c)
        if not x["threads"]:
            raise ValueError("没有本地会话可整理，请先运行 scan。")
        tasks = documents(c)
        ranking = rank(tasks)
        chains = steps(c)
        signals, pending = rule_list(c)
        briefs = load_briefs(c, tasks)
        transitions = task_sequences(tasks)
        cards, missing = load_cards(c, tasks)
        trace_pages(c, tasks)
        coverage_page(c, x)
        flow_page(ranking, chains, transitions, cards)
        workflow_page(cards, missing)
        signals_page(signals, pending, tasks)
        ordered, ss = project_pages(c, tasks, briefs)
        collections_pages(tasks)
        summary = skills_page(ranking)
        overview(x, ranking, signals, ordered, ss, summary, briefs, tasks, cards, transitions)
        save_manifest(c, ordered)
    finally:
        c.rollback()
    print(f"笔记入口 {REPORT / HEAD['home']}", flush=True)
