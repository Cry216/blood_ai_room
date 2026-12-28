# Blood AI Room

Evidence-first multi-agent `/solve` & MCP orchestration hub written in [Blood](https://github.com/anomalyco/blood) (`v0.0.25`).

> **Status: `v0.1` Technical Prototype (Stage A0).**
> Proves native compilation, capability-sandboxed read-only Git inspection, interactive + headless-tested TUI, and guarded model-provider/budget contracts on Blood `0.0.25`. Multi-agent MCP hub, formal `pkg/verify` proofs, SQLite persistence, and live `/solve` workflows are planned in [ROADMAP.md](ROADMAP.md).

## What Works Today (`v0.1`)

- **Pinned Toolchain & Supply Chain:** Blood `0.0.25` pinned in `package.blood` and 9 BLAKE3-verified dependencies in `package.lock`.
- **Static Read-Only Sandbox (`caps`):** `package.blood` restricts capabilities to `[.Env, .Fs, .Stdio, .Tty]` — `.Process` and `.Net` are statically excluded by the Blood compiler. Inspected repositories are never modified and their code is never executed.
- **Read-Only Git Evidence Engine (`repo.blood`):** Reads `HEAD`, branch, commit summary, sorted `HEAD` tree file list, and UTF-8 blobs directly from the Git object store via `pkg/git`, with 1-based line numbers and citation anchors (`path:start-end@commit`). Rejects directories, binary NUL bytes, non-UTF-8 files, and unborn `HEAD`.
- **Native Interactive TUI (`screen.blood`):** Built on `pkg/tui` with repo/commit header, bounded-window file picker (`Tab`/`Enter` or `j`/`k`/arrows), scrollable 1-based line viewer (`d`/`u`/`PgDn`/`PgUp`), `q` quit, and ANSI/OSC terminal escape sanitization across content, filenames, and window titles.
- **Model Provider Contract & Budget Guards (`provider.blood`):** Blood `service ModelProvider` with deterministic zero-network stubs (`Stub`, `StubRaw`), `@derive(std.Json)` response decoding, multi-line verbatim citation verification against `HEAD`, and overflow-safe pre-call, dispatch-time, and post-call `BudgetPolicy`/`BudgetLedger` enforcement (calls, input/output/total tokens, micro-USD cost).
- **Portable Self-Contained Tests (20 tests):** Pure-Blood Git loose-object test fixtures (`fixture_tests.blood`) + headless TUI tests (`tui.TestApp`, `tui.lint_layout`, `tui.audit_focus`) — zero external repos, zero Python/JS, zero TTY required.

## Prerequisites

- **Blood `0.0.25`** (see [Blood install docs](https://github.com/anomalyco/blood#get-started)):
  - **Linux / macOS:** Clang 16+ and Blood `0.0.25` (`install.sh`).
  - **Windows 10/11 x86-64 (experimental in Blood `0.x`):** Clang 16+, `lld-link.exe` (e.g. `scoop install llvm`), Visual Studio C++ Build Tools, Windows SDK, and Blood `0.0.25` (`install.ps1 -Version 0.0.25`).

## Build, Test & Run

```sh
blood check --all-errors
blood lint
blood test --show-output
blood build ai_room.main -o ./ai_room
```

On Windows PowerShell:

```powershell
blood check --all-errors
blood lint
blood test --show-output
blood build ai_room.main -o .\ai_room.exe
```

### CLI Usage

```sh
# Read-only Git inspection + Stage 4 stub provider citation & budget check
./ai_room --inspect /path/to/local/git/repo [relative/file/path]

# Launch interactive TUI screen
./ai_room --tui /path/to/local/git/repo

# Show help
./ai_room --help
```

## Project Layout

| File | Responsibility |
|---|---|
| `package.blood`, `package.lock` | Pinned `toolchain: "0.0.25"`, `caps`, deps (`git`, `tui`), and BLAKE3 lockfile |
| `repo.blood`, `repo_tests.blood` | Atomic read-only `HEAD` tree/blob reader, 1-based line numbering, citation anchors |
| `screen.blood`, `screen_tests.blood` | `pkg/tui` interactive viewer, viewport windowing, terminal sanitization, headless `TestApp` tests |
| `provider.blood`, `provider_tests.blood` | `service ModelProvider`, JSON parsing, citation verification, `BudgetPolicy`/`BudgetLedger` |
| `fixture_tests.blood` | Pure-Blood deterministic Git repository generator for portable tests |
| `main.blood` | CLI entrypoint (`--inspect`, `--tui`, `--help`) |
| `ROADMAP.md` | Full Vector A architecture plan (Stages A0–A4) |
| `AGENTS.md` | Rules & Blood `0.0.25` workflow guide for coding agents (Devin / Antigravity) |

## Caveats (Pre-Alpha Blood)

- Blood is early pre-alpha with no backward compatibility before `1.0`.
- Blood's cryptography and TLS (`std.crypto`, `pkg/tls`) are unaudited — do not expose them directly to untrusted production networks.
- Windows support in Blood `0.x` is experimental (`blood rewrite` and `blood toolchain install` are POSIX-only; `pkg/bsqlite` uses exclusive file locking without multi-process shared WAL).
