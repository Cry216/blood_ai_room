"""Black-box regression for worktree_test dirt diagnostics; uses isolated Git fixtures.
Run: python3 tests/native_test_dirty_diagnostics.py /path/to/ai_room
Optional --expect-red checks that the original binary fails the new diagnostics,
while it still rejects unsafe work; never touches a user checkout or provider.
"""
import argparse
import contextlib
import http.client
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("binary", type=Path)
ap.add_argument("--expect-red", action="store_true")
opts = ap.parse_args()
exe = opts.binary.resolve(strict=True)
env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("GIT_", "AI_ROOM_"))}
env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0",
           PYTHONUTF8="1")
# Explicitly exercise Python's default bytecode behavior, not the QA controller's settings.
env.pop("PYTHONDONTWRITEBYTECODE", None)
env.pop("PYTHONPYCACHEPREFIX", None)
env.pop("PYTHONOPTIMIZE", None)
env.pop("PYTHONHASHSEED", None)
failures = []
def check(ok, context):
    if not ok:
        failures.append(context)
def execute(args, *, cwd, data=None, expect=None):
    r = subprocess.run([str(a) for a in args], cwd=cwd, env=env, input=data,
                       capture_output=True, timeout=40)
    out, err = r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
    if expect is not None:
        assert r.returncode == expect, (r.returncode, out, err)
    return r.returncode, out, err

def git(path, *argv):
    return execute(["git", *argv], cwd=path, expect=0)[1].strip()

@contextlib.contextmanager
def hub(base, command):
    repo = base / "fixture repo"
    repo.mkdir(parents=True)
    env["AI_ROOM_DATA_DIR"] = str(base / "room data")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "Fixture")
    git(repo, "config", "user.email", "fixture@example.invalid")
    git(repo, "config", "core.autocrlf", "false")
    (repo / "calc.py").write_bytes(b"def twice(n): return n*2\n")
    (repo / "test_calc.py").write_bytes(
        b"import unittest\nfrom calc import twice\nclass Calc(unittest.TestCase):\n    def test_twice(self): self.assertEqual(twice(2),4)\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "baseline")
    head = git(repo, "rev-parse", "HEAD")
    work = base / "trees" / "dirty-fixture"
    cmd = [str(exe), "--web", str(base / "room.db"), str(repo), "--port", "0",
           "--worktrees-dir", str(base / "trees"), "--test-cmd", *map(str, command)]
    with (base / "server.log").open("wb") as log:
        p = subprocess.Popen(cmd, cwd=base, env=env, stdin=subprocess.DEVNULL, stdout=log,
                             stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=="nt" else 0)
        try:
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                line = (base / "server.log").read_text(encoding="utf-8", errors="replace")
                match = re.search(r"http://127\.0\.0\.1:(\d+)/", line)
                if match:
                    c = http.client.HTTPConnection("127.0.0.1", int(match[1]), timeout=1)
                    try:
                        c.request("GET", "/health")
                        if c.getresponse().status == 200:
                            break
                    except OSError:
                        pass
                    finally:
                        c.close()
                assert p.poll() is None, line
                time.sleep(.04)
            else:
                raise RuntimeError("loopback fixture failed to start")
            url = f"http://127.0.0.1:{match[1]}/mcp"
            card = {"card_id": "dirty-fixture"}
            def call(tool, params=None, ok=True):
                r, out, err = execute([exe, "--call", url, tool, "-"], cwd=base,
                                      data=json.dumps(params or {}, ensure_ascii=False).encode())
                if ok:
                    assert r == 0, (tool, r, out, err)
                    return json.loads(out)
                assert r != 0, (tool, out)
                return out + err
            call("solve_create", {**card, "mode": "normal", "goal": "verify test diagnostics",
                                  "scope": ["calc.py","test_calc.py"]})
            call("worktree_create", card)
            assert work.is_dir()
            yield work, card, call
            assert git(repo, "rev-parse","HEAD") == head and not git(repo,"status","--porcelain")
        finally:
            if p.poll() is None:
                try:
                    if os.name == "nt":
                        p.send_signal(signal.CTRL_BREAK_EVENT)
                    else:
                        p.terminate()
                    p.wait(timeout=4)
                except (OSError, subprocess.TimeoutExpired):
                    p.kill()
                    p.wait(timeout=5)

def refusal(call, card, work, required, fixture_root):
    raw = call("worktree_test", card, ok=False)
    payload = json.loads(raw)
    assert payload.get("error") == "DirtyWorktree", payload
    message = payload["message"]
    assert isinstance(message, str)
    assert call("worktree_status", card)["latest_test_run"] is None
    # Check DECODED message bytes, not just JSON escaping; a raw escape or
    # newline would be serialized safely but still unsafe inside terminal/UI.
    assert all(32 <= ord(ch) < 127 for ch in message), repr(message)
    assert "PRIVATE_ARG_SENTINEL_7A" not in message and str(fixture_root) not in message
    assert "sql" not in message.lower(), message
    for expected in required:
        check(expected in message, f"{fixture_root.name}: missing {expected!r}")
    print(f"{fixture_root.name}: {raw.strip()[:1400]}", flush=True)
    return message

with tempfile.TemporaryDirectory(prefix="blood-test-diagnostics-") as td:
    base = Path(td)
    py = sys.executable
    with hub(base/"01-pyc", [py, "-m", "unittest"]) as (wt, card, call):
        out = refusal(call, card, wt, ["During the test", "__pycache__", "calc.", "test_calc.", "-B"], base/"01-pyc")
        assert len(list(wt.glob("__pycache__/*.pyc"))) == 2
        assert (wt/"calc.py").read_bytes() == b"def twice(n): return n*2\n"
    with hub(base/"02-B", [py, "-B", "-m", "unittest"]) as (wt, card, call):
        result = call("worktree_test", card)
        assert result["passed"] is True and result["exit_code"] == 0 and not list(wt.glob("__pycache__/*.pyc"))
        assert not git(wt, "status", "--porcelain")
        print("02-B: clean PASS with exact receipt", flush=True)
    with hub(base/"03-dirty-before", [py, "-B", "-c", "from pathlib import Path;Path('must-not-run').write_text('x')"]) as (wt, card, call):
        (wt/"local.txt").write_text("preexisting work", encoding="utf-8")
        (wt/"calc.py").write_text("preexisting tracked edit", encoding="utf-8")
        refusal(call, card, wt, ["Before the test", "tracked: calc.py", "untracked: local.txt"], base/"03-dirty-before")
        assert not (wt/"must-not-run").exists() and (wt/"local.txt").read_text()=="preexisting work"
    with hub(base/"04-mutating-test", [py,"-B","-c","from pathlib import Path;Path('calc.py').write_text('modified');Path('unexpected.txt').write_text('PRIVATE_ARG_SENTINEL_7A')"]) as (wt, card, call):
        refusal(call, card, wt, ["During the test", "tracked: calc.py","untracked: unexpected.txt"], base/"04-mutating-test")
        assert (wt/"calc.py").read_text()=="modified" and (wt/"unexpected.txt").read_text()=="PRIVATE_ARG_SENTINEL_7A"
    with hub(base/"05-index-flag", ["git","update-index","--assume-unchanged","calc.py"]) as (wt, card, call):
        refusal(call, card, wt, ["During the test","index flag: calc.py","assume-unchanged"], base/"05-index-flag")
        assert git(wt,"ls-files","-v","calc.py").startswith("h ")
    with hub(base/"06-head-change", ["git","commit","--allow-empty","-m","fixture"]) as (wt, card, call):
        head = git(wt,"rev-parse","HEAD")
        refusal(call, card, wt, ["HEAD changed"], base/"06-head-change")
        assert git(wt,"rev-parse","HEAD") != head
    with hub(base/"07-branch-change", ["git","checkout","--detach","HEAD"]) as (wt, card, call):
        head = git(wt, "rev-parse", "HEAD")
        refusal(call, card, wt, ["branch changed"], base/"07-branch-change")
        assert git(wt,"branch","--show-current")=="" and git(wt,"rev-parse","HEAD")==head
    naming = "from pathlib import Path;[Path('file-'+str(i)+'.txt').write_text('x') for i in range(20)]"
    if os.name!="nt":
        naming += ";Path('a\\nx\\x1b[31m.txt').write_text('x')"
    with hub(base/"08-bound-paths",[py,"-B","-c",naming]) as (wt,card,call):
        out=refusal(call,card,wt,["sample","more"],base/"08-bound-paths")
        check(len(out)<2500 and "\x1b" not in out and out.count("untracked: ")<=4, "08: bounded or escaped samples")
        if os.name!="nt":
            check("[31m.txt" in out and "a\nx" not in out, "08: missing quoted unsafe-name evidence")
        assert len(list(wt.glob("file-*.txt")))==20

if opts.expect_red:
    assert failures, "baseline mistakenly passed all new diagnostics"
    print("EXPECTED BASELINE RED:", json.dumps(failures))
else:
    assert not failures, json.dumps(failures)
    print("PASS all dirty diagnostics, with original hard gates intact")
