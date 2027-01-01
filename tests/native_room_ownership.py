#!/usr/bin/env python3
"""Check explicit DB/checkout binding against real clones; no providers or credentials."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile


def dump(db):
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        return sorted(conn.iterdump())


def main():
    exe = Path(sys.argv[1]).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="blood room owner ") as t:
        temp = Path(t).resolve()
        a, b, c = (temp / "a" / "project", temp / "b" / "project", temp / "other")
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("AI_ROOM_", "GIT_"))}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
                   AI_ROOM_DATA_DIR=str(temp / "data"))
        def run(*argv, check=True):
            p = subprocess.run([str(x) for x in argv], env=env, cwd=temp, check=False,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=25)
            if check and p.returncode: raise AssertionError((argv,p.returncode,p.stdout,p.stderr))
            return p
        def git(repo, *args):
            return run("git", "-C", repo, "-c", "user.name=QA", "-c", "user.email=fixture@example.invalid",
                       "-c", "commit.gpgsign=false", *args)
        a.mkdir(parents=True)
        b.parent.mkdir()
        git(a, "init", "-q", "-b", "main")
        (a / "note.txt").write_bytes(b"one\n")
        git(a, "add", ".")
        git(a, "commit", "-qm", "first")
        git(b.parent, "clone", "-q", a, b)
        (b / "note.txt").write_bytes(b"two\n")
        git(b, "commit", "-qam", "other revision")
        git(temp, "clone", "-q", b, c)
        db = temp / "room.db"
        run(exe, "--record", db, a, "card:A", "first checkout")
        def reject(option, path, *args):
            before = dump(db)
            p = run(exe, option, db, path, *args, check=False)
            assert p.returncode and dump(db) == before, (option, p.returncode, p.stderr)
            assert b"room" in p.stderr.lower() or b"repository" in p.stderr.lower(), p.stderr
            print("PASS rejected without changing database:", option, *args)
        reject("--check-stale", b, "card:A")
        reject("--record", b, "card:B", "wrong checkout")
        reject("--record", c, "card:A", "existing card under a different room")
        approved = run(exe, "--check-stale", db, os.path.relpath(a, temp), "card:A")
        assert b"is_stale: false" in approved.stdout
        # Different named rooms still intentionally coexist inside one explicit database.
        run(exe, "--record", db, c, "card:C", "separate named room")
        reject("--check-stale", a, "card:C")
        assert b"is_stale: false" in run(exe, "--check-stale", db, c, "card:C").stdout
        print("PASS separate named rooms and owner alias")


if __name__ == "__main__":
    main()
