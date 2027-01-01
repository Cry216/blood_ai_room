# Contributing to Blood AI Room

Thank you for contributing to **Blood AI Room**. Keep changes focused, verifiable, and aligned with the repository's security and Blood `0.0.25` invariants documented here and in [AGENTS.md](AGENTS.md).

## Prerequisites

- **Pinned Blood toolchain (`0.0.25`):** Declared in `package.blood` (`toolchain: "0.0.25"`) and BLAKE3-locked in `package.lock`. **Do not silently upgrade the Blood toolchain version** in unrelated PRs.
  - **Linux / macOS (SHA-256 verified):**
    ```sh
    tmp="$(mktemp -d)"
    curl -fsSL https://raw.githubusercontent.com/anomalyco/blood/v0.0.25/tools/install/install.sh -o "${tmp}/install.sh"
    sh "${tmp}/install.sh" --version 0.0.25
    rm -rf "${tmp}"
    export PATH="$HOME/.blood/bin:$PATH"
    blood --version
    ```
  - **Windows x86-64 (SHA-256 verified, PowerShell):**
    ```powershell
    Invoke-WebRequest -UseBasicParsing -Uri "https://raw.githubusercontent.com/anomalyco/blood/v0.0.25/tools/install/install.ps1" -OutFile "$env:TEMP\blood-install.ps1"
    pwsh -File "$env:TEMP\blood-install.ps1" -Version 0.0.25
    $env:PATH = "$env:LOCALAPPDATA\Programs\Blood\bin;$env:PATH"
    blood --version
    ```
- **Native compiler & linker:**
  - **Linux:** Clang 16+ (`clang --version`).
  - **macOS (Apple Silicon / arm64, macOS 15+):** Xcode Command Line Tools (`clang --version`).
  - **Windows:** Clang 16+, `lld-link.exe`, `LLVM-C.dll` (LLVM), MSVC Build Tools (C++ workload), and Windows 10/11 SDK.
- **Locked dependencies:** Run `blood pkg fetch` once after cloning to populate the local cache from `package.lock`.

Before writing or editing `.blood` code, read [AGENTS.md](AGENTS.md) for Blood `0.0.25` syntax traps and inspect real stdlib/package signatures offline with `blood guide`, `blood map`, and `blood show --docs <symbol>`.

## Mandatory Local Verification Gate

Run all four verification commands locally before opening or updating any Pull Request:

```sh
blood --frozen check --all-errors
blood lint
blood test --show-output
blood build ai_room.main -o ./ai_room
```

On Windows, build the native executable with:

```powershell
blood build ai_room.main -o .\ai_room.exe
```

All four commands must exit `0`:
- `blood --frozen check --all-errors` must succeed against the locked dependency graph.
- `blood lint` must report **`0 lint findings`**.
- `blood test --show-output` must pass with **`0` failed, skipped, or refused tests**. The historical v1.0.0 suite had 172 passing tests and 30 MCP tools. Run the entire current suite, including the new command-bound, usage and async regressions. Record the actual counts from the run rather than assuming the baseline count.
- Sanity-check the built binary with CLI smoke tests:
  ```sh
  ./ai_room --version
  ./ai_room --help
  ./ai_room --inspect . package.blood
  ./ai_room --mcp-config --port 8765
  ./ai_room --unknown-flag                                   # must exit with code 2
  ./ai_room --call http://example.com/mcp room_status "{}"  # must exit with code 2
  ```

## Hard Repository Invariants

Every change must preserve the invariants listed here and in [AGENTS.md](AGENTS.md):

1. **Narrow `std.sys.Process` capability boundary, zero wildcard binds, and zero direct `pkg/tls`:**
   - Read-only inspection, state-machine, storage, and web modules (`repo.blood`, `evidence.blood`, `working_diff.blood`, `symbol_anchor.blood`, `solve.blood`, `store.blood`, `web_ui.blood`) must never require `std.sys.Process`.
   - Direct subprocess execution (`std.sys.command` / `std.sys.run_bytes`) is strictly isolated to `worktree_runner.blood` and `agent_runner.blood` using direct argv (zero shell invocation) with strict input validation; `mcp_hub.blood`, `mcp_transport.blood`, `auto_orchestrator.blood`, `tui_orchestrator.blood`, and `main.blood` may only propagate `std.sys.Process` in `needs { ... }` for opt-in worktree, test and auto-solve dispatch. Locked phase helpers must omit the Process effect.
   - Keep `Mutex<McpHttpState>` free of subprocess execution and waits. Collect immutable requests under the lock and commit results after reacquiring it.
   - `AI_ROOM_AGENT_TOKENS` binds tool identities to individual bearer tokens. Shared `AI_ROOM_TOKEN` mode remains cooperative. Keep `script-src 'nonce-…'` in sync with the Web script tag on every response.
   - Never bind to `0.0.0.0` / `ANY_ADDR`, wire `pkg/tls` directly, or use `unsafe` or `innerHTML` anywhere in `ai_room.*`.
   - The HTTP-MCP server binds strictly to `127.0.0.1` with loopback `Host`/`Origin` DNS-rebinding guards, fail-closed `Redacted` Bearer token auth, and single-hop `ClientFetch` (refusing `3xx` redirects).
2. **Read-only evidence inspection:**
   - Evidence inspection (`repo.blood`, `evidence.blood`, `working_diff.blood`, `symbol_anchor.blood`) must remain strictly read-only against inspected Git repositories and must **never execute code** from inspected repositories.
3. **Windows `pkg/bsqlite` single-owner `LockFileEx` discipline:**
   - `pkg/bsqlite` acquires an exclusive `LockFileEx` lock on Windows and rejects multi-process shared WAL.
   - Never open two competing processes against the same `.db` file (e.g., never run `--mcp-stdio`, `--mcp-http`, or a second `--tui --db` against a database owned by `--hub-tui`). Route additional clients through the running loopback hub via Streamable HTTP, `--mcp-proxy`, or `--call`, and always release the linear `RoomStore` deterministically via `RoomStore.close`.
4. **Additive-only SQLite migrations:**
   - Migrations in `store.blood` (`v1` `0001_core_tables`, `v2` `0002_decisions_fts5`, `v3` `0003_solve_card_state`, `v4` `0004_room_messages`, `v5` `0005_worktrees_and_test_runs`, plus additive v6 test-command receipt columns, v7 usage coverage/attempt fences, and v8 `0008_card_target_and_debate_decision`) are verified with SHA-256 checksums.
   - **Never modify existing migrations or alter their checksums.** Preserve v1–v8; further schema evolution must be added strictly as a new version (`v9+`).
5. **Terminal escape sanitization:**
   - All untrusted text originating from inspected repositories, SQLite records, MCP payloads, or CLI arguments must be sanitized via `sanitize_terminal_label`, `safe_cli_output`, or `v.text_untrusted` before reaching terminal UI surfaces, OSC titles, stdout, or stderr.
6. **Portable tests and clean file hygiene:**
   - Keep all tests portable across Linux and Windows (`std.r#test.TempDir` and pure-Blood fixtures in `fixture_tests.blood`; no hardcoded `/tmp` paths or external repos).
   - Commit files as **UTF-8 without BOM** with **LF line endings** (`.gitattributes` enforces `* text=auto eol=lf`) and zero unintended ASCII control bytes.

## Pull Request Process

1. Branch from `main` using a descriptive branch name (e.g., `fix/...` or `feat/...`).
2. Keep PRs tightly scoped and document any protocol, CLI, or schema impact accurately.
3. Run the full local verification gate above and the offline [CSV replay](examples/README.md#five-minute-csv-repair-scripted-replay-real-evidence) with Git 2.28+ and Python 3. Confirm the **Ubuntu x86-64**, **Windows x86-64**, and **macOS arm64** CI checks pass on your PR.
4. Do not push directly to `main`.
