"""Loopback-only booking rehearsal. No production traffic or personal data."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import secrets
import sqlite3
import tempfile
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import store

ROOT = Path(__file__).resolve().parent
STATIC = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/app.js": ("app.js", "text/javascript")}
TOKEN = re.compile(r"[a-f0-9]{32}")


class Handler(BaseHTTPRequestHandler):
    server_version = "Studio"
    sys_version = ""

    def log_message(self, *args):
        pass  # Do not record URLs, cookies or request bodies.

    def reply(self, status, body, mime="application/json", cookie=None):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", f"studio={cookie}; HttpOnly; SameSite=Strict; Path=/")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        host = f"127.0.0.1:{self.server.server_port}"
        return self.headers.get("Host") == host and self.headers.get("Origin", "http://" + host) == "http://" + host

    def visitor(self):
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except CookieError:
            return None
        value = jar["studio"].value if "studio" in jar else ""
        return value if TOKEN.fullmatch(value) else None

    def do_GET(self):
        if not self.local():
            return self.reply(403, {"error": "origin"})
        route = urlsplit(self.path).path
        if route == "/api/state":
            current = self.visitor()
            token = current or secrets.token_hex(16)
            try:
                data = store.state(self.server.database, hashlib.sha256(token.encode()).hexdigest())
            except sqlite3.Error:
                return self.reply(503, {"error": "unavailable"})
            return self.reply(200, dict(data, version=self.server.version), cookie=None if current else token)
        if route in STATIC:
            name, mime = STATIC[route]
            file = ROOT / "public" / name
            if file.is_file():
                return self.reply(200, file.read_bytes(), mime)
        return self.reply(404, {"error": "not_found"})

    def do_POST(self):
        if not self.local():
            return self.reply(403, {"error": "origin"})
        token = self.visitor()
        if not token:
            return self.reply(401, {"error": "session"})
        if self.path not in ("/api/book", "/api/cancel"):
            return self.reply(404, {"error": "not_found"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "content_type"})
        length = self.headers.get("Content-Length", "")
        if not re.fullmatch("[0-9]{1,4}", length) or not 0 < int(length) <= 1024:
            return self.reply(413, {"error": "size"})
        try:
            body = json.loads(self.rfile.read(int(length)))
            if not isinstance(body, dict) or not all(isinstance(v, str) for v in body.values()):
                raise ValueError
            owner = hashlib.sha256(token.encode()).hexdigest()
            if self.path == "/api/book":
                if set(body) != {"slot", "key"} or not TOKEN.fullmatch(body["key"]):
                    raise ValueError
                data = store.book(self.server.database, owner, body["slot"], body["key"])
            else:
                if set(body) != {"id"} or not TOKEN.fullmatch(body["id"]):
                    raise ValueError
                data = store.cancel(self.server.database, owner, body["id"])
            return self.reply(200, data)
        except ValueError:
            return self.reply(400, {"error": "invalid"})
        except store.Conflict as exc:
            return self.reply(404 if str(exc) == "not_found" else 409, {"error": str(exc)})
        except sqlite3.Error:
            return self.reply(503, {"error": "unavailable"})


class Studio(ThreadingHTTPServer):
    request_queue_size = 64

    def __init__(self, db: Path, port=0):
        self.database = db
        self.version = (ROOT / "VERSION").read_text(encoding="utf8").strip()
        store.initialize(db)
        super().__init__(("127.0.0.1", port), Handler)


def serve(db: Path, port: int) -> None:
    with Studio(db, port) as http:
        print(f"http://127.0.0.1:{http.server_port}", flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--db", type=Path, help="可选，使用仓库外专用的演练库保留状态")
    args = parser.parse_args()
    if args.db:
        if args.db.resolve().is_relative_to(ROOT):
            parser.error("请将数据库放在样例目录外")
        if args.db.suffix != ".sqlite3":
            parser.error("只复用专门的 .sqlite3 演练数据库")
        serve(args.db, args.port)
    else:
        with tempfile.TemporaryDirectory() as directory:
            serve(Path(directory) / "studio.sqlite3", args.port)
