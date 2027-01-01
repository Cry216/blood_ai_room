"""Native containment checks on exact delivered executable and temporary Git only."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
import unicodedata

from native_room_identity import new_repo

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("executable", type=Path)
ap.add_argument("--expect-red", action="store_true")
args = ap.parse_args()
exe = args.executable.resolve(strict=True)
env = {k:v for k,v in os.environ.items() if not k.upper().startswith(("AI_ROOM_", "GIT_"))}
env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0", PYTHONUTF8="1")
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
failures = []

def run(argv, cwd, extra=None):
    return subprocess.run([str(x) for x in argv], cwd=cwd, env={**env, **(extra or {})},
                          capture_output=True, timeout=30, check=True)

@contextlib.contextmanager
def boot(base, repo, name, worktrees=None):
    with (base / (name + ".log")).open("wb") as f:
        db = base / (name + ".db")
        cmd = [exe, "--web", db, repo, "--port", "0"]
        if worktrees is not None:
            cmd.extend(["--worktrees-dir", worktrees])
        proc = subprocess.Popen([str(x) for x in cmd], cwd=base, env=env, stdin=subprocess.DEVNULL,
                                stdout=f, stderr=f)
        try:
            until = time.monotonic() + 15
            while time.monotonic() < until:
                log = (base / (name + ".log")).read_text(encoding="utf-8", errors="replace")
                if proc.poll() is not None:
                    yield None, log, proc.returncode
                    return
                match = re.search(r"http://127\.0\.0\.1:([1-9][0-9]*)/", log)
                if match:
                    url = "http://127.0.0.1:" + match[1]
                    try:
                        with opener.open(url + "/health", timeout=1) as r:
                            ready = r.status == 200
                    except OSError:
                        ready = False
                    if ready:
                        def call(tool, params):
                            p = subprocess.run([str(exe), "--call", url+"/mcp", tool, "-"], cwd=base,
                                env=env, input=json.dumps(params).encode(), capture_output=True, timeout=40)
                            return p.returncode, json.loads((p.stdout + p.stderr).decode("utf-8"))
                        yield call, log, 0
                        return
                time.sleep(.05)
            raise AssertionError((name, "room startup timeout", log[-500:]))
        finally:
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)

def check(value, case, detail=""):
    if value:
        print("PASS", case, flush=True)
    elif args.expect_red:
        failures.append(case)
        print("BASELINE RED", case, detail, flush=True)
    else:
        raise AssertionError((case, detail))

with tempfile.TemporaryDirectory(prefix="blood-root-guard-") as td:
    base = Path(td).resolve()
    env["AI_ROOM_DATA_DIR"] = str(base / "room data")
    repo = base / "test repo ü"
    new_repo(repo, env)
    initial = run(["git", "-C", repo, "rev-parse", "HEAD"], base).stdout
    (repo / "subdir").mkdir()

    def refusal(case, path, spelling=repo):
        with boot(base, spelling, case, path) as (call, log, rc):
            # Do not dispatch any card if a vulnerable baseline accepts a path.
            check(call is None and rc != 0 and "outside the repository root" in log, case,
                  "server served /health for forbidden path" if call else log[-400:])
        assert not (base / (case + ".db")).exists() or args.expect_red

    def acceptance(case, path):
        with boot(base, repo, case, path) as (call, log, rc):
            if not call or rc != 0:
                check(False, case, log[-300:])
                return
            if not args.expect_red:
                code, result = call("solve_create", {"card_id": case, "mode":"normal",
                                    "goal":"check new worktree", "scope":["hello.txt"]})
                assert code == 0, result
                code, result = call("worktree_create", {"card_id":case})
                assert code == 0, result
                expected = Path(path) / case
                assert (expected / "hello.txt").read_bytes() == b"hello\n"
                assert os.path.samefile(expected, result["worktree_path"]), result
                assert not Path(result["worktree_path"]).resolve().is_relative_to(repo.resolve()), result
            check(True, case)

    refusal("same", repo)
    refusal("existing-subdir", repo / "subdir")
    refusal("missing-descendant", repo / "missing" / "nested")
    refusal("tracked-file-root", repo / "hello.txt")
    refusal("not-directory-parent", repo / "hello.txt" / "child")
    refusal("relative-descendant", Path(repo.name) / "new")
    outside_file = base / "not-a-directory"
    outside_file.write_text("synthetic fixture", encoding="utf-8")
    refusal("external-file-parent", outside_file / "child")
    for label, name in (("case-alias", repo.name.swapcase()), ("nfd-alias", unicodedata.normalize("NFD",repo.name))):
        variant = base / name
        if str(variant) != str(repo) and variant.exists() and os.path.samefile(variant, repo):
            refusal(label, variant / "new")
        else:
            print("INFO no distinct actual", label, "on this filesystem", flush=True)

    acceptance("unicode-sibling", base / "room data" / "worktrees" / "new")
    acceptance("prefix-sibling", base / "test repo ü-other" / "trees")
    link = base / "alias into repo"
    if os.name == "nt":
        run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
             "$ErrorActionPreference='Stop'; New-Item -ItemType Junction -Path $env:QA_LINK -Target $env:QA_REPO | Out-Null"],
             base, {"QA_LINK":str(link), "QA_REPO":str(repo)})
        assert link.is_dir() and os.path.samefile(link, repo)
    else:
        link.symlink_to(repo, target_is_directory=True)
    refusal("junction-or-symlink-missing-descendant", link / "new" / "dir")
    external_root = base / "actual external root"
    external_root.mkdir()
    external_link = base / "external link"
    if os.name == "nt":
        run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
             "$ErrorActionPreference='Stop'; New-Item -ItemType Junction -Path $env:QA_LINK -Target $env:QA_REPO | Out-Null"],
             base, {"QA_LINK":str(external_link), "QA_REPO":str(external_root)})
    else:
        external_link.symlink_to(external_root, target_is_directory=True)
    assert os.path.samefile(external_root, external_link)
    acceptance("external-link-placement", external_link / "new")
    if not args.expect_red:
        assert (external_root / "new" / "external-link-placement" / "hello.txt").read_bytes() == b"hello\n"
    if os.name == "nt":
        empty_target = base / "junction-target"
        empty_target.mkdir()
        dangling = base / "dangling junction"
        run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
             "$ErrorActionPreference='Stop'; New-Item -ItemType Junction -Path $env:QA_LINK -Target $env:QA_REPO | Out-Null"],
             base, {"QA_LINK":str(dangling), "QA_REPO":str(empty_target)})
        empty_target.rmdir()
        refusal("dangling-junction", dangling / "new")
        if len(repo.drive) == 2:
            verbatim = "\\\\?\\" + str(repo)
            refusal("extended-dos-repo", repo / "new", spelling=verbatim)
            refusal("extended-dos-candidate", verbatim + "\\new")
            refusal("mixed-separators", str(repo).replace("\\", "/") + "/New")
            refusal("ambiguous-windows-parent-segment", str(repo / "subdir" / ".." / "new"))
            refusal("ambiguous-windows-external-parent-segment", str(base / "room data" / ".." / "outside-new"))
        import ctypes
        short = ctypes.WinDLL("kernel32", use_last_error=True).GetShortPathNameW
        short.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
        short.restype = ctypes.c_uint32
        buf = ctypes.create_unicode_buffer(32768)
        n = short(str(repo), buf, len(buf))
        if n and n < len(buf) and os.path.normcase(buf.value) != os.path.normcase(str(repo)):
            assert os.path.samefile(buf.value, repo)
            refusal("actual-short-name", Path(buf.value) / "new")
        else:
            print("INFO filesystem did not provide distinct DOS short-name alias", flush=True)
    else:
        link_sub = base / "alias-to-sub"
        link_sub.symlink_to(repo / "subdir", target_is_directory=True)
        raw = link_sub / ".." / "not-created"
        assert raw.resolve() == repo / "not-created"
        refusal("symlink-followed-before-parent", raw)
        dangling = base / "dangling"
        dangling.symlink_to(base / "not-created-target", target_is_directory=True)
        refusal("dangling-link", dangling / "new")
    # Default derived path must also be outside the checkout, not just its DB parent.
    if not args.expect_red:
        default_repo = base / "default-case" / "worktrees"
        default_repo.parent.mkdir()
        new_repo(default_repo, env)
        old_data = env["AI_ROOM_DATA_DIR"]
        env["AI_ROOM_DATA_DIR"] = str(default_repo.parent)
        try:
            with boot(default_repo.parent, default_repo, "default-derived") as (call, log, rc):
                check(call is None and rc != 0 and "outside the repository root" in log,
                      "derived-default-inside-repo", log[-400:])
        finally:
            env["AI_ROOM_DATA_DIR"] = old_data
        assert not (default_repo.parent / "default-derived.db").exists()
        assert not run(["git", "-C", default_repo, "status", "--porcelain"], default_repo.parent).stdout
    assert run(["git", "-C", repo, "rev-parse", "HEAD"], base).stdout == initial
    assert not run(["git", "-C", repo, "status", "--porcelain"], base).stdout

if args.expect_red:
    assert failures, "expected at least one original defect"
else:
    assert not failures
print("PASS native root-containment suite", flush=True)
