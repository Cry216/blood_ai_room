"""Offline command-line/TUI acceptance for explicit card scope (POSIX PTY).

Run from a fresh source or extracted release directory, passing the executable.
Creates only a temporary git fixture and a room on an ephemeral port. No models.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pty
import re
import select
import struct
import subprocess
import tempfile
import termios
import time


def test(binary: Path, rows: int, cols: int):
    env = {
        k: v for k, v in os.environ.items()
        if not k.upper().startswith(("AI_ROOM_", "GIT_"))
    }
    env.update(TERM="xterm-256color", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0",
               PYTHONDONTWRITEBYTECODE="1", LC_ALL="C.UTF-8")
    with tempfile.TemporaryDirectory(prefix="blood-first-run-") as folder:
        base = Path(folder)
        repo = base / "sample project"
        repo.mkdir()
        env["AI_ROOM_DATA_DIR"] = str(base / "data")

        def git(*args):
            return subprocess.check_output(["git", *args], cwd=repo, env=env).decode().strip()

        git("init", "-q", "-b", "main")
        git("config", "user.name", "Scope Fixture")
        git("config", "user.email", "fixture@example.invalid")
        (repo / "aaa.txt").write_text("not task scope\n", encoding="utf-8")
        (repo / "actual file.txt").write_text("task scope\n", encoding="utf-8")
        git("add", ".")
        git("commit", "-qm", "scope fixture")
        head = git("rev-parse", "HEAD")
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        proc = subprocess.Popen(
            [str(binary), "--hub-tui", str(base / "local-room.db"),
             str(repo), "--port", "0"],
            cwd=binary.parent, env=env, stdin=slave, stdout=slave,
            stderr=slave, start_new_session=True,
        )
        os.close(slave)
        transcript = bytearray()

        def drain(seconds=0.35):
            end = time.monotonic() + seconds
            mark = len(transcript)
            while time.monotonic() < end:
                delay = min(0.1, end - time.monotonic())
                if delay <= 0 or not select.select([master], [], [], delay)[0]:
                    continue
                try:
                    data = os.read(master, 65536)
                except OSError:
                    break
                if not data:
                    break
                transcript.extend(data)
            return bytes(transcript[mark:])

        def press(keys):
            os.write(master, keys)
            return drain()

        def type_line(text):
            # One logical entry; no paste/terminal feature dependency.
            for char in text:
                os.write(master, char.encode())
                drain(0.012)
            return press(b"\r")

        try:
            until = time.monotonic() + 8
            port = None
            while time.monotonic() < until:
                drain(0.2)
                match = re.search(rb"127\.0\.0\.1:(\d{2,5})", transcript)
                if match:
                    port = int(match.group(1))
                    if port:
                        break
                if proc.poll() is not None:
                    raise RuntimeError("room exited before terminal ready")
            assert port, "no ephemeral port in TUI startup"

            def cards():
                out = subprocess.check_output(
                    [str(binary), "--call", f"http://127.0.0.1:{port}/mcp", "room_status"],
                    env=env, cwd=base, timeout=8,
                )
                return json.loads(out)["cards"]

            assert cards() == [], "fixture was not empty"
            press(b"n")
            type_line("Fix one scoped bug")
            assert cards() == [], "RED: entering goal persisted a guessed scope instead of asking for explicit files"
            press(b"\r")
            assert cards() == [], "empty scope created a card"
            type_line("../escape")
            assert cards() == [], "traversal persisted"
            # Replace rejected path without relying on Ctrl+U or terminal shortcuts.
            for _ in "../escape":
                press(b"\x7f")
            type_line("actual file.txt")
            assert cards() == [], "first scope entry prematurely created a card"
            type_line("planned/output.csv")
            assert cards() == [], "second scope entry prematurely created a card"
            press(b"\x1b[A")
            press(b"\x7f")  # Remove last (when input empty).
            type_line("planned/final.csv")
            press(b"\r")
            created = cards()
            assert len(created) == 1, "explicit confirmation did not create exactly one card"
            card = created[0]
            assert card["goal"] == "Fix one scoped bug"
            scope = card.get("scope") or json.loads(card["scope_json"])
            assert scope == ["actual file.txt", "planned/final.csv"], scope
            press(b"n")
            type_line("discarded")
            type_line("other.txt")
            press(b"\x1b")
            # Escape handling has an event timeout; drain before global 'q'.
            drain(0.5)
            assert len(cards()) == 1, "cancel persisted draft"
            press(b"q")
            assert proc.wait(timeout=8) == 0, "failed clean exit"
            assert git("rev-parse", "HEAD") == head and not git("status", "--porcelain"), "main modified"
            return {"rows": rows, "cols": cols, "result": "PASS",
                    "scope": scope, "main_unchanged": True}
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=3)
            os.close(master)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    result = {"binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
              "tests": [test(binary, 30, 120), test(binary, 24, 80)],
              "scope": "Native POSIX PTY and live loopback MCP, no provider calls"}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.report:
        args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
