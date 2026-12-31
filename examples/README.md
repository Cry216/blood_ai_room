# Live multi-agent room demo (`v1.0.0`)

No API keys, Python, Node, jq, or network access are needed. Run from the root of a Git repository containing at least one nonempty tracked UTF-8 text file. The demo inspects read-only **HEAD** evidence and working-tree diff (`evidence_working_diff`); no repository files are edited and no worktrees are created during the default demo. Keep the server running while invoking the demo in a second terminal.

| Terminal | Linux / macOS | Windows PowerShell 5.1 / 7+ |
| --- | --- | --- |
| 1: start the room | `./ai_room` | `.\ai_room.exe` |
| 2: run the demo | `./examples/live_demo.sh` | `.\examples\live_demo.ps1` |

To also test the `v1.0.0` machine-verified `--test-cmd` gate and per-card `git worktree` controls from the Web UI, start terminal 1 with an opt-in test command (for example, `./ai_room --test-cmd blood --frozen check --all-errors` or `.\ai_room.exe --test-cmd blood test`) and click **Create Worktree** / **Run Tests** on any active card. (Note: when `--test-cmd` is enabled, `solve_review` requires a passing `worktree_test` receipt, so run `live_demo` against a default room without `--test-cmd`.)

Open **http://127.0.0.1:8300/** before running terminal 2. Watch the chat, accepted review, budget, two independent blind plans, and active lease. Click **Approve Plan** on the blind card yourself. The live lease lasts 120 seconds; re-run the demo to see it again (cards receive fresh IDs).

Pass the binary path and MCP URL as the first two arguments, or set `AI_ROOM_BIN` and `AI_ROOM_URL`. For a different port, start the server with `--port 8398`, then use `./examples/live_demo.sh ./ai_room http://127.0.0.1:8398/mcp` or `.\examples\live_demo.ps1 .\ai_room.exe http://127.0.0.1:8398/mcp`. If the server uses `AI_ROOM_TOKEN`, export/set the same environment variable in terminal 2; the scripts inherit it. Append `--fast` (shell) or `-Fast` (PowerShell) to omit the brief animation pauses.

The scripts skip leased/unreadable/binary/empty tracked files, attach a verbatim line-1 citation when line 1 begins with a plain ASCII word (or submit `citations: []` otherwise), and populate full blind `plan_text` designs on the blind card. They stop on the first MCP error (for example, a wrong token or a race with another lease holder); use a fresh room database if you want to reset the demo.

The demo simulates agent calls and reported usage. It generates a handoff summary after acceptance. Run it with shared-token or loopback authentication because it uses several distinct agent identities. The script does not switch credentials for per-agent mode.
