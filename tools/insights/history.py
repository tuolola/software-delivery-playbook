"""Read-only Codex App Server API with independent, local rollout reconciliation."""

from __future__ import annotations

import contextlib
import json
import os
import queue
import re
import subprocess as sp
import threading
import time
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

from common import (
    HOME,
    ROOT,
    VERSION,
    clean,
    codex_exe,
    dbfile,
    dbread,
    digest,
    dump,
    getmeta,
    labels,
    project_for,
    sequence,
    setmeta,
    short,
    success,
)

ID = re.compile(r"([a-fA-F0-9-]{36})\.jsonl(?:\.zst)?$")
SCAN_REV = "scan-2"
WIN = sp.CREATE_NO_WINDOW if os.name == "nt" else 0


class ApiError(Exception):
    pass


class LineClient:
    """Single request in flight. Do not save server output or stderr to disk."""

    def __init__(self, command):
        self.proc = sp.Popen(
            command, cwd=ROOT, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.DEVNULL, creationflags=WIN
        )
        self.q = queue.Queue(maxsize=128)
        self.closed = False
        self.reader = threading.Thread(target=self.pump, daemon=True)
        self.reader.start()

    def pump(self):
        try:
            for b in self.proc.stdout:
                if self.closed:
                    return
                self.q.put(b)
        finally:
            if not self.closed:
                self.q.put(None)

    def send(self, obj):
        try:
            self.proc.stdin.write(dump(obj).encode() + b"\n")
            self.proc.stdin.flush()
        except OSError as exc:
            raise ApiError("reader-exit") from exc

    def recv(self):
        try:
            line = self.q.get(timeout=60)
        except queue.Empty as e:
            self.close()
            raise ApiError("reader-timeout") from e
        if line is None:
            raise ApiError("reader-exit")
        return json.loads(line)

    def close(self):
        self.closed = True
        with contextlib.suppress(OSError):
            self.proc.stdin.close()
        try:
            self.proc.wait(3)
        except sp.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.proc.stdout.close()


class Server(LineClient):
    def __init__(self):
        super().__init__(
            [
                codex_exe(),
                "app-server",
                "--stdio",
                "--disable",
                "plugins",
                "--disable",
                "apps",
                "--disable",
                "memories",
            ]
        )
        self.req = 0
        try:
            self.call(
                "initialize",
                {
                    "clientInfo": {"name": "codex_insights", "title": "Codex Insights", "version": VERSION},
                    "capabilities": {"experimentalApi": True},
                },
            )
            self.send({"method": "initialized", "params": {}})
        except Exception:
            self.close()
            raise

    def call(self, method, params):
        # Never resume, create, delete, re-title or mark read.
        if method not in {"initialize", "thread/list", "thread/read", "thread/turns/list"}:
            raise ValueError("只允许读取会话及初始化 App Server")
        self.req += 1
        self.send({"method": method, "params": params, "id": self.req})
        while True:
            msg = self.recv()
            if "method" in msg and "id" in msg:
                self.send({"id": msg["id"], "error": {"code": -32601, "message": "Unsupported"}})
                continue
            if msg.get("id") != self.req:
                continue
            if "error" in msg:
                raise ApiError(method + "#" + str(msg["error"].get("code")))
            return msg["result"]

    def pages(self, method, **kwargs):
        seen = set()
        while True:
            r = self.call(method, kwargs)
            yield from r["data"]
            cursor = r.get("nextCursor")
            if not cursor:
                return
            if cursor in seen:
                raise ApiError("pagination-loop")
            seen.add(cursor)
            kwargs["cursor"] = cursor

    def listing(self):
        result = {}
        for archived in (False, True):
            for t in self.pages("thread/list", limit=100, archived=archived, modelProviders=[]):
                if (
                    t.get("threadSource") in (None, "user")
                    and isinstance(t.get("source"), str)
                    and not t.get("ephemeral")
                ):
                    if (
                        t.get("source") in ("exec", "subagent", "review")
                        or t.get("originator") == "codex_exec"
                    ):
                        continue
                    result[t["id"]] = dict(
                        archived=archived,
                        title=t.get("name") or "",
                        cwd=t.get("cwd") or "",
                        created=t.get("createdAt"),
                        updated=t.get("updatedAt"),
                    )
        return result

    def turns(self, sid):
        head = self.call("thread/read", {"threadId": sid, "includeTurns": False})["thread"]
        if head["id"] != sid or head.get("threadSource") not in (None, "user"):
            raise ApiError("other-thread")
        try:
            return list(
                self.pages("thread/turns/list", threadId=sid, itemsView="full", limit=12, sortDirection="asc")
            )
        except ApiError as ex:
            if not any(s in str(ex) for s in ["#-32601", "#-32602"]):
                raise
            return self.call("thread/read", {"threadId": sid, "includeTurns": True})["thread"]["turns"]


def state_rows():
    path = dbfile("state")
    if not path:
        return {}, 0
    with contextlib.closing(dbread(path)) as c:
        cols = {v[1] for v in c.execute("PRAGMA table_info(threads)")}
        want = [
            "id",
            "source",
            "thread_source",
            "originator",
            "rollout_path",
            "title",
            "cwd",
            "created_at",
            "updated_at",
            "archived",
            "git_origin_url",
        ]
        q = "SELECT " + ",".join(k if k in cols else "NULL AS " + k for k in want) + " FROM threads"
        rows = {}
        skip = 0
        for t in c.execute(q):
            if (
                t["thread_source"] not in (None, "user")
                or (t["source"] or "").startswith("{")
                or t["source"] in ("exec", "subagent", "review")
                or t["originator"] == "codex_exec"
            ):
                skip += 1
                continue
            rows[t["id"]] = dict(
                archived=bool(t["archived"]),
                title=t["title"] or "",
                created=t["created_at"],
                updated=t["updated_at"],
                cwd=t["cwd"] or "",
                repo=t["git_origin_url"],
                file=Path(t["rollout_path"] or "").name,
            )
    return rows, skip


def files():
    byid = {}
    counts = Counter()
    for folder in ("sessions", "archived_sessions"):
        for p in (HOME / folder).rglob("*.jsonl*"):
            m = ID.search(p.name)
            if not m or p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(HOME):
                continue
            counts["compressed" if p.suffix == ".zst" else "plain"] += 1
            if folder == "archived_sessions":
                counts["archiveFiles"] += 1
            if p.suffix == ".jsonl" or m[1] not in byid:
                byid[m[1]] = p
    return byid, dict(counts)


class Rollouts(LineClient):
    def __init__(self, sources):
        self.sources = sources
        super().__init__(["node", "--no-warnings", str(ROOT / "rollout.mjs")])

    def segment(self, fid):
        if fid not in self.sources:
            raise ApiError("missing-page")
        self.send(str(self.sources[fid]))
        meta, events = None, []
        while True:
            p = self.recv()
            if p["kind"] == "eof":
                if p.get("failed") or not meta:
                    raise ApiError("unreadable-page")
                return meta, events, p.get("bad", 0)
            if p["kind"] == "meta":
                meta = p
            else:
                events.append(p)

    def thread(self, sid, primary):
        chain, segments = [], []
        fid = primary
        cutoff = {}
        bad = 0
        while fid:
            if fid in segments or len(segments) > 500:
                raise ApiError("cyclic-page")
            meta, events, nbad = self.segment(fid)
            if not chain and (meta.get("id") != sid or meta.get("source") in ("internal", "exec")):
                raise ApiError("wrong-page-owner")
            bound = cutoff.get("end_ordinal_exclusive")
            if bound is not None:
                events = [e for e in events if e["o"] < bound]
            elif cutoff.get("end_byte_offset") is not None:
                events = [e for e in events if e["pos"] < cutoff["end_byte_offset"]]
            chain.append(events)
            segments.append(fid)
            cutoff = meta.get("base") or {}
            fid = cutoff.get("thread_id")
            bad += nbad
        return collect(reversed(chain)), segments, bad


def collect(pages):
    turns = OrderedDict()
    known = set()
    for events in pages:
        for e in events:
            if e["kind"] == "rollback":
                for _ in range(min(len(turns), max(0, int(e.get("n") or 0)))):
                    turns.popitem()
                continue
            tid = e["tid"]
            t = turns.setdefault(tid, {"id": tid, "status": "inProgress", "items": []})
            if e["kind"] == "start":
                t["startedAt"] = e["at"]
            elif e["kind"] == "end":
                t["status"] = e["status"]
            elif e["kind"] == "item":
                item = e["value"]
                k = (tid, item.get("id"))
                if k[1] and k in known:
                    continue
                known.add(k)
                t["items"].append(item)
    return list(turns.values())


def projection(c, sid):
    if c is None:
        return []
    rows = []
    for row in c.execute(
        """SELECT turn_id,status,started_at FROM thread_turns
                WHERE thread_id=? ORDER BY rollout_ordinal""",
        (sid,),
    ):
        items = [
            json.loads(i[0])
            for i in c.execute(
                """SELECT item_json FROM thread_items
           WHERE thread_id=? AND turn_id=? AND item_type IN ('userMessage','agentMessage',
           'commandExecution','mcpToolCall','imageGeneration','imageView','fileChange','webSearch')
           ORDER BY rollout_ordinal""",
                (sid, row[0]),
            )
        ]
        rows.append(dict(id=row[0], status=row[1], startedAt=row[2], items=items))
    return rows


def canonical(turns):
    result = []
    seen = set()
    for t in turns:
        tid = t["id"]
        if tid in seen:
            continue
        seen.add(tid)
        q, answer, comment, events, ids = [], [], [], [], []
        for i in t.get("items") or []:
            typ = i.get("type")
            if typ == "userMessage":
                s = "\n".join(
                    z.get("text", "")
                    for z in (i.get("content") or [])
                    if z.get("type") in ("text", "input_text")
                )
                q.append(s.strip() or "〔非文本输入〕")
                ids.append(i.get("id") or digest([tid, len(q)])[:20])
            elif typ == "agentMessage":
                s = i.get("text") or ""
                (comment if i.get("phase") == "commentary" else answer).append(s)
            else:
                kinds = labels(i)
                if kinds:
                    events.append([success(i), kinds])
        at = t.get("startedAt") or 0
        if at > 10**11:
            at /= 1000
        result.append(
            dict(
                tid=tid,
                at=int(at),
                status=t.get("status", "unknown"),
                user="\n".join(q),
                answer="\n".join(answer) or (comment[-1] if comment else ""),
                nmsg=len(q),
                ids=ids,
                events=events,
            )
        )
    return result


def coverage(turns):
    return {i for t in turns for i in t["ids"]}


def combine(native, raw, projected):
    """Use the app's selected history as primary; repair missing turns from the selected rollout chain."""
    a, b, c = coverage(native), coverage(raw), coverage(projected)
    if a and a == b:
        return native, "app"
    if b and b < a:
        return native, "app"
    if b and not a:
        return raw, "rollout"
    if b and a:
        # Both inputs are selected histories. A disconnected segment is never included.
        lookup = {t["tid"]: t for t in native}
        merged = []
        for t in raw:
            v = lookup.get(t["tid"])
            merged.append(v if v and not set(t["ids"]) - set(v["ids"]) else t)
        if a - b:
            present = {t["tid"] for t in raw}
            merged.extend(t for t in native if t["tid"] not in present)
            merged.sort(key=lambda t: t["at"])
        return merged, "app+rollout"
    if a:
        return native, "app"
    if c:
        return projected, "projection"
    if native:
        return native, "app"
    return raw or projected, ("rollout" if raw else "projection" if projected else "empty")


def assign_projects(items):
    """Keep equal directory names separate unless their repository identity agrees."""
    folders = defaultdict(lambda: defaultdict(set))
    location = {}
    for sid, meta in items.items():
        name = project_for(meta["cwd"], meta.get("repo"))
        cwd = os.path.normcase(os.path.normpath(meta["cwd"] or "."))
        location[sid] = (name, cwd)
        repos = folders[name][cwd]
        raw = (meta.get("repo") or "").split("?", 1)[0].rstrip("/").removesuffix(".git")
        if raw:
            # Never persist a full path, hostname, account name or original URL.
            remote = re.sub(r"^[a-zA-Z]+://", "", raw).rsplit("@", 1)[-1]
            repos.add(digest(remote.replace(":", "/", 1).casefold()))
    for sid, (name, cwd) in location.items():
        paths = folders[name]
        if len(paths) > 1 and not set.intersection(*paths.values()):
            name += "-" + digest(cwd)[:6]
        items[sid]["project"] = name


def save_thread(c, sid, meta, listed, stamp, turns, source, segments, audit):
    project = meta.get("project") or project_for(meta["cwd"], meta.get("repo"))
    title = short(clean(meta["title"], True), 110)
    old = [r[0] for r in c.execute("SELECT rowid FROM turns WHERE sid=?", (sid,))]
    c.executemany("DELETE FROM search WHERE rowid=?", [(v,) for v in old])
    c.execute("DELETE FROM turns WHERE sid=?", (sid,))
    c.execute(
        "INSERT OR REPLACE INTO threads VALUES(?,?,?,?,?,?,?,?,?,?,?,1)",
        (
            sid,
            project,
            title,
            meta["created"],
            meta["updated"],
            int(meta["archived"]),
            int(listed),
            source,
            stamp,
            dump(segments),
            dump(audit),
        ),
    )
    for seq, t in enumerate(turns, 1):
        user = clean(t["user"])
        answer = clean(t["answer"])
        events = t["events"]
        row = c.execute(
            """INSERT INTO turns(sid,tid,seq,at,status,user,answer,events,nmsg,ids)
                 VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (
                sid,
                t["tid"],
                seq,
                t["at"] or meta["created"],
                t["status"],
                user,
                answer,
                dump(events),
                t["nmsg"],
                dump(t["ids"]),
            ),
        )
        c.execute(
            "INSERT INTO search(rowid,user,answer,actions) VALUES(?,?,?,?)",
            (row.lastrowid, user, answer, " ".join(sequence(events, True)).replace("git.", "git ")),
        )


def unselected(c, raw, fs, states):
    """Only keep stray local pages linked to a known root. Never feed them to the model."""
    if not raw or not states:
        return {}
    indexed = {r[0] for r in c.execute("SELECT sid FROM threads WHERE active")}
    states = set(states).intersection(indexed)
    with contextlib.closing(dbread(dbfile("state"))) as sc:
        internal = {t[0] for t in sc.execute("SELECT id FROM threads") if t[0] not in states}
    selected = {p for (r,) in c.execute("SELECT segments FROM threads WHERE active") for p in json.loads(r)}
    leftovers = set(fs) - selected - internal
    old = {row["fid"]: row for row in c.execute("SELECT * FROM variants")}
    accepted = set()
    unknown = 0
    failures = 0
    for fid in sorted(leftovers):
        st = fs[fid].stat()
        stamp = digest([SCAN_REV, st.st_mtime_ns, st.st_size])
        if fid in old and old[fid]["stamp"] == stamp and old[fid]["sid"] in states:
            accepted.add(fid)
            continue
        try:
            meta, events, bad = raw.segment(fid)
        except ApiError:
            failures += 1
            continue
        if meta.get("id") not in states or meta.get("source") in ("internal", "exec"):
            unknown += 1
            continue
        accepted.add(fid)
        rows = canonical(collect([events]))
        for t in rows:
            t["user"] = clean(t["user"], True)
            t["answer"] = clean(t["answer"], True)
        c.execute("INSERT OR REPLACE INTO variants VALUES(?,?,?,?)", (fid, meta["id"], stamp, dump(rows)))
    c.executemany("DELETE FROM variants WHERE fid=?", [(fid,) for fid in old.keys() - accepted])
    return {"variantFiles": len(accepted), "skippedUnlinked": unknown, "variantReadErrors": failures}


def freeze_baseline(c):
    """Keep the original ID set so a new thread cannot hide an omitted one."""
    snap = getmeta(c, "scan", {})
    if getmeta(c, "baseline") or not snap.get("server") or snap.get("issues"):
        return
    rows = c.execute("SELECT sid,audit FROM threads WHERE active=1 ORDER BY sid").fetchall()
    if not rows or len(rows) != snap.get("union"):
        return
    if any(not json.loads(r["audit"])["appRead"] or json.loads(r["audit"])["errors"] for r in rows):
        return
    ids = [r["sid"] for r in rows]
    setmeta(c, "baseline", dict(scanned=snap["scanned"], ids=ids, sha256=digest(ids)))


def scan(c, *, offline=False, force=False):
    started = time.time()
    api = raw = hist = None
    listed = {}
    problem = []
    try:
        if not offline:
            try:
                api = Server()
                listed = api.listing()
            except (ApiError, OSError):
                if api:
                    api.close()
                api = None
                problem.append("app-unavailable")
                print("App Server 不可用，改用本地只读历史。", flush=True)
        states, skip = state_rows()
        items = {**listed, **states}
        assign_projects(items)
        if not items:
            raise RuntimeError("没有找到主会话。保留上次索引，检查 CODEX_HOME 及 state 数据库。")
        fs, stats = files()
        try:
            raw = Rollouts(fs)
        except OSError:
            problem.append("rollout-reader-unavailable")
        hp = dbfile("thread_history")
        if hp:
            hist = dbread(hp)
        print(
            f"App Server 列出 {len(listed)} 个，本地索引有 {len(states)} 个主会话，合计 {len(items)} 个。",
            flush=True,
        )
        changed = 0
        old = {r["sid"]: r for r in c.execute("SELECT * FROM threads")}
        for n, (sid, meta) in enumerate(sorted(items.items(), key=lambda e: e[1]["created"] or 0), 1):
            fileid = ID.search(meta.get("file", ""))
            fid = fileid[1] if fileid else sid
            prev = old.get(sid)

            def stamp_for(links, meta=meta, fid=fid):
                details = []
                for k in links:
                    p = fs.get(k)
                    try:
                        st = p.stat() if p else None
                    except OSError:
                        st = None
                    details.append([k, st.st_mtime_ns if st else 0, st.st_size if st else 0])
                return digest(
                    [SCAN_REV, meta["updated"], meta["archived"], fid, details, clean(meta["title"])]
                )

            links = json.loads(prev["segments"]) if prev else []
            if (
                not force
                and prev
                and prev["stamp"] == stamp_for(links)
                and not (api and not json.loads(prev["audit"]).get("appRead"))
                and not json.loads(prev["audit"]).get("errors")
            ):
                label = meta["project"]
                if (
                    (api and int(sid in listed) != prev["listed"])
                    or not prev["active"]
                    or label != prev["project"]
                ):
                    with c:
                        c.execute(
                            "UPDATE threads SET active=1,listed=?,project=? WHERE sid=?",
                            (int(sid in listed) if api else prev["listed"], label, sid),
                        )
                continue
            errors = []
            native, physical, projected = [], [], []
            links = [fid]
            ok = False
            if api:
                try:
                    native = canonical(api.turns(sid))
                    ok = True
                except ApiError as ex:
                    errors.append(str(ex))
            if raw:
                try:
                    full, links, bad = raw.thread(sid, fid)
                    physical = canonical(full)
                    if bad:
                        errors.append("malformed:" + str(bad))
                except ApiError as ex:
                    errors.append(str(ex))
            if hist:
                if not native and not physical:
                    projected = canonical(projection(hist, sid))
                sqlcount = hist.execute(
                    "SELECT count(*) FROM thread_items WHERE thread_id=? AND item_type='userMessage'", (sid,)
                ).fetchone()[0]
            else:
                sqlcount = None
            turns, source = combine(native, physical, projected)
            api_ids, raw_ids, selected_ids = coverage(native), coverage(physical), coverage(turns)
            absent = (api_ids | raw_ids) - selected_ids
            if absent:
                errors.append("unresolved-messages:" + str(len(absent)))
            audit = dict(
                appRead=ok,
                api=len(api_ids),
                raw=len(raw_ids),
                projected=sqlcount,
                selected=len(selected_ids),
                apiOnly=len(api_ids - raw_ids) if raw and ok else None,
                logOnly=len(raw_ids - api_ids) if raw and ok else None,
                mismatch=bool(ok and raw and api_ids != raw_ids),
                errors=errors,
            )
            if prev and errors and not turns:
                problem.append("kept-previous:" + sid)
                continue
            with c:
                save_thread(c, sid, meta, sid in listed, stamp_for(links), turns, source, links, audit)
            changed += 1
            if changed % 40 == 0 or changed == 1:
                print(f"核对 {n}/{len(items)}，已更新 {changed}。", flush=True)
        with c:
            if states:
                c.executemany("UPDATE threads SET active=0 WHERE sid=?", [(i,) for i in old if i not in items])
                stats.update(unselected(c, raw, fs, states))
            stats.update(
                dict(
                    scanned=int(started),
                    listed=len(listed),
                    state=len(states),
                    union=len(items),
                    excluded=skip,
                    updated=changed,
                    issues=problem,
                    server=bool(api),
                    offline=offline,
                )
            )
            setmeta(c, "scan", stats)
            freeze_baseline(c)
        stats.update(
            dict(
                c.execute("""SELECT count(distinct sid) sessions, count(*) turns,
             sum(nmsg) messages FROM unique_turns""").fetchone()
            )
        )
        print(dump(stats), flush=True)
        return stats
    finally:
        for obj in (api, raw, hist):
            if obj:
                obj.close()
