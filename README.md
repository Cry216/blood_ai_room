# Blood AI Room

[![CI](https://github.com/Cry216/blood_ai_room/actions/workflows/ci.yml/badge.svg)](https://github.com/Cry216/blood_ai_room/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Cry216/blood_ai_room)](https://github.com/Cry216/blood_ai_room/releases)
[![Blood](https://img.shields.io/badge/Blood-0.0.25-blue)](https://github.com/anomalyco/blood)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**A local coordination room for running multiple AI coding agents (Claude Code, Cursor, Antigravity, Codex, DeepSeek, or shell scripts) on the same Git repository — packed into one single native binary with a built-in dark-mode Web UI and terminal TUI.**

The native room requires no Python, Node.js, Docker, or cloud account of its own. It uses your OS runtime; Git is needed for worktree operations, and automated agents and tests need their own installed executables. The optional CSV replay uses Git and Python 3. Download the executable, point it at your repo, open `http://127.0.0.1:8300/`, and connect your agents over standard MCP.

![Blood AI Room v1.0.0 Web UI — /solve board, isolated per-card worktree & PASS test receipt, pipeline configuration, usage and room chat](docs/web-ui.png)

These are historical v1.0.0 screenshots, not screenshots of the v1.1.0 candidate. They use this repository at `0afa1ba` and a separate local room. The PASS receipt is from `blood --frozen check --all-errors` in the card worktree. The usage panel contains one manually reported Codex review call, including cached input. No price was reported. The pipeline label shows the configured roles.

---

## Why Use This Instead of Two Separate Agent Tabs?

When you run two AI tools on the same repo side by side, five things go wrong fast:

- **Agents stomp each other's working tree** -> Isolate any `/solve` card on its own branch (`ai-room/<card_id>`) via **`worktree_create`** (stored cleanly outside your repo under `<data_root>/worktrees/<slug>_<hash>`), declare a validated **1–32 file scope**, claim cooperative **file leases** (`lease_acquire`), inspect live uncommitted diffs via **`evidence_working_diff`**, and let the operator merge back cleanly with **`worktree_merge`** (refuses dirty main repos).
- **Agents claim "tests pass" without proof** -> Start the room with an opt-in **`--test-cmd`** (e.g. `--test-cmd blood test` for a Blood project) and run **`worktree_test`** to persist a SHA-256 output receipt bound to the card's exact `HEAD` commit and the configured test argument vector. When `--test-cmd` is configured, accepting work or merging requires a fresh passing receipt for both. Changing the commit or command invalidates the old receipt for that gate; pre-v1.1 receipts without a command hash remain history, not current proof.
- **Agents hallucinate line numbers or review outdated code** -> Citations in `solve_submit` are optional when diff review suffices, and every attached citation requires a **non-empty verbatim quote verified against the card's active worktree `HEAD` (or main repo `HEAD`)**. If a new commit edits cited lines or mutates the enclosing symbol, the card is flagged **`stale`** and blocked from acceptance — and agents recover cleanly by resubmitting without canceling the card.
- **One agent rubber-stamps its own work** -> The room enforces **no self-review** (`reviewer != author`) and supports **true blind planning** (two agents submit full independent designs via `solve_plan`, with Plan A masked from `room_status` and `/api/overview` until Plan B arrives, then compared side-by-side in the Web UI and still viewable read-only post-approval via **View Plans**).
- **Decisions vanish across chats and IDEs** -> Every task, worktree, test receipt, review, citation, and room chat message is stored in a **persistent OS data directory** (`AI_ROOM_DATA_DIR`, `%LOCALAPPDATA%\blood_ai_room\rooms`, `$XDG_DATA_HOME/blood_ai_room/rooms`, or `~/.local/share/blood_ai_room/rooms`) with instant **full-text search (FTS5)**.

> **How it works:** Blood AI Room is a **local MCP server (`127.0.0.1`) + visual board** with 30 MCP tools and an opt-in cross-vendor auto-orchestrator. Your existing agents (Claude Code, Cursor, Antigravity, Codex, DeepSeek) connect to it as MCP clients and share one source of truth. Evidence reading and working-tree diffing are strictly read-only; opt-in per-card `git worktree` and `--test-cmd` execution is isolated inside `worktree_runner.blood` and `agent_runner.blood` via direct argv (zero shell invocation).

---

## Quickstart (60 Seconds)

### 1. Pick the matching download

Open the [release for the version you want](https://github.com/Cry216/blood_ai_room/releases). Only use an asset that is actually attached to that release, or a separately delivered candidate archive and its matching checksum. The platform list below is the **v1.1 build target list**, not a claim that every current public tag ships every build.

| Your machine | Archive ending | After extracting |
| --- | --- | --- |
| Windows 10/11, Intel or AMD 64-bit (VC++ v14 x64 runtime) | `-windows-x86_64.zip` | `ai_room.exe` |
| macOS 15+, Apple Silicon (M-series) | `-macos-arm64.tar.gz` | `ai_room` |
| macOS 15+, Intel | `-macos-x86_64.tar.gz` | `ai_room` |
| Linux, Intel or AMD 64-bit, glibc 2.34+ | `-linux-x86_64.tar.gz` | `ai_room` |
| Linux, ARM64, glibc 2.34+ | `-linux-arm64.tar.gz` | `ai_room` |

On a Mac, **About This Mac** shows the chip or processor. See [Mac startup and trust](docs/macos.md) before first launch. On Windows, **Settings → System → About → System type** shows the architecture. If Windows reports `VCRUNTIME140.dll` missing, install Microsoft's [official Visual C++ v14 x64 Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist), then reopen the extracted executable. No separate native Windows ARM64 build is supplied here; the language has an experimental cross target, but it is not a verified native product. Do not mistake x64 emulation for native verification. Linux musl (e.g. Alpine) is not the glibc build target. A source ZIP is not a binary download.

Compare the entire SHA-256 hex digest with the **same filename** in that version's `SHA256SUMS.txt` (or the supplied candidate `.sha256` receipt). In PowerShell run `Get-FileHash -Algorithm SHA256 -LiteralPath '.\archive.zip'`; on macOS run `shasum -a 256 "archive.tar.gz"`, on Linux `sha256sum "archive.tar.gz"`. Substitute the actual filename. If the digest differs, **do not run it**. Extract the entire archive, not just the executable, so the documentation and example scripts stay next to it.

### 2. Start a Room for Your Git Repo

From the **unpacked release directory**, point the binary at an existing Git repository with at least one commit. Replace the example path below with the absolute path to your actual target repository. Do not copy the executable into the target repository:

**Windows (PowerShell):**
```powershell
.\ai_room.exe start "C:\path\to\your-repo"
```

**Linux / macOS:**
```sh
./ai_room start "/path/to/your/repo"
```

If `ai_room` is on your `PATH`, run `ai_room` from inside the target repository instead. The room prints `Room DB: <path>` and keeps its SQLite history outside the repository (under `AI_ROOM_DATA_DIR/rooms` if set, otherwise its OS user data directory).

A plain start opens the room and its tools. **It does not start agents, sign into providers, or solve a card automatically.** For an automated run, configure the installed worker, an independent reviewer for normal cards, and the repository's trusted test command when starting the room (see [Auto-solve](#auto-solve)). Then create and run a card. The offline walkthrough below needs no provider.

Use `chmod +x ./ai_room` if extraction on Unix lost the executable bit. Release archives contain the examples and their documentation. Verify the downloaded archive against the corresponding entry in `SHA256SUMS.txt`.

Or target any repo path, custom port, machine-verified **`--test-cmd`** gate, custom **`--worktrees-dir`**, or combined **5-tab TUI + Web UI + MCP** mode. Use the test command appropriate for your target repository and its installed tooling; `blood test` and `cargo test --quiet` below are Blood and Rust examples, respectively. For PowerShell, use `.\ai_room.exe` and your quoted Windows repository path, as above.
```sh
./ai_room start "/path/to/your/repo" --port 8300 --test-cmd blood test
./ai_room start "/path/to/your/repo" --port 8300 --tui --test-cmd -- cargo test --quiet
```

Prefer an explicit SQLite file path? `--web` and `--hub-tui` support the exact same flags:
```sh
./ai_room --web /tmp/my-room.db "/path/to/your/repo" --port 8300 --test-cmd blood test
./ai_room --hub-tui /tmp/my-room.db "/path/to/your/repo" --port 8300 --worktrees-dir /tmp/wt
```

### 3. Open the Built-in Web UI (or Run the 5-Second Live Demo)

Open **`http://127.0.0.1:8300/`** in your browser.

No login or token is required on `127.0.0.1` by default (optional `AI_ROOM_TOKEN` setup is in [Security & Limits](#security--honest-limits)).

Want to see two agents collaborate live right away without connecting API keys? Open a second terminal in the unpacked release directory (or cloned repo) and run the scripted live-room demo (no model CLI or Python needed) ([examples/README.md](examples/README.md); pass the binary path or set `AI_ROOM_BIN` if `ai_room` is elsewhere):
```sh
./examples/live_demo.sh         # Linux / macOS
.\examples\live_demo.ps1        # Windows PowerShell 5.1 / 7+
```

The live demo writes example cards and simulated usage (1,550 tokens / $0.0042) to the selected room; no provider is called or billed. It runs only in a room without a test gate. If you started the room with `--test-cmd`, keep your gate enabled and use the CSV replay instead. For a stronger, self-contained demonstration of real Git worktree editing, a failing test, rework and a successful test receipt, run the optional [CSV repair replay](examples/README.md#five-minute-csv-repair-scripted-replay-real-evidence) from the extracted archive root. It needs Git and Python 3, uses a temporary room and repo, and does not alter your project.

---

## Connect Your Agents

Point two or more agents at `http://127.0.0.1:8300/mcp`. In the Web UI, **Copy MCP Config** shows templates for the running room: Claude Code, Cursor / HTTP, Codex (TOML), Stdio Proxy, and CLI `--call`. Choose your shell for terminal commands.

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
Replace the example `command` with the **full path** to your unpacked executable. On Windows you can use `C:/Tools/Blood AI Room/ai_room.exe` in JSON; paths with spaces are one string, with no extra embedded quotes. Multiple clients share the single running hub:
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
In a second terminal, open the unpacked release folder. Check the connection without changing the room:

```sh
# Linux / macOS
./ai_room --call 'http://127.0.0.1:8300/mcp' room_status
```
```powershell
# Windows PowerShell 5.1 / 7+
.\ai_room.exe --call 'http://127.0.0.1:8300/mcp' room_status
```

To **post one message**, pass JSON on stdin. PowerShell 5.1 can send ASCII to native programs and decode their replies with a legacy code page. This block uses UTF-8 for the call and restores the previous console encoding afterward. With per-agent tokens, change the example author to the identity assigned to your client token.
```sh
printf '%s\n' '{"author":"cli-agent","body":"@orchestrator готов"}' | ./ai_room --call 'http://127.0.0.1:8300/mcp' room_post -
```
```powershell
& {
    $oldEncoding = [Console]::OutputEncoding
    try {
        $OutputEncoding = [System.Text.UTF8Encoding]::new($false)
        [Console]::OutputEncoding = $OutputEncoding
        '{"author":"cli-agent","body":"@orchestrator готов"}' | .\ai_room.exe --call 'http://127.0.0.1:8300/mcp' room_post -
    } finally {
        [Console]::OutputEncoding = $oldEncoding
    }
}
```

For an authenticated room set `AI_ROOM_TOKEN` privately in the client environment. `--mcp-config` works offline: use its `no_auth` templates for the default room, or the top-level templates for an authenticated room. Each client needs only its own section, not the entire JSON document. Never send your token in room messages.

---

## Example Walkthrough: Isolated Worktree + Machine-Verified Test Gate

1. **Start the room with an opt-in test command (`--test-cmd`):** From the unpacked release directory, replace the repository path with your actual target and `blood test` with its trusted test command (the example assumes a Blood project with Blood installed).
   ```sh
   ./ai_room start "/path/to/your/repo" --test-cmd blood test
   ```
   Open `http://127.0.0.1:8300/` — the `Test cmd:` pill confirms machine-verified test gating is active, and default per-card worktrees live cleanly outside your repo under `<data_root>/worktrees/<slug>_<hash>`.
2. **Create a task in the Web UI:**
   Click **`+ New /solve`**, set ID `fix-parser`, goal `"Guard empty input in parser"`, mode **`normal`**, and select 1–32 paths in scope. Pick tracked files or use **Add a repository-relative path** for a planned file such as `reports/report.py`.
3. **Tell Agent A (e.g., Claude Code or Antigravity):**
   > Check `room_status` in MCP `blood-ai-room` and take card `fix-parser`. Call `worktree_create` to isolate your edits on branch `ai-room/fix-parser`, acquire a lease (`lease_acquire`), make the fix inside the worktree, inspect uncommitted changes via `evidence_working_diff` (`card_id: "fix-parser"`), commit to the worktree branch, run `worktree_test` for a passing receipt, submit via `solve_submit`, release your lease, and notify `@reviewer` via `room_post`.
4. **Tell Agent B (e.g., Cursor or a second chat):**
   > Check `room_status`, `worktree_status`, and `room_messages` in `blood-ai-room`. Inspect the diff (`evidence_diff` / `evidence_working_diff`) and passing test receipt, complete `solve_review`, and ask the operator to merge with `worktree_merge` or **Merge & Cleanup** in the Web UI.
5. **Automatic test-gate & staleness protection:**
   If a new commit lands in the worktree, or the configured test argv changes, the old PASS is no longer sufficient. Run `worktree_test` under the current command and review the new receipt before acceptance or merge. If cited lines or an enclosing symbol drift, `solve_review` marks the card **`stale`**, and Agent A recovers directly via a fresh `solve_submit` without canceling.
6. **Searchable decision memory:**
   Switch to **History Search** in the Web UI (or tab `4:History` in TUI) anytime to search past goals, summaries, and citations.

### Task Modes (`/solve`)

| Mode | When to use it | Flow |
|---|---|---|
| `normal` | Everyday feature or bugfix | Author submits (optional verbatim `HEAD` citations) -> independent reviewer accepts or requests rework (up to 5 reworks / 6 submissions; optional arbiter on `dispute: true`). |
| `blind` | High-risk changes where you want two independent designs | Two agents submit full independent plans (`solve_plan` with `plan_text` and `edge_cases`, masked until both arrive) -> **you compare Plan A & Plan B side-by-side and approve one** in the Web UI or TUI -> author implements & submits -> reviewer (or arbiter) verifies `edge_cases_checked: true`. |
| `exact_solo` | Strict machine-checked tasks with adequate automated checks | Explicit single-agent mode; no independent model reviewer. Single agent submits with exact pass/output-hash tracking (up to 4 submissions/turns; stops on repeated identical failure hash or turn limit). |
| `debate` | Architecture or design trade-offs | Two debate rounds (`solve_debate`, optional `HEAD`-verified citations, posted to room chat) -> moderator finalizes via `solve_synthesize` (checking staleness on accept). |

---

## Built-in Web UI & 5-Tab TUI

- **Web UI (`http://127.0.0.1:<port>/`):** 100% offline single-file dark-mode app (zero external CDNs, zero `innerHTML`). Three columns: `/solve` board + Token & Cost Usage and leases on the left; 3 clean daily workspace tabs (**Card Details** with **`Worktree & Verification`** controls, PASS/FAIL test receipt + output modal, side-by-side blind plan comparison, and post-approval **View Plans**; **Code & Diff** with File, Commit Diff, and worktree-aware **Working Tree** diff; **History Search** with FTS5) in the center; live `@mention` Room Chat with offline SVG agent avatars on the right.
- **Native 5-Tab TUI (`--hub-tui` or `--tui <repo> --db <db>`):** Framed panels, `Worktree:` and `Tests: PASS|FAIL` lines on `1:/solve`, 3-mode `2:Evidence` (File / Commit Diff `v` / Working Tree `w`), theme-colored syntax & diff highlighting, clickable tabs & file list, arrow keys (`↑`/`↓`/`←`/`→`), `PageUp`/`PageDown`, and live instant refresh whenever an agent calls MCP or you click in the Web UI.

![Blood AI Room v1.0.0 Native 5-Tab TUI](docs/tui.png)

<details>
<summary>TUI Tabs & Keyboard Shortcuts</summary>

| Tab | What's inside | Keys |
|---|---|---|
| `1:/solve` | Task cards, `Worktree:` & `Tests: PASS\|FAIL` receipts, Markdown summary, citations, Approve / Check Stale / Cancel | `n` new card, `x` cancel, `g` jump to citation |
| `2:Evidence` | Clickable `HEAD` files with colored syntax highlighting + commit diff + live Working Tree diff | `↑`/`↓` or `j`/`k` files, `PgUp`/`PgDn` scroll, `v` commit diff, `w` working tree diff |
| `3:Leases & Budget` | Active file leases + Calls / Tokens / Cost progress bars | `PgUp`/`PgDn` scroll |
| `4:History` | Full-text FTS5 search over past decisions | `/` search, `↑`/`↓` select |
| `5:Chat` | Live room feed (`[#id] author -> @recipient: message`) | `m` compose message |

Global keys: `1`–`5` or `←`/`→` or mouse click switch tabs · `r` refresh · `q` quit cleanly.

</details>

<details>
<summary>All 30 MCP Tools + 4 Prompts & 2 Resources</summary>

| Category | Tool | What it does |
|---|---|---|
| **Room & Chat** | `room_status` | Repo `HEAD`, `--test-cmd` status, active `/solve` cards (with `worktree` & `latest_test_run`), leases, and budget totals |
| | `room_post` | Post `chat` / `handoff` / `review` / `system` message with `@mention` extraction |
| | `room_messages` | Cursor-based chat feed (`after_id`, `limit`, `card_id`, `only_for_agent`) |
| | `room_wait` | Long-poll for room messages or card status changes |
| | `room_simulate` | Run a read-only deterministic chaos simulation (`seed`, `steps` `1..=2000`) |
| **`/solve`** | `solve_create` | Create a task card (`normal`, `blind`, `exact_solo`, `debate`) with 1–32 file scope |
| | `solve_plan` | Submit an independent `blind` plan (`hash`, `plan_text`, `edge_cases`; masked until both arrive) |
| | `solve_approve` | Approve one `blind` plan hash |
| | `solve_submit` | Submit revision verified against active worktree `HEAD` (or main `HEAD`), enforcing `--test-cmd` gate for `exact_solo` |
| | `solve_review` | Begin review, accept (after `--test-cmd` receipt + line/symbol staleness check), or reject |
| | `solve_dispute` | Escalate to an independent arbiter with a falsifiable `discriminating_test` |
| | `solve_arbitrate` | Record independent arbiter verdict (`--test-cmd` receipt + blind `edge_cases_checked: true` enforced on accept) |
| | `solve_debate` | Record a structured `debate` round (up to 2) with optional `HEAD`-verified citations |
| | `solve_synthesize` | Finalize a `debate` card after 2 rounds (`accept: true|false`, staleness-checked on accept) |
| | `solve_auto_run` | Run configured worker/reviewer (worker only for explicit `exact_solo`); `async_run: true` enables background status. Pauses for blind-plan approval and never merges |
| | `solve_handoff_summary` | Generate a Markdown handoff for the code change or the recorded debate decision |
| | `solve_cancel` | Cancel a non-terminal card, release its leases, and post a notice |
| **Worktrees & Tests** | `worktree_create` | Create an isolated per-card Git worktree and branch `ai-room/<card_id>` outside the main repo |
| | `worktree_status` | Read-only live worktree `HEAD`, `dirty_count`, and `latest_test_run` receipt |
| | `worktree_test` | Execute opt-in `--test-cmd` on the card's active worktree (or main repo) and persist output hash, tested HEAD, and command hash |
| | `worktree_merge` | Operator merges an accepted card branch into the target recorded at card creation after checking the checked-out branch, revision, scope, cleanliness, and configured test receipt; optional cleanup |
| | `worktree_cleanup` | Operator removes a card's worktree directory and optionally deletes its `ai-room/<card_id>` branch (idempotent) |
| **Evidence** | `evidence_list` | List tracked files at local `HEAD` (main repo or an active card worktree via optional `card_id`) |
| | `evidence_read` | Read bounded 1-based lines from a `HEAD` file (`<= 64 KiB`, `<= 2,000` lines; optional `card_id` for active worktrees) |
| | `evidence_diff` | Compute read-only Git commit diff (`<= 256 KiB`) |
| | `evidence_working_diff` | Compute read-only staged/unstaged working-tree diff (main repo or an active card worktree via `card_id`) |
| | `evidence_symbol_check` | Check whether a cited function/class/struct shifted vs mutated across commits |
| **Leases & Budget** | `lease_acquire` | Claim an exclusive TTL file lease (`1 ms .. 1 h`, default `5 min`) |
| | `lease_release` | Release an active lease |
| | `budget_status` | Read room/card budget usage and remaining policy headroom |

**Built-in MCP Prompts (`prompts/list`, `prompts/get` with optional `card_id`):**
- `solve-worker` — worker loop (`room_status` -> `worktree_create` -> `lease_acquire` -> edit/commit -> `worktree_test` -> `solve_submit` -> `lease_release` -> `room_post`; operator reviews and merges separately)
- `solve-reviewer` — independent review (`worktree_status`, `evidence_diff` / `evidence_working_diff`, citation & test-receipt verification, `solve_review`)
- `solve-blind-planner` — isolated `blind` planning (`solve_plan` + `edge_cases`)
- `solve-arbiter` — objective dispute resolution via `discriminating_test` (`solve_arbitrate`)

**Built-in MCP Resources (`resources/list`, `resources/read`):**
- `airoom://room/status` (`application/json`) — live room status JSON snapshot
- `airoom://room/workflow` (`text/markdown`) — `/solve` protocol, worktree & citation cheat sheet

Every MCP `initialize` / `server/discover` response also carries concise server `instructions` describing the isolated worktree loop, `--test-cmd` gate, `HEAD` commit rule, and no-self-review invariants.

</details>

<details>
<summary>CLI Reference</summary>

```text
ai_room [start [repo_path]] [--port <PORT>] [--tui] [--worktrees-dir <DIR>] [auto options] [--test-timeout <SECS>] [--test-cmd [--] <PROG> [ARGS...]]
ai_room --version | -V                                                     Print room and pinned Blood toolchain version
ai_room --web <db_path> <repo_path> [--port <PORT>] [--worktrees-dir <DIR>] [auto options] [--test-timeout <SECS>] [--test-cmd [--] <PROG> [ARGS...]]
ai_room --hub-tui <db_path> <repo_path> [--port <PORT>] [--worktrees-dir <DIR>] [auto options] [--test-timeout <SECS>] [--test-cmd [--] <PROG> [ARGS...]]
ai_room --mcp-http <db_path> <repo_path> [--port <PORT>] [--worktrees-dir <DIR>] [auto options] [--test-timeout <SECS>] [--test-cmd [--] <PROG> [ARGS...]]
ai_room --mcp-stdio <db_path> <repo_path>                                  Standalone single-owner stdio MCP server
ai_room --mcp-proxy <loopback_url>                                         Stdio-to-HTTP loopback proxy for additional MCP clients
ai_room --mcp-config [--port <PORT> | --url <loopback_url>]                Print offline client templates, with and without auth (never prints secrets)
ai_room --call <loopback_url> <tool_name> [json_args | - | --stdin | --file <path>]  One-shot MCP tool call from shell/scripts
ai_room --tui <repo_path> [--db <db_path>]                                 Read-only Git viewer or offline DB TUI
ai_room --inspect <repo_path> [file_path]                                  Read-only HEAD tree & numbered file inspection
ai_room --diff <repo_path> <base_rev> <head_rev>                           Read-only commit diff
ai_room --working-diff <repo_path> [--staged | --unstaged]                 Read-only staged/unstaged working-tree diff
ai_room --symbol-check <repo> <base> <head> <path> <start> <end> [quote]   Check structural symbol staleness across commits
ai_room --history <db_path> <query>                                        Search FTS5 decision history
ai_room --record <db_path> <repo_path> <card_id> <goal>                    Record a HEAD revision & citation snapshot
ai_room --check-stale <db_path> <repo_path> <card_id>                      Check latest card citations against HEAD
ai_room --status <db_path>                                                 Show DB schema version, rooms, cards, leases, budget
ai_room --solve-check <mode> <relative-path>                               Validate /solve mode and relative file scope
ai_room --sim-seed <SEED> [--steps <N>]                                    Run deterministic multi-agent chaos simulation
ai_room --help                                                             Show usage

auto options:
  --auto-worker <vendor[:model]> [--auto-worker-bin <PROG>]
  [--auto-reviewer <vendor[:model]> [--auto-reviewer-bin <PROG>]]  # required for normal/blind automation
  [--auto-allow-same-vendor]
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

CI checks, lints and tests on the available native Blood host toolchains. It builds generic release binaries, packages them, validates each extracted archive on the matching OS/CPU, starts the room from outside the repo, and runs the offline CSV replay. Both Mac binaries are built on Apple Silicon; a separate Intel Mac job is required to accept the x86-64 archive. Linux runs inside pinned Ubuntu 22.04 on current x64 and ARM64 hosts; its packaged ELF must not require a glibc symbol newer than 2.34. A successful compile or a previous version’s green run is not evidence for the current download. See the exact release run for actual platform results. The historical v1.0.0 suite contained 172 tests; all current verification gates must pass, including the new v1.1 regression tests.
- **Bounded Multi-Mode `/solve` Proofs (`pkg/verify`):** Real-engine conformance (`verify.conform`), temporal liveness (`verify.liveness`, zero deadlocks), safety invariants (no stale acceptance, `StaleBlocked -> Resubmit` recovery, no self-review, no unauthorized arbitration, blind `edge_cases_checked` gate on both review & arbitration, no budget bypass), and red-green mutant witnesses `PROVED` across **all 4 modes** (`normal` `183` states / `411` edges, plus `blind`, `debate`, and `exact_solo` in `solve_extended_verify_tests.blood`), plus exhaustive production-wired `WorktreeCoordinator` isolation, commit-binding, fresh-test-receipt, merge-gate, and cleanup proofs in `worktree_verify_tests.blood`.
- **Shrinking Property-Based Security Fuzzing (`pbt_fuzz_tests.blood`):** 6 deterministic `verify.property` security suites (`250` shrinking trials each) + 1 fail-closed `verify.check` negative witness verifying security invariants in the generated cases across FTS5 sanitization, loopback `Host`/`Origin`/URL guards, terminal escape stripping, `@mention` parsing, 6-language symbol anchors, and `/solve` scope validation.
- **Concurrent TTL Lease Linearizability & Chaos Simulation:** `verify.linearizable` proof (double-grant mutant rejected) + 50-seed x 120-step deterministic chaos sweep across all 4 modes with zero invariant violations.
- **Structural Symbol-Aware Staleness:** 6-language lexer-backed anchor engine (Blood, Rust, Python, TypeScript/JS, C, SQL) separating harmless line shifts (`CosmeticShift`) from enclosing function/signature edits (`SymbolMutated`).

---

## Security & Honest Limits

- **Optional local Bearer auth and configurable budgets:** Set `AI_ROOM_TOKEN="your-secret"` before starting to require `Authorization: Bearer <token>` on `/mcp` and `/api/*` (constant-time `std.Redacted` comparison; the Web UI prompts for the token in `sessionStorage` and clears all DOM data on lock). Optionally tune room ceilings via `AI_ROOM_MAX_CALLS` (`1..=10000`, default `64`) and `AI_ROOM_MAX_COST_MICRO_USD` (`1..=1000000000`, default `5000000`; invalid values fail closed with exit `2`).
- **Loopback-only hardening:** Binds strictly to `127.0.0.1` with DNS-rebinding `Host`/`Origin` checks, strict CSP (`default-src 'none'` and a fresh per-response script nonce, zero external CDNs), XSS-safe `textContent` rendering (zero `innerHTML`), single-hop `--mcp-proxy`/`--call` (refuses non-loopback hosts and `3xx` redirects), a narrow compile-time `std.sys.Process` boundary (direct subprocess execution via `std.sys.command` / `std.sys.run_bytes` is strictly isolated to `worktree_runner.blood` and `agent_runner.blood` with direct argv and zero shell invocation), and terminal escape sanitization.
- **Honest limitations:**
  - **Pre-alpha toolchain:** Blood `0.0.25` and Windows support are experimental. Do not expose `ai_room` directly to the public internet.
  - **Single database owner on Windows:** Keep one `--web` / `--hub-tui` process owning a given `.db` file; connect all additional agents through HTTP MCP, `--mcp-proxy`, or `--call` rather than launching a second process on the same `.db`.
  - **Cooperative guardrails:** File leases and durable attempt fences coordinate room operations; they are not OS access controls. Git worktrees are not security sandboxes. Token/cost reports can be incomplete; a recorded subtotal is not a provider invoice or a guaranteed spend cap. Git inspection is local read-only (use your normal `git` CLI for `clone`/`fetch`/`push`).

---

## Build from Source

<details>
<summary>Linux / macOS & Windows build instructions (pinned Blood 0.0.25)</summary>

**Linux x86-64/ARM64 or an Apple Silicon Mac (Clang 16+):** On an Intel Mac, use the Intel binary; the pinned language release does not distribute an Intel Mac compiler. To build for Intel on an Apple Silicon Mac, use the [macOS build instructions](docs/macos.md).
```sh
tmp="$(mktemp -d)"
curl -fsSL https://raw.githubusercontent.com/anomalyco/blood/v0.0.25/tools/install/install.sh -o "${tmp}/install.sh"
sh "${tmp}/install.sh" --version 0.0.25
rm -rf "${tmp}"
export PATH="$HOME/.blood/bin:$PATH"

git clone https://github.com/Cry216/blood_ai_room.git
cd blood_ai_room
blood pkg fetch
blood --frozen check --all-errors && blood lint && blood test --show-output && \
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
blood --frozen check --all-errors
if ($LASTEXITCODE -ne 0) { throw "Check failed" }
blood lint
if ($LASTEXITCODE -ne 0) { throw "Lint failed" }
blood test --show-output
if ($LASTEXITCODE -ne 0) { throw "Tests failed" }
blood build ai_room.main --release -o .\ai_room.exe
```

</details>

---

## Auto-solve

On `start`, `--web`, `--hub-tui` and `--mcp-http`, configure the worker and reviewer for normal or blind automation, and put `--test-cmd` last. It consumes the remaining arguments as a direct argv vector. Run the examples below from the unpacked release directory, substituting the actual target repository path and its trusted test command; `blood test` assumes a Blood project with Blood installed.

```sh
./ai_room start "/path/to/your/repo" --auto-worker claude --auto-reviewer codex --test-timeout 300 --test-cmd blood test
```

For explicitly selected machine-checked `exact_solo` cards, a reviewer preset is optional:

```sh
./ai_room start "/path/to/your/repo" --auto-worker codex --test-timeout 300 --test-cmd blood test
```

Create an `exact_solo` card only if its acceptance criteria are fully mechanical. It runs the worker and tests, not an independent reviewer. Normal and blind automation still require two configured roles. An installed vendor CLI (or trusted adapter), its authentication, and the test executable are separate prerequisites. Local CLI readiness is not proof of a logged-in account, available quota, provider availability or successful model execution. Use `--auto-worker-bin` and `--auto-reviewer-bin` for explicit executable paths. Test commands run on the host. The default test timeout is 300 seconds (allowed range 10–1800). Same-vendor normal or blind automation requires `--auto-allow-same-vendor`. Ollama supports planning and review only.

Choose **Run Auto-Solve** on a compatible card, or call `solve_auto_run` with `{"card_id":"fix-parser","max_reworks":2,"async_run":true}`. The retry limit defaults to two and accepts zero through five. The room reports asynchronous progress; closing the modal does not cancel work. A review retry uses the original submitted commit rather than silently redoing implementation. A disputed card needs arbitration. A successful run returns `ready_to_merge`; inspect **PR Summary** and merge manually. For blind cards, **Auto-Generate Plans** pauses at `plan_ready` for your decision; compare the two designs and approve one before resuming. Debate remains manual.

See [Operations and recovery](docs/operations.md) for async progress, cancellation, command-bound test receipts, honest usage reporting, and what to do if the server is interrupted.

Claude uses `acceptEdits` for work and `plan` for advisory roles. Codex uses `workspace-write` and `read-only` respectively. To plan or review with OpenCode or Antigravity, supply a trusted read-only adapter using the corresponding binary flag. The room cannot verify an adapter's sandbox. Ollama needs an explicit model, for example `ollama:qwen2.5-coder:3b`.

Set `AI_ROOM_AGENT_TOKENS` to distinct, high-entropy secrets for your named agents and trusted operator identity to enforce HTTP identities. Give each client only its own secret as `AI_ROOM_TOKEN` (or configure its HTTP Bearer header). Creation, approval, cancellation, automation, merge and cleanup require `human` or `orchestrator` in this mode; dispute escalation is reserved for authorized card participants or operators. Shared-token and unauthenticated modes remain cooperative. See [SECURITY.md](SECURITY.md) for execution and trust limits.

## Architecture Decisions

- Blood 0.0.25 exposes effects in function signatures. The process boundary is limited to the worktree and agent runners, and locked dispatch phases omit the process effect.
- SQLite has one owning process per database. Windows uses an exclusive `LockFileEx` lock. Other clients connect through the loopback hub.
- The small-scope hypothesis motivates exhaustive exploration of bounded task histories. `pkg/verify` compares an independent transition model with the production engine and checks safety and liveness. Negative mutants must fail. Real Git tests cover effects outside that model.
- A shared bearer token grants cooperative room access. Per-agent tokens bind identity-bearing HTTP calls to individual agents.
- Work roles may edit. Planning and review use the available vendor read-only controls. Ollama is advisory only. Vendor controls and worktrees do not provide OS isolation.

## Documentation & License

- [examples/README.md](examples/README.md) — scripted live room and CSV repair replay
- [docs/operations.md](docs/operations.md) — command-bound receipts, asynchronous operation, usage and interrupted run recovery
- [SECURITY.md](SECURITY.md) — threat model, supported versions, and private vulnerability reporting
- [CONTRIBUTING.md](CONTRIBUTING.md) — toolchain setup, verification gate, and invariants
- [AGENTS.md](AGENTS.md) — Blood `0.0.25` guide for coding agents contributing to this repo
- [ROADMAP.md](ROADMAP.md) — delivered milestones and upcoming work
- [LICENSE](LICENSE) — MIT License (`Copyright (c) 2026 Cry216`)
