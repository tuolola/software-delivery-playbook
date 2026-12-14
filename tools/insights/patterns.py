"""Aggregate by independent user session, not by number of commands or prompt length."""

import json
from collections import defaultdict
from itertools import groupby

from common import day

LABELS = {
    "build": "构建",
    "test": "检查或测试",
    "device": "设备操作",
    "remote": "远端操作",
    "http": "请求接口",
    "db": "数据检查",
    "deps": "依赖操作",
    "container": "服务操作",
    "edit": "变更文件",
    "browser": "浏览器操作",
    "web": "检索资料",
    "image": "生成图片",
    "github": "GitHub 操作",
    "figma": "设计工具",
    "google_drive": "文档操作",
    "uml_platform": "建模工具",
    "search": "搜索",
    "image_gen": "生成图片",
}
GROUPS = {
    "git": {"git.commit", "git.push", "git.add", "github", "git.ls-remote"},
    "branch": {"git.merge", "git.rebase", "git.fetch", "git.switch", "git.checkout", "git.cherry-pick"},
    "audit": {"git.status", "git.diff", "git.log", "git.show"},
    "build": {"build", "device"},
    "deploy": {"remote", "container", "github"},
    "env": {"deps", "container"},
    "test": {"test", "browser", "device", "http"},
    "debug": {"test", "build", "browser", "http", "remote", "edit"},
    "integration": {"http", "test", "edit"},
    "storage": {"db", "edit"},
    "auth": {"edit", "http", "test"},
    "ux": {"edit", "browser", "figma"},
    "feature": {"edit", "test", "build"},
    "refactor": {"edit", "test", "build"},
    "docs": {"edit", "google_drive"},
    "localize": {"edit", "browser"},
    "assets": {"image", "image_gen", "figma", "edit"},
    "research": {"web", "search", "github", "browser"},
    "review": {"inspect", "git.diff", "browser", "web"},
    "device": {"device", "http", "test", "build"},
    "ops": {"remote", "container", "http", "db"},
    "agent": {"edit", "web", "github"},
    "voice": {"http", "test", "device", "browser"},
    "learn": {"edit", "uml_platform", "browser", "web"},
}
# Simple ordered subsequences with a separate, successful event per step.
CHECKS = [
    ("git.status", "git.diff", "git.commit", "git.push", "git.status"),
    ("git.commit", "git.push"),
    ("git.status", "git.diff", "git.commit", "git.push"),
    ("git.commit", "git.push", "git.status"),
    ("git.commit", "git.push", "git.ls-remote"),
    ("git.push", "git.ls-remote"),
    ("git.push", "github"),
    ("git.fetch", "git.merge"),
    ("git.status", "edit", "test", "git.diff"),
    ("edit", "build", "test"),
    ("edit", "browser"),
    ("edit", "test"),
    ("remote", "http"),
]


def chain_label(seq):
    return " → ".join(LABELS.get(k, k.replace("git.", "git ")) for k in seq)


def ordered(events, subseq):
    if not subseq:
        return False
    j = 0
    for status, kinds in events:
        if status == "+" and subseq[j] in kinds:
            j += 1
            if j == len(subseq):
                return True
    return False


def action_map(events):
    return {k for status, keys in events for k in keys if status == "+"}


def normalized(events):
    """Collapse repeats and retain only unambiguous, successful single-action events."""
    chosen = [
        keys[0]
        for status, keys in events
        if status == "+"
        and len(keys) == 1
        and keys[0]
        not in {
            "inspect",
            "shell",
            "view",
            "mcp",
            "git.rev-parse",
            "git.show",
            "git.branch",
            "git.log",
            "git.remote",
        }
    ]
    return [k for k, _ in groupby(chosen)]


def recurring(task_group):
    support = defaultdict(set)
    for task in task_group:
        for t in task["turns"]:
            stream = normalized(json.loads(t["events"]))
            for n in (2, 3, 4):
                for i in range(len(stream) - n + 1):
                    key = tuple(stream[i : i + n])
                    if len(set(key)) < 2:
                        continue
                    if task["flow"] in GROUPS and not set(key).intersection(GROUPS[task["flow"]]):
                        continue
                    support[key].add(task["sid"])
    candidates = sorted(
        ((seq, len(v)) for seq, v in support.items() if len(v) >= 3),
        key=lambda p: (-p[1] * (len(p[0]) + 1), -len(p[0]), p[0]),
    )
    selected = []
    for seq, n in candidates:
        if any(set(seq).issubset(best) or set(seq).issuperset(best) for best, _ in selected):
            continue
        selected.append((seq, n))
        if len(selected) >= 2:
            break
    return selected


def rank(tasks):
    by = defaultdict(list)
    for task in tasks:
        by[task["flow"]].append(task)
    result = []
    for flow, parts in by.items():
        threads = {t["sid"] for t in parts}
        voice = {t["sid"] for t in parts if t["correction"]}
        interrupted = {
            t["sid"] for t in parts if any(u["status"] in ("failed", "interrupted") for u in t["turns"])
        }
        evidence = {
            t["sid"]
            for t in parts
            if any(action_map(json.loads(u["events"])) & GROUPS.get(flow, set()) for u in t["turns"])
        }
        projects = len({t["project"] for t in parts})
        days = len({day(t["at"]) for t in parts})
        support = len(threads)
        result.append(
            dict(
                flow=flow,
                n=support,
                tasks=len(parts),
                projects=projects,
                days=days,
                actions=len(evidence),
                corrections=len(voice),
                interrupted=len(interrupted),
                chain=recurring(parts),
                sources=parts,
            )
        )
    return sorted(result, key=lambda e: (-e["n"], -e["tasks"], e["flow"]))


def steps(c):
    checks = defaultdict(list)
    for t in c.execute(
        "SELECT sid,tid,seq,project,at,events FROM unique_turns WHERE nmsg>0 AND status!='inProgress' ORDER BY at"
    ):
        actions = json.loads(t["events"])
        for seq in CHECKS:
            if ordered(actions, seq):
                checks[seq].append(dict(t))
    return [(seq, checks[seq]) for seq in CHECKS if checks[seq]]


def samples(items, limit=3):
    """Favor variety across projects first, then across sessions, then recency."""
    result = []
    threads = set()
    projects = set()
    for diverse in (True, False):
        for x in sorted(items, key=lambda v: -v["at"]):
            if x["sid"] in threads or (diverse and x["project"] in projects):
                continue
            projects.add(x["project"])
            threads.add(x["sid"])
            result.append(x)
            if len(result) >= limit:
                return result
    return result


def task_sequences(tasks, minimum=3):
    """Mine adjacent 2/3-task sequences. Never bridge a gap or cross a session."""
    observed = defaultdict(list)
    for sid, items in groupby(tasks, key=lambda t: t["sid"]):
        window = []
        for t in items:
            start = t["turns"][0]["seq"]
            if window and start != window[-1]["turns"][-1]["seq"] + 1:
                window = []
            if t["flow"] == "other" or not any(r["status"] == "completed" for r in t["turns"]):
                window = []
                continue
            if window and window[-1]["flow"] == t["flow"]:
                window[-1] = t
                continue
            window = (window + [t])[-3:]
            for n in (2, 3):
                if len(window) < n:
                    continue
                parts = window[-n:]
                seq = tuple(r["flow"] for r in parts)
                observed[seq].append(dict(sid=sid, project=t["project"], at=t["at"], parts=parts))
    result = []
    for steps, rows in observed.items():
        sessions = len({t["sid"] for t in rows})
        if sessions < minimum:
            continue
        result.append(
            dict(
                steps=steps,
                n=sessions,
                occurrences=len(rows),
                projects=len({r["project"] for r in rows}),
                days=len({day(r["at"]) for r in rows}),
                examples=samples(rows, 2),
            )
        )
    return sorted(result, key=lambda e: (-e["n"], -e["projects"], -e["occurrences"], e["steps"]))
