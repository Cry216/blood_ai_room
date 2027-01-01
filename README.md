# Blood AI Room

[![Blood 0.0.25](https://img.shields.io/badge/Blood-0.0.25-blue)](https://github.com/anomalyco/blood)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A local coordination room for AI coding agents on one Git repository. It keeps each
task in a scoped worktree, records test evidence tied to the tested commit and command,
and lets a separate reviewer inspect the result before you choose to merge. The core
is one native Blood executable with a Web UI, terminal UI and MCP server.

## Try it now (offline, no account)

- Take the matching **binary archive**, verify its SHA-256 and extract it completely; see [download checks](#1-download-and-check).
- With current Git and Python 3 installed, open a terminal in the extracted folder:
  - Linux/macOS: `sh examples/walkthrough_csv/run_walkthrough.sh ./ai_room`
  - Windows PowerShell: `.\examples\walkthrough_csv\run_walkthrough.ps1 .\ai_room.exe`
- This scripted local replay shows real Git worktree rework and test receipts, without model calls.
  To run your own agents afterward, see [Auto-solve](#auto-solve).

## 1. Download and check

Choose the archive that matches your machine. The candidate build targets below
are not a claim that every public release ships all five binaries.

| Machine | Archive suffix |
| --- | --- |
| Windows 10/11, Intel/AMD 64-bit | `-windows-x86_64.zip` |
| Linux, Intel/AMD 64-bit, glibc 2.34+ | `-linux-x86_64.tar.gz` |
| Linux, ARM64, glibc 2.34+ | `-linux-arm64.tar.gz` |
| macOS 15+, Apple Silicon | `-macos-arm64.tar.gz` |
| macOS 15+, Intel | `-macos-x86_64.tar.gz` |

**Version status:** this documents a v1.1.0 candidate, not a published release. In the RC2 review, GitHub's latest published release was v1.0.0.
Only use a candidate archive actually delivered to you with a matching checksum, or a
release asset explicitly attached to the intended version. Downloading v1.0.0 does not
give you the v1.1 fixes; hosted CI and native platform claims require results for the
exact downloaded artifact.

The delivered RC2 archive was exercised natively on Windows 11 x64 and Linux x64,
through QEMU on Linux ARM64, and statically only on the two cross-built Mac previews.
That historical evidence does not certify a later candidate or release.

Compare the full SHA-256 with the same filename in the corresponding
`SHA256SUMS.txt` or supplied `.sha256` receipt. Substitute the actual archive name:

- Windows PowerShell: `Get-FileHash -Algorithm SHA256 -LiteralPath '.\archive.zip'`
- Linux: `sha256sum archive.tar.gz`
- macOS: `shasum -a 256 archive.tar.gz`

Do not run an archive with a mismatched digest. Extract the entire archive into its
own folder. On Unix, use `chmod u+x ./ai_room` if extraction lost the execute bit.
From that folder run `./ai_room --version` (Linux/Mac) or
`.\ai_room.exe --version` (Windows).

The native room needs no Python, Node, Docker or cloud account of its own. A current Git installation
is needed for worktrees (see exact tested versions in acceptance evidence). Windows may need the [Microsoft Visual C++ v14 x64
runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist)
if VCRUNTIME140.dll is missing. There is no verified native Windows ARM64 package;
Linux musl distributions such as Alpine are not the glibc target.
For Mac chip selection, minimum OS and download trust, see [macOS startup](docs/macos.md).

A source ZIP is **not** the executable archive. If you downloaded source, select
the exact revision and follow [pinned Blood 0.0.25 build instructions](docs/operations.md#build-from-source)
before continuing. Do not compile just to try a ready binary archive.

## 2. What the offline replay verifies

Use the commands at the top of this README from the unpacked directory. On Windows,
the script supports PowerShell 5.1 or 7+ and finds `py -3` or Python on PATH.
No running room, model CLI, API key or external network is required.

Watch a broken CSV parser fail, an incomplete fix receive rework, and the corrected
worktree pass. The final handoff carries the actual tested Git commit and test-command
receipt. The worker and reviewer are **scripted**, not real models; Git, tests and
HTTP calls are real. The temporary fixture is separate from your projects. The replay
does not bill models or claim a quality/cost advantage over one agent.

## 3. Use it on your own project

### Auto-solve

You need a trusted Git repository with at least one commit, a clean target branch,
an installed/authenticated worker CLI, an independent reviewer CLI for a normal card,
and an installed test executable. Authenticate each CLI with its usual vendor
workflow and check its version (e.g. `claude --version`, `codex --version`).
A local version probe is not evidence of login, quota or network access.

Run the following from the unpacked binary folder, replacing the repo and test argv.
This example assumes a Python project using unittest, with Python 3 available.
`-B` avoids generating untracked bytecode in the worktree. For another project use
its actual trusted test command. Put `--test-cmd` last; all following arguments form
the direct command vector.

```sh
./ai_room start "/path/to/your/repo" --auto-worker claude --auto-reviewer codex --test-cmd python3 -B -m unittest
```

```powershell
.\ai_room.exe start "C:\path\to\your-repo" --auto-worker claude --auto-reviewer codex --test-cmd python -B -m unittest
```

Open the printed loopback Web URL (normally http://127.0.0.1:8300/).
Check the worker/reviewer status and test command. If a CLI is missing, install and
authenticate it or use the documented `--auto-worker-bin`/`--auto-reviewer-bin`
options, then restart with the same repo. Do not weaken the test gate to make a
failed check disappear.

1. Click **+ New /solve**, choose mode `normal` and ID `fix-csv`. Goal:
   “Parse 12,5 as 12.5, preserve empty values, and add regression tests.”
2. Choose the actual files permitted to change, for example `parser.py` and
   `test_parser.py` in a repository containing those files (1–32 exact
   repository-relative paths; add planned files explicitly). Do not guess your scope.
3. Click **Run Auto-Solve**. Automation invokes the configured local CLIs and tests.
   Check progress and any rework. With failed/missing dependencies, correct the
   cause and resume; don't duplicate the task. An accepted card is not merged.
4. Inspect the diff, reviewer result, test receipt and **PR Summary**. Check the
   current target branch and verification gate, then decide whether to use
   **Merge & Cleanup** for an eligible fast-forward. Diverged branches need explicit
   reconciliation; a passing integration preview is evidence, not a merge.
   A receipt only covers the recorded test and commit. See
   [merge and recovery guidance](docs/operations.md#run-review-and-merge).

To use the native terminal board, add `--tui` before `--test-cmd` at startup.
Press `n` on the /solve tab, type the goal and press Enter, then type each
repository-relative file path on its own Enter. Review scope with Up/Down, remove
the last path with Backspace on an empty field, and press Enter on the empty field
to create the normal card. Esc cancels. Then use Run Auto-Solve in the live Web UI.
The standalone `--tui <repo> --db <db>` mode is not an automatic agent runner.

### Other modes and trust

A plain `ai_room start <repo>` (no auto arguments) opens the room and manual MCP
tools; it does not launch agents. Manual MCP clients connect using **Copy MCP Config**
in the Web UI or `ai_room --mcp-config`; connecting a client does not configure its
CLI for automatic dispatch. See [client setup](docs/operations.md#connect-your-agents).
Choose `blind` only when independent plans and a human choice are useful;
`exact_solo` has no independent reviewer and is for fully machine-checkable tasks.
Debate is manual.

The hub binds to loopback. Default unauthenticated or shared-token use assumes
cooperative clients; different display names are not authenticated identities.
Use distinct per-agent bearer secrets for independently authenticated HTTP
identities, keep the operator credential private, and never put secrets in chat
or test argv. Worktrees and leases are not OS sandboxes. Real agents may access
host files, network and bill your provider according to their permissions.
Usage reports can be incomplete; a budget is not a guaranteed spend cap.
See [Security](SECURITY.md) and [Operations](docs/operations.md).

## More documentation

- [Operations and recovery](docs/operations.md): CLI/adapters, identity, manual MCP tools,
  all task modes, async progress, receipts, interrupted-run recovery, and formal verification.
- [Examples](examples/README.md): isolated CSV replay and scripted live-room demo.
- [Build from source](docs/operations.md#build-from-source), [Contributing](CONTRIBUTING.md),
  [Roadmap](ROADMAP.md), [Agent guide](AGENTS.md), [MIT License](LICENSE).
- [Releases](https://github.com/Cry216/blood_ai_room/releases) and
  [CI run history](https://github.com/Cry216/blood_ai_room/actions/workflows/ci.yml).
  Check the exact revision and artifact; don't infer current success from a badge.

![Historical v1.0.0 Web UI, not a candidate screenshot](docs/web-ui.png)

The screenshot illustrates the historical room at 0afa1ba, with a real Blood check
receipt and manually reported Codex usage (no price was reported), not a new
benchmark or native platform acceptance.
