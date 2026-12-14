"""Explicit user signals. A lexical hit only nominates an excerpt; The model must confirm it."""

from __future__ import annotations

import re
from collections import defaultdict

from astra import infer, schema
from common import MODEL, clean, day, digest, dump
from distill import excerpt

# Key, claim to verify, guidance for the next similar request, local recall pattern.
RULES = {
    "ci": (
        "推送后还要确认流水线结果",
        "用户提到 Actions 或 CI 时，按目标分支和本次提交匹配运行。分开报告远端提交、流水线和线上验收。没有证据的阶段标为待确认。",
        r"(?:确保|保证|查看|看下|检查|确认|等到|跟进|验证|关注|等待|跑通|通过|要看|看看).{0,14}(?:actions?|流水线|CI\b)|(?:actions?|流水线|CI\b).{0,15}(?:通过|正常|成功|正确|验证|检查)",
    ),
    "read": (
        "明确要求先分析或只读，暂时不改",
        "遇到“先看看”“只读”且明确限制修改时，先给差异、原因和建议。即使上一次已授权实施，这次仍按当前范围处理。",
        r"只看不改|只读|先只看|只分析|只做分析|先不动|先不(?:用|要)?(?:改|动|写|做|执行)|只告诉我|先别改|不改代码|不要改|别(?:动|修改)代码|先不要(?:实施|执行|编码|修改)|不要(?:改动|修改|改|写)(?:代码|文件)|先讨论|先给.{0,6}方案|先出方案",
    ),
    "scope": (
        "限定改动范围，保留其他部分",
        "先列出允许变更的模块和必须原样保留的模块，再用文件差异和针对性回归检查边界。避免顺便重构。",
        r"只改|只需要改|只修改|仅修改|只做.{0,4}部分|别动|其他.{0,5}(?:不动|不改|不变)|不要影响|不能影响|尽量不改|最小改动|兼容之前|保持.{0,10}不变",
    ),
    "all": (
        "明确要求一起处理未提交内容或按仓库分别交付",
        "先按仓库列出待交付内容和排除项，区分生成物与源文件。当前明确要求覆盖所有改动时再扩大范围。跨仓库分别给出结果。",
        r"(?:全部|所有|一起|一并|分别|统一).{0,10}(?:提交|推送|上传)|(?:提交|推送).{0,10}(?:全部|所有|一起|一并|分别|统一)",
    ),
    "test": (
        "要求实际运行、实测或走通完整流程",
        "优先给出可以复现的测试场景、运行环境和实际观察。区分本地、真机与线上，外部操作按当次授权执行。",
        r"实际(?:跑|测|验证|操作|使用|检查)|自测|实测|真机|端到端|完整(?:测|验|跑)|跑一遍|验证一遍|自己(?:测|跑|验证|操作|检验)|跑通|浏览器.{0,8}(?:测|验证)",
    ),
    "parity": (
        "要求跨端、跨版本或对照基准逐项对齐",
        "以明确的基准版本为准，逐条对比字段、交互和异常路径。注明已对齐、仍有差异、尚未验证，附上核对位置。",
        r"(?:全(?:部|面)|完全|严格|一比一|逐一|字段级|保持|百分百|必须|确保|仔细).{0,8}(?:一致|对齐|还原|对应|覆盖|比对|匹配)|(?:一比一|1[:：]1).{0,5}(?:还原|复刻)|(?:迁移|重构|对齐|还原|原有|旧版|之前).{0,12}(?:功能|一致|逻辑|原始|字段|保持|不变|完整|接口|页面)",
    ),
    "i18n": (
        "要求补齐英文或同步中英文内容",
        "确认涉及的语言与渠道，检查两套文本的功能含义、链接、版本及布局。只对本次指定的画面或文档扩展。",
        r"中英文|中英双语|中文和英文|国际化|英文版|多语言|中英切换|语言切换|英语版|英文翻译|英文.{0,8}(?:同步|更新|修改)",
    ),
    "reference": (
        "技术选型或实现前明确要求参考开源项目或官方资料",
        "给出可核实的仓库或文档，并检查相关源码、版本和本地兼容性。按当次指定的 Star 下限筛选，不把某次阈值当作所有项目的固定要求。",
        r"开源|github|官方文档|参考项目|参考实现|官方示例|现成.{0,5}(?:工具|项目|方案|库)|(?:高|多|万)\s*(?:star|stars|星)",
    ),
    "reuse": (
        "要求优先复用已有代码、组件或工具",
        "先盘点现有模块和接口，列明能直接复用的部分。只为已核实的差距补实现，同时交代兼容成本。",
        r"(?:不要|减少|禁止|不能|避免|不许|无需).{0,8}(?:重复|造轮子|再实现|重新实现|自己写|自己做)|(?:优先|直接|尽量|充分|应该|必须).{0,6}(?:复用|开源|现有|已有)|复用.{0,10}(?:代码|已有|模块|实现|组件|功能|逻辑)|直接用现成",
    ),
    "artifact": (
        "要求可安装的包或明确交付位置",
        "交付时列出平台、版本、构建类型和可访问的产物路径。构建通过、安装成功与功能验收分开说明。",
        r"(?:打包|安装包|发布包|apk\b|release包).{0,20}(?:给我|安装|测试|目录|路径|桌面|位置|手机|上传|运行|在哪里|哪里|在哪)|(?:给我|上传|手机|自己|重新|提供).{0,10}(?:打包|安装包|APK\b)",
    ),
    "short": (
        "要求更精简、通俗或适合目标受众的表达",
        "先给结论和可直接使用的文本，按受众调整口吻。需要时再附依据，勿删掉关键限制和未验证项。",
        r"简洁|简单点|精简|简短|通俗|人话|太长|简单说|简单介绍|随意一点|口语|说清楚|看不懂|通俗易懂|简单一点",
    ),
    "compare": (
        "要求对多个可选方案进行比较并给推荐",
        "沿用同一组评价标准，明确哪一项最符合目标、牺牲什么以及何时选择其他方案。",
        r"你推荐|你建议|你认为|你的建议|你的推荐|哪个合适|哪个更好|哪个最好|方案.{0,8}差别|优缺点|方案对比|利弊|优劣|对比.{0,8}方案",
    ),
}
SPEC = schema(accepted=["integer"])
TASK = """逐条核对一个候选行为倾向是否由用户这条请求明确支持。每行格式为 [编号,候选规则代号,用户请求]。
只在用户明确提出与候选规则实质相同的要求时才返回编号。排除提及术语、引用他人、助手承诺、反问质疑、不同含义、只有技术背景或目前无法确定的情况。严禁推断用户未明确的授权与偏好。可以一个也不选。
规则代号及含义：""" + dump({k: v[0] for k, v in RULES.items()})
PAT = {k: re.compile(v[2], re.I) for k, v in RULES.items()}


def candidates(c):
    c.execute("CREATE TABLE IF NOT EXISTS signals(hash TEXT PRIMARY KEY,accepted INTEGER NOT NULL)")
    known = dict(c.execute("SELECT hash,accepted FROM signals"))
    version = digest([TASK, MODEL])[:16]
    for t in c.execute("""SELECT tid,sid,seq,user,project,at FROM unique_turns
            WHERE nmsg>0 AND status!='inProgress' AND length(user) BETWEEN 2 AND 800 ORDER BY at,sid,seq"""):
        content = clean(t["user"], True)
        for k, p in PAT.items():
            m = p.search(content)
            if not m:
                continue
            text = excerpt(content[max(0, m.start() - 75) : m.end() + 96], 190)
            if not text:
                continue
            h = digest([version, k, t["tid"], text])
            yield k, h, known.get(h), text, dict(t)


def check(c):
    todo = [(k, h, text) for k, h, ok, text, t in candidates(c) if ok is None]
    print(f"候选条件需要确认 {len(todo)} 条。", flush=True)
    for n in range(0, len(todo), 95):
        piece = todo[n : n + 95]
        payload = [[i + 1, k, text] for i, (k, h, text) in enumerate(piece)]

        def verify(r, piece=piece):
            if not all(1 <= i <= len(piece) for i in r["accepted"]):
                raise ValueError("signal-index")

        response = infer(c, "signals", TASK, payload, SPEC, verify)
        selected = set(response["accepted"])
        with c:
            c.executemany(
                "INSERT OR REPLACE INTO signals VALUES(?,?)",
                [(h, int(i + 1 in selected)) for i, (k, h, text) in enumerate(piece)],
            )
        print(f"确认过 {n + len(piece)}/{len(todo)}，本批有明确支持的 {len(selected)} 条。", flush=True)


def rule_list(c):
    confirmed = defaultdict(list)
    pending = 0
    for k, h, ok, text, t in candidates(c):
        if ok == 1:
            confirmed[k].append(t)
        if ok is None:
            pending += 1
    found = []
    for k, rows in confirmed.items():
        sessions = len({r["sid"] for r in rows})
        if sessions < 3:
            continue
        projects = len({r["project"] for r in rows})
        days = len({day(r["at"]) for r in rows})
        global_rule = projects >= 3 and days >= 3
        level = (
            "高"
            if sessions >= 10 and days >= 5 and global_rule
            else ("中" if sessions >= 5 and days >= 3 else "待观察")
        )
        found.append(
            dict(
                key=k,
                title=RULES[k][0],
                advice=RULES[k][1],
                scope="跨项目" if global_rule else "局部",
                sessions=sessions,
                projects=projects,
                days=days,
                level=level,
                rows=rows,
            )
        )
    return sorted(found, key=lambda x: (-x["sessions"], x["title"])), pending
