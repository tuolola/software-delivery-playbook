"""Turn recurring intents into reviewable, conditional runbooks, never executable actions."""

from __future__ import annotations

import json

from astra import infer, schema
from common import MODEL, digest, getmeta, sequence, setmeta
from distill import FLOWS, documents, excerpt
from patterns import rank, samples

SPEC = schema(
    groups=[
        schema(
            k="integer",
            cards=[
                schema(
                    title="string",
                    when="string",
                    inputs="string",
                    steps=["string"],
                    acceptance="string",
                    boundary="string",
                    evidence=["integer"],
                )
            ],
        )
    ]
)

PROMPT = """你在写一个开发者的中文工作流手册。每组 k 是一类历史任务，可能包含彼此毫无关系的目标。
数组每行来自不同的会话，格式为 [编号,目标,用户补充,当时结果,经验,操作标签,终态]。操作标签有 ! 表示异常，? 表示状态未知。样本经过截短和过滤。
每组返回一次。仅提炼其中最有价值的一个反复工作流程。必须由至少三条同组记录实质支持同一情境，不能靠同属一个大类凑数。无足够证据返回空 cards。
有证据时 cards 仅有一张。title 用不超过 20 字的具体动宾短语，when 写何时适用，inputs 写开始前应知道的材料。steps 写 3 到 5 个能实际完成的步骤，每步一句约 35 字。acceptance 写如何检验结果，boundary 指出什么情况下必须停下来或应限制范围。
evidence 写出 3 到 5 个组内行号，必须支持所述共同目标。步骤可以包括预防历史失误的建议。不要把未验证的结果、某个项目的路径或一次性约定写成通用事实。
只提供可人工核对的作业清单，不编写脚本、指令、具体地址或授权。不要自动允许合并、推送、删除、部署、发送或接触凭据。涉及这类动作应写明需要用户当次授权。"""


def prepare(tasks):
    jobs = {}
    for row in rank(tasks):
        key = row["flow"]
        if key == "other" or row["n"] < 10 or row["days"] < 3:
            continue
        candidates = [
            t for t in row["sources"] if any(z["status"] == "completed" for z in t["turns"]) and t["goal"]
        ]
        chosen = samples(candidates, 22)
        if len(chosen) < 3:
            continue
        payload = []
        for i, t in enumerate(chosen, 1):
            actions = list(dict.fromkeys(a for u in t["turns"] for a in sequence(json.loads(u["events"]))))
            if len(actions) > 10:
                actions = actions[:5] + actions[-5:]
            payload.append(
                [
                    i,
                    excerpt(t["goal"], 40),
                    excerpt(t["correction"], 50),
                    excerpt(t["result"], 55),
                    excerpt(t["lesson"], 64),
                    " ".join(actions),
                    t["turns"][-1]["status"],
                ]
            )
        fingerprint = digest([MODEL, SPEC, PROMPT, FLOWS[key], payload, [t["group"] for t in chosen]])
        jobs[key] = (fingerprint, payload, chosen)
    return jobs


def validate(result, sizes):
    if sorted(g["k"] for g in result["groups"]) != list(range(1, len(sizes) + 1)):
        raise ValueError("workflow-coverage")
    for g in result["groups"]:
        if len(g["cards"]) > 1:
            raise ValueError("workflow-count")
        for card in g["cards"]:
            refs = card["evidence"]
            if (
                not 3 <= len(set(refs)) <= 5
                or len(set(refs)) != len(refs)
                or not all(1 <= j <= sizes[g["k"] - 1] for j in refs)
            ):
                raise ValueError("workflow-sources")
            if not 3 <= len(card["steps"]) <= 5 or not all(s.strip() for s in card["steps"]):
                raise ValueError("workflow-steps")
            if any(not card[f].strip() for f in ("title", "when", "inputs", "acceptance", "boundary")):
                raise ValueError("workflow-content")


def build(c):
    state = getmeta(c, "workflow_cards", {})
    pending = [(k, *v) for k, v in prepare(documents(c)).items() if state.get(k, {}).get("hash") != v[0]]
    print(f"需要复核 {len(pending)} 类任务的工作流。", flush=True)
    for start in range(0, len(pending), 4):
        batch = pending[start : start + 4]
        payload = [dict(k=i, category=FLOWS[flow], data=data) for i, (flow, _, data, _) in enumerate(batch, 1)]
        sizes = [len(z["data"]) for z in payload]
        reply = infer(c, "workflow", PROMPT, payload, SPEC, lambda v, sizes=sizes: validate(v, sizes))
        for v in reply["groups"]:
            key, fingerprint, _, selected = batch[v["k"] - 1]
            for card in v["cards"]:
                card["evidence"] = [selected[i - 1]["group"] for i in card["evidence"]]
            state[key] = dict(hash=fingerprint, cards=v["cards"])
        with c:
            setmeta(c, "workflow_cards", state)
        print(f"已复核 {min(start + 4, len(pending))}/{len(pending)} 类任务。", flush=True)


def load_cards(c, tasks):
    state = getmeta(c, "workflow_cards", {})
    cards = {}
    missing = []
    for k, (h, _, chosen) in prepare(tasks).items():
        if state.get(k, {}).get("hash") != h:
            missing.append(k)
            continue
        current = {t["group"]: t for t in chosen}
        for card in state[k]["cards"]:
            evidence = [current[z] for z in card["evidence"] if z in current]
            if len({t["sid"] for t in evidence}) < 3:
                missing.append(k)
                continue
            cards[k] = dict(**card, sources=evidence)
    return cards, missing
