"""Read-only planning for the next verifiable step. No inference of user authorization."""

from __future__ import annotations

from checkpoints import CONTEXT, inside, inspect_evidence, load_plan, summarize
from verification import has_run

ROUTES = {
    "01": ("idea-validation", "核对目标用户的实际做法，标出未验证的假设与停止条件。"),
    "02": ("product-specification", "将承诺和排除项写成可被反例推翻的业务断言。"),
    "03": ("open-source-fit", "对照现有约束实测最难的依赖，保留选择理由与退路。"),
    "04": ("interface-change-review", "在核心页核实主要状态、窄屏、键盘和设计依据。"),
    "05": ("product-delivery", "从入口追踪权限、契约、持久数据和失败恢复。"),
    "06": ("product-delivery", "在干净环境按真实运行方式构建并启动。"),
    "07": ("product-delivery", "连通首个缺失的业务行为，验证保存、刷新和重试。"),
    "08": ("product-delivery", "从要求和差异反向审查，说明自查范围和未解决问题。"),
    "09": ("quality-verification", "逐项核实执行记录、人工观察、模拟范围和受影响回归。"),
    "10": ("security-readiness", "用合成数据核对权限隔离、敏感信息处理及关键失败。"),
    "11": ("package-delivery", "从实际交付包在独立环境安装，验证版本、摘要及用户路径。"),
    "12": ("release-and-verify", "核实目标、预算、托管绑定、备份与恢复点，列出未决事项。"),
    "13": ("release-and-verify", "先查运行版本、远端回执和本轮发布授权，勿重复部署。"),
    "14": ("product-operations", "核对线上版本、时间窗和分母，不用模拟数据代替实际运营。"),
    "15": ("product-delivery", "依据反馈和已有用户行为验证迭代，复查迁移与回归。"),
    "16": ("product-delivery", "核实交接中的版本、未提交差异、下一步和不可重复的操作。"),
}


def strict_evidence(base, phase):
    """Supplement structural checks with local execution or explicit review for each case."""
    plan, digest, entries = inspect_evidence(base, phase)
    methods = {c["id"]: c.get("method", "test") for r in plan["requirements"] for c in r["cases"]}
    for code, item in entries.items():
        item["method"] = methods.get(code, "stage")
        row = item["receipt"]
        if item["status"] != "pass":
            continue
        if row["environment"] == "simulated":
            item.update(status="simulated", reason="只有模拟记录，需核实真实目标路径")
        elif methods.get(code) == "test" and not has_run(base, row):
            item.update(status="unverified", reason="仅有登记，缺少本版 verify 的执行报告")
    return plan, digest, entries


def strict_audit(base, phase):
    plan, _, entries = strict_evidence(base, phase)
    return summarize(plan, entries)


def suggestion(code, item):
    state = item["status"]
    skill, action = ROUTES.get(code, ("quality-verification", "从真实入口验证该用例并核对反例。"))
    if state == "fail":
        skill, action = "diagnose-with-evidence", "保存原失败，定位首个偏差，修复后重跑原用例与相关回归。"
    elif state == "blocked":
        action = "先查是否仍在执行及已有回执，核实解除条件，暂不重复动作。"
    elif code.startswith("A"):
        action = ("执行人工观察，保存本版脱敏证据并用 record 登记。" if item["method"] == "review"
                  else "核实对应测试的输入与断言，使用 verify 运行并检查实际结果。")
    if state == "stale":
        action = "旧证据已失效，先核对变化。" + action
    if code in {"13", "14"}:
        action = "只读核对现状和授权边界。" + action
    row = item["receipt"]
    return dict(code=code, goal=item["label"], status=state, reason=item["reason"], skill=skill,
                action=action, evidence=row["proof"] if row else None)


def recommend(base, phase):
    """Give a deterministic candidate, with blockers separate from runnable suggestions."""
    result = dict(phase=phase, blocked=[], remaining=[], review=[], executed=[],
                  caution="仅供核对，不授予写入、付费或发布权限。先检查实际依赖和已有回执。")
    if not inside(base, CONTEXT + "/PLAN.json").is_file():
        return dict(result, state="start", next=dict(code="PLAN", skill="product-delivery",
                    action="先核对目标与项目现有记录。需要手册计划时，已有目录用 adopt，新目录用 new。"))
    plan, cases = load_plan(base)
    result["version"] = plan["version"]
    blank = [code for code, (_, assertion) in cases.items() if not assertion]
    absent = [name for name in plan["source"] if not inside(base, name).exists()]
    if blank or not plan["source"] or absent:
        details = []
        if blank:
            details.append("补齐可观察断言 " + "、".join(blank))
        if not plan["source"]:
            details.append("列出确实存在的源码、测试与锁文件路径")
        if absent:
            details.append("核实缺失路径 " + "、".join(absent))
        return dict(result, state="plan", next=dict(code="PLAN", skill="product-specification",
                    action="。".join(details) + "。保留用户原始要求和禁止结果。"))
    _, result["snapshot"], entries = strict_evidence(base, phase)
    result["total"] = len(entries)
    # Stage 16 applies throughout, including before an external release decision.
    ordered = [c for c in entries if c.isdigit() and int(c) < 9] + sorted(cases)
    ordered += [c for c in ("09", "10", "11", "12", "16", "13", "14", "15") if c in entries]
    for code in ordered:
        item = entries[code]
        if item["status"] in ("pass", "skip"):
            target = "executed" if item["method"] == "test" else "review"
            result[target].append(code)
            continue
        target = "blocked" if item["status"] == "blocked" else "remaining"
        result[target].append(suggestion(code, item))
    pending = result["remaining"]
    local = [s for s in pending if s["code"] not in {"13", "14", "15"}]
    failed = [s for s in local if s["status"] == "fail"]
    external = [s for s in pending if s["code"] in {"13", "14", "15"}]
    incidents = [s for s in external if s["status"] == "fail" and
                 entries[s["code"]]["receipt"]["environment"] == "production"]
    if incidents:
        state, step = "investigate_live", incidents[0]
        step["action"] = ("先只读确认线上版本、受影响用户和已有回执。暂停扩大影响，"
                          "核实恢复权限、回退点及新写入。不能盲目重发或回滚。")
    elif failed:
        state, step = "repair", failed[0]
    elif local:
        step = local[0]
        state = "verify" if step["code"] in cases else "continue"
    elif result["blocked"]:
        state, step = "waiting", result["blocked"][0]
    elif external:
        state, step = "review_release", external[0]
        if plan["profile"] == "booking":
            state = "demo_only"
            step["action"] = "本机演练只支持隔离验证，不能当作生产系统。请保留未上线结论。"
    else:
        state, step = "review", dict(code="REVIEW", skill="product-delivery",
                                    action="记录齐全。逐项复核实际结果、人工报告、用户入口和本轮终点。")
    return dict(result, state=state, next=step)


def describe(result):
    step = result["next"]
    print(f"{result.get('version', '未建计划')} / {result['phase']}　{result['state']}")
    print(f"下一步 {step['code']} {step.get('goal', '')}　{step['skill']}")
    if step.get("reason"):
        print(step["reason"])
    print(step["action"])
    if step.get("evidence"):
        print("上次证据", step["evidence"])
    if "total" in result:
        print(f"共 {result['total']} 项，本机有执行报告 {len(result['executed'])} 项，"
              f"阶段或人工记录 {len(result['review'])} 项，待做 {len(result['remaining'])} 项，"
              f"受阻 {len(result['blocked'])} 项。")
    for item in result["blocked"]:
        print("受阻", item["code"], item["reason"])
    print(result["caution"])
