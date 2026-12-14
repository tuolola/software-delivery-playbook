"""Second pass over every current, completed task. Private review only."""

from __future__ import annotations

import argparse
import contextlib
import sys
from collections import Counter
from pathlib import Path

from astra import InferenceError, infer, schema
from common import DATA, SENSITIVE, day, digest, dump, out, reader, store, write, writer_lock
from distill import FLOWS, documents, excerpt
from lookup import status

STAGES = {
    "idea": "想法验证", "spec": "产品规划", "stack": "技术选型", "design": "视觉交互",
    "architecture": "系统架构", "bootstrap": "初始化", "build": "功能实现", "review": "代码审查",
    "test": "测试验收", "privacy": "安全隐私", "package": "打包", "infra": "基础设施",
    "release": "正式上线", "growth": "运营", "iterate": "迭代", "agent": "协作与交接",
}
OUTPUT = schema(cards=[schema(
    stage=tuple(STAGES), kind=("correction", "pitfall", "practice"),
    situation="string", action="string", proof="string", limit="string",
    support=["integer"], exceptions=["integer"],
)])
INSTRUCTION = """从软件项目任务摘要中找出值得写成操作手册的具体经验。每条输入依次是局部编号、类别、目标、
用户补充、结果、证据类型与经验。只采用本批出现的材料。优先补充常规开发清单容易漏掉的条件、返工和反例。
每批最多六张卡，证据不足可返回空数组。每张卡只写一个明确情境，字段均用不超过四十字的中文短句。
stage 按实际环节选择。kind 为 correction 时至少一条来源有用户纠正或明确偏好。
pitfall 至少要有一条踩坑来源。practice 表示实际做法或决策。situation 写触发条件，action 写具体动作，
proof 写如何复验，limit 写不适用的边界。复验动作可以是建议，不能将其当作已有结果。
support 仅列直接支持本卡的不同编号，最多五条。exceptions 仅列与本卡方向相反或限制范围的编号，没有则留空。
不给项目、平台、个人起名字，不输出路径、账号和具体标识。单例只作为候选，不夸大成个人习惯。""" + dump(STAGES)


def packets(tasks, size=80):
    """Stable within a snapshot. Enumerate every task, including tasks with no lesson."""
    if size <= 0:
        raise ValueError("批量大小须为正")
    ordered = sorted(tasks, key=lambda t: (t["flow"], t["at"], t["group"]))
    for start in range(0, len(ordered), size):
        group = ordered[start:start + size]
        rows = [
            [i, FLOWS[t["flow"]], excerpt(t["goal"], 45), excerpt(t["correction"], 48),
             excerpt(t["result"], 45), t["kind"], excerpt(t["lesson"], 64)]
            for i, t in enumerate(group, 1)
        ]
        yield group, rows


def verify_cards(reply, rows):
    if len(reply["cards"]) > 6:
        raise ValueError("excess-cards")
    for card in reply["cards"]:
        positive, counter = card["support"], card["exceptions"]
        refs = positive + counter
        if not 1 <= len(positive) <= 5 or len(set(refs)) != len(refs):
            raise ValueError("empty-or-repeated-reference")
        if not all(type(k) is int and 1 <= k <= len(rows) for k in refs):
            raise ValueError("unknown-reference")
        if not all(card[k].strip() for k in ("situation", "action", "proof", "limit")):
            raise ValueError("missing-action")
        if card["kind"] == "correction" and not any(
            rows[k - 1][3] or rows[k - 1][5] == "preference" for k in positive
        ):
            raise ValueError("missing-correction")
        if card["kind"] == "pitfall" and not any(rows[k - 1][5] == "pitfall" for k in positive):
            raise ValueError("missing-pitfall")


def summarize(card, tasks):
    cited = [tasks[k - 1] for k in card["support"]]
    n = len({t["sid"] for t in cited})
    p = len({t["project"] for t in cited})
    dates = len({day(t["at"]) for t in cited})
    label = "跨项目候选" if n >= 3 and p >= 2 and dates >= 2 else "局部候选"
    if card["exceptions"]:
        label = "有反例，先核对范围"

    def sources(key):
        return [
            {"session": tasks[k - 1]["sid"], "turns": [r["seq"] for r in tasks[k - 1]["turns"]]}
            for k in card[key]
        ]

    return {**{k: v for k, v in card.items() if k not in ("support", "exceptions")},
            "scope": label, "sessions": n, "projects": p, "days": dates,
            "evidence": sources("support"), "counter": sources("exceptions")}


def report(data, destination: Path):
    lines = ["# 二次蒸馏候选 · 仅本地使用", "",
             f"本次输入 {data['tasks']} 个任务，{data['turns']} 个已归纳轮次，产生 {len(data['cards'])} 张候选卡。",
             "编号只用于回看同一快照。复验方法是待执行建议。引用数只反映样本，不等于出现总数。", ""]
    for index, card in enumerate(data["cards"], 1):
        lines += [f"## C{index:03}　{STAGES[card['stage']]} · {out(card['situation'])}", "",
                  f"- {card['scope']}，涉及 {card['sessions']} 个会话、{card['projects']} 个项目标签",
                  f"- 动作　{out(card['action'])}", f"- 复验　{out(card['proof'])}",
                  f"- 边界　{out(card['limit'])}"]
        for label, key in (("来源", "evidence"), ("反例", "counter")):
            for s in card[key]:
                refs = ", ".join(str(k) for k in s["turns"])
                lines.append(f"- {label}　[会话](codex://threads/{s['session']})　轮次 {refs}")
        lines.append("")
    if any(SENSITIVE.search(card[k]) for card in data["cards"]
           for k in ("situation", "action", "proof", "limit")):
        raise InferenceError("生成内容需要在本地重新核对")
    write(destination / "review.json", dump(data))
    write(destination / "review.md", "\n".join(lines))


def analyze_all(c, destination: Path, preview=True):
    info = status(c)
    tasks = documents(c)
    batches = list(packets(tasks))
    turns = sum(len(t["turns"]) for t in tasks)
    if turns != info["processed"]:
        raise RuntimeError("归纳证据与任务计数不一致")
    print(f"快照 {info['threads']} 个会话，{turns} 轮，{len(tasks)} 个任务，"
          f"{len(batches)} 批，未归纳 {info['remaining']} 轮，进行中 {info['pending']} 轮。", flush=True)
    if preview:
        return
    if not tasks or info["remaining"] or info["errors"] or info["baseline"]["missing"]:
        raise ValueError("请先检查覆盖及缺失项，完成首轮归纳后再继续")
    cards, inputs = [], []
    for i, (batch, rows) in enumerate(batches, 1):
        result = infer(c, "practice-review", INSTRUCTION, rows, OUTPUT,
                       lambda reply: verify_cards(reply, rows))
        cards.extend(summarize(card, batch) for card in result["cards"])
        inputs.extend(t["group"] for t in batch)
        print(f"复核 {i}/{len(batches)}，累计覆盖 {len(inputs)} 个任务。", flush=True)
    if len(set(inputs)) != len(tasks):
        raise RuntimeError("任务标识发生重复，请核查索引")
    data = dict(tasks=len(tasks), turns=turns, groups=inputs, version=digest([INSTRUCTION, OUTPUT]),
                by_stage=Counter(card["stage"] for card in cards), cards=cards)
    report(data, destination)
    print(f"已写入 {len(cards)} 张本地候选卡。人工复核后再决定是否纳入手册。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true", help="仅读取索引并统计待复核任务")
    mode.add_argument("--allow-cloud", action="store_true", help="用当前 Codex 模型复核全部过滤后的任务摘要")
    args = parser.parse_args()
    with contextlib.ExitStack() as stack:
        if args.allow_cloud:
            stack.enter_context(writer_lock())
        c = stack.enter_context(contextlib.closing(store() if args.allow_cloud else reader()))
        analyze_all(c, DATA / "review", not args.allow_cloud)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError, InferenceError) as error:
        sys.exit(f"二次复核停止。{error}")
