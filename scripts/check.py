"""Offline repository integrity checks. Pass --sync-readme to refresh the file tree."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit

from check_examples import check_booking, check_guided, check_shot
from install import GUIDES

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
SKILLS = ROOT / "skills"
DIAGRAMS = ROOT / "docs/diagrams"
IGNORE = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", ".idea", ".vscode"}
BAD_PATHS = {"private", ".env", ".vendor", ".codex", "auth.json", "sessions", "archived_sessions"}
SENSITIVE = re.compile(
    r"(?i)(?:github_pat_|gh[pousr]_|sk-(?:proj-|svcacct-)?)[a-z0-9_=-]{24,}"
    r"|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
    r"|[a-z]:[\\/]Users[\\/][^\\/]+[\\/]|/(?:Users|home)/[\w.-][^/\n]*/"
    r"|https?://[^/\s]+:[^/\s]+@|codex://threads/[a-f0-9-]{36}"
)
LINK = re.compile(r"\]\(([^)\s]+)\)")
PROBLEMS = []


def verify(condition, message):
    if not condition:
        PROBLEMS.append(message)


def read(file: Path) -> str:
    return file.read_text(encoding="utf8")


def inventory(folder: Path, prefix="") -> tuple[list[str], list[Path]]:
    entries = [p for p in folder.iterdir() if p.name not in IGNORE
               and p.name not in {".DS_Store", "Thumbs.db"} and p.suffix != ".pyc"]
    entries.sort(key=lambda p: (not p.is_dir(), p.name.lower()))
    lines, files = [], []
    for index, item in enumerate(entries):
        rel = item.relative_to(ROOT)
        if item.is_symlink() or getattr(item, "is_junction", lambda: False)():
            raise ValueError("禁止发布链接 " + str(rel))
        if item.name in BAD_PATHS or item.suffix in {".db", ".jsonl", ".zst", ".pem", ".pfx", ".key",
                                                     ".log", ".zip", ".tgz", ".rar"} or ".sqlite" in item.name:
            raise ValueError("仓库含私有或生成内容，请移至外部目录")
        last = index + 1 == len(entries)
        lines.append(prefix + ("└── " if last else "├── ") + item.name + ("/" if item.is_dir() else ""))
        if item.is_dir():
            sub, leaves = inventory(item, prefix + ("    " if last else "│   "))
            if not leaves:
                raise ValueError(f"请处理不受版本管理的空目录 {rel}")
            lines.extend(sub)
            files.extend(leaves)
        else:
            files.append(item)
    return lines, files


def block(text: str, key: str, body: str) -> str:
    begin, end = f"<!-- begin:{key} -->", f"<!-- end:{key} -->"
    if text.count(begin) != 1 or text.count(end) != 1:
        raise ValueError("README 区块标记缺失或重复 " + key)
    before, after = text.split(begin)
    return before + begin + "\n" + body + "\n" + end + after.split(end)[1]


def check_diagrams(text: str) -> None:
    diagrams = sorted(DIAGRAMS.glob("*.mmd"))
    verify(len(diagrams) == 8, "需要八份 Mermaid 源文件")
    verify({p.stem for p in diagrams} == {p.stem for p in DIAGRAMS.glob("*.svg")}, "SVG 源文件不匹配")
    atlas = read(ROOT / "docs/atlas/index.html")
    for file in diagrams:
        source = read(file)
        key = file.stem
        verify(source.startswith("flowchart "), f"{key} 流程图类型错误")
        verify(f'data-chart="{key}"' in atlas, f"{key} 未加入图集")
        pattern = r"^!\[[^\]]+\]\(docs/diagrams/" + re.escape(key) + r"\.svg\)$"
        verify(len(re.findall(pattern, text, re.M)) == 1, f"{key} 应在 README 直接展示一次")
        svg = ET.parse(file.with_suffix(".svg")).getroot()
        verify(svg.get("data-source-sha256") == hashlib.sha256(source.encode()).hexdigest(),
               f"{key} 源文件变更后需重绘 SVG")
        verify(svg.get("viewBox") and len(svg.findall(".//{*}text")) >= 8, f"{key} SVG 内容不完整")
        for node in svg.iter():
            verify(node.tag.split("}")[-1] not in {"script", "foreignObject", "image", "a"},
                   f"{key} 包含外部或活动内容")
            for attr in node.attrib:
                verify(not attr.lower().startswith("on") and not attr.endswith("href"),
                       f"{key} 存在外部引用或事件")


def check_entry(text: str) -> None:
    entry = read(ROOT / "START_HERE.md")
    orchestration = read(SKILLS / "product-delivery/SKILL.md")
    base = "https://github.com/tuolola/software-delivery-playbook/blob/main/"
    verify(base + "START_HERE.md" in text and "(START_HERE.md)" in text, "README 缺少可复制入口")
    for file in (ROOT / "AGENTS.md", ROOT / "global/AGENTS.md", ROOT / "templates/project/AGENTS.md"):
        verify("START_HERE.md" in read(file), f"{file.name} 缺少统一入口")
    verify("START_HERE.md" in orchestration, "总流程技能缺少统一入口")
    verify({str(p.relative_to(ROOT).as_posix()) for p in (ROOT / "workflows").glob("*.md")}
           == set(GUIDES[1:]) and len(GUIDES) == 6, "工作流与安装清单不一致")
    for rel in GUIDES[1:]:
        verify(f"({rel})" in entry and f"({rel})" in text and Path(rel).name in orchestration,
               f"交付工作流未连通 {rel}")
    for link in LINK.findall(entry):
        if link.startswith(base):
            verify((ROOT / link[len(base):]).is_file(), "统一入口的远端文件不存在 " + link)
    verify(text.count("<details>") == 1 and "```mermaid" not in text, "README 只折叠文件树，图表直接展示")


def check_skills(text: str) -> int:
    names = {p.parent.name for p in SKILLS.glob("*/SKILL.md")}
    verify(len(names) == 15, "预期 15 个技能")
    rules = read(ROOT / "global/AGENTS.md")
    for name in sorted(names):
        folder = SKILLS / name
        source = read(folder / "SKILL.md")
        header = re.match(r"\A---\nname: ([a-z0-9-]+)\ndescription: ([^\n]+)\n---\n", source)
        verify(header and header[1] == name and 20 <= len(header[2]) <= 1024, f"{name} 技能描述异常")
        verify(f"`{name}`" in rules and f"(skills/{name}/SKILL.md)" in text,
               f"{name} 缺少规则或 README 导航")
        for ref in (folder / "references").glob("*.md"):
            verify(f"(references/{ref.name})" in source, f"{name} 的参考文件未链接 {ref.name}")
        config = read(folder / "agents/openai.yaml")
        fields = {k: json.loads(v) for k, v in re.findall(r'^  (\w+): (".*")$', config, re.M)}
        verify(25 <= len(fields.get("short_description", "")) <= 64, f"{name} 简介长度异常")
        verify("$" + name in fields.get("default_prompt", "") and fields.get("display_name"),
               f"{name} 缺少调用入口")
        verify("allow_implicit_invocation: true" in config, f"{name} 未启用隐式触发")
    with (ROOT / "tests/routing.csv").open(encoding="utf8", newline="") as handle:
        samples = list(csv.DictReader(handle))
    got = Counter((s["skill"], s["scenario"]) for s in samples)
    expected = Counter((s, k) for s in names for k in ("positive", "negative", "boundary"))
    verify(got == expected and all(s["prompt"] and s["expected"] for s in samples), "行为样例缺失或重复")
    return len(samples)


def check_files(files: list[Path]) -> int:
    count = 0
    for path in files:
        rel = path.relative_to(ROOT)
        if path.suffix == '.png':
            check_shot(path)
            continue
        data = read(path)
        verify(not SENSITIVE.search(data), f"{rel} 疑似带有私人标识或凭据")
        if path.suffix != ".md":
            continue
        clean = re.sub(r"^```[\s\S]*?^```[ \t]*$", "", data, flags=re.M)
        for link in LINK.findall(clean):
            parts = urlsplit(link)
            if parts.scheme == "https":
                continue
            count += 1
            target = (path.parent / unquote(parts.path)).resolve() if parts.path else path
            verify(not parts.scheme and target.is_relative_to(ROOT) and target.exists(), f"{rel} 链接无效 {link}")
            if parts.fragment and target.is_file() and target.is_relative_to(ROOT):
                verify(f'id="{parts.fragment}"' in read(target), f"{rel} 锚点不存在 {link}")
    return count


def main():
    opts = argparse.ArgumentParser(description=__doc__)
    opts.add_argument("--sync-readme", action="store_true")
    args = opts.parse_args()
    tree, files = inventory(ROOT)
    text = read(README)
    check_diagrams(text)
    updated = block(text, "tree", "```text\nsoftware-delivery-playbook/\n" + "\n".join(tree) + "\n```")
    if args.sync_readme and updated != text:
        README.write_text(updated, encoding="utf8", newline="\n")
        text = updated
    verify(updated == text, "README 目录过期，请运行 python scripts/check.py --sync-readme")
    check_entry(text)
    samples = check_skills(text)
    check_booking()
    check_guided()
    links = check_files(files)
    if PROBLEMS:
        sys.exit("\n".join(dict.fromkeys(PROBLEMS)))
    print(f"通过。{len(files)} 个文件，8 张图，15 个技能，{links} 处本地链接，{samples} 项行为样例结构。")


if __name__ == "__main__":
    main()
