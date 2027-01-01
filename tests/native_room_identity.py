#!/usr/bin/env python3
"""Real-process sticky-room regression on NTFS/APFS/ext4. No provider, non-local HTTP, or user Git config.

Usage: python tests/native_room_identity.py PATH/ai_room[.exe] [ROUND5_OLD_BINARY]
The optional second executable seeds an existing correctly named database to check upgrade continuity.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sqlite3
import sys
import tempfile
import time
import unicodedata
import urllib.request
from contextlib import contextmanager, closing

MARK = "local case fixture; no user data"


def run(args, **kwargs):
    return subprocess.run([str(x) for x in args], check=True, capture_output=True, timeout=25, **kwargs)


def new_repo(repo, env):
    repo.mkdir()
    run(["git", "-C", repo, "init", "-q", "-b", "main"], env=env)
    (repo / "hello.txt").write_bytes(b"hello\n")
    run(["git", "-C", repo, "add", "."], env=env)
    run(["git", "-C", repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "-c", "commit.gpgsign=false", "commit", "-qm", "base"], env=env)


@contextmanager
def room(exe, spelling, temp, env, db=None):
    with tempfile.NamedTemporaryFile(dir=temp, delete=False) as label:
        log_path = Path(label.name)
    with log_path.open("wb") as out:
        argv = [exe, "start", spelling] if db is None else [exe, "--web", db, spelling]
        p = subprocess.Popen([str(x) for x in [*argv, "--port", "0"]], cwd=temp, env=env,
                             stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 25
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            health = None
            while time.monotonic() < deadline:
                log = log_path.read_text("utf-8", errors="replace")
                if p.poll() is not None:
                    raise AssertionError("server exited before readiness: " + log[-1000:])
                match = re.search(r"http://127\.0\.0\.1:(\d+)/", log)
                if match:
                    url = "http://127.0.0.1:" + match.group(1)
                    try:
                        with opener.open(url + "/health", timeout=.6) as r:
                            health = r.status
                    except OSError:
                        pass
                    if health == 200:
                        break
                time.sleep(.06)
            else:
                raise AssertionError("timeout starting local fixture: " + log[-1000:])
            def tool(name, **args):
                cmd = run([exe, "--call", url + "/mcp", name, "-"], cwd=temp, env=env,
                          input=json.dumps(args, ensure_ascii=False).encode("utf-8"))
                return json.loads(cmd.stdout)
            yield tool
        finally:
            if p.poll() is None:
                p.terminate()
            try:
                p.wait(timeout=8)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait(timeout=5)


def messages(tool):
    return [m["body"] for m in tool("room_messages")["messages"]]


def check_legacy_room_rows(exe, repo, temp, env):
    # Simulate the durable schema produced by pre-canonical-spelling builds.
    # The room IDs intentionally differ; the paths describe the very same
    # directory. This regression also works on case-sensitive Linux/macOS.
    db = temp / "legacy explicit.db"
    db.touch()
    run([exe, "--status", db], env=env, cwd=temp)
    canonical = "room:" + repo.name
    legacy = "room:legacy-old-spelling"
    raw_root = str(repo)
    def sql(statement, args=()):
        with closing(sqlite3.connect(db)) as con:
            con.execute("PRAGMA foreign_keys=ON")
            cur = con.execute(statement, args)
            result = cur.fetchall()
            con.commit()
            return result
    sql("INSERT INTO rooms(id,name,repo_root,created_at_ns) VALUES(?,?,?,?)",
        (legacy, "legacy-old-spelling", raw_root, 1))
    sql("INSERT INTO room_messages(room_id,author_agent,body,created_at_ns) VALUES(?,?,?,?)",
        (legacy, "fixture", MARK, 1))
    def check(room_id):
        with room(exe, repo, temp, env, db=db) as tool:
            assert tool("room_status")["room_id"] == room_id, "wrong room selected"
            assert messages(tool) == [MARK], "old history not active"
    check(legacy)
    assert sql("SELECT id FROM rooms") == [(legacy,)], "duplicate room created"
    run([exe, "--record", db, repo, "legacy-card", "continued original room"], env=env, cwd=temp)
    assert sql("SELECT room_id FROM solve_cards WHERE id='legacy-card'") == [(legacy,)]
    print("PASS explicit legacy room retains ID, chat and CLI records")
    # RC1 may already have auto-created a blank canonical row.
    sql("INSERT INTO rooms(id,name,repo_root,created_at_ns) VALUES(?,?,?,?)",
        (canonical, repo.name, raw_root, 2))
    check(legacy)
    assert sql("SELECT count(*) FROM rooms") == [(2,)]
    print("PASS existing empty canonical room does not hide legacy history")
    # Even usage recorded with no cards or messages is history.
    sql("INSERT INTO budget_events(room_id, model, calls_delta, input_tokens, output_tokens, cost_micro_usd, outcome, created_at_ns)"
        " VALUES(?,?,?,?,?,?,?,?)", (canonical, "fixture", 0, 0, 0, 0, "fixture", 3))
    def dump():
        with closing(sqlite3.connect(db)) as con:
            return sorted(con.iterdump())
    before = dump()
    for argv in ([exe, "--record", db, repo, "confused-card", "must refuse"],
                 [exe, "--mcp-stdio", db, repo],
                 [exe, "--web", db, repo, "--port", "0"]):
        result = subprocess.run([str(x) for x in argv], env=env, cwd=temp,
                                input=b"", capture_output=True, timeout=8)
        assert result.returncode != 0 and b"multiple room histories" in result.stderr, result
        assert dump() == before, "ambiguous histories changed"
    # Existing history is still addressable by explicit card; status lists both.
    status = run([exe, "--status", db], env=env, cwd=temp).stdout
    assert legacy.encode() in status and canonical.encode() in status
    assert b"is_stale: false" in run([exe, "--check-stale", db, repo, "legacy-card"], env=env, cwd=temp).stdout
    print("PASS multiple actual histories refused, unchanged and inspectable")
    # Canonical history (only a usage row!) now wins over an entirely empty alias.
    # These removals affect test fixtures ONLY, never user databases.
    sql("DELETE FROM rooms WHERE id=?", (legacy,))
    sql("INSERT INTO rooms(id,name,repo_root,created_at_ns) VALUES(?,?,?,?)",
        (legacy, "legacy-old-spelling", raw_root, 4))
    with room(exe, repo, temp, env, db=db) as tool:
        assert tool("room_status")["room_id"] == canonical
        assert messages(tool) == []
    print("PASS populated canonical room remains active over empty legacy alias")


def main():
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    exe = Path(sys.argv[1]).resolve(strict=True)
    previous = Path(sys.argv[-1]).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="blood same room ") as td:
        temp = Path(td).resolve()
        data = temp / "data"
        env = {**os.environ, "AI_ROOM_DATA_DIR": str(data), "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0"}
        # The actual Unicode spelling is preserved/discovered by each host FS, not lowercased by the app.
        parent = temp / "Parent É"
        parent.mkdir()
        repo = parent / "ProjectOne"
        other = parent / "pROJECToNE"
        new_repo(repo, env)
        with room(previous, repo, temp, env) as tool:
            room_id = tool("room_post", author="fixture", body=MARK)["room_id"]
        dbs = lambda: {p.name for p in (data / "rooms").glob("*.db")}
        initial = dbs()
        assert len(initial) == 1, initial
        def check(alias, label):
            with room(exe, alias, temp, env) as tool:
                assert tool("room_status")["room_id"] == room_id, label + ": room id"
                assert messages(tool) == [MARK], label + ": message missing"
            assert dbs() == initial, label + ": extra database"
            print("PASS", label, flush=True)
        check(repo, "original on-disk spelling and database")
        check(os.path.relpath(repo, temp), "relative path")
        if os.name == "nt" and repo.drive and len(repo.drive) == 2:
            check(str(repo)[0].swapcase() + str(repo)[1:], "drive letter casing")
            check("\\\\?\\" + str(repo), "extended drive path")
        if other.exists() and os.path.samefile(other, repo):
            check(other, "case alias")
            permuted = temp / "pARENT é" / "projectone"
            if permuted.exists() and os.path.samefile(permuted, repo):
                check(permuted, "Unicode + nested case alias")
            nfd = Path(unicodedata.normalize("NFD", str(repo)))
            if str(nfd) != str(repo) and nfd.exists() and os.path.samefile(nfd, repo):
                check(nfd, "Unicode normalization alias")
        # A junction/symlink stays inside this test's own temporary directory only.
        link = temp / "linked"
        if os.name == "nt":
            powershell = ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command",
                          "$ErrorActionPreference='Stop'; New-Item -ItemType Junction -Path $env:ROOM_LINK "
                          "-Target $env:ROOM_TARGET | Out-Null"]
            run(powershell, env={**env, "ROOM_LINK": str(link), "ROOM_TARGET": str(repo)}, cwd=temp)
        else:
            link.symlink_to(repo, target_is_directory=True)
        check(link, "directory junction or symlink")
        if not other.exists():
            new_repo(other, env)
            assert not os.path.samefile(repo, other)
            with room(exe, other, temp, env) as tool:
                assert messages(tool) == [], "distinct case-sensitive repo read a sibling room"
                assert tool("room_post", author="fixture", body="second")["room_id"] != room_id
            assert len(dbs()) == 2, "case-sensitive directories should not share the same database"
            with room(exe, repo, temp, env) as tool:
                assert messages(tool) == [MARK]
            print("PASS two distinct case-sensitive checkouts")
        else:
            print("INFO filesystem folds case; case-sensitive sibling check not applicable on this volume")
        check_legacy_room_rows(exe, repo, temp, env)


if __name__ == "__main__":
    main()
