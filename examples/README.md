# Scripted demos

The live room demo needs the native binary and a shell (PowerShell on Windows), but no API keys, Python, Node, jq, or external network access. Open both terminals in the unpacked release directory. Replace the example repository path below with the absolute path to a Git repository you want to inspect. Its HEAD must contain at least one nonempty tracked UTF-8 text file. The demo inspects read-only **HEAD** evidence and working-tree diff (`evidence_working_diff`); no repository files are edited and no worktrees are created during the default demo. Keep the server running while invoking the demo in a second terminal.

| Terminal | Linux / macOS | Windows PowerShell 5.1 / 7+ |
| --- | --- | --- |
| 1: start the room | `./ai_room start "/path/to/your/repo"` | `.\ai_room.exe start "C:\path\to\your-repo"` |
| 2: run the demo | `./examples/live_demo.sh` | `.\examples\live_demo.ps1` |

To also test the machine-verified `--test-cmd` gate and per-card `git worktree` controls from the Web UI, start terminal 1 with an opt-in test command (for example, `./ai_room start "/path/to/your/repo" --test-cmd blood --frozen check --all-errors` or `.\ai_room.exe start "C:\path\to\your-repo" --test-cmd blood test`) and click **Create Worktree** / **Run Tests** on any active card. (Note: when `--test-cmd` is enabled, `solve_review` requires a passing `worktree_test` receipt, so run `live_demo` against a default room without `--test-cmd`.)

Open **http://127.0.0.1:8300/** before running terminal 2. Watch the chat, accepted review, budget, two independent blind plans, and active lease. Click **Approve Plan** on the blind card yourself. The live lease lasts 120 seconds; re-run the demo to see it again (cards receive fresh IDs).

Pass the binary path and MCP URL as the first two arguments, or set `AI_ROOM_BIN` and `AI_ROOM_URL`. For a different port, add `--port 8398` after the repository path in terminal 1, then use `./examples/live_demo.sh ./ai_room http://127.0.0.1:8398/mcp` or `.\examples\live_demo.ps1 .\ai_room.exe http://127.0.0.1:8398/mcp`. If the server uses `AI_ROOM_TOKEN`, export/set the same environment variable in terminal 2; the scripts inherit it. Append `--fast` (shell) or `-Fast` (PowerShell) to omit the brief animation pauses.

The scripts skip leased/unreadable/binary/empty tracked files, attach a verbatim line-1 citation when line 1 begins with a plain ASCII word (or submit `citations: []` otherwise), and populate full blind `plan_text` designs on the blind card. They stop on the first MCP error (for example, a wrong token or a race with another lease holder); use a fresh room database if you want to reset the demo.

The demo records simulated usage (1,550 tokens / $0.0042) in this room only; no provider is called or billed. If the room has a test gate, the scripts refuse before writing anything; use the isolated CSV replay below instead. It generates a handoff summary after acceptance. Run it with shared-token or loopback authentication because it uses several distinct agent identities. The script does not switch credentials for per-agent mode.

### Five-minute CSV repair: scripted replay, real evidence

Requires the built room binary, current Git and Python 3 (standard library only). On Windows use PowerShell 5.1 or 7+ and the `py -3` launcher or `python` on PATH.
No API keys, model installation, running server, or network beyond loopback.
From the extracted release archive root or the source checkout containing the built binary:

- Linux/macOS: `sh examples/walkthrough_csv/run_walkthrough.sh ./ai_room`
- Windows PowerShell: `.\examples\walkthrough_csv\run_walkthrough.ps1 .\ai_room.exe`

The replay starts a private temporary room on an ephemeral port, runs the broken
parser, and creates an isolated Git worktree. The first patch fixes `"12,5"` but
the reviewer rejects its treatment of empty cells as zero. The second patch must
pass both cases. The script checks the PASS receipt against the actual commit and configured command hash,
confirms main is unchanged, and prints the room's Markdown handoff before
removing the fixture. The worker and reviewer are scripted identities, not a
measurement of model quality; Git, verification and the HTTP tool calls are real.
Release CI runs this replay after extracting each platform archive; a successful run proves that particular packaged replay, not live provider connectivity.

For day-to-day automated pipelines, see [Operations and recovery](../docs/operations.md).
