"""Build and probe the local studio in isolation. No configurable network target."""

from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
import sys
import zipfile
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "booking"
MEMBERS = ("VERSION", "server.py", "store.py", "public/index.html", "public/app.js", "public/style.css")


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def bundle_bytes(source: Path) -> bytes:
    """Archive six fixed files with stable order, metadata and newlines."""
    payloads = {}
    for name in MEMBERS:
        target = source / name
        require(target.is_file() and target.resolve() == source.resolve() / name,
                "缺少独立的源文件 " + name)
        payloads[name] = target.read_bytes().replace(b"\r\n", b"\n")
        require(payloads[name], "不能打包空文件 " + name)
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as bundle:
        for name, data in payloads.items():
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, data)
    return content.getvalue()


def package(source: Path, archive: Path) -> str:
    """Write the candidate exclusively and derive the digest from the actual file."""
    data = bundle_bytes(source)
    with archive.open("xb") as handle:
        handle.write(data)
    return hashlib.sha256(archive.read_bytes()).hexdigest()


def unpack(archive: Path, target: Path, expected: str):
    require(hashlib.sha256(archive.read_bytes()).hexdigest() == expected, "交付包摘要不符")
    with zipfile.ZipFile(archive) as bundle:
        require(tuple(bundle.namelist()) == MEMBERS and not bundle.testzip(), "交付包成员异常")
        target.mkdir()
        for name in MEMBERS:
            dest = target / name
            dest.parent.mkdir(exist_ok=True)
            with dest.open("xb") as file:
                file.write(bundle.read(name))


class Visitor:
    """Each visitor owns a separate cookie. Keep it out of the report."""

    def __init__(self):
        self.cookie = ""

    def call(self, port, route="/api/state", body=None, headers=None):
        metadata = {"Content-Type": "application/json"}
        if self.cookie:
            metadata["Cookie"] = self.cookie
        metadata.update(headers or {})
        connection = HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            connection.request("GET" if body is None else "POST", route,
                               None if body is None else json.dumps(body), metadata)
            response = connection.getresponse()
            raw = response.read()
            if response.getheader("Set-Cookie"):
                self.cookie = response.getheader("Set-Cookie").split(";", 1)[0]
            value = json.loads(raw) if response.getheader("Content-Type", "").startswith("application/json") else raw
            return response.status, value
        finally:
            connection.close()

    def expect(self, port, route="/api/state", body=None, *, status=200, headers=None):
        code, result = self.call(port, route, body, headers)
        require(code == status, f"{route} 预期 {status} 实际 {code}")
        return result


@contextmanager
def runtime(folder: Path, database: Path):
    """Boot a fresh Python interpreter from a clean extraction, then reap it."""
    proc = subprocess.Popen([sys.executable, "-B", "server.py", "--db", str(database.resolve())],
                            cwd=folder, stdout=subprocess.PIPE, encoding="utf8")
    try:
        address = proc.stdout.readline().strip()
        require(re.fullmatch(r"http://127\.0\.0\.1:[0-9]+", address), "服务启动失败")
        yield int(address.rsplit(":", 1)[1])
    finally:
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        proc.stdout.close()


def smoke(port: int, visitor: Visitor, folder: Path):
    for route, name in (("/", "index.html"), ("/app.js", "app.js"), ("/style.css", "style.css")):
        require(visitor.expect(port, route) == (folder / "public" / name).read_bytes(),
                "加载了错误的静态资源 " + name)
    state = visitor.expect(port)
    require(state["version"] == (folder / "VERSION").read_text(encoding="utf8").strip(),
            "版本不符")
    return state
