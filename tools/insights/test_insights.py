"""Regression suite. Synthetic fixtures only; no network, no live model or Codex profile."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import astra
import audit
import common
import curate
import distill
import history
import lookup
import notes
import patterns
import signals
import workflows
from common import clean, digest, dump

A = "01001111-aaaa-7000-a001-111111111111"
B = "01002222-bbbb-7000-a002-222222222222"
C = "01003333-cccc-7000-a003-333333333333"


def sample(tid="turn-A", text="提交推送到 main，确保 CI 成功", status="completed"):
    return {
        "tid": tid,
        "at": 1788242885,
        "status": status,
        "user": text,
        "answer": "检查通过",
        "nmsg": 1,
        "ids": ["msg-" + tid],
        "events": [["+", ["git.status"]], ["+", ["git.push"]]],
    }


def remote_item(end):
    return dict(
        end=end,
        flow="git",
        goal="提交代码",
        result="已提交",
        correction="",
        kind="method",
        lesson="按提交核对",
    )


def metadata(when=1788242885, archived=False):
    return dict(title="测试流程", cwd="fixture/project", created=when, updated=when, archived=archived)


def insert(c, sid, turns, t=1788242885, archived=False):
    with c:
        history.save_thread(
            c,
            sid,
            metadata(t, archived),
            True,
            "test",
            turns,
            "app",
            [sid],
            dict(
                appRead=True, mismatch=False, errors=[], selected=sum(a["nmsg"] for a in turns), raw=1, api=1
            ),
        )


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="insights-check-")
        self.addCleanup(self.temp.cleanup)
        folder = Path(self.temp.name)
        self.private = folder / "private"
        self.report = self.private / "notes"
        for module, name, value in [
            (common, "DATA", self.private),
            (notes, "REPORT", self.report),
            (audit, "REPORT", self.report),
            (common, "HOME", folder),
            (history, "HOME", folder),
        ]:
            p = patch.object(module, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.c = common.store()
        self.addCleanup(self.c.close)

    def test_profile_separation(self):
        with patch.object(common, "HOME", self.private / "unrelated"):
            with self.assertRaises(RuntimeError):
                common.store()
            with self.assertRaises(RuntimeError):
                common.reader()

    def test_process_lock_and_readonly_search(self):
        with common.writer_lock():
            with self.assertRaises(RuntimeError), common.writer_lock():
                pass
            view = common.reader()
            try:
                self.assertEqual(lookup.status(view)["threads"], 0)
                with self.assertRaises(common.sqlite3.OperationalError):
                    view.execute("DELETE FROM threads")
            finally:
                view.close()
        with common.writer_lock():
            pass

    def test_baseline_compares_ids_even_with_same_totals(self):
        insert(self.c, A, [sample()])
        insert(self.c, B, [sample("2")])
        with self.c:
            common.setmeta(self.c, "scan", dict(union=2, scanned=1788242885, server=True))
            history.freeze_baseline(self.c)
        insert(self.c, C, [sample("3")])
        with self.c:
            self.c.execute("UPDATE threads SET active=0 WHERE sid=?", (B,))
            history.freeze_baseline(self.c)
        b = lookup.status(self.c)["baseline"]
        self.assertEqual((b["covered"], b["count"], b["new"], b["missing"]), (1, 2, 1, [B]))
        self.assertFalse(audit.check(self.c, links=False)["ok"])

    def test_short_and_long_search_filters(self):
        insert(self.c, A, [sample()])
        insert(self.c, B, [sample("turn-B", "学习打包"), sample("turn-C", "只要说明")], archived=True)
        for q in ("提交推送", "提交", "推送到 m", "推", "MAIN"):
            self.assertEqual(lookup.search(self.c, q)[0]["source"], "codex://threads/" + A)
        self.assertEqual(len(lookup.search(self.c, "检查通过", role="answer")), 3)
        self.assertEqual(len(lookup.search(self.c, "提交", archived=True)), 0)
        self.assertEqual(len(lookup.search(self.c, "打包", archived=True)), 1)
        self.assertEqual(len(lookup.search(self.c, "git push", role="action", project="proj")), 3)
        self.assertEqual(lookup.search(self.c, "git push", role="user"), [])
        self.assertEqual(lookup.search(self.c, 'a" OR 1=1 --'), [])
        self.assertEqual(len(lookup.search(self.c, "", limit=1, page=3)), 1)
        self.assertEqual(len(lookup.search(self.c, after=lookup.date_value("2026-09-02"))), 0)
        self.assertEqual(lookup.date_value("2026-09-02") - lookup.date_value("2026-09-01"), 86400)

    def test_lookup_ref(self):
        insert(self.c, A, [sample("1"), sample("2", "增加测试")])
        ref = lookup.reference(A, 1)
        self.assertEqual(len(lookup.show(self.c, ref, 1)), 2)
        self.assertEqual(lookup.show(self.c, A + "@2")[0]["user"], "增加测试")
        with self.assertRaises(ValueError):
            lookup.show(self.c, A + "@0")
        with self.assertRaises(ValueError):
            lookup.show(self.c, "' or 1=1")
        with self.assertRaises(ValueError):
            lookup.show(self.c, A + "@900")

    def test_interactive_search_is_local(self):
        insert(self.c, A, [sample()])
        answers = ["提交推送", "1", "+", "-", "/返回", "/经验 本地", "/退出"]
        with (
            patch("builtins.input", side_effect=answers),
            patch("builtins.print") as displayed,
            patch.object(astra, "run_model") as model,
        ):
            lookup.browse(self.c)
            self.assertIn("检查通过", str(displayed.call_args_list))
            model.assert_not_called()

    def test_thread_replacement_clears_fts(self):
        insert(self.c, A, [sample()])
        insert(self.c, A, [sample("new", "草稿更新")])
        self.assertFalse(lookup.search(self.c, "提交推送"))
        self.assertEqual(len(lookup.search(self.c, "草稿更新")), 1)

    def test_interrupted_copy_beats_inherited_prefix(self):
        insert(self.c, A, [sample(status="inProgress")])
        insert(self.c, B, [sample(status="interrupted")], t=1788242999)
        info = lookup.status(self.c)
        self.assertEqual((info["messages"], info["turns"], info["pending"], info["remaining"]), (1, 1, 0, 1))
        self.assertEqual(lookup.search(self.c, "推送")[0]["source"], "codex://threads/" + B)
        self.assertEqual(len(distill.jobs(self.c)), 1)
        self.assertEqual(lookup.show(self.c, A + "@1")[0]["status"], "inProgress")
        insert(self.c, C, [sample(status="completed")], t=1788243999)
        self.assertEqual(lookup.search(self.c, "提交推送")[0]["source"], "codex://threads/" + C)

    def test_inheritance_prefers_complete_input(self):
        short = sample()
        insert(self.c, A, [short])
        long = sample()
        long.update(ids=["msg-turn-A", "extra"], nmsg=2, user="提交推送，等 CI 通过")
        insert(self.c, B, [long], t=1788244885)
        x = lookup.status(self.c)
        self.assertEqual((x["messages"], x["turns"], x["duplicateMessages"]), (2, 1, 1))
        self.assertEqual(lookup.search(self.c, "提交推送")[0]["source"], "codex://threads/" + B)
        self.assertEqual(len(lookup.search(self.c, "提交推送", session=A)), 1)
        self.assertEqual(len(lookup.search(self.c, role="title")), 2)
        self.assertEqual(len(lookup.search(self.c, "测试", role="title", session=A)), 1)
        self.assertEqual(len(lookup.search(self.c, role="title", archived=True)), 0)
        self.assertEqual(len(distill.jobs(self.c)), 1)

    def test_hidden_variant_does_not_enter_model(self):
        insert(self.c, A, [sample()])
        with self.c:
            self.c.execute(
                "INSERT INTO variants VALUES(?,?,?,?)", (B, A, "v", dump([sample("variant", "旧片段测试")]))
            )
        self.assertEqual(len(lookup.variants(self.c, "旧片段")), 1)
        self.assertFalse(lookup.search(self.c, "旧片段"))
        self.assertNotIn("旧片段", dump(distill.jobs(self.c)))
        insert(self.c, A, [sample("update")])
        self.assertEqual(len(lookup.variants(self.c)), 1)

    def test_classifier_cache_and_invalidation(self):
        insert(self.c, A, [sample(), sample("2", "继续")])
        reply = {"sessions": [{"k": 1, "tasks": [remote_item(2)]}]}
        with patch.object(astra, "run_model", return_value=(reply, {})) as mock:
            distill.analyze(self.c)
            distill.analyze(self.c)
            self.assertEqual(mock.call_count, 1)
            self.assertEqual(len(distill.documents(self.c)), 1)
            self.assertEqual(len(lookup.search(self.c, "按提交", role="insight", flow="git")), 1)
            self.assertEqual(len(lookup.search(self.c, "按提交", role="insight", archived=True)), 0)
            self.assertEqual(len(lookup.search(self.c, flow="git")), 2)
            self.assertEqual(lookup.show(self.c, A + "@1")[0]["insight"]["flow"], "git")
            self.assertEqual(distill.jobs(self.c), [])
            insert(self.c, A, [sample(), sample("2", "再同步"), sample("3", "未结束", "inProgress")])
            self.assertIsNone(lookup.show(self.c, A + "@2")[0]["insight"])
            self.assertEqual(len(lookup.search(self.c, flow="git")), 0)
            self.assertFalse(distill.documents(self.c))
            parts = distill.jobs(self.c)
            self.assertEqual([[t["tid"] for t in v] for v, _ in parts], [["turn-A", "2"]])
            self.assertEqual(lookup.status(self.c)["pending"], 1)
            self.assertEqual(lookup.status(self.c)["remaining"], 2)
            insert(self.c, A, [sample()])
            self.assertEqual(lookup.status(self.c)["remaining"], 1)
            self.assertFalse(distill.documents(self.c))

    def test_interruption_preserves_first_batch(self):
        insert(self.c, A, [sample()])
        insert(self.c, B, [sample("2", "后续请求")])
        first = {"sessions": [{"k": 1, "tasks": [remote_item(1)]}]}
        chunks = distill.jobs(self.c)
        with patch.object(astra, "run_model", side_effect=[(first, {}), astra.InferenceError("limit")]):
            self.assertEqual(distill.extract(self.c, chunks[:1]), 1)
            with self.assertRaises(astra.InferenceError):
                distill.extract(self.c, chunks[1:])
        self.assertEqual([z["tid"] for p, _ in distill.jobs(self.c) for z in p], ["2"])

    def test_cached_reply_revalidated(self):
        spec = astra.schema(v="integer")
        with patch.object(astra, "run_model", return_value=({"v": 3}, {})) as mock:
            for _ in range(2):
                self.assertEqual(astra.infer(self.c, "test", "test", [], spec), {"v": 3})
            self.assertEqual(mock.call_count, 1)
            self.assertEqual(self.c.execute("SELECT count(*) FROM cache").fetchone()[0], 1)

    def test_last_redaction_guard_blocks_model(self):
        with patch.object(astra, "run_model") as model:
            for part in ("IP 是192.0.2.9", "alice@example.invalid", "密码=abcde12345"):
                with self.assertRaises(astra.InferenceError):
                    astra.infer(self.c, "test", "fixture", [part], astra.schema(answer="string"))
            model.assert_not_called()
            self.assertEqual(self.c.execute("SELECT count(*) FROM cache").fetchone()[0], 0)

    def test_malformed_groups_not_cached(self):
        insert(self.c, A, [sample()])
        bad = {"sessions": [{"k": 1, "tasks": [remote_item(7)]}]}
        with patch.object(astra, "run_model", return_value=(bad, {})), patch("astra.time.sleep"):
            with self.assertRaises(astra.InferenceError):
                distill.analyze(self.c)
        self.assertEqual(self.c.execute("SELECT count(*) FROM cache").fetchone()[0], 0)
        self.assertEqual(len(distill.jobs(self.c)), 1)

    def test_signal_separation(self):
        for s, t in [(A, 0), (B, 1), (C, 2)]:
            x = sample("turn" + str(t), "这次提交推送到 main 并确保 Actions 成功")
            x["at"] += 86400 * t
            insert(self.c, s, [x])
        with patch.object(astra, "run_model", return_value=({"accepted": [1, 2, 3]}, {})):
            signals.check(self.c)
        rules, left = signals.rule_list(self.c)
        self.assertEqual(left, 0)
        self.assertEqual(rules[0]["scope"], "局部")
        self.assertEqual(rules[0]["sessions"], 3)

    def test_project_and_workflow_citations_resume(self):
        messages = []
        for n in range(1, 13):
            sid = f"01{n:06x}-abcd-7000-bbbb-000000000000"
            row = sample(f"trial-{n}", "核对后提交改动")
            row["at"] += 86400 * n
            insert(self.c, sid, [row], t=row["at"])
            messages.append({"k": n, "tasks": [remote_item(1)]})
        with self.c:
            common.setmeta(self.c, "scan", dict(union=12, scanned=1788242885, server=True))
            history.freeze_baseline(self.c)
        project = {
            "projects": [
                dict(
                    k=1,
                    brief="使用独立分支",
                    cards=[dict(topic="验证", context="跨版本交付", check="先核对代码", evidence=[1, 2])],
                )
            ]
        }
        flow = {
            "groups": [
                dict(
                    k=1,
                    cards=[
                        dict(
                            title="检查提交",
                            when="需要交付",
                            inputs="改动范围",
                            steps=["看状态", "查差异", "按范围提交"],
                            acceptance="确认提交标识",
                            boundary="不擅自推送",
                            evidence=[1, 2, 3],
                        )
                    ],
                )
            ]
        }
        with patch.object(
            astra, "run_model", side_effect=[({"sessions": messages}, {}), (project, {}), (flow, {})]
        ) as run:
            distill.analyze(self.c)
            for _ in range(2):
                curate.curate(self.c)
                workflows.build(self.c)
            self.assertEqual(run.call_count, 3)
        notes.generate(self.c)
        result = audit.check(self.c)
        self.assertTrue(result["ok"], result["errors"])
        self.assertIn("检查提交", (self.report / notes.HEAD["manual"]).read_text(encoding="utf8"))
        tasks = distill.documents(self.c)
        cards, missing = workflows.load_cards(self.c, tasks)
        self.assertEqual(len(cards["git"]["sources"]), 3)
        self.assertFalse(missing)
        self.assertIn("project", curate.load_briefs(self.c, tasks))
        self.assertIn("git", workflows.load_cards(self.c, tasks[:-1])[1])

    def test_markdown_citations_and_empty_scope(self):
        insert(self.c, A, [sample()])
        insert(self.c, B, [sample("B", "测试一条漏例")], archived=True)
        with self.c:
            common.setmeta(self.c, "scan", dict(union=2, scanned=1788242885, server=True))
            history.freeze_baseline(self.c)
        with patch.object(
            astra,
            "run_model",
            return_value=(
                {"sessions": [{"k": 1, "tasks": [remote_item(1)]}, {"k": 2, "tasks": [remote_item(1)]}]},
                {},
            ),
        ):
            distill.analyze(self.c)
        notes.generate(self.c)
        result = audit.check(self.c)
        self.assertTrue(result["ok"], result["errors"])
        self.assertFalse(audit.check(self.c, require_complete=True)["ok"])
        manifest = json.loads((self.report / "manifest.json").read_text(encoding="utf8"))
        self.assertEqual(manifest["revision"], notes.revision(self.c))
        home = notes.HEAD["home"]
        self.assertEqual(manifest["pages"][home], digest((self.report / home).read_text(encoding="utf8")))
        insert(self.c, C, [sample("3")])
        self.assertNotEqual(manifest["revision"], notes.revision(self.c))
        (self.report / "broken.md").write_text("[links](void.md#xxx)", encoding="utf8")
        self.assertEqual(audit.check_links(self.report)[2], ["broken.md"])

    def test_in_progress_kept_searchable(self):
        insert(self.c, A, [sample(status="inProgress")])
        self.assertEqual(distill.jobs(self.c), [])
        self.assertTrue(lookup.search(self.c, "推送"))
        self.assertEqual(lookup.status(self.c)["pending"], 1)


class ParsingTests(unittest.TestCase):
    def test_project_label_collision_respects_repository_identity(self):
        items = {A: dict(cwd="fixture/one/pkg"), B: dict(cwd="fixture/two/pkg"), C: dict(cwd="fixture/two/pkg")}
        history.assign_projects(items)
        self.assertNotEqual(items[A]["project"], items[B]["project"])
        self.assertEqual(items[B]["project"], items[C]["project"])
        self.assertNotIn("alice", items[A]["project"])
        items[A]["repo"] = "https://example.invalid/org/pkg.git"
        items[B]["repo"] = "git@example.invalid:org/pkg.git"
        history.assign_projects(items)
        self.assertEqual({m["project"] for m in items.values()}, {"pkg"})

    def test_workflow_requires_independent_citations(self):
        card = dict(
            title="核验推送",
            when="已获授权",
            inputs="分支",
            steps=["检查", "交付", "确认"],
            acceptance="提交一致",
            boundary="不强推",
            evidence=[1, 2, 3],
        )
        result = {"groups": [{"k": 1, "cards": [card]}]}
        workflows.validate(result, [3])
        for invalid in ([1, 2, 4], [1, 1, 3], [1, 2]):
            card["evidence"] = invalid
            with self.assertRaises(ValueError):
                workflows.validate(result, [3])

    def test_workflow_candidates_need_diverse_sources(self):
        tasks = []
        for i in range(12):
            tasks.append(
                dict(
                    group=str(i),
                    sid=str(i),
                    project=str(i % 3),
                    at=1788242885 + 86400 * i,
                    goal="测试功能",
                    flow="test",
                    lesson="",
                    correction="",
                    result="测试通过",
                    turns=[dict(seq=1, events="[]", status="completed")],
                )
            )
        self.assertFalse(workflows.prepare(tasks[:9]))
        self.assertEqual(len(workflows.prepare(tasks)["test"][2]), 12)
        for t in tasks:
            t["sid"] = "same"
        self.assertFalse(workflows.prepare(tasks))

    def test_task_sequences_no_gaps_or_duplicate_votes(self):
        def task(sid, n, k, status="completed"):
            return dict(sid=sid, at=1788242885, project=sid, flow=k, turns=[dict(seq=n, status=status)])

        vals = [
            task(A, 1, "ux"),
            task(A, 2, "ux"),
            task(A, 3, "git"),
            task(A, 4, "ux"),
            task(A, 5, "git"),
            task(B, 1, "ux"),
            task(B, 2, "other"),
            task(B, 3, "git"),
            task(B, 4, "ux"),
            task(B, 6, "git"),
            task(C, 1, "ux", "interrupted"),
            task(C, 2, "git"),
        ]
        rows = patterns.task_sequences(vals, 1)
        pair = next(v for v in rows if v["steps"] == ("ux", "git"))
        self.assertEqual((pair["occurrences"], pair["n"]), (2, 1))
        self.assertEqual(pair["examples"][0]["parts"][0]["turns"][0]["seq"], 2)
        self.assertFalse(patterns.task_sequences(vals))

    def test_server_paging_and_loop_guard(self):
        server = object.__new__(history.Server)
        p1 = {"data": [1], "nextCursor": "p2"}
        p2 = {"data": [2], "nextCursor": None}
        with patch.object(server, "call", side_effect=[p1, p2]) as call:
            self.assertEqual(list(server.pages("thread/list", limit=1)), [1, 2])
            self.assertEqual(call.call_args.args[1]["cursor"], "p2")
        with patch.object(server, "call", side_effect=[p1, p1]):
            with self.assertRaises(history.ApiError):
                list(server.pages("thread/list"))

    def test_server_legacy_read_and_no_fallback_on_real_error(self):
        server = object.__new__(history.Server)
        header = {"thread": {"id": A, "threadSource": "user"}}
        full = {"thread": {"id": A, "turns": [1, 2]}}
        with patch.object(server, "call", side_effect=[header, history.ApiError("#-32601"), full]):
            self.assertEqual(server.turns(A), [1, 2])
        with patch.object(server, "call", side_effect=[header, history.ApiError("reader-timeout")]):
            with self.assertRaises(history.ApiError):
                server.turns(A)

    def test_id_and_turn_order(self):
        with self.assertRaises(ValueError):
            distill.validate_groups({"sessions": [dict(k=1, tasks=[remote_item(2), remote_item(1)])]}, [1])
        with self.assertRaises(ValueError):
            distill.validate_groups({"sessions": []}, [9])

    def test_rollout_merge_and_rollback(self):
        start = {"kind": "start", "tid": "abc", "at": 1}
        item = {
            "kind": "item",
            "tid": "abc",
            "value": dict(type="userMessage", id="m1", content=[dict(type="text", text="ok")]),
        }
        end = {"kind": "end", "tid": "abc", "status": "completed"}
        tmp = history.collect(
            [[start, item], [item, end, dict(kind="start", tid="bad", at=5), dict(kind="rollback", n=1)]]
        )
        self.assertEqual(len(tmp), 1)
        self.assertEqual(history.canonical(tmp)[0]["ids"], ["m1"])

    def test_chain_cutoff_and_cycle(self):
        r = object.__new__(history.Rollouts)
        first = [
            dict(kind="start", o=1, pos=0, tid="t", at=1),
            dict(kind="start", o=3, pos=80, tid="old", at=2),
        ]
        fake = {
            A: (
                {"id": A, "base": {"thread_id": B, "end_ordinal_exclusive": 3}},
                [dict(kind="start", o=3, pos=0, tid="new", at=3)],
                0,
            ),
            B: ({"id": B}, first, 0),
        }
        r.segment = lambda k: fake[k]
        items, pages, errors = r.thread(A, A)
        self.assertEqual([v["id"] for v in items], ["t", "new"])
        self.assertEqual(pages, [A, B])
        fake[B][0]["base"] = {"thread_id": A}
        with self.assertRaises(history.ApiError):
            r.thread(A, A)

    def test_zstd_and_plain_match(self):
        with tempfile.TemporaryDirectory(prefix="insights-zst-") as d:
            p = Path(d) / "test.jsonl"
            p.write_text(
                "\n".join(
                    dump(x)
                    for x in [
                        dict(type="session_meta", payload=dict(id=A, source="vscode")),
                        dict(type="event_msg", payload=dict(type="task_started", started_at=1, turn_id="t")),
                        dict(type="response_item", payload=dict(type="reasoning", content="DO_NOT_INDEX")),
                        dict(
                            type="event_msg",
                            payload=dict(
                                type="item_completed",
                                turn_id="t",
                                item=dict(
                                    type="UserMessage", id="m", content=[dict(type="text", text="打包")]
                                ),
                            ),
                        ),
                        dict(
                            type="event_msg",
                            payload=dict(
                                type="item_completed",
                                turn_id="t",
                                item=dict(
                                    type="CommandExecution",
                                    command="git status",
                                    id="e",
                                    exit_code=0,
                                    aggregated_output="DO_NOT_INDEX",
                                ),
                            ),
                        ),
                        dict(type="event_msg", payload=dict(type="task_complete", turn_id="t")),
                    ]
                )
                + "\n",
                encoding="utf8",
            )
            q = Path(str(p) + ".zst")
            subprocess.run(
                [
                    "node",
                    "-e",
                    "const fs=require('fs');fs.writeFileSync(process.argv[2],require('zlib').zstdCompressSync(fs.readFileSync(process.argv[1])))",
                    str(p),
                    str(q),
                ],
                check=True,
            )
            r = history.Rollouts({A: p, B: q})
            try:
                x = r.segment(A)
                y = r.segment(B)
                self.assertEqual(x, y)
                t = history.canonical(history.collect([x[1]]))
                self.assertEqual(t[0]["user"], "打包")
                self.assertNotIn("DO_NOT_INDEX", dump(y))
                self.assertEqual(t[0]["events"], [["+", ["git.status"]]])
            finally:
                r.close()

    def test_fallback_priority(self):
        primary = [sample()]
        alt = [sample("other")]
        self.assertEqual(history.combine(primary, primary, alt)[1], "app")
        self.assertEqual(history.combine([], primary, alt)[1], "rollout")
        self.assertEqual(history.combine([], [], alt)[1], "projection")
        self.assertEqual(len(history.combine(primary, primary + alt, [])[0]), 2)
        self.assertEqual(history.combine(primary + alt, primary, []), (primary + alt, "app"))
        self.assertEqual(
            history.coverage(history.combine(primary, alt, [])[0]), history.coverage(primary + alt)
        )

    def test_sensitive_data(self):
        for raw in [
            "https://host.invalid/a?u=secretvalue",
            "alice@example.invalid",
            "sk-" + "example" * 3,
            "Bearer " + "a"*15,
            "密码是abcDEF765!",
            "令牌: mySecretValue",
            "key=abcd1234",
            "服务器192.0.2.1:1234",
            "138" + "0"*8,
            "-----BEGIN " + "PRIVATE KEY-----\nTEST\n-----END PRIVATE KEY-----",
        ]:
            self.assertIn(common.MASK, clean(raw))
            self.assertNotIn(raw, distill.excerpt(raw, 120))
        for v in ("secretvalue", "测试凭据", "FAKE_TEXT"):
            self.assertNotIn(
                v, distill.excerpt("API_KEY=secretvalue\n```py\n测试凭据\nFAKE_TEXT\n```\n请检查", 200)
            )

    def test_no_command_bodies_or_raw_tools(self):
        t = history.canonical(
            [
                dict(
                    id="t",
                    items=[
                        dict(type="reasoning", text="secret"),
                        dict(
                            type="mcpToolCall",
                            tool="browser",
                            arguments="secret",
                            result="secret",
                            status="completed",
                        ),
                        dict(
                            type="commandExecution",
                            command="git -C 'repo dir' status; git diff",
                            aggregatedOutput="secret",
                            exitCode=0,
                        ),
                    ],
                )
            ]
        )
        self.assertNotIn("secret", dump(t))
        self.assertEqual(t[0]["events"], [["+", ["browser"]], ["+", ["git.status", "git.diff"]]])
        self.assertFalse(patterns.ordered(t[0]["events"], ["git.status", "git.diff"]))

    def test_failed_command_is_not_verified(self):
        seq = [["+", ["git.status"]], ["!", ["git.push"]]]
        self.assertFalse(patterns.ordered(seq, ["git.status", "git.push"]))
        self.assertTrue(patterns.ordered(seq + [["+", ["git.push"]]], ["git.status", "git.push"]))
        self.assertNotIn("git.push", common.labels(dict(type="commandExecution", command="echo 'git push'")))

    def test_reject_unknown_command_and_bad_schema(self):
        with self.assertRaises(ValueError):
            astra.validate({"value": "unexpected"}, astra.schema(value=("one", "two")))
        with self.assertRaises(ValueError):
            astra.validate({"value": True}, astra.schema(value="integer"))
        obj = object.__new__(history.Server)
        with self.assertRaises(ValueError):
            obj.call("thread/delete", {})


if __name__ == "__main__":
    unittest.main()
