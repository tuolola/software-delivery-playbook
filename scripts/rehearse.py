"""Run a real, disposable loopback release, failure and rollback without user data."""

from __future__ import annotations

import argparse
import json
import math
import platform
import sqlite3
import secrets
import shutil
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from checkpoints import audit, prepare, write_receipt
from delivery import new_project
from studio_lab import MEMBERS, Visitor, package, require, runtime, smoke, unpack


def availability(state, code="sat-am"):
    return next(s["free"] for s in state["slots"] if s["code"] == code)


def race(port: int, users=12):
    visitors = [Visitor() for _ in range(users)]
    start = threading.Barrier(users, timeout=15)

    def attempt(visitor):
        require(availability(visitor.expect(port)) == 1, "起始余位错误")
        start.wait()
        return visitor.call(port, "/api/book", {"slot": "sat-am", "key": secrets.token_hex(16)})

    with ThreadPoolExecutor(max_workers=users) as pool:
        results = list(pool.map(attempt, visitors))
    winners = [i for i, result in enumerate(results) if result[0] == 200]
    full = results.count((409, {"error": "full"}))
    require(len(winners) == 1 and full == users - 1, "并发预约出现超卖或异常")
    winner = winners[0]
    require(availability(visitors[winner].expect(port)) == 0, "余位没有归零")
    visitors[winner].expect(port, "/api/cancel", {"id": results[winner][1]["id"]})
    require(availability(visitors[winner].expect(port)) == 1, "取消后余位未恢复")
    return dict(visitors=users, accepted=1, full=full, restored=1)


def benchmark(port, workers, rounds=4):
    """Closed-loop reads only. The numbers describe this test host, not a service SLA."""
    start = threading.Barrier(workers, timeout=15)

    def read(_):
        visitor = Visitor()
        visitor.expect(port)
        start.wait()
        samples = []
        for _ in range(rounds):
            before = time.perf_counter()
            state = visitor.expect(port)
            require(availability(state) == 1, "压测读到错误库存")
            samples.append((before, time.perf_counter()))
        return samples

    with ThreadPoolExecutor(max_workers=workers) as pool:
        samples = [pair for series in pool.map(read, range(workers)) for pair in series]
    latencies = sorted((b - a) * 1000 for a, b in samples)
    elapsed = max(b for _, b in samples) - min(a for a, _ in samples)
    return dict(workers=workers, reads=len(samples), errors=0,
                p95_ms=round(latencies[math.ceil(0.95 * len(samples)) - 1], 2),
                rps=round(len(samples) / elapsed, 1))


def rehearse(directory):
    project = directory / "studio-project"
    new_project(project, "booking", "预约、刷新、取消和并发争抢。", True, announce=lambda _: None)
    source = project / "studio"
    _, goals, before = audit(project, "preview")
    require(goals == len(before) == 19, "新项目不应含已通过记录")
    previous = directory / "previous"
    candidate = directory / "candidate"
    database = directory / "studio.sqlite3"
    visitor = Visitor()
    original = directory / "original.zip"
    checksum = package(source, original)
    unpack(original, previous, checksum)
    require(checksum == package(source, directory / "repeat.zip"), "重复构建的产物不同")
    with runtime(previous, database) as port:
        old = smoke(port, visitor, previous)
        require(old["mine"] is None and availability(old) == 1, "初始状态异常")
        result = dict(environment="loopback only", os=platform.system(), python=platform.python_version(),
                      sqlite=sqlite3.sqlite_version, sha256=checksum, files=len(MEMBERS),
                      version=old["version"], race=race(port))
        result["load"] = [benchmark(port, count) for count in (1, 8, 16, 1)]
    # Simulate a deployment where a static asset went missing after extraction.
    stage = directory / "source"
    shutil.copytree(previous, stage)
    next_version = old["version"] + "-fault"
    (stage / "VERSION").write_text(next_version + "\n", encoding="utf8")
    alternate = directory / "candidate.zip"
    unpack(alternate, candidate, package(stage, alternate))
    (candidate / "public/style.css").unlink()
    with runtime(candidate, database) as port:
        require(visitor.expect(port)["version"] == next_version, "候选版本未切换")
        payload = {"slot": "sat-pm", "key": secrets.token_hex(16)}
        receipt = visitor.expect(port, "/api/book", payload)
        try:
            smoke(port, visitor, candidate)
        except RuntimeError as failure:
            require(str(failure) == "/style.css 预期 200 实际 404", "出现预料外的故障")
            result["detected"] = str(failure)
        else:
            raise RuntimeError("未能拦住损坏的候选版")
    # Return to the original archive with the same database; do not restore old data.
    restored = directory / "restored"
    unpack(original, restored, checksum)
    with runtime(restored, database) as port:
        state = smoke(port, visitor, restored)
        require(state["mine"] == {"id": receipt["id"], "slot": "sat-pm"}, "回退后丢失新写入")
        require(visitor.expect(port, "/api/book", payload) == receipt, "重试后收据变化")
        require(availability(visitor.expect(port), "sat-pm") == 3, "重试重复占位")
        visitor.expect(port, "/api/cancel", {"id": receipt["id"]})
        final = visitor.expect(port)
        require(not final["mine"] and availability(final, "sat-pm") == 4, "回退后业务不可用")
        result["rollback"] = dict(version=state["version"], new_write_preserved=True,
                                  retry_unchanged=True, cancellation_verified=True)
    proof = project / "race.json"
    proof.write_text(json.dumps(result["race"]), encoding="utf8")
    write_receipt(project, prepare(project, ["A04"], "pass", "local", proof.name,
                                   "12 人争 1 位，1 人成功且取消后恢复"))
    _, _, after = audit(project, "preview")
    require(len(after) == 18 and not any(s.startswith("A04 ") for s in after), "收据未只关闭对应的用例")
    require(audit(project, "live")[2], "本地记录不能直接证明上线")
    result["scaffold"] = dict(initial_gaps=len(before), after_race=len(after), production_verified=False)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, help="另存本次非敏感 JSON，已有文件不会覆盖")
    parser.add_argument("--archive", type=Path, help="另存可单独运行的六文件 ZIP")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        results = rehearse(Path(tmp))
        text = json.dumps(results, ensure_ascii=False, indent=2)
        print(text)
        if args.archive:
            with args.archive.open("xb") as output:
                output.write((Path(tmp) / "original.zip").read_bytes())
        if args.report:
            with args.report.open("x", encoding="utf8", newline="\n") as file:
                file.write(text + "\n")


if __name__ == "__main__":
    main()
