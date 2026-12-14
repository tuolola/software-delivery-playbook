"""Run python -B insights.py --help from this directory."""

from __future__ import annotations

import argparse
import contextlib
import sys

from astra import InferenceError
from audit import check
from common import dump, getmeta, reader, store, writer_lock
from curate import curate
from distill import FLOWS, analyze, documents
from history import scan
from lookup import (
    browse,
    date_value,
    positive,
    print_search,
    print_show,
    print_status,
    reference,
    search,
    show,
    status,
    variants,
)
from notes import generate
from patterns import rank, task_sequences
from signals import check as check_signals
from workflows import build as build_workflows


def arguments():
    p = argparse.ArgumentParser(
        description="Codex 全量历史检索和经验蒸馏。模型分析需显式添加 --allow-cloud 并使用已有 Codex 登录。",
        prog="insights",
    )
    sub = p.add_subparsers(dest="command", title="可用命令")

    def make(k, desc):
        return sub.add_parser(k, help=desc, description=desc)

    def as_json(a):
        a.add_argument("--json", action="store_true", help="以 JSON 输出")

    for key, desc in [
        ("scan", "刷新本地脱敏索引，不做模型推理"),
        ("update", "刷新索引，增量分析并更新笔记"),
        ("analyze", "分析索引中新增或变更的轮次并更新笔记"),
    ]:
        f = make(key, desc)
        if key != "analyze":
            f.add_argument(
                "--offline",
                action="store_true",
                help="不启动 App Server，只从本机数据库及文件刷新历史，update 也不调用模型",
            )
            f.add_argument("--force", action="store_true", help="重新读取全部主会话，仍复用未变化的分析")
        if key != "scan":
            f.add_argument("--allow-cloud", action="store_true", help="允许通过 Codex 把过滤后的摘录提交给模型，可能消耗额度")
            f.add_argument("--preview", action="store_true", help="估算待分析轮次和批次，不消耗模型额度")
            f.add_argument("--batches", type=positive, help="仅做指定数量的任务批次，不进行第二阶段归纳")
    make("browse", "打开本地交互式检索，可输入序号查看历史")
    f = make("search", "全文搜索，默认去除继承的轮次。短词也可直接检索。")
    f.add_argument("query", nargs="?", default="", help="原样匹配的检索短语")
    f.add_argument("--project", help="项目标签，支持部分匹配")
    f.add_argument(
        "--role",
        choices=["all", "user", "answer", "action", "insight", "title"],
        default="all",
        help="默认搜索请求、答复、操作。insight 查任务、纠正和经验。title 查会话标题，留空关键词列出全部主会话。",
    )
    f.add_argument("--archived", action="store_true", help="只看已归档主会话")
    f.add_argument("--from", type=date_value, dest="after", help="香港时间起始日 YYYY-MM-DD，含当天")
    f.add_argument("--to", type=date_value, dest="before", help="香港时间结束日 YYYY-MM-DD，含当天")
    f.add_argument("--flow", help="工作流代号，可用 flows 列出")
    f.add_argument("--session", help="指定主会话，包含继承的轮次")
    f.add_argument("--limit", type=positive, default=15)
    f.add_argument("--page", type=positive, default=1)
    as_json(f)
    f = make("show", "按会话或会话@轮次读取脱敏上下文")
    f.add_argument("ref", help="完整会话 ID 或 search 返回的短标识")
    f.add_argument("--context", type=positive, default=0, help="同时查看前后各 N 轮")
    as_json(f)
    f = make("variants", "只查主会话没有选用的旧片段，不计入分析")
    f.add_argument("word", nargs="?", default="")
    f.add_argument("--project")
    f.add_argument("--segment", dest="handle", help="按旧文件标识显示脱敏片段")
    f.add_argument("--limit", type=positive, default=20)
    as_json(f)
    as_json(make("status", "覆盖率、去重和断点进度"))
    f = make("flows", "按独立主会话数量列出常见任务")
    f.add_argument("--sequences", action="store_true", help="显示同一会话内高频相邻的两步和三步任务")
    as_json(f)
    make("notes", "从当前索引重新生成 Markdown，不调用模型")
    f = make("check", "检查数据库、消息去重、模型结果和笔记链接")
    f.add_argument("--complete", action="store_true", help="要求所有非进行中轮次完成归纳")
    as_json(f)
    return p


def main():
    parser = arguments()
    args = parser.parse_args()
    command = args.command
    if not command:
        parser.print_help()
        return 0
    if command in ("analyze", "update"):
        needs_model = not args.preview and not getattr(args, "offline", False)
        if needs_model and not args.allow_cloud:
            parser.error("本次会将历史摘录交给模型，请先核对数据权限及费用，再显式加 --allow-cloud。只估算可用 --preview。")
    options = vars(args).copy()
    options.pop("command")
    js = options.pop("json", False)
    local_read = command in ("browse", "search", "show", "variants", "status", "flows") or (
        command == "analyze" and args.preview
    )
    with contextlib.ExitStack() as stack:
        if not local_read:
            stack.enter_context(writer_lock())
        c = stack.enter_context(contextlib.closing(reader() if local_read else store()))
        if command in ("scan", "update"):
            scan(c, offline=args.offline, force=args.force)
            if command == "scan":
                return 0
            if args.offline:
                generate(c)
                return 0
        if command in ("update", "analyze"):
            if not getmeta(c, "scan"):
                raise ValueError("请先运行 scan。")
            try:
                analyze(c, args.batches, args.preview)
                if not args.preview and not args.batches:
                    check_signals(c)
                    curate(c)
                    build_workflows(c)
            except (InferenceError, KeyboardInterrupt):
                print("已完成的批次已入库。可用 analyze 继续。", file=sys.stderr)
                raise
            if not args.preview:
                generate(c)
            return 0
        if command == "browse":
            browse(c)
        elif command == "status":
            data = status(c)
            print(dump(data)) if js else print_status(data)
        elif command == "search":
            rows = search(c, **options)
            print(dump(rows)) if js else print_search(rows)
        elif command == "show":
            rows = show(c, **options)
            print(dump(rows)) if js else print_show(rows)
        elif command == "variants":
            rows = variants(c, **options)
            if js:
                print(dump(rows))
            else:
                print("非当前记录，仅用于本地核对，未提交模型。")
                for r in rows:
                    print(r["segment"], r["project"], r["date"], r["status"])
                    if args.handle:
                        print(r["user"], r["answer"], sep="\n")
                    else:
                        print("  " + r["text"])
        elif command == "flows" and args.sequences:
            data = [
                dict(
                    steps=d["steps"],
                    name=" → ".join(FLOWS[k] for k in d["steps"]),
                    sessions=d["n"],
                    occurrences=d["occurrences"],
                    projects=d["projects"],
                    days=d["days"],
                    examples=[
                        [reference(t["sid"], t["turns"][0]["seq"]) for t in ex["parts"]]
                        for ex in d["examples"]
                    ],
                )
                for d in task_sequences(documents(c))
            ]
            if js:
                print(dump(data))
            else:
                for row in data:
                    print(
                        f"{row['sessions']:4} 个会话  {row['occurrences']:4} 次   {row['name']}   {' → '.join(row['examples'][0])}"
                    )
        elif command == "flows":
            data = [
                dict(
                    key=d["flow"],
                    name=FLOWS[d["flow"]],
                    sessions=d["n"],
                    tasks=d["tasks"],
                    projects=d["projects"],
                    days=d["days"],
                )
                for d in rank(documents(c))
            ]
            if js:
                print(dump(data))
            else:
                for row in data:
                    print(
                        f"{row['key']:14} {row['sessions']:4} 个会话  {row['tasks']:4} 个任务   {row['name']}"
                    )
        elif command == "notes":
            generate(c)
        elif command == "check":
            data = check(c, args.complete)
            if js:
                print(dump(data))
            else:
                print("完整性检查" + ("通过" if data["ok"] else "未通过"), dump(data["counts"]))
                for s in data["errors"] + data["notes"]:
                    print(s)
            return 0 if data["ok"] else 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
    except (OSError, RuntimeError, ValueError, InferenceError) as exc:
        print("未完成", str(exc), file=sys.stderr)
        raise SystemExit(2)
