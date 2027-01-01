"""Scripted replay with real ai_room, Git, test receipts and handoff; no model APIs."""
from pathlib import Path
import json
import os
import re
import subprocess
import sys
import tempfile
import time


def run(binary):
    exe = Path(binary).resolve(strict=True)
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("AI_ROOM_", "GIT_"))}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")

    def cmd(args, cwd, **kwargs):
        out = subprocess.run([str(a) for a in args], cwd=cwd, env=env,
                             text=True, encoding="utf-8", errors="replace",
                             capture_output=True, timeout=30, **kwargs)
        if out.returncode:
            raise RuntimeError(f"{args[:2]}: {out.stderr[-900:]} {out.stdout[-900:]}")
        return out.stdout.strip()

    def require(ok, msg):
        if not ok:
            raise RuntimeError(msg)

    def write(path, text):
        path.write_bytes(text.encode("utf-8"))

    with tempfile.TemporaryDirectory(prefix="blood-csv-") as temp:
        root = Path(temp)
        repo = root / "repo"
        repo.mkdir()
        env["AI_ROOM_DATA_DIR"] = str(root / "data")
        git = lambda cwd, *args: cmd(["git", "-C", cwd, *args], root)
        git(repo, "init", "-b", "main")
        git(repo, "config", "user.name", "CSV replay")
        git(repo, "config", "user.email", "replay@example.invalid")
        broken = 'def weight(cell):\n    return int(cell.split(",")[0] or 0)\n'
        iteration = 'def weight(cell):\n    return float(cell.replace(",", ".") or 0)\n'
        fixed = 'def weight(cell):\n    return float(cell.replace(",", ".")) if cell.strip() else None\n'
        write(repo / "weights.py", broken)
        write(repo / "verify.py", '''import csv, io
from weights import weight
rows = list(csv.reader(io.StringIO('weight\\n"12,5"\\n""\\n')))
assert weight(rows[1][0]) == 12.5, "decimal comma must preserve the fraction"
assert weight(rows[2][0]) is None, "empty cell means unknown, not zero"
print("decimal comma and empty cell: PASS")
''')
        git(repo, "add", "weights.py", "verify.py")
        git(repo, "commit", "-m", "Fixture: broken CSV weight parsing")
        base = git(repo, "rev-parse", "HEAD")
        log = root / "server.log"
        with log.open("wb") as output:
            server = subprocess.Popen([str(exe), "--mcp-http", str(root / "room.db"),
                                       str(repo), "--port", "0", "--worktrees-dir", str(root / "trees"),
                                       "--test-cmd", sys.executable, "-B", "verify.py"],
                                      cwd=root, env=env, stdin=subprocess.DEVNULL,
                                      stdout=output, stderr=subprocess.STDOUT)
            try:
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline:
                    info = log.read_bytes().decode("utf-8", errors="replace")
                    port = re.search(r"127\.0\.0\.1:([1-9][0-9]*)", info)
                    if port:
                        break
                    if server.poll() is not None:
                        raise RuntimeError(info)
                    time.sleep(0.05)
                else:
                    raise RuntimeError("room did not announce its ephemeral port")
                url = f"http://127.0.0.1:{port.group(1)}/mcp"
                def call(tool, **parameters):
                    raw = cmd([exe, "--call", url, tool, "-"], root, input=json.dumps(parameters))
                    result = json.loads(raw)
                    require(not result.get("error"), str(result))
                    return result
                card = {"card_id": "fix-csv-comma"}
                call("solve_create", **card, mode="normal", goal="Preserve decimal comma and empty cells",
                     scope=["weights.py"])
                call("worktree_create", **card)
                work = root / "trees" / card["card_id"]
                require(git(work, "branch", "--show-current") == "ai-room/fix-csv-comma", "wrong branch")
                before = call("worktree_test", **card)
                require(before["passed"] is False and before["commit_oid"] == base, "baseline must fail")
                print("1/4 Before: red on decimal comma")
                write(work / "weights.py", iteration)
                git(work, "commit", "-am", "Preserve comma fraction")
                rejected = call("worktree_test", **card)
                require(rejected["passed"] is False and "empty cell" in rejected["stderr_tail"], "empty-cell catch absent")
                call("solve_submit", **card, author="fixture-worker", summary="Preserves comma")
                call("solve_review", **card, reviewer="fixture-reviewer", accept=False)
                print("2/4 Independent scripted reviewer: empty cell still becomes zero; rework requested")
                write(work / "weights.py", fixed)
                git(work, "commit", "-am", "Keep unknown distinct from zero")
                head = git(work, "rev-parse", "HEAD")
                receipt = call("worktree_test", **card)
                require(receipt["passed"] and receipt["commit_oid"] == head and
                        re.fullmatch("[0-9a-f]{64}", receipt["output_hash"]), "invalid PASS receipt")
                status = call("room_status")
                require(re.fullmatch("[0-9a-f]{64}", receipt["test_cmd_hash"]) and
                        receipt["test_cmd_hash"] == status["test_cmd_hash"] and
                        receipt["test_cmd_display"] and receipt["test_cmd_display"] == status["test_cmd_display"],
                        "receipt does not identify the configured test command")
                call("solve_submit", **card, author="fixture-worker", summary="Comma preserved and empty is unknown")
                verdict = call("solve_review", **card, reviewer="fixture-reviewer", accept=True)
                require(verdict["status"] == "accepted", "review was not accepted")
                require(git(repo, "rev-parse", "HEAD") == base and not git(repo, "status", "--porcelain"), "main changed")
                handoff = call("solve_handoff_summary", **card)
                require(handoff["scope_ok"] and handoff["test_receipt_matches_head"] and
                        handoff["test_receipt_matches_cmd"], "handoff gate mismatch")
                print(f"3/4 PASS: {head} | SHA-256 {receipt['output_hash']}")
                print("4/4 Main unchanged; real MCP handoff follows. No merge, no paid models.")
                print(handoff["markdown"])
            finally:
                if server.poll() is None:
                    server.terminate()
                    try:
                        server.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        server.kill()
                        server.wait()


if __name__ == "__main__":
    run(sys.argv[1])
