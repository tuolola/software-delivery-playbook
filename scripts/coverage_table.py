"""Check a requirement and action CSV without opening any linked resources."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

FIELDS = ("entry_id", "action_id", "requirement", "role", "viewport", "page", "location",
          "precondition", "action", "expected", "actual", "environment", "version", "status",
          "evidence", "reason")
STATUS = ("通过", "失败", "待核实", "跳过")


def aggregate(states):
    if "失败" in states:
        return "失败"
    if "待核实" in states:
        return "待核实"
    if "跳过" in states:
        return "跳过" if set(states) == {"跳过"} else "待核实"
    return "通过"


def summarize(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or []) != FIELDS:
            raise ValueError("请保留模板表头及列顺序")
        rows = list(reader)
    if not rows:
        raise ValueError("至少需要一个动作")
    entries, requirements = defaultdict(list), defaultdict(list)
    actions, versions, errors = {}, set(), []
    for index, source in enumerate(rows, 2):
        if None in source or any(x is None for x in source.values()):
            errors.append(f"第 {index} 行列数异常")
            continue
        row = {k: v.strip() for k, v in source.items()}
        status, code = row["status"], row["action_id"]
        missing = [key for key in FIELDS if key not in {"actual", "version", "evidence", "reason"}
                   and not row[key]]
        if missing:
            errors.append(f"第 {index} 行缺少 " + ", ".join(missing))
        if status not in STATUS:
            errors.append(f"第 {index} 行状态不明")
        if code in actions:
            errors.append(f"第 {index} 行动作编号重复")
        if status in ("通过", "失败"):
            if not all(row[key] for key in ("actual", "version", "evidence")):
                errors.append(f"第 {index} 行缺少实际观察、版本或证据")
            versions.add(row["version"])
        if status != "通过" and not row["reason"]:
            errors.append(f"第 {index} 行需要填写原因")
        entries[row["entry_id"]].append(status)
        requirements[row["requirement"]].append(status)
        actions[code] = status
    if len(versions) > 1:
        errors.append("存在不同版本的执行结果，请每版单独汇总")
    if errors:
        raise ValueError("\n".join(errors))

    def report(groups):
        items = {k: aggregate(states) for k, states in groups.items()}
        return {"total": len(items), "counts": dict(Counter(items.values())), "status": items}

    return {"version": next(iter(versions), None), "actions": report({k: [v] for k, v in actions.items()}),
            "entries": report(entries), "requirements": report(requirements)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", type=Path)
    parser.add_argument("--complete", action="store_true", help="存在失败、跳过、待核实时返回 1")
    args = parser.parse_args()
    data = summarize(args.table)
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return int(args.complete and set(data["actions"]["counts"]) != {"通过"})


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        sys.exit(f"检查停止。{error}")
