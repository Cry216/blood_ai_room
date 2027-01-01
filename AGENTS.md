# AGENTS.md — Blood AI Room (Blood `0.0.25`)

Instructions for all coding agents (Devin, Antigravity, Claude, Codex, Gemini) working in this repository.

## 1. Environment Bootstrap (Mandatory Before Editing)

Never guess Blood syntax from memory — Blood is early pre-alpha and changes rapidly between releases.

- **Pinned toolchain:** `0.0.25` (declared in `package.blood` and locked in `package.lock`).
- **Linux / macOS install (e.g. Devin container):**
  ```sh
  tmp="$(mktemp -d)"
  curl -fsSL https://raw.githubusercontent.com/anomalyco/blood/v0.0.25/tools/install/install.sh -o "${tmp}/install.sh"
  sh "${tmp}/install.sh" --version 0.0.25
  rm -rf "${tmp}"
  export PATH="$HOME/.blood/bin:$PATH"
  blood --version
  ```
- **Windows install:** download and run `tools/install/install.ps1 -Version 0.0.25` from `anomalyco/blood`, with Clang 16+, `lld-link.exe`, MSVC Build Tools, and Windows SDK installed.
- **Inspect real APIs offline before writing code:**
  - `blood guide` / `blood guide std` / `blood guide effects` / `blood guide concurrency` / `blood guide traps`
  - `blood map --sig 'git.*'` / `blood map --sig 'tui.*'` / `blood map --sig 'verify.*'`
  - `blood show --docs <symbol>`
  - Installed skill file: `~/.blood/toolchains/v0.0.25/share/skill/SKILL.md` (Linux/macOS) or `%LOCALAPPDATA%\Programs\Blood\share\blood\skill\SKILL.md` (Windows).

## 2. Blood `0.0.25` Syntax Rules (High-Frequency Traps)

- No `let mut` — `let x = ...` is mutable by default; write `mut` on function params and call sites (`f(mut x)`).
- No imports — use qualified paths (`std.text.join`, `git.open`, `tui.TestApp`); `@prelude` (`Vec`, `Option`, `Result`, `Map`, `Set`, `Ordering`, `Shared`, `Mutex`, `Atomic`) resolves bare.
- No `/* */` block comments (`//` and `///` only). No `+` on `str` (use `"$a$b"` or `std.bytes.Bytes`). No `as` casts (use `.to_u64()`).
- Always mark exported items `pub` and package-private helpers `priv` (bare/unused public helpers trigger `lint[unwired_export]`).
- `catch` arms do not accept `e: Type =>`; match specific error structs/enums (`std.sys.IoError { path, kind } => ...`) and leave `e => ...` only for a single remaining error type.
- Avoid `catch { _ => () }` (`lint[EmptyCatchSwallow]`).
- `std.os.args()[0]` is the **first CLI argument**, not the executable name.
- Check `[i]` bounds or use `.get_view(i)` — out-of-bounds `[i]` traps and kills the entire process (code `101`, skipping `defer`).

## 3. Project Invariants (Do Not Violate)

1. **Read-Only Evidence Safety & Narrow Capability Boundary:** Read-only code inspection, state-machine, storage, and web modules (`repo.blood`, `evidence.blood`, `working_diff.blood`, `symbol_anchor.blood`, `solve.blood`, `store.blood`, `web_ui.blood`) must never require `std.sys.Process`, execute code from inspected repositories, or mutate them. `worktree_runner.blood` and `agent_runner.blood` are the **only** modules permitted to invoke `std.sys.command` / `std.sys.run_bytes` — strictly via direct argv (zero shell invocation) with strict input validation for opt-in per-card Git, test and agent CLI operations; `mcp_hub.blood`, `mcp_transport.blood`, `auto_orchestrator.blood`, `tui_orchestrator.blood`, and `main.blood` may only propagate `std.sys.Process` in `needs { ... }` for tool dispatch and must never spawn subprocesses directly. Never bind `0.0.0.0` / `ANY_ADDR`, wire `pkg/tls` directly, or use `unsafe` / `innerHTML` anywhere in `ai_room.*`.
   - **`store.blood` `v5` worktree invariant:** `update_card_worktree_status` does not check active-branch duplicates — use it only for `"merged"` / `"cleaned"` transitions, and always use `upsert_card_worktree` when activating (`status: "active"`).
   - Never hold `Mutex<McpHttpState>` during a process call or sleep. Locked helpers must omit `std.sys.Process` from their effect requirements.
   - `AI_ROOM_AGENT_TOKENS` binds each HTTP bearer to one agent. Keep `AI_ROOM_TOKEN` and unauthenticated loopback modes cooperative. Keep the token map out of child environments. Ollama may advise only.
   - Store migrations are additive; preserve v1–v8 (v6 command-bound receipts; v7 usage coverage and attempt fences; v8 card target branch and debate decision). A configured test gate requires both matching tested commit and test-command hash. Do not treat missing usage as a reported zero.
   - Durable auto-attempt guards and lease revalidation fence interrupted/stale results. Do not bypass them; see [operations](docs/operations.md).
   - Each Web response must use a fresh random script nonce. Match the script tag to `script-src 'nonce-…'` and render user text via DOM text nodes.
2. **Untrusted Input Sanitization:** Every string coming from an inspected Git repository (`repo_name`, `branch`, `path`, file contents) must be sanitized before reaching terminal labels, OSC titles, or raw UI surfaces (`v.text_untrusted` / `terminal.push_sanitized`).
3. **Budget Accounting Integrity:** Call counters must be charged on dispatch (before transport/parse errors can early-return) and arithmetic must be overflow-safe.
4. **Windows Compatibility:**
   - Never assume multi-process shared WAL in `pkg/bsqlite` (Windows uses exclusive `LockFileEx`). Use a single process owner for the database (Stage A2/A3).
   - Keep tests 100% portable across Windows and Linux (no hardcoded `/tmp` paths — use `std.r#test.TempDir`; no external repo paths).
5. **No Unaudited Production TLS:** Never wire `pkg/tls` / `std.crypto` to untrusted public networks or production API keys directly; loopback `127.0.0.1` or an external audited TLS proxy is required.
6. **100% Blood Core Logic:** Executable logic belongs in `.blood` files, not Python/JS wrappers.

## 4. Mandatory Verification Gate (Run After Every Edit)

```sh
blood --frozen check --all-errors
blood lint
blood test --show-output
blood build ai_room.main -o ./ai_room
```

The historical v1.0.0 baseline had 30 MCP tools and 172 passing tests. Run the current entire suite, including new regression cases. All four commands must exit `0` with `0 lint findings` and `0` failed/skipped/refused tests before committing or opening a PR. See `ROADMAP.md` and `CONTRIBUTING.md` for milestone scope and invariants.
