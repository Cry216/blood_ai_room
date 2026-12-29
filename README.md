# Blood AI Room

Evidence-first `/solve` and MCP orchestration in native [Blood](https://github.com/anomalyco/blood), pinned to toolchain `0.0.25`.

> **v1.0 A4 prototype, pre-alpha.** Keep inspected Git repositories read-only. The loopback hub and TUI share one process and one SQLite `RoomStore`; Windows `bsqlite` uses exclusive `LockFileEx` and cannot share a database with a second process. Blood `0.x` and Windows support are experimental. Do not expose the hub to the internet or use the unaudited TLS stack for production keys.

## Build and verify

```sh
blood pkg lock
blood --frozen check --all-errors
blood lint
blood test --show-output
blood build ai_room.main -o ./ai_room
```

On Windows use `blood build ai_room.main -o .\ai_room.exe`. Prerequisites: Clang 16+, `lld-link.exe`, MSVC Build Tools, Windows SDK, Blood `0.0.25`. Dependencies are locked in `package.lock`.

## CLI

```text
ai_room --tui <repo_path>                                read-only Git viewer (A0)
ai_room --tui <repo_path> --db <db_path>                 local Orchestrator TUI
ai_room --hub-tui <db_path> <repo_path> [--port <PORT>]  single-owner TUI + HTTP MCP
ai_room --mcp-http <db_path> <repo_path> [--port <PORT>] standalone loopback hub
ai_room --mcp-stdio <db_path> <repo_path>                standalone stdio MCP (one owner)
ai_room --mcp-proxy <http://127.0.0.1:PORT/mcp>          stdio proxy for existing hub
ai_room --inspect <repo_path> [relative_path]            read-only HEAD evidence
ai_room --diff <repo_path> <base_rev> <head_rev>         read-only commit diff
ai_room --history <db_path> <query>                      FTS5 decision history
ai_room --record / --check-stale / --status / --solve-check
ai_room --help
```

Use `--help` for complete argument forms. Use an absolute `db_path` for MCP clients. Never start `--mcp-stdio`, `--mcp-http`, or a second local TUI against a database already owned by `--hub-tui`; use `--mcp-proxy` for additional clients instead. The hub listens only on `127.0.0.1` (default port `8300`); `--port 0` selects an ephemeral port but the interactive hub currently does not print the assigned port, so choose an explicit port for clients.

Set `AI_ROOM_TOKEN` in the hub's environment for Bearer authentication; clients must pass `Authorization: Bearer <token>`. The TUI displays only `auth=bearer` or `auth=none`, never the token. Without `AI_ROOM_TOKEN`, the endpoint is unauthenticated **on loopback only**. Host/Origin checks, body limits, and JSON content-type checks also apply.

For an HTTP MCP client, configure transport URL `http://127.0.0.1:8765/mcp` after starting `ai_room --hub-tui room.db /path/to/repo --port 8765`, and add the Bearer header if configured. For clients requiring stdio MCP, run `ai_room --mcp-proxy http://127.0.0.1:8765/mcp` as their command while the hub remains running; pass the same `AI_ROOM_TOKEN` to the proxy. Do not configure multiple direct `--mcp-stdio` processes against the same database on Windows.

## Orchestrator TUI

Keys: `1`–`4` select tabs, `j`/`k` select cards or files, `d`/`u` scroll, `v` toggles the selected card's read-only base-to-HEAD diff in Evidence, `/` enters history search, `r` refreshes, `q` quits. The tabs are `/solve` board, Evidence/diff, Leases & Budget, and History/decisions. The board shows mode/status, summaries and citations, supports confirmed blind-plan approval through the solve state machine, and checks citation staleness. History uses FTS5 with hostile queries handled safely. Source and Markdown views sanitize untrusted terminal data; binary/invalid files are not executed or rendered as raw terminal bytes. MCP POST updates wake and refresh the live TUI; quitting joins the server and releases the SQLite owner.

See [ROADMAP.md](ROADMAP.md) for architecture and stage boundaries; [AGENTS.md](AGENTS.md) for contributor invariants.
