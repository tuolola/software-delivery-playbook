"""Private, local data store for Codex Insights. No external dependencies."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HOME = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).resolve()
DATA = Path(os.environ.get("INSIGHTS_DATA", Path.home() / ".local" / "share" / "software-delivery-playbook" / "private")).resolve()
if DATA.is_relative_to(ROOT.parents[1]):
    raise ValueError("请将 INSIGHTS_DATA 指向整个工作流仓库以外的私有目录。")
REPORT = DATA / "notes"
TZ = timezone(timedelta(hours=8))
MODEL = os.environ.get("INSIGHTS_MODEL") or "gpt-6.3-astra"
MASK = "〔已遮盖〕"
VERSION = "1.0"
# Independent final check for common identifying patterns in the index, notes and model inputs.
SENSITIVE = re.compile(
    r"(?i)-----BEGIN [^\n]{0,60}PRIVATE KEY|"
    r"(?:bearer\s+|gh[pousr]_|github_pat_|glpat-|sk-[a-z]{1,10}-|AKIA|xox[bprs]-|AIza)[a-z0-9_./+=-]{12,}|"
    r"(?:api[ _-]?key|password|secret|authorization|密码|密钥|令牌)\s*[=:：]\s*['\"]?[a-z0-9_$+./=-]{7,}|"
    r"[a-z0-9_.+-]+@[a-z0-9_.-]+\.[a-z]{2,}|"
    r"(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?|"
    r"(?<!\d)1[3-9]\d{9}(?!\d)"
)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def digest(obj):
    return hashlib.sha256((obj if isinstance(obj, str) else dump(obj)).encode()).hexdigest()


def day(epoch):
    return datetime.fromtimestamp(epoch, TZ).strftime("%Y-%m-%d") if epoch else "未知"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name("." + path.name + "." + str(os.getpid()) + ".tmp")
    tmp.write_text(text.rstrip() + "\n", encoding="utf-8")
    tmp.replace(path)


def dbread(path):
    con = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=8)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    return con


def dbfile(prefix):
    base = Path(os.environ.get("CODEX_SQLITE_HOME", HOME))
    return max(
        (p for p in base.glob(prefix + "_*.sqlite") if p.stem.split("_")[-1].isdigit()),
        key=lambda p: int(p.stem.split("_")[-1]),
        default=None,
    )


def reader():
    """Do not create a second index on a mistaken path, even during local searches."""
    file = DATA / "insights.sqlite"
    if not file.is_file():
        raise ValueError("尚无本机索引，请先运行 scan。")
    c = dbread(file)
    if getmeta(c, "profile") != digest(str(HOME).casefold()):
        c.close()
        raise RuntimeError("本机索引与当前 CODEX_HOME 不匹配，请检查 INSIGHTS_DATA。")
    return c


@contextmanager
def writer_lock():
    """OS releases this lock after interruption, including an unclean process exit."""
    DATA.mkdir(parents=True, exist_ok=True)
    with (DATA / "writer.lock").open("a+b") as guard:
        try:
            guard.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(guard.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(guard.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError(
                "暂时无法锁定索引。请等待另一项扫描或归纳完成，仍可用 search、show、status。"
            ) from error
        yield


def store():
    DATA.mkdir(parents=True, exist_ok=True)
    file = DATA / "insights.sqlite"
    c = sqlite3.connect(file, timeout=30)
    c.row_factory = sqlite3.Row
    c.executescript("""
    PRAGMA foreign_keys=ON;
    PRAGMA journal_mode=WAL;
    PRAGMA secure_delete=ON;
    PRAGMA temp_store=MEMORY;
    CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS threads(
      sid TEXT PRIMARY KEY, project TEXT NOT NULL, title TEXT NOT NULL, created INTEGER, updated INTEGER,
      archived INTEGER, listed INTEGER, source TEXT, stamp TEXT, segments TEXT, audit TEXT, active INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS turns(
      rowid INTEGER PRIMARY KEY, sid TEXT REFERENCES threads(sid) ON DELETE CASCADE,
      tid TEXT, seq INTEGER, at INTEGER, status TEXT, user TEXT, answer TEXT, events TEXT,
      nmsg INTEGER, ids TEXT, UNIQUE(sid,tid));
    CREATE INDEX IF NOT EXISTS ix_seq ON turns(sid,seq);
    CREATE INDEX IF NOT EXISTS ix_tid ON turns(tid);
    CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(user,answer,actions,tokenize='trigram');
    CREATE TABLE IF NOT EXISTS cache(
      id TEXT PRIMARY KEY, stage TEXT, model TEXT, result TEXT, saved INTEGER, usage TEXT);
    CREATE TABLE IF NOT EXISTS extraction(
      sid TEXT, tid TEXT, hash TEXT, result TEXT, PRIMARY KEY(sid,tid));
    CREATE TABLE IF NOT EXISTS variants(
      fid TEXT PRIMARY KEY, sid TEXT REFERENCES threads(sid), stamp TEXT, content TEXT);
    """)
    current = digest(str(HOME).casefold())
    if getmeta(c, "profile", current) != current:
        c.close()
        raise RuntimeError("当前索引属于另一 CODEX_HOME，请为新来源设置单独的 INSIGHTS_DATA。")
    setmeta(c, "profile", current)
    # An inherited prefix can stop before the original turn received its terminal event.
    # Prefer a known terminal status when the full user input is available in both copies.
    if getmeta(c, "selection_policy") != "prefer-terminal-v2":
        c.execute("DROP VIEW IF EXISTS unique_turns")
        c.execute("""CREATE VIEW unique_turns AS
           SELECT * FROM (
             SELECT t.*,h.project,h.title,h.archived,h.created,
                row_number() OVER (PARTITION BY t.tid ORDER BY t.nmsg DESC,
                  t.status='completed' DESC, t.status IN ('failed','interrupted') DESC,
                  h.created ASC,length(t.events) DESC,t.sid ASC) chosen
             FROM turns t JOIN threads h ON t.sid=h.sid WHERE h.active=1
           ) WHERE chosen=1""")
        setmeta(c, "selection_policy", "prefer-terminal-v2")
    c.commit()
    return c


def setmeta(c, k, v):
    c.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, dump(v)))


def getmeta(c, k, default=None):
    row = c.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
    return json.loads(row[0]) if row else default


def codex_exe():
    exe = shutil.which("codex.exe" if os.name == "nt" else "codex")
    if not exe:
        raise FileNotFoundError("找不到 Codex CLI 可执行程序")
    return exe


# Never store raw arguments, patches, tool output, attachments, model reasoning, or secrets.
# Local searchable text is already sanitized. The model receives a second, shorter pass.
_PATTERNS = [
    r"(?is)-----BEGIN [^\r\n]{0,72}?(?:PRIVATE KEY|CERTIFICATE)-----.*?(?:-----END [^\r\n]{1,85}-----|\Z)",
    r"(?is)<(?:environment_context|permissions instructions|system-reminder|developer_instructions|collaboration_mode|subagent_notification|turn_aborted)\b[^>]*>.*?(?:</(?:environment_context|permissions|system-reminder|developer_instructions|collaboration_mode|subagent_notification|turn_aborted)>|\Z)",
    r"(?i)(?:https?|wss?|sftp|ftp|mongodb(?:\+srv)?|redis|mysql|postgres(?:ql)?|amqps?)://[^\s。；，、）)>\]】"
    + "\"'"
    + r"]+",
    r"(?i)(?:[a-z0-9_\-.]+)@[a-z0-9_.-]+\.[a-z]{2,}",
    r"(?i)(?:\b(?:bearer|basic)\s+[a-z0-9_.+/=-]{5,}|(?:gh[pousr]_|github_pat_|glpat-|hf_|sk[-_]|xox[bpars]-|AIza|AKIA|ASIA|eyJ)[a-z0-9_.+/=-]{7,})",
    r"(?i)(?:(?<![\w])(?:[a-zA-Z0-9_./-]*(?:secret|api[-_ ]?key|access[-_ ]?key|passw(?:or)?d|token|cookie|private[-_ ]?key|client[-_ ]?id|signing[-_ ]?key|authorization|credentials?|appid|auth[-_ ]?key|pwd|password|sessionid|dsn)[a-z0-9_./-]*)[\"']?\s*(?:[:=：]\s*|是\s*|为\s*)[^\r\n，。；]{1,1200})",
    r"(?i)(?:账号|帐号|口令|凭据|验证码|密钥|令牌|密码|秘钥|银行卡号|身份证号|手机号|用户名|登录名|公钥|私钥|微信号|key|token|secret|appid|accesskey|password)\s*(?:(?:是|为|如下|[=:：])\s*| +)[^\n，。；]{1,480}",
    r"(?i)(?:--(?:password|token|api-key|secret|key|auth|user)|(?:^|\s)-p)\s+[\"']?[a-z0-9_!@#%&.,+=$:/-]{5,}",
    r"(?i)(?<![a-z0-9])(?:[a-f0-9]{2}[-:]){5}[a-f0-9]{2}(?![a-z0-9])",
    r"(?i)(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?",
    r"(?i)(?<!\d)(?:\+?(?:86|852|853)\s*[- ]?)?1[3-9]\d(?:[- ]?\d){8}(?!\d)|(?<!\d)\d{12,19}[xX]?(?!\d)",
    r"(?i)\b[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\b",
    r"(?i)(?:[a-z]:[\\/](?:Users|Documents and Settings)[\\/]|/(?:Users|home)/)[^\\/\s]+",
    r"(?i)(?:\b[a-z0-9+/_.=-]{35,}|[a-f0-9]{20,}|https?://)",
    r"(?i)(?<![a-z0-9_-])(?=[a-z0-9_-]{15,}(?![a-z0-9_-]))(?=[a-z0-9_-]*\d)(?=[a-z0-9_-]*[a-z])[a-z0-9_-]{15,}",
]
_FILTERS = [re.compile(r) for r in _PATTERNS]
_CODE = re.compile(r"(?s)(?:\x60{3}|~{3}).*?(?:\x60{3}|~{3}|\Z)")
_CLOUD = re.compile(
    r"(?i)(?:\b[a-z]:[\\/]|/Users/|/home/|/mnt/|/var/|/etc/)[^\s，。；、】）]+|(?:[a-z0-9-]+\.)+(?:com|net|io|org|cn|cloud|dev|app|ai|edu|tech|xyz)(?!\w)|(?:\b[a-z0-9_-]{22,}\b)|[A-Za-z0-9._+-]+@[A-Za-z0-9_-]+"
)
_RISK_LINE = re.compile(
    r"(?i)(?:-----begin|ssh-(?:rsa|ed25519)|\b(?:set-cookie|cookie|authorization)\b\s*[:=]|://[^/\s]+:[^/\s]+@|(?:密钥|密码|验证码|私钥|秘钥|secret|passw(?:or)?d|access.?key|api.?key|token|凭据|口令).{0,15}(?:[=:：]|是|为|\s+)[^\s]{3,})"
)


def clean(s, cloud=False):
    if not s:
        return ""
    s = str(s).replace("\x00", "").replace("\r", "")
    if cloud:
        s = _CODE.sub("〔代码〕", s)
        s = "\n".join(MASK if _RISK_LINE.search(l) else l for l in s.splitlines())
    for pattern in _FILTERS:
        s = pattern.sub(MASK, s)
    if cloud:
        s = _CLOUD.sub(MASK, s)
    s = re.sub(r"[\x01-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069]", " ", s)
    return re.sub(r"(?:〔已遮盖〕\s*){2,}", MASK + " ", s).strip()


def short(s, size=120):
    s = " ".join(str(s or "").split())
    if len(s) <= size:
        return s
    a = (size - 1) * 2 // 3
    return s[:a] + "…" + s[-(size - a - 1) :]


def out(s, size=120):
    s = short(clean(s, True), size)
    return re.sub(r"[\x60*|<>#\[\]!\n]", " ", s).replace("](", " ")


def project_for(cwd, repo=""):
    cwd = str(cwd or "").replace("\\", "/").rstrip("/")
    # Keep a local repository/worktree label, never an authenticated upstream URL.
    name = re.split(r"[/\\:]", (repo or "").split("?")[0].strip("/"))[-1].removesuffix(".git")
    if not name:
        parts = cwd.split("/")
        leaf = parts[-1]
        if leaf.lower() in ("administrator", "desktop", "documents", "downloads", "users", "", "system32"):
            leaf = "散项"
        name = leaf
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f\[\]\x60#]', "-", clean(name))[:65] or "散项"
    if safe == "散项" or MASK in safe:
        return "工作区-" + digest(cwd)[:8]
    return safe


GIT = re.compile(
    r"""(?i)(?<![\w./-])git(?:\.exe)?\s+(?:(?:-C|-c|--git-dir|--work-tree)\s+(?:"[^"]{1,320}"|'[^']{1,320}'|\S+)\s+|--no-pager\s+)*(status|diff|add|commit|fetch|pull|push|merge|rebase|switch|checkout|restore|reset|clean|stash|rev-parse|show|log|worktree|branch|remote|ls-remote|cherry-pick|tag|clone|apply)\b"""
)
COMMANDS = [
    (
        "build",
        r"\b(?:npm|pnpm|yarn|bun|cargo|mvnw?|gradlew?(?:\.bat)?|flutter|dotnet|go|vite|docker)\b.{0,45}?\b(?:build|assemble\w+|bundle\w+|package|publish|archive)\b|(?:gradlew?|gradle)\S*\s+\S*assemble|xcodebuild\b|electron-builder\b",
    ),
    (
        "test",
        r"\b(?:npm|pnpm|yarn|bun|cargo|mvnw?|gradlew?|flutter|dotnet|go)\b.{0,55}?\b(?:test|e2e|check|lint|typecheck)\b|\b(?:pytest|vitest|jest|playwright|unittest|tsc|eslint)\b|node\s+--test",
    ),
    ("device", r"\badb(?:\.exe)?\s|\bxcrun\b|simctl\b|flutter\s+devices"),
    (
        "remote",
        r"\b(?:ssh|sftp|scp|rsync|plink|pscp)(?:\.exe)?\s|(?:deploy|publish)[._-](?:prod|server|web|release)|deploy\.(?:sh|ps1)",
    ),
    ("http", r"\b(?:curl|wget|invoke-webrequest|invoke-restmethod|httpie)\b"),
    ("db", r"\b(?:psql|mysql|sqlite3|redis-cli|mongosh)\b"),
    ("deps", r"\b(?:npm|pip|pnpm|yarn|bun|uv)\s+(?:i|install|add|sync|ci)\b"),
    ("container", r"\b(?:docker|kubectl|pm2|systemctl|nginx)\b"),
    ("inspect", r"\b(?:get-content|get-childitem|select-string|rg|ls|grep|readfile|cat|type|dir|findstr)\b"),
]
COMMANDS = [(k, re.compile(v, re.I)) for k, v in COMMANDS]


def labels(item):
    typ = item.get("type", "")
    if typ == "commandExecution":
        cmd = item.get("command", "") or ""
        if not isinstance(cmd, str):
            cmd = " ".join(map(str, cmd))
        # Avoid counting echoed commands and shell examples in patches as actions.
        cmd = re.sub(r"(?s)@['\"].*?\n['\"]@", "", cmd[:16000])
        cmd = re.sub(r"(?im)(?:write-output|write-host|echo|printf)\s+[^\n;]+", "", cmd)
        hits = ["git." + m.group(1).lower() for m in GIT.finditer(cmd)]
        return hits or [next((label for label, rx in COMMANDS if rx.search(cmd)), "shell")]
    if typ == "fileChange":
        return ["edit"]
    if typ in ("webSearch", "imageView", "imageGeneration"):
        return [{"webSearch": "web", "imageView": "view", "imageGeneration": "image"}[typ]]
    if typ == "mcpToolCall":
        name = str(item.get("server", "")) + " " + str(item.get("tool", ""))
        for s in (
            "github",
            "figma",
            "google_drive",
            "browser",
            "cua",
            "playwright",
            "uml_platform",
            "search",
            "image_gen",
        ):
            if s in name.lower():
                return ["browser" if s in ("cua", "playwright") else s]
        return ["mcp"]
    return []


def success(item):
    code = item.get("exitCode", item.get("exit_code"))
    state = str(item.get("status") or "").lower()
    if state in {"failed", "declined", "error", "cancelled", "canceled", "interrupted"}:
        return "!"
    if isinstance(code, int):
        return "+" if code == 0 else "!"
    return "+" if state in {"completed", "succeeded", "success"} else "?"


def sequence(events, detailed=False):
    result = []
    for e in events:
        for name in e[1]:
            if not detailed and name in ("shell", "inspect", "mcp", "view"):
                continue
            key = name + (e[0] if e[0] != "+" else "")
            if not result or result[-1] != key:
                result.append(key)
    return result
