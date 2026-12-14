"""Turn per-task memories into short project reading notes with checked citations."""

from collections import Counter, defaultdict

from astra import infer, schema
from common import MODEL, day, digest, getmeta, setmeta
from distill import documents, excerpt

SPEC = schema(
    projects=[
        schema(
            k="integer",
            brief="string",
            cards=[schema(topic="string", context="string", check="string", evidence=["integer"])],
        )
    ]
)
PROMPT = """读取互不相关的项目历史。请为每个编号 k 写一段“下次接手这个项目，我需要先知道什么”的备忘，便于后续开发者查证。
每个输入项目 data 按最近时间优先或多样性抽样，每行依次为独立条目编号、月份、用户目的、反馈、结果摘要、类型、经验、轮次终态。不要混用不同项目。
每个 k 返回一次，brief 仅写一条最有价值的项目特征或经常发生的返工，45 字内。cards 写 1 到 4 条具体可操作且不重复的经验。
topic 是简短标题，context 用 45 字内描述具体情境与已有证据，check 用 60 字内说明下次怎样核验或预防，evidence 是该项目中直接支持结论的 1 到 3 个条目编号。
偏向多次出现、确定性强、有实际代价的经验，优先说明版本、边界、兼容条件。不得从任务中断、无法运行或单次操作臆测项目通则。没有直接观察到的结果写成待查条件。
避免提及任何主机名、网址、手机号、账户、绝对路径、登录手段和敏感细节。避免照抄输入，不提供攻击性细节。"""


def pick_tasks(tasks, limit=38):
    chosen = []
    seen = Counter()
    seen_flow = Counter()

    def score(t):
        return (
            t["kind"] in ("pitfall", "decision", "method"),
            bool(t["correction"]),
            any(z["status"] == "completed" for z in t["turns"]),
            len(t["lesson"]) >= 15,
            t["at"],
        )

    ordered = sorted(
        (t for t in tasks if t["lesson"] and "已遮盖" not in t["lesson"]), key=score, reverse=True
    )
    for thread_max, flow_max in [(1, 3), (2, 7), (4, 10)]:
        for t in ordered:
            if len(chosen) >= limit:
                break
            if seen[t["sid"]] >= thread_max or seen_flow[t["flow"]] >= flow_max or t in chosen:
                continue
            chosen.append(t)
            seen[t["sid"]] += 1
            seen_flow[t["flow"]] += 1
    return sorted(chosen, key=lambda x: -x["at"])


def prepare(tasks):
    groups = defaultdict(list)
    for t in tasks:
        groups[t["project"]].append(t)
    jobs = {}
    for name, ts in sorted(groups.items()):
        if len({t["sid"] for t in ts}) < 3:
            continue
        sel = pick_tasks(ts)
        if len(sel) < 3:
            continue
        payload = []
        for i, t in enumerate(sel, 1):
            payload.append(
                [
                    i,
                    day(t["at"])[:7],
                    excerpt(t["goal"], 45),
                    excerpt(t["correction"], 45),
                    excerpt(t["result"], 55),
                    t["kind"],
                    excerpt(t["lesson"], 70),
                    t["turns"][-1]["status"],
                ]
            )
        jobs[name] = (digest([MODEL, SPEC, PROMPT, payload, [t["group"] for t in sel]]), payload, sel)
    return jobs


def curate(c):
    state = getmeta(c, "briefs", {})
    pending = [(k, *v) for k, v in prepare(documents(c)).items() if state.get(k, {}).get("hash") != v[0]]
    print(f"需更新 {len(pending)} 份跨会话项目复盘。", flush=True)
    for start in range(0, len(pending), 4):
        pack = pending[start : start + 4]
        data = [dict(k=i, data=p[2]) for i, p in enumerate(pack, 1)]

        def verify(r, pack=pack):
            if sorted(v["k"] for v in r["projects"]) != list(range(1, len(pack) + 1)):
                raise ValueError("project-coverage")
            for v in r["projects"]:
                size = len(pack[v["k"] - 1][3])
                for card in v["cards"]:
                    if not card["evidence"] or not all(1 <= z <= size for z in card["evidence"]):
                        raise ValueError("citation-index")

        reply = infer(c, "project", PROMPT, data, SPEC, verify)
        for v in reply["projects"]:
            name, h, payload, tasks = pack[v["k"] - 1]
            for card in v["cards"]:
                card["evidence"] = [tasks[i - 1]["group"] for i in dict.fromkeys(card["evidence"])]
            state[name] = dict(hash=h, result=v)
        with c:
            setmeta(c, "briefs", state)
        print(f"已更新 {min(start + 4, len(pending))}/{len(pending)} 份项目复盘。", flush=True)


def load_briefs(c, tasks):
    state = getmeta(c, "briefs", {})
    return {
        name: state[name]["result"]
        for name, (h, _, _) in prepare(tasks).items()
        if name in state and state[name]["hash"] == h
    }
