"""Use an empty, temporary Codex home to check skill discovery without starting a turn."""

from __future__ import annotations

import json
import argparse
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import install
from delivery import new_project


def list_skills(executable: str, home: Path, project: Path) -> list[dict]:
    env = {k: v for k, v in os.environ.items()
           if k.upper() in {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "LOCALAPPDATA",
                            "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL"}}
    env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(home / ".codex"))
    (home / ".codex").mkdir(parents=True, exist_ok=True)
    process = subprocess.Popen(
        [executable, "app-server", "--stdio", "--disable", "plugins",
         "--disable", "apps", "--disable", "memories"],
        cwd=project, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, text=True, encoding="utf8",
    )
    replies: queue.Queue = queue.Queue()

    def receive():
        for line in process.stdout:
            replies.put(line)
        replies.put(None)

    worker = threading.Thread(target=receive, daemon=True)
    worker.start()

    def send(method, params, request_id=None):
        message = {"method": method, "params": params}
        if request_id is not None:
            message["id"] = request_id
        process.stdin.write(json.dumps(message) + "\n")
        process.stdin.flush()
        if request_id is None:
            return
        while True:
            line = replies.get(timeout=25)
            if line is None:
                raise RuntimeError("Codex App Server 提前退出，请检查 CLI 版本。")
            reply = json.loads(line)
            if reply.get("id") == request_id:
                if "error" in reply:
                    raise RuntimeError(f"{method} 失败，错误码 {reply['error'].get('code')}")
                return reply["result"]

    try:
        send("initialize", {"clientInfo": {"name": "playbook_check", "version": "1.0"}}, 1)
        send("initialized", {})
        response = send("skills/list", {"cwds": [str(project)], "forceReload": True}, 2)
        return response["data"][0]["skills"]
    finally:
        process.stdin.close()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        worker.join(timeout=2)
        process.stdout.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generated", action="store_true", help="核对生成器创建的全新无 Git 项目")
    args = parser.parse_args()
    executable = shutil.which("codex.exe" if os.name == "nt" else "codex")
    if not executable:
        sys.exit("需要可执行的 Codex CLI。")
    with tempfile.TemporaryDirectory(prefix="playbook-discovery-") as directory:
        base = Path(directory).resolve()
        project = base / "project"
        if args.generated:
            new_project(project, "booking", "预约演练", True, announce=lambda _: None)
        else:
            project.mkdir()
            (project / ".git").mkdir()
            plan = install.preview(install.args_for_install(["--project", str(project)]))
            install.apply(plan)
        expected = {p.parent.name for p in install.SKILLS.glob("*/SKILL.md")}
        rows = list_skills(executable, base / "home", project)
        found = {row["name"] for row in rows
                 if row.get("enabled", True) and row.get("name") in expected
                 and Path(row.get("path") or row.get("pathToSkMd") or "").resolve().is_relative_to(project)}
        print(f"项目级技能发现 {len(found)}/{len(expected)}")
        print(", ".join(sorted(found)))
        if expected != found:
            sys.exit("未加载 " + ", ".join(sorted(expected - found)))


if __name__ == "__main__":
    main()
