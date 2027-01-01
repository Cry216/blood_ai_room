"""Native Windows regression: the documented live demo round-trips a non-ASCII Git path.

Run: python tests/windows_demo_utf8.py path/to/ai_room.exe [release-root] [shell]
Needs Windows PowerShell 5.1 or pwsh, Git and an already-built executable. No LLM
or network service is used; a temporary room and a loopback port are discarded.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

def main():
    if os.name != "nt":
        raise SystemExit("native Windows required (not a skipped PASS)")
    exe = Path(sys.argv[1]).resolve(strict=True)
    release = Path(sys.argv[2]).resolve(strict=True) if len(sys.argv)>2 else Path(__file__).resolve().parents[1]
    ps = shutil.which(sys.argv[3] if len(sys.argv)>3 else "powershell.exe")
    script = (release / "examples/live_demo.ps1").resolve(strict=True)
    if not ps or not shutil.which("git"):
        raise SystemExit("requires Git and Windows PowerShell or pwsh")
    fixture_name = "\u0437\u0430\u0434\u0430\u0447\u0430.txt"
    with tempfile.TemporaryDirectory(prefix="blood-win-demo-") as temp:
        root = Path(temp)
        repo = root / "\u0442\u0435\u0441\u0442 repo"
        repo.mkdir()
        env = {k:v for k,v in os.environ.items() if not k.upper().startswith(("GIT_","AI_ROOM_"))}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   AI_ROOM_DATA_DIR=str(root / "data"), TEMP=str(root), TMP=str(root))
        def run(*args, inp=None, extra=None, check=True):
            return subprocess.run(list(map(str,args)),cwd=root,env={**env,**(extra or {})},
                input=inp,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90,check=check,
                creationflags=subprocess.CREATE_NO_WINDOW)
        def git(*args):
            return run("git","-C",repo,*args).stdout.strip()
        git("init","-b","main")
        git("config","user.name","Windows UTF8 fixture")
        git("config","user.email","fixture@example.invalid")
        (repo/fixture_name).write_bytes(b"first tracked line\n")
        git("add","--",fixture_name)
        git("commit","-qm","case")
        before=git("rev-parse","HEAD")
        log=root/"server.log"
        with log.open("wb") as f:
            server=subprocess.Popen([str(exe),"--web",str(root/"room.db"),str(repo),"--port","0"],
                cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                deadline=time.monotonic()+25
                while time.monotonic()<deadline:
                    out=log.read_bytes()
                    m=re.search(rb"Web UI: http://127\.0\.0\.1:([1-9][0-9]*)/",out)
                    if m:break
                    if server.poll() is not None:raise RuntimeError(out.decode("utf-8","replace"))
                    time.sleep(.05)
                else:raise RuntimeError("room did not announce its loopback port")
                url="http://127.0.0.1:"+m[1].decode()+"/mcp"
                listed=json.loads(run(exe,"--call",url,"evidence_list","-",
                                      inp=b"{}").stdout.decode("utf-8"))
                if listed["files"] != [fixture_name]: raise RuntimeError("bad UTF-8 fixture")
                # Set a legacy encoding inside this isolated child only. Non-UTF
                # console output is common on stock PS 5.1 and on hosted runners.
                code=("[Console]::OutputEncoding=[Text.Encoding]::GetEncoding(437);"
                    "$before=[Console]::OutputEncoding.CodePage;"
                    "$ErrorActionPreference='Stop';"
                    "try { & $env:FIX_SCRIPT -BinaryPath $env:FIX_EXE -Url $env:FIX_URL -Fast }"
                    "finally { if ([Console]::OutputEncoding.CodePage -ne $before) { throw 'console encoding leaked' } }")
                p=run(ps,"-NoLogo","-NoProfile","-NonInteractive","-Command",code,check=False,
                      extra={"FIX_SCRIPT":str(script),"FIX_EXE":str(exe),"FIX_URL":url})
                if p.returncode or b"Demo ready:" not in p.stdout:
                    raise RuntimeError("demo failed: "+(p.stdout+p.stderr)[-1800:].decode("utf-8","replace"))
                if git("rev-parse","HEAD")!=before or git("status","--porcelain"):
                    raise RuntimeError("demo changed the fixture repository")
                print("PASS: Unicode-only path, real PS live demo, console encoding restored, repo unchanged")
            finally:
                if server.poll() is None:server.terminate()
                try:server.wait(timeout=7)
                except subprocess.TimeoutExpired:server.kill();server.wait(timeout=7)
if __name__=="__main__":
    main()
