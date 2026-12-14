"""Create a project locally, record evidence, or check a chosen delivery endpoint."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import install
from checkpoints import ENVIRONMENTS, PHASES, RESULTS, audit, encode, prepare, write_receipt
from guidance import describe, recommend, strict_audit
from verification import verify
from profiles import PROFILES, kickoff, make_plan
from studio_lab import MEMBERS, SAMPLE

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "templates/project"


def files_for(base, profile, idea):
    def entry(source, rel, body=None):
        target = base / rel
        install.check_path(source)
        install.check_path(target)
        return install.Item(source, target, "新增", body)

    for source in sorted(TEMPLATE.rglob("*.md")):
        body = None
        if source.name == "AGENTS.md":
            body = source.read_bytes() + b"\n" + (ROOT / "global/AGENTS.md").read_bytes()
        elif source == TEMPLATE / "README.md":
            title, _, _, first = PROFILES[profile]
            extra = ("此处是固定演练。所有报告初始待验。" if profile == "booking" else
                     "产品和验收文档中标注的预约样例仅供参考，生成后按本项目目标替换。")
            body = (f"# {title} · 项目入口\n\n> {idea}\n\n"
                    f"首条验证　{first}\n\n{extra}\n\n"
                    "[从这里开始](START.md) · [项目索引](PROJECT_INDEX.md) · "
                    "[待办与证据](docs/context/TASKS.md) · [执行计划](docs/context/PLAN.json)\n\n"
                    "## 运行前核实\n\n"
                    "从项目自身的清单、锁文件和实际运行记录补齐首次安装、启动、停止和恢复步骤。"
                    "使用临时数据验证首条路径，写清哪些依赖仍为模拟。\n").encode()
        elif source == TEMPLATE / "PROJECT_INDEX.md":
            body = source.read_bytes() + "\n[本项目第一步](START.md) · [版本与断言](docs/context/PLAN.json)\n".encode()
        yield entry(source, source.relative_to(TEMPLATE), body)
    yield entry(TEMPLATE, "START.md", kickoff(profile, idea).encode())
    yield entry(TEMPLATE, "docs/context/PLAN.json", encode(make_plan(profile, idea)))
    args = install.args_for_install(["--project", str(base), "--skills-only"])
    for source, target in install.selected_sources(args, base / "AGENTS.md", base / ".agents/skills"):
        yield entry(source, target.relative_to(base))
    if profile == "booking":
        for name in MEMBERS:
            yield entry(SAMPLE / name, Path("studio") / name)


def validate_idea(idea):
    if not idea or not idea.strip() or len(idea) > 500 or re.search(r"[\r\n\x00-\x1f]", idea):
        raise ValueError("请给出一行不含敏感信息的业务目标，最多 500 字")
    return idea.strip()


def adopt_project(base, profile, idea, apply, *, announce=print):
    """Create only missing context files. Never install rules or rewrite existing notes."""
    install.check_path(base)
    if not base.is_dir() or profile == "booking":
        raise ValueError("接入需要已存在的产品目录和实际产品类型")
    idea = validate_idea(idea)
    context = Path("docs/context")
    plan = base / context / "PLAN.json"
    install.check_path(plan)
    if plan.exists():
        raise ValueError("已有 PLAN.json，请先用 next 核对并复用现有记录")
    items = [install.Item(TEMPLATE, plan, "新增", encode(make_plan(profile, idea)))]
    for name in ("TASKS.md", "NOW.md", "DECISIONS.md"):
        target = base / context / name
        install.check_path(target)
        if target.is_file():
            announce(f"保留 {name}")
            continue
        if target.exists():
            raise ValueError(f"目标并非文件 {name}")
        source = TEMPLATE / context / name
        install.check_path(source)
        items.append(install.Item(source, target, "新增"))
    announce("计划新增 " + "、".join(item.destination.name for item in items))
    if not apply:
        announce("仅预览。加 --apply 才创建项目内的接续文件。")
        return
    install.apply(items)
    announce("已接入，保留原规则与业务文件。用 next 查看第一项缺口。")


def new_project(base, profile, idea, apply, *, announce=print):
    install.check_path(base)
    if base.exists() or not base.parent.is_dir():
        raise ValueError("目标必须是现有父目录中的全新目录。已有项目请用 install.py --project")
    plan = list(files_for(base, profile, validate_idea(idea)))
    announce(f"{PROFILES[profile][0]}，{len(plan)} 个项目内文件。{base}")
    if not apply:
        announce("仅预览。不会安装依赖或改全局配置。加 --apply 创建。")
        return
    base.mkdir()
    try:
        install.apply(plan)
    except BaseException:
        try:
            base.rmdir()
        except OSError:
            pass
        raise
    announce("已创建，从 START.md 开始。所有阶段初始均待验证。")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    runner = []
    if argv[:1] == ["verify"] and "--" in argv:
        mark = argv.index("--")
        argv, runner = argv[:mark], argv[mark + 1:]
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("new", help="在新目录创建本地规则、技能、项目模板和执行计划")
    start.add_argument("project", type=Path)
    start.add_argument("--profile", choices=PROFILES, required=True)
    start.add_argument("--idea", help="仅用于本地 START.md 和初始需求，请先脱敏")
    start.add_argument("--apply", action="store_true")
    adopt = commands.add_parser("adopt", help="向已存在目录添加缺少的接续文件，保留项目代码和规则")
    adopt.add_argument("project", type=Path)
    adopt.add_argument("--profile", required=True, choices=[p for p in PROFILES if p != "booking"])
    adopt.add_argument("--idea", required=True, help="本轮目标，先脱敏")
    adopt.add_argument("--apply", action="store_true")
    step = commands.add_parser("next", help="只读定位下一步、受阻项和待复核证据")
    step.add_argument("project", type=Path)
    step.add_argument("--phase", choices=PHASES, default="preview")
    step.add_argument("--json", action="store_true")
    run = commands.add_parser("verify", help="按用例号执行已核实的本机测试并检查本轮 JUnit 报告",
                              epilog="在 -- 后传入命令及一个 {junit} 输出路径占位符。默认只预览。")
    run.add_argument("project", type=Path)
    run.add_argument("--for", nargs="+", dest="codes", required=True)
    run.add_argument("--timeout", type=int, default=300, help="命令超时秒数，默认 300")
    run.add_argument("--apply", action="store_true", help="实际运行已审查的本机命令并写入证据")
    run.set_defaults(runner=runner)
    record = commands.add_parser("record", help="给本版记录一次已有的实测或审查结果")
    record.add_argument("project", type=Path)
    record.add_argument("--for", nargs="+", dest="codes", required=True)
    record.add_argument("--result", choices=RESULTS, required=True)
    record.add_argument("--environment", choices=ENVIRONMENTS, required=True)
    record.add_argument("--proof", required=True, help="脱敏证据在项目中的相对路径")
    record.add_argument("--note", required=True)
    record.add_argument("--apply", action="store_true")
    check = commands.add_parser("check", help="只读检查阶段与用例证据。缺项时返回 1")
    check.add_argument("project", type=Path)
    check.add_argument("--phase", choices=PHASES, required=True)
    check.add_argument("--strict", action="store_true", help="另核对本版自动化用例有实际执行报告，拒绝纯模拟通过")
    return parser.parse_args(argv)


def main(argv=None):
    args = cli(argv)
    base = args.project.expanduser().absolute()
    install.check_path(base)
    if args.command == "new":
        idea = args.idea
        if args.profile == "booking":
            if idea:
                raise ValueError("预约样例的需求固定。自有业务请使用其他项目类型")
            idea = "在回环地址演练周末陶艺预约，选时段、刷新、取消和争抢最后一个名额。"
        new_project(base, args.profile, idea, args.apply)
    elif args.command == "adopt":
        adopt_project(base, args.profile, args.idea, args.apply)
    elif args.command == "next":
        state = recommend(base, args.phase)
        if args.json:
            print(json.dumps(state, ensure_ascii=False, indent=2))
        else:
            describe(state)
    elif args.command == "verify":
        return verify(base, args.codes, args.runner, args.timeout, args.apply)
    elif args.command == "record":
        row = prepare(base, args.codes, args.result, args.environment, args.proof, args.note)
        if args.apply:
            print("已记录", write_receipt(base, row).relative_to(base))
        else:
            print("仅预览。", row["version"], row["codes"], row["result"], row["environment"], row["digest"])
    else:
        inspect = strict_audit if args.strict else audit
        version, count, issues = inspect(base, args.phase)
        print(f"{version} / {args.phase}　检查 {count} 项，发现 {len(issues)} 个缺口")
        for issue in issues:
            print("-", issue)
        if not issues:
            print("记录齐全。仍需核实报告内容与发布授权，工具不会执行发布。")
        if not args.strict:
            print("本次仅检查登记。用 check --strict 核对自动化用例执行来源。")
        return int(bool(issues))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as error:
        sys.exit(f"操作停止。{error}")
