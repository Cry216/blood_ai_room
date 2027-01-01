#!/usr/bin/env python3
"""Offline acceptance: python tests/native_card_identity.py NEW_BINARY [RC2_BINARY].
If an RC2 executable is supplied, create and reopen a genuine legacy room, not a mock DB."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from native_room_identity import new_repo, room


def rejected(tool, name, code, text, **args):
    try:
        result = tool(name, **args)
    except subprocess.CalledProcessError as error:
        result = json.loads((error.stdout + error.stderr).decode("utf-8").strip())
    assert result.get("error") == code and text in result.get("message", ""), (name, result)
    return result["message"]


def main(binary, old=None):
    binary = Path(binary).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="blood card ids ") as temp:
        root = Path(temp)
        repo, db = root / "repo", root / "room.db"
        env = {k:v for k,v in os.environ.items() if not k.startswith(("AI_ROOM_", "GIT_"))}
        env.update(AI_ROOM_DATA_DIR=str(root / "data"), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        new_repo(repo, env)
        create = dict(goal="Portable card ID", mode="normal", scope=["hello.txt"])
        old_names = ["Legacy Card!", "Pair-Old", "PAIR-OLD"] if old else []
        if old:
            with room(Path(old).resolve(strict=True), repo, root, env, db) as f:
                for name in old_names:
                    assert f("solve_create", card_id=name, **create)["status"] == "open"
        def saved():
            with closing(sqlite3.connect(db)) as c:
                return c.execute("SELECT id,goal,status,base_commit_oid,updated_at_ns FROM solve_cards ORDER BY id").fetchall()
        legacy = saved() if old else []
        with room(binary, repo, root, env, db) as f:
            for name in ("Invoice April!", "LPT2.txt", "COM9", "a"*65, "a..b", "x.LoCK", "aux.zip"):
                rejected(f, "solve_create", "InvalidCardId", "invoice-april", card_id=name, **create)
            assert f("solve_create", card_id="invoice-april", **create)["status"] == "open"
            for name in ("invoice-april", "INVOICE-APRIL"):
                msg = rejected(f, "solve_create", "Conflict", "already exists", card_id=name, **create)
                assert "constraint" not in msg
            msg = rejected(f, "solve_plan", "InvalidTransition", "normal/open", card_id="invoice-april",
                           agent="worker", hash="h", plan_text="p", edge_cases="none")
            assert "solve_submit" in msg
            f("solve_submit", card_id="invoice-april", author="worker", summary="Ready")
            rejected(f, "solve_review", "SelfReview", "reviewer", card_id="invoice-april", reviewer="worker", accept=True)
            for name in old_names:
                assert f("solve_handoff_summary", card_id=name)["card_id"] == name
                code = "InvalidInput" if name == "Legacy Card!" else "Conflict"
                for tool, args in [("solve_cancel",{}), ("worktree_create",{}), ("solve_auto_run",{}),
                                   ("room_post",dict(author="operator", body="test"))]:
                    rejected(f, tool, code, "read-only", card_id=name, **args)
        final = saved()
        assert len(final) == len(legacy)+1
        assert [r for r in final if r[0] in old_names] == legacy
        print("PASS portable IDs, case-insensitive duplicates, normal/open guidance and self-review.")
        if old: print("PASS genuine RC2 legacy upgrade: preserved 3 original rows, status and timestamps; read-only handoff, blocked mutations.")


if __name__ == "__main__":
    main(*sys.argv[1:])
