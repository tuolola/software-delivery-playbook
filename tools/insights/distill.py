"""Incremental extraction. Each completed request belongs to exactly one bounded task span."""

from __future__ import annotations

import json
import re
import time
from collections import OrderedDict
from itertools import groupby

from astra import InferenceError, infer, schema
from common import MODEL, clean, digest, dump, sequence, short

FLOWS = {
    "git": "提交、推送与流水线核验",
    "branch": "多分支同步与合并冲突",
    "audit": "改动审查与仓库清理",
    "build": "构建、打包与安装",
    "deploy": "部署与在线验收",
    "env": "开发环境与依赖配置",
    "test": "测试设计与回归验证",
    "debug": "故障定位与修复",
    "integration": "接口设计与前后端联调",
    "storage": "数据结构、迁移与数据核对",
    "auth": "登录、角色与访问控制",
    "ux": "界面与交互调整",
    "feature": "功能实现与业务规则",
    "refactor": "重构与兼容迁移",
    "docs": "文档、教程与交付说明",
    "localize": "多语言内容与文案校对",
    "assets": "图像与素材制作",
    "research": "技术调研与开源选型",
    "plan": "需求澄清与方案拆解",
    "review": "现状盘点与差距评估",
    "agent": "AI 工具、技能与工作流配置",
    "device": "硬件连接、控制与设备联调",
    "voice": "语音与多模态服务接入",
    "learn": "教学、建模与学习辅导",
    "ops": "运行监控与维护",
    "other": "其他或证据不足",
}
TIPS = ("preference", "decision", "pitfall", "method", "none")
SPEC = schema(
    sessions=[
        schema(
            k="integer",
            tasks=[
                schema(
                    end="integer",
                    flow=tuple(FLOWS),
                    goal="string",
                    result="string",
                    correction="string",
                    kind=TIPS,
                    lesson="string",
                )
            ],
        )
    ]
)
INSTRUCTION = (
    """为一位开发者整理真实历史，按实际目的提取任务和经验。每个输入是一个互相独立的会话片段。k 为编号，prev 只有上文，rows 中每条依次为本段行号、用户要求、操作摘要、结果摘录、状态。
按语义把连续的多轮需求合为任务。追问、修正、重试合并到原任务。用户另行要求提交、合并、打包、部署时另起任务。每段通常 1 至 5 个任务，不要为每个小修订单独建任务。
每个 k 恰好返回一次。tasks 按出现顺序排列，end 为任务涵盖的最后行号，第一段从 1 开始，之后从上个 end+1 开始。end 递增，最后必须为本段最后行号 n。不得跨会话。
意图由用户决定，不能因实现中例行调用 git status、测试或搜索就改写目的。不要把提及“提交”当成要求推送。优先匹配最具体意图，证据不足用 other。flow 表如下
"""
    + dump(FLOWS)
    + """
goal 用动宾短语概括实际任务，18 字左右。result 用 24 字以内标明已核验的结果、报告所述结果或未决点，未证实不猜。操作 ! 表示命令异常，? 表示未知，不代表任务最终失败。仅 turn completed 不足以判定成功，若缺证据标注待验证。interrupted/failed 只能如实说明。
correction 仅记录用户实际纠正的方向、反复强调的条件，24 字以内，无则空串。kind 为 preference 仅限用户亲口表述的习惯与偏好，decision 为确定采用的项目方案，pitfall 为有具体证据的失败或返工，method 为验证过的可复用做法，其他为 none。lesson 写出最有用的一条可迁移经验或项目约束，40 字以内，none 必须为空串。不把助手建议说成用户决定，不将某个项目的一次要求普遍化。保留关键技术名，严禁包含人名、地址、密钥、联系方式、原始命令或逐字长引文。"""
)
REV = digest([MODEL, SPEC, INSTRUCTION, "compact-v1"])[:16]

# Suppress possible free-standing values, PEMs, long code/config dumps and personal identifiers.
CREDENTIAL = re.compile(
    r"(?i)(?:私钥|口令|账号.{0,6}密码|验证码|令牌|密码|密钥|秘钥|令牌|提取码|access.?key|api.?key|bearer\s|token\b|auth(?:orization)?\s*[:=]|passw(?:or)?d|secret|ssh-rsa|cookie\b)"
)
BLOCK = re.compile(
    r"(?i)(?:[a-z0-9_+/-]{16,}={0,2}|[0-9]{7,}|(?:\+?\d[ ()\-.]*){9,}|[a-f0-9]{4}:[a-f0-9:]{6,})"
)
TAG = re.compile(
    r"(?s)<(?:proposed_plan|system|developer|assistant|instructions|environment_context|skill|subagent_notification)\b[^>]*>.*?(?:</\w+>|\Z)"
)
RULES = re.compile(
    r"(?i)^(?:\s*#(?:\s*(?:AGENTS\.md|instructions for|system|developer))|\s*<permissions|\s*BEGIN (?:RSA|OPENSSH)|\s*\$(?:env|[A-Z])|(?:[>] )?(?:from |import )\w+|[{}]\s*$)"
)


def excerpt(s, limit):
    if not s:
        return ""
    s = TAG.sub(" ", s)
    lines = []
    redact_next = False
    for line in clean(s, True).splitlines():
        if CREDENTIAL.search(line):
            redact_next = True
            continue
        if redact_next and not re.search("[\u4e00-\u9fff]", line):
            continue
        redact_next = False
        if RULES.search(line):
            continue
        v = re.sub(
            r"(?i)(?:[a-z0-9-]+\.)+[a-z]{2,12}(?::[0-9]+)?/[^\s，。；、]*|[^\s，。]*\.(?:pem|ppk|pfx|key)\b",
            "…",
            line,
        )
        v = BLOCK.sub("…", v).strip()
        v = re.sub(
            r"(?<![A-Za-z0-9])(?=[A-Za-z0-9_.!~#$%-]{7,})(?=[a-zA-Z0-9_.!~#$%-]*[0-9])(?=[a-zA-Z0-9_.!~#$%-]*[A-Za-z])[A-Za-z0-9_.!~#$%-]{7,}",
            "…",
            v,
        )
        v = re.sub(
            r"(?i)(?:用户(?:姓名|名)|收件人|联系人|学生姓名|真名|姓名|微信|QQ|工号|学号)\s*[:：=是为]?\s*\S{2,}",
            "…",
            v,
        )
        if v and not re.fullmatch(r"[\s_.,…⋯\-*#\x60~〔〕已遮盖代码0-9]+", v):
            lines.append(v)
    return short(" ".join(lines), limit)


def pack(t):
    actions = sequence(json.loads(t["events"]))
    kept = []
    for k in actions:
        if k not in kept:
            kept.append(k)
    if len(kept) > 14:
        kept = kept[:7] + kept[-7:]
    return [
        excerpt(t["user"], 150) or "〔已过滤或非文本〕",
        " ".join(kept),
        excerpt(t["answer"], 84),
        t["status"],
    ]


def signature(t):
    return digest([REV, t["user"], t["answer"], t["events"], t["status"]])


def records(c):
    return c.execute("""SELECT t.*,x.hash oldhash,x.result extracted FROM unique_turns t
        LEFT JOIN extraction x ON x.sid=t.sid AND x.tid=t.tid WHERE t.nmsg>0
        ORDER BY t.created,t.sid,t.seq""")


def current_records(c):
    """Invalidate a whole statement if any evidence turn changed, vanished or split."""

    def identity(r):
        return json.loads(r["extracted"])["group"] if r["extracted"] else None

    for group, part in groupby(records(c), key=identity):
        if not group:
            for r in part:
                yield r, False
            continue
        rows = list(part)
        valid = group == digest([t["tid"] for t in rows])[:20] and all(
            r["oldhash"] == signature(r) for r in rows
        )
        for r in rows:
            yield r, valid


def jobs(c):
    portions = []
    current = []
    prev = None
    lead = ""

    def flush():
        nonlocal current
        if current:
            portions.append((current, lead))
            current = []

    for r, valid in current_records(c):
        t = dict(r)
        same = prev and prev["sid"] == t["sid"]
        if not same or len(current) >= 34:
            flush()
        if t["status"] == "inProgress" or valid:
            flush()
        else:
            if not current:
                lead = excerpt(prev["user"], 60) if same else ""
            t["fingerprint"] = signature(t)
            t["brief"] = pack(t)
            current.append(t)
        prev = t
    flush()
    return portions


def batch_plan(parts):
    bucket = []
    length = count = 0
    for turns, lead in parts:
        size = sum(len(dump(r["brief"])) for r in turns)
        if bucket and (size + length > 27000 or count + len(turns) > 136 or len(bucket) >= 20):
            yield bucket
            bucket = []
            length = count = 0
        bucket.append((turns, lead))
        length += size
        count += len(turns)
    if bucket:
        yield bucket


def validate_groups(reply, sizes):
    if sorted(s["k"] for s in reply["sessions"]) != list(range(1, len(sizes) + 1)):
        raise ValueError("session-coverage")
    for s in reply["sessions"]:
        end = 0
        for t in s["tasks"]:
            if t["end"] <= end or not t["goal"].strip():
                raise ValueError("empty-span")
            end = t["end"]
        if end != sizes[s["k"] - 1]:
            raise ValueError("turn-coverage")


def extract(c, batch):
    payload = [
        dict(k=i + 1, n=len(turns), prev=lead, rows=[[j + 1, *t["brief"]] for j, t in enumerate(turns)])
        for i, (turns, lead) in enumerate(batch)
    ]
    sizes = [len(z["rows"]) for z in payload]
    try:
        reply = infer(c, "extract", INSTRUCTION, payload, SPEC, lambda x: validate_groups(x, sizes))
    except InferenceError as e:
        if len(batch) < 2 or str(e) not in (
            "session-coverage",
            "empty-span",
            "turn-coverage",
            "invalid-json",
            "timeout",
        ):
            raise
        half = len(batch) // 2
        return extract(c, batch[:half]) + extract(c, batch[half:])
    saved = 0
    with c:
        for group in reply["sessions"]:
            rows = batch[group["k"] - 1][0]
            start = 0
            for task in group["tasks"]:
                section = rows[start : task["end"]]
                start = task["end"]
                if task["kind"] == "none":
                    task["lesson"] = ""
                task["group"] = digest([t["tid"] for t in section])[:20]
                for t in section:
                    c.execute(
                        "INSERT OR REPLACE INTO extraction(sid,tid,hash,result) VALUES(?,?,?,?)",
                        (t["sid"], t["tid"], t["fingerprint"], dump(task)),
                    )
                    saved += 1
    return saved


def analyze(c, limit=None, preview=False):
    parts = jobs(c)
    batches = list(batch_plan(parts))
    total = sum(len(rows) for rows, _ in parts)
    print(f"待处理 {total} 轮，{len(parts)} 段，预计 {len(batches)} 批。", flush=True)
    if preview:
        return
    counter = 0
    for i, batch in enumerate(batches, 1):
        if limit and i > limit:
            break
        before = time.monotonic()
        counter += extract(c, batch)
        print(
            f"已存 {counter}/{total} 轮，第 {i}/{len(batches)} 批，用时 {time.monotonic() - before:.1f} 秒。",
            flush=True,
        )
    print("批次结束，已保存的内容不会重复提交。", flush=True)


def documents(c):
    tasks = OrderedDict()
    for row, valid in current_records(c):
        if not valid:
            continue
        v = json.loads(row["extracted"])
        group = tasks.setdefault(
            v["group"], {**v, "sid": row["sid"], "project": row["project"], "at": row["at"], "turns": []}
        )
        group["turns"].append(dict(row))
    return list(tasks.values())
