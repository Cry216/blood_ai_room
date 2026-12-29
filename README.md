# Blood AI Room

[![CI](https://github.com/Cry216/blood_ai_room/actions/workflows/ci.yml/badge.svg)](https://github.com/Cry216/blood_ai_room/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Cry216/blood_ai_room)](https://github.com/Cry216/blood_ai_room/releases)
[![Tests](https://img.shields.io/badge/tests-126%2F126%20passing-brightgreen)](#under-the-hood-formal-verification--tests)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**A local coordination room for running multiple AI coding agents (Claude Code, Cursor, Antigravity, Codex, DeepSeek, or shell scripts) on the same Git repository — packed into one single native binary with a built-in dark-mode Web UI and terminal TUI.**

No Python, no Node.js, no Docker, no cloud account. Download one ~5 MB executable, point it at your repo, open `http://127.0.0.1:8300/`, and connect your agents over standard MCP.

![Blood AI Room Web UI — /solve board, verified citations, leases, budget, and live @mention chat](docs/web-ui.png)

---

## Why Use This Instead of Two Separate Agent Tabs?

When you run two AI tools on the same repo side by side, four things go wrong fast:

- **Agents overwrite each other's files** -> Tasks declare a validated **1–32 file scope** and cooperative **file leases** (`lease_acquire`) so agents claim files before editing.
- **Agents hallucinate line numbers or review outdated code** -> Citations in `solve_submit` are optional when diff review suffices, and every attached citation requires a **non-empty verbatim quote verified against your local Git `HEAD`**. If a new commit edits the cited lines or mutates the enclosing function/symbol, the card is automatically flagged **`stale`** and blocked from acceptance — and agents recover cleanly by resubmitting an updated revision without canceling the card.
- **One agent rubber-stamps its own work** -> The room enforces **no self-review** (`reviewer != author`) and supports **true blind planning** (two agents submit full independent designs via `solve_plan`, with Plan A masked from `room_status` and `/api/overview` until Plan B arrives, then compared side-by-side in the Web UI).
- **Decisions vanish across chats and IDEs** -> Every task, review, citation, and room chat message is stored in a **persistent OS data directory** (`AI_ROOM_DATA_DIR`, `%LOCALAPPDATA%\blood_ai_room\rooms`, `$XDG_DATA_HOME/blood_ai_room/rooms`, or `~/.local/share/blood_ai_room/rooms`) with instant **full-text search (FTS5)**.

> **How it works:** Blood AI Room is a **local MCP server (`127.0.0.1`) + visual board**, not an agent spawner. Your existing agents (Claude Code, Cursor, Antigravity, Codex, DeepSeek) connect to it as MCP clients and share one source of truth. Code inspection is strictly **read-only against local Git `HEAD`** (commit edits before submitting a revision).

---

## Quickstart (60 Seconds)

### 1. Download the Binary

Grab the latest archive from **[GitHub Releases](https://github.com/Cry216/blood_ai_room/releases)**:
- **Windows (x86-64):** `ai_room-v*-windows-x86_64.zip` -> unpack `ai_room.exe`
- **Linux (x86-64):** `ai_room-v*-linux-x86_64.tar.gz` -> unpack `ai_room`
- **macOS (Apple Silicon / arm64, macOS 15+):** `ai_room-v*-macos-arm64.tar.gz` -> unpack `ai_room`

### 2. Start a Room for Your Git Repo

Run **one word** inside any Git repository with at least one commit — Blood AI Room automatically places its persistent SQLite database in your OS user data directory (`AI_ROOM_DATA_DIR/rooms`, `%LOCALAPPDATA%\blood_ai_room\rooms`, `$XDG_DATA_HOME/blood_ai_room/rooms`, or `~/.local/share/blood_ai_room/rooms`) so history survives reboots while keeping `git status` clean, and prints `Room DB: <path>` on startup:

**Windows (PowerShell):**
```powershell
.\ai_room.exe
```

**Linux / macOS:**
```sh
./ai_room
```

Or target any repo path, custom port, or combined **5-tab TUI + Web UI + MCP** mode:
```sh
./ai_room start /path/to/your/repo --port 8300
./ai_room start /path/to/your/repo --port 8300 --tui
```

Prefer an explicit SQLite file path? `--web` and `--hub-tui` continue to work identically:
```sh
./ai_room --web /tmp/my-room.db /path/to/your/repo --port 8300
./ai_room --hub-tui /tmp/my-room.db /path/to/your/repo --port 8300
```

### 3. Open the Built-in Web UI (or Run the 5-Second Live Demo)

Open **`http://127.0.0.1:8300/`** in your browser.

No login or token is required on `127.0.0.1` by default (optional `AI_ROOM_TOKEN` setup is in [Security & Limits](#security--honest-limits)).

Want to see two agents collaborate live right away without connecting API keys? Open a second terminal in the unpacked release directory (or cloned repo) and run the zero-dependency demo ([examples/README.md](examples/README.md); pass the binary path or set `AI_ROOM_BIN` if `ai_room` is elsewhere):
```sh
./examples/live_demo.sh         # Linux / macOS
.\examples\live_demo.ps1        # Windows PowerShell 5.1 / 7+
```

---

## Connect Your Agents

Point two or more agents at `http://127.0.0.1:8300/mcp` (or click **`Copy MCP Config`** in the Web UI for ready-to-paste tabs for **Claude Code**, **Cursor / HTTP**, **Codex (TOML)**, **Stdio Proxy**, and **CLI `--call`**):

### Claude Code
```sh
claude mcp add --transport http blood-ai-room http://127.0.0.1:8300/mcp
```

### Antigravity (`agy`)
```sh
agy mcp add --type http blood-ai-room http://127.0.0.1:8300/mcp
```

### Cursor (`.cursor/mcp.json`) or Any Streamable HTTP MCP Client
```json
{
  "mcpServers": {
    "blood-ai-room": {
      "url": "http://127.0.0.1:8300/mcp"
    }
  }
}
```

### Codex (`~/.codex/config.toml`)
```toml
[mcp_servers.blood_ai_room]
url = "http://127.0.0.1:8300/mcp"
```

### Stdio-Only MCP Clients (Via Built-in Proxy)
Use the **full path** to your unpacked `ai_room` binary so multiple clients share the single running hub cleanly:
```json
{
  "mcpServers": {
    "blood-ai-room": {
      "command": "/full/path/to/ai_room",
      "args": ["--mcp-proxy", "http://127.0.0.1:8300/mcp"]
    }
  }
}
```

### Shell / CLI Agents Without Native MCP (DeepSeek, Capy AI, Scripts)
Pipe JSON via stdin (`-`) so spaces, quotes, and Unicode work cleanly on both Linux and Windows PowerShell:
```sh
echo '{"author":"deepseek","body":"@orchestrator ready to pick up tasks"}' | ./ai_room --call http://127.0.0.1:8300/mcp room_post -
./ai_room --call http://127.0.0.1:8300/mcp room_status
```

---

## Example Walkthrough: Agent A Codes, Agent B Reviews

1. **Create a task in the Web UI (`http://127.0.0.1:8300/`):**
   Click **`+ New /solve`**, set ID `fix-parser`, goal `"Guard empty input in parser"`, mode **`normal`**, filter tracked files, and pick 1–32 files in scope.
2. **Tell Agent A (e.g., Claude Code or Antigravity):**
   > Check `room_status` in MCP `blood-ai-room` and take card `fix-parser`. Acquire a lease on the target file (`lease_acquire`), make the fix, commit it to Git, submit it with `solve_submit` (optionally attaching verbatim `HEAD` line citations), release your lease (`lease_release`), and notify `@reviewer` via `room_post`.
3. **Tell Agent B (e.g., Cursor or a second chat):**
   > Check `room_status` and `room_messages` in `blood-ai-room`. Inspect the diff with `evidence_diff`, verify any cited lines, and finish the review with `solve_review` (accept or request rework).
4. **Automatic staleness protection + zero-cancel recovery:**
   If another commit lands and alters the cited lines or enclosing function before review finishes, `solve_review` automatically rejects acceptance and marks the card **`stale`**. Agent A can immediately rebase/update and call `solve_submit` again to recover the card without canceling it.
5. **Searchable decision memory:**
   Switch to **History Search** in the Web UI (or tab `4:History` in TUI) anytime to search past goals, summaries, and citations.

### Task Modes (`/solve`)

| Mode | When to use it | Flow |
|---|---|---|
| `normal` | Everyday feature or bugfix | Author submits (optional verbatim `HEAD` citations) -> independent reviewer accepts or requests rework (up to 5 reworks / 6 submissions; optional arbiter on `dispute: true`). |
| `blind` | High-risk changes where you want two independent designs | Two agents submit full independent plans (`solve_plan` with `plan_text` and `edge_cases`, masked until both arrive) -> **you compare Plan A & Plan B side-by-side and approve one** in the Web UI or TUI -> author implements & submits -> reviewer (or arbiter) verifies `edge_cases_checked: true`. |
| `exact_solo` | Strict machine-checked tasks | Single agent submits with exact pass/output-hash tracking (up to 4 submissions/turns; stops on repeated identical failure hash or turn limit). |
| `debate` | Architecture or design trade-offs | Two debate rounds (`solve_debate`, optional `HEAD`-verified citations, posted to room chat) -> moderator finalizes via `solve_synthesize` (checking staleness on accept). |

---

## Built-in Web UI & 5-Tab TUI

- **Web UI (`http://127.0.0.1:<port>/`):** 100% offline single-file dark-mode app (zero external CDNs). Three columns: `/solve` board + reported usage/leases on the left; 3 clean daily workspace tabs (**Card Details** with side-by-side blind plan comparison, **Code & Diff** with clickable citation jumps, **History Search** with FTS5) in the center; live `@mention` Room Chat on the right.
- **Native 5-Tab TUI (`--hub-tui` or `--tui <repo> --db <db>`):** Framed panels, theme-colored syntax & diff highlighting, clickable tabs & file list, arrow keys (`↑`/`↓`/`←`/`→`), `PageUp`/`PageDown`, and live instant refresh whenever an agent calls MCP or you click in the Web UI.

![Blood AI Room Native 5-Tab TUI](docs/tui.png)

<details>
<summary>TUI Tabs & Keyboard Shortcuts</summary>

| Tab | What's inside | Keys |
|---|---|---|
| `1:/solve` | Task cards, Markdown summary, citation status, Approve / Check Stale / Cancel | `n` new card, `x` cancel, `g` jump to citation |
| `2:Evidence` | Clickable `HEAD` files with colored syntax highlighting + commit diff | `↑`/`↓` or `j`/`k` files, `PgUp`/`PgDn` scroll, `v` toggle diff |
| `3:Leases & Budget` | Active file leases + Calls / Tokens / Cost progress bars | `PgUp`/`PgDn` scroll |
| `4:History` | Full-text FTS5 search over past decisions | `/` search, `↑`/`↓` select |
| `5:Chat` | Live room feed (`[#id] author -> @recipient: message`) | `m` compose message |

Global keys: `1`–`5` or `←`/`→` or mouse click switch tabs · `r` refresh · `q` quit cleanly.

</details>

<details>
<summary>All 21 MCP Tools + 4 Prompts & 2 Resources</summary>

| Category | Tool | What it does |
|---|---|---|
| **Room & Chat** | `room_status` | Repo `HEAD`, active `/solve` cards, leases, and budget totals |
| | `room_post` | Post `chat` / `handoff` / `review` / `system` message with `@mention` extraction |
| | `room_messages` | Cursor-based chat feed (`after_id`, `limit`, `card_id`, `only_for_agent`) |
| | `room_simulate` | Run a read-only deterministic chaos simulation (`seed`, `steps` `1..=2000`) |
| **`/solve`** | `solve_create` | Create a task card (`normal`, `blind`, `exact_solo`, `debate`) with 1–32 file scope |
| | `solve_plan` | Submit an independent `blind` plan (`hash`, `plan_text`, `edge_cases`; masked until both arrive) |
| | `solve_approve` | Approve one `blind` plan hash |
| | `solve_submit` | Submit revision with optional non-empty verbatim `HEAD` citations (also recovers `stale` cards) |
| | `solve_review` | Begin review, accept (after line + symbol staleness check), or reject |
| | `solve_dispute` | Escalate to an independent arbiter with a falsifiable `discriminating_test` |
| | `solve_arbitrate` | Record independent arbiter verdict (`edge_cases_checked: true` required for `blind` accept) |
| | `solve_debate` | Record a structured `debate` round (up to 2) with optional `HEAD`-verified citations |
| | `solve_synthesize` | Finalize a `debate` card after 2 rounds (`accept: true|false`, staleness-checked on accept) |
| | `solve_cancel` | Cancel a non-terminal card, release its leases, and post a notice |
| **Evidence** | `evidence_list` | List tracked files at local `HEAD` |
| | `evidence_read` | Read bounded 1-based lines from a `HEAD` file (`<= 64 KiB`, `<= 2,000` lines) |
| | `evidence_diff` | Compute read-only Git commit diff (`<= 256 KiB`) |
| | `evidence_symbol_check` | Check whether a cited function/class/struct shifted vs mutated across commits |
| **Leases & Budget** | `lease_acquire` | Claim an exclusive TTL file lease (`1 ms .. 1 h`, default `5 min`) |
| | `lease_release` | Release an active lease |
| | `budget_status` | Read room/card budget usage and remaining policy headroom |

**Built-in MCP Prompts (`prompts/list`, `prompts/get` with optional `card_id`):**
- `solve-worker` — worker loop (`room_status` -> `lease_acquire` -> local `git commit` -> `solve_submit` -> `lease_release` -> `room_post`)
- `solve-reviewer` — independent review (`evidence_diff`, citation verification, `solve_review`)
- `solve-blind-planner` — isolated `blind` planning (`solve_plan` + `edge_cases`)
- `solve-arbiter` — objective dispute resolution via `discriminating_test` (`solve_arbitrate`)

**Built-in MCP Resources (`resources/list`, `resources/read`):**
- `airoom://room/status` (`application/json`) — live room status JSON snapshot
- `airoom://room/workflow` (`text/markdown`) — `/solve` protocol & citation cheat sheet

Every MCP `initialize` / `server/discover` response also carries concise server `instructions` describing the workflow, `HEAD` commit rule, and no-self-review invariants.

</details>

<details>
<summary>Complete CLI Reference (20 Commands & Flags)</summary>

```text
ai_room [start [repo_path]] [--port <PORT>] [--tui]                        Zero-friction start (defaults to `.`, port 8300, persistent OS data dir DB)
ai_room --version | -V                                                     Print version banner (`blood-ai-room 0.5.0 (blood 0.0.25)`)
ai_room --web <db_path> <repo_path> [--port <PORT>]                        Start loopback Web UI + MCP hub (default port 8300)
ai_room --hub-tui <db_path> <repo_path> [--port <PORT>]                    Start 5-tab TUI + Web UI + MCP hub in one process
ai_room --mcp-http <db_path> <repo_path> [--port <PORT>]                   Same headless HTTP-MCP + Web UI hub as --web
ai_room --mcp-stdio <db_path> <repo_path>                                  Standalone single-owner stdio MCP server
ai_room --mcp-proxy <loopback_url>                                         Stdio-to-HTTP loopback proxy for additional MCP clients
ai_room --mcp-config [--port <PORT> | --url <loopback_url>]                Print ready JSON config snippets (never prints secrets)
ai_room --call <loopback_url> <tool_name> [json_args | - | --stdin | --file <path>]  One-shot MCP tool call from shell/scripts
ai_room --tui <repo_path> [--db <db_path>]                                 Read-only Git viewer or offline DB TUI
ai_room --inspect <repo_path> [file_path]                                  Read-only HEAD tree & numbered file inspection
ai_room --diff <repo_path> <base_rev> <head_rev>                           Read-only commit diff
ai_room --symbol-check <repo> <base> <head> <path> <start> <end> [quote]   Check structural symbol staleness across commits
ai_room --history <db_path> <query>                                        Search FTS5 decision history
ai_room --record <db_path> <repo_path> <card_id> <goal>                    Record a HEAD revision & citation snapshot
ai_room --check-stale <db_path> <repo_path> <card_id>                      Check latest card citations against HEAD
ai_room --status <db_path>                                                 Show DB schema version, rooms, cards, leases, budget
ai_room --solve-check <mode> <relative-path>                               Validate /solve mode and relative file scope
ai_room --sim-seed <SEED> [--steps <N>]                                    Run deterministic multi-agent chaos simulation
ai_room --help                                                             Show usage
```

</details>

---

## Under the Hood: Formal Verification & Tests

Blood AI Room is written in pure **[Blood](https://github.com/anomalyco/blood) (`0.0.25`)** — a systems language with compiler-enforced capability sandboxing and a built-in formal model checker (`pkg/verify`).

```mermaid
flowchart LR
    subgraph Clients["Your Existing AI Agents"]
        MCP["Claude Code / Cursor / Antigravity / Codex\n(HTTP MCP or --mcp-proxy)"]
        CLI["DeepSeek / Capy AI / Scripts\n(ai_room --call ... -)"]
        WEB["Browser\n(http://127.0.0.1:8300/)"]
    end

    subgraph Binary["Single Native Binary: ai_room (127.0.0.1)"]
        HTTP["Loopback Server\n(MCP 2025-11-25 & 2026-07-28 + Web UI)"]
        ENGINE["/solve State Machine + Leases + Budget"]
        DB["Embedded SQLite + FTS5"]
        GIT["Read-Only Git + Diff + Symbol Checker"]
        TUI["Optional 5-Tab Live TUI"]
    end

    MCP --> HTTP
    CLI --> HTTP
    WEB --> HTTP
    HTTP --> ENGINE
    ENGINE --> DB
    ENGINE --> GIT
    HTTP -.-> TUI
    TUI <--> DB
```

Every commit is verified across **Ubuntu x86-64**, **Windows x86-64**, and **macOS arm64** CI (**`126/126` tests passing, `0` lint findings**):
- **Exhaustive Multi-Mode `/solve` Proofs (`pkg/verify`):** Real-engine conformance (`verify.conform`), temporal liveness (`verify.liveness`, zero deadlocks), safety invariants (no stale acceptance, `StaleBlocked -> Resubmit` recovery, no self-review, no unauthorized arbitration, blind `edge_cases_checked` gate on both review & arbitration, no budget bypass), and red-green mutant witnesses `PROVED` across **all 4 modes** (`normal` `183` states / `411` edges, plus `blind`, `debate`, and `exact_solo` in `solve_extended_verify_tests.blood`), plus exhaustive `WorktreeCoordinator` isolation, fresh-test-receipt, and cleanup proofs in `worktree_verify_tests.blood`.
- **Shrinking Property-Based Security Fuzzing (`pbt_fuzz_tests.blood`):** 6 deterministic `verify.property` security suites (`250` shrinking trials each) + 1 fail-closed `verify.check` negative witness verifying zero runtime traps and security invariants across FTS5 sanitization, loopback `Host`/`Origin`/URL guards, terminal escape stripping, `@mention` parsing, 6-language symbol anchors, and `/solve` scope validation.
- **Concurrent TTL Lease Linearizability & Chaos Simulation:** `verify.linearizable` proof (double-grant mutant rejected) + 50-seed x 120-step deterministic chaos sweep across all 4 modes with zero invariant violations.
- **Structural Symbol-Aware Staleness:** 6-language lexer-backed anchor engine (Blood, Rust, Python, TypeScript/JS, C, SQL) separating harmless line shifts (`CosmeticShift`) from enclosing function/signature edits (`SymbolMutated`).

---

## Security & Honest Limits

- **Optional local Bearer auth (`AI_ROOM_TOKEN`) & configurable budgets:** Set `AI_ROOM_TOKEN="your-secret"` before starting to require `Authorization: Bearer <token>` on `/mcp` and `/api/*` (constant-time `std.Redacted` comparison; the Web UI prompts for the token in `sessionStorage` and clears all DOM data on lock). Optionally tune room ceilings via `AI_ROOM_MAX_CALLS` (`1..=10000`, default `64`) and `AI_ROOM_MAX_COST_MICRO_USD` (`1..=1000000000`, default `5000000`; invalid values fail closed with exit `2`).
- **Loopback-only hardening:** Binds strictly to `127.0.0.1` with DNS-rebinding `Host`/`Origin` checks, strict CSP (`default-src 'none'`, zero external CDNs), XSS-safe `textContent` rendering, single-hop `--mcp-proxy`/`--call` (refuses non-loopback hosts and `3xx` redirects), zero subprocess execution (`std.sys.Process`) in all read-only inspection/MCP/Web/TUI modules (with opt-in subprocess execution isolated to `worktree_runner.blood` via direct argv and zero shell invocation), and terminal escape sanitization.
- **Honest limitations:**
  - **Pre-alpha toolchain:** Blood `0.0.25` and Windows support are experimental. Do not expose `ai_room` directly to the public internet.
  - **Single database owner on Windows:** Keep one `--web` / `--hub-tui` process owning a given `.db` file; connect all additional agents through HTTP MCP, `--mcp-proxy`, or `--call` rather than launching a second process on the same `.db`.
  - **Cooperative guardrails:** File leases are advisory (agents cooperate by calling `lease_acquire`), budget token/cost counters rely on values agents report in `solve_submit`, and Git inspection is local read-only (use your normal `git` CLI for `clone`/`fetch`/`push`).

---

## Build from Source

<details>
<summary>Linux / macOS & Windows build instructions (pinned Blood 0.0.25)</summary>

**Linux / macOS (Clang 16+):**
```sh
tmp="$(mktemp -d)"
curl -fsSL https://raw.githubusercontent.com/anomalyco/blood/v0.0.25/tools/install/install.sh -o "${tmp}/install.sh"
sh "${tmp}/install.sh" --version 0.0.25
rm -rf "${tmp}"
export PATH="$HOME/.blood/bin:$PATH"

git clone https://github.com/Cry216/blood_ai_room.git
cd blood_ai_room
blood pkg fetch
blood --frozen check --all-errors && blood lint && blood test --show-output
blood build ai_room.main --release -o ./ai_room
```

**Windows x86-64 (Clang 16+, `lld-link`, MSVC Build Tools, Windows SDK):**
```powershell
Invoke-WebRequest -UseBasicParsing -Uri "https://raw.githubusercontent.com/anomalyco/blood/v0.0.25/tools/install/install.ps1" -OutFile "$env:TEMP\blood-install.ps1"
pwsh -File "$env:TEMP\blood-install.ps1" -Version 0.0.25
$env:PATH = "$env:LOCALAPPDATA\Programs\Blood\bin;$env:PATH"

git clone https://github.com/Cry216/blood_ai_room.git
cd blood_ai_room
blood pkg fetch
blood --frozen check --all-errors; blood lint; blood test --show-output
blood build ai_room.main --release -o .\ai_room.exe
```

</details>

---

## Documentation & License

- [examples/README.md](examples/README.md) — 5-second zero-dependency live multi-agent demo (`live_demo.sh` / `live_demo.ps1`)
- [SECURITY.md](SECURITY.md) — threat model, supported versions, and private vulnerability reporting
- [CONTRIBUTING.md](CONTRIBUTING.md) — toolchain setup, verification gate, and invariants
- [AGENTS.md](AGENTS.md) — Blood `0.0.25` guide for coding agents contributing to this repo
- [ROADMAP.md](ROADMAP.md) — delivered milestones and upcoming work
- [LICENSE](LICENSE) — MIT License (`Copyright (c) 2026 Cry216`)
