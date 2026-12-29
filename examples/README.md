# Live multi-agent room demo

No API keys, Python, Node, jq, or network access are needed. Run from the root of a Git repository containing at least one nonempty tracked UTF-8 text file. The room reads evidence from **HEAD**; no agents or repository edits are actually performed. Keep the server running while invoking the demo in a second terminal.

| Terminal | Linux / macOS | Windows PowerShell 5.1 / 7+ |
| --- | --- | --- |
| 1: start the room | `./ai_room` | `.\ai_room.exe` |
| 2: run the demo | `./examples/live_demo.sh` | `.\examples\live_demo.ps1` |

Open **http://127.0.0.1:8300/** before running terminal 2. Watch the chat, accepted review, budget, two independent blind plans, and active lease. Click **Approve Plan** on the blind card yourself. The live lease lasts 120 seconds; re-run the demo to see it again (cards receive fresh IDs).

Pass the binary path and MCP URL as the first two arguments, or set `AI_ROOM_BIN` and `AI_ROOM_URL`. For a different port, start the server with `--port 8398`, then use `./examples/live_demo.sh ./ai_room http://127.0.0.1:8398/mcp` or `.\examples\live_demo.ps1 .\ai_room.exe http://127.0.0.1:8398/mcp`. If the server uses `AI_ROOM_TOKEN`, export/set the same environment variable in terminal 2; the scripts inherit it. Append `--fast` (shell) or `-Fast` (PowerShell) to omit the brief animation pauses.

The scripts skip leased/unreadable/binary/empty tracked files, attach a verbatim line-1 citation when line 1 begins with a plain ASCII word (or submit `citations: []` otherwise), and populate full blind `plan_text` designs on the blind card. They stop on the first MCP error (for example, a wrong token or a race with another lease holder); use a fresh room database if you want to reset the demo.
