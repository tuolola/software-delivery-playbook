"""Preview or copy the playbook. The default invocation writes nothing."""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
GUIDES = ("START_HERE.md", "workflows/discovery.md", "workflows/execution.md",
          "workflows/verification.md", "workflows/recovery.md", "workflows/handoff.md")


@dataclass(frozen=True)
class Item:
    source: Path
    destination: Path
    state: str
    payload: bytes | None = None


def check_path(path: Path) -> None:
    """Reject a redirect even when its target does not exist yet."""
    for part in (path, *path.parents):
        if part.is_symlink() or getattr(part, "is_junction", lambda: False)():
            raise ValueError(f"不通过链接或联接点安装，请改用真实路径 {part}")
        if part != path and part.exists() and not part.is_dir():
            raise ValueError(f"父路径并非目录 {part}")


def args_for_install(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--home", type=Path, help="以指定目录模拟用户主目录，忽略 CODEX_HOME")
    target.add_argument("--project", type=Path, help="仅安装到已存在项目的根目录")
    content = parser.add_mutually_exclusive_group()
    content.add_argument("--skills-only", action="store_true", help="保留所有 AGENTS.md")
    content.add_argument("--rules-only", action="store_true", help="仅安装规则")
    parser.add_argument("--skill", action="append", help="按名称选择，可重复，默认只安装选定技能")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="只预览，这是默认行为")
    mode.add_argument("--apply", action="store_true", help="仅创建不存在的文件")
    args = parser.parse_args(argv)
    if args.rules_only and args.skill:
        parser.error("--skill 与 --rules-only 不能同时使用")
    return args


def destinations(args: argparse.Namespace) -> tuple[Path, Path]:
    if args.project:
        base = args.project.expanduser().absolute()
        if not base.is_dir():
            raise ValueError("项目根目录必须已存在")
        rules = base / "AGENTS.md"
    else:
        base = (args.home or Path.home()).expanduser().absolute()
        configured = os.environ.get("CODEX_HOME") if args.home is None else None
        codex = Path(configured).expanduser().absolute() if configured else base / ".codex"
        rules = codex / "AGENTS.md"
    return rules, base / ".agents" / "skills"


def selected_sources(args: argparse.Namespace, rules: Path, skills: Path):
    if not args.skills_only and not args.skill:
        if rules.with_name("AGENTS.override.md").exists():
            print("注意：目标同时存在 AGENTS.override.md，请核对实际加载的规则。")
        yield ROOT / "global" / "AGENTS.md", rules
    if args.rules_only:
        return
    names = {p.parent.name for p in SKILLS.glob("*/SKILL.md")}
    chosen = set(args.skill or names)
    if not names or not chosen <= names:
        raise ValueError(f"找不到技能 {sorted(chosen - names)}")
    for name in sorted(chosen):
        if not re.fullmatch("[a-z0-9-]+", name):
            raise ValueError(f"非法技能名 {name}")
        if name == "product-delivery":
            for guide in GUIDES:
                path = ROOT / guide
                check_path(path)
                if not path.is_file():
                    raise ValueError(f"交付入口缺少 {guide}")
                yield path, skills / name / guide
        source = SKILLS / name
        check_path(source)
        for path in sorted(source.rglob("*")):
            check_path(path)
            if path.is_file() and path.suffix in {".md", ".yaml"}:
                yield path, skills / path.relative_to(SKILLS)


def preview(args: argparse.Namespace) -> list[Item]:
    rules, skills = destinations(args)
    items = []
    for source, destination in selected_sources(args, rules, skills):
        check_path(source)
        check_path(destination)
        if not source.is_file():
            raise ValueError(f"源文件缺失 {source}")
        state = "新增"
        if destination.exists():
            identical = destination.is_file() and destination.read_bytes() == source.read_bytes()
            state = "相同" if identical else "冲突"
        items.append(Item(source, destination, state))
    return items


def apply(items: list[Item]) -> None:
    """Create exclusively. If a copy fails, undo only this run's new paths."""
    created: list[Path] = []
    directories: list[Path] = []
    try:
        for item in items:
            if item.state != "新增":
                continue
            target = item.destination
            check_path(target)
            missing = []
            for ancestor in target.parents:
                if ancestor.exists():
                    break
                missing.append(ancestor)
            for folder in reversed(missing):
                folder.mkdir()
                directories.append(folder)
            check_path(target)
            payload = item.source.read_bytes() if item.payload is None else item.payload
            with target.open("xb") as output:
                created.append(target)
                output.write(payload)
    except BaseException:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        for folder in reversed(directories):
            try:
                folder.rmdir()
            except OSError:
                pass
        raise


def main(argv: list[str] | None = None) -> int:
    args = args_for_install(argv)
    try:
        items = preview(args)
        for item in items:
            print(f"{item.state}  {item.destination}")
        if any(i.state == "冲突" for i in items):
            print("存在不同内容，整批未写入。请手工合并或仅选择不冲突的内容。", file=sys.stderr)
            return 2
        count = sum(i.state == "新增" for i in items)
        if args.apply:
            apply(items)
            print(f"完成。新增 {count} 个文件，相同 {len(items)-count} 个。")
        else:
            print(f"仅预览。计划新增 {count} 个文件。确认后以相同参数加 --apply 执行。")
        return 0
    except (ValueError, OSError) as error:
        print(f"安装停止。{error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
