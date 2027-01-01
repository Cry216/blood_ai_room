# Blood AI Room — Roadmap & Milestone History

**Architecture:** A single-binary, effect-checked **Evidence-First `/solve`, Room Chat, and Loopback MCP Hub** written in native [Blood](https://github.com/anomalyco/blood) (`0.0.25`).

External coding agents (Claude Code, Cursor, Antigravity, Codex, DeepSeek, or shell scripts) connect over standard MCP (`127.0.0.1` HTTP, `--mcp-proxy`, or `--call`); humans coordinate through the built-in dark-mode Web UI (`http://127.0.0.1:<port>/`) or the 5-tab native TUI (`pkg/tui`).

---

## Delivered Milestones (`v0.1` -> `v1.0.0`)

### Stage A0 — Repo Foundation & Read-Only Prototype (`v0.1`)
- [x] Pinned Blood `0.0.25` manifest (`package.blood`) and BLAKE3-verified `package.lock`
- [x] Read-only Git `HEAD` tree/blob reader (`repo.blood`) with 1-based line numbers and binary/UTF-8 guards
- [x] Initial interactive `pkg/tui` viewer (`screen.blood`) with terminal escape sanitization and headless `tui.TestApp` tests
- [x] `ModelProvider` stub, JSON reply parser, verbatim `HEAD` citation verifier, and `BudgetPolicy`/`BudgetLedger` (`provider.blood`)
- [x] Self-contained pure-Blood Git test fixture generator (`fixture_tests.blood`, zero `.Process`) and GitHub Actions CI

### Stage A1 — `/solve` State Machine & Formal Verification (`pkg/verify`)
- [x] Pure `/solve` state machine (`solve.blood`, `caps: []`) and persistence bridge (`solve_store.blood`):
  - Modes: `normal`, `blind` (two independent plans + explicit hash approval), `exact_solo`, `debate` (state-machine proved), and independent `arbiter` escalation on falsifiable `dispute: true`
  - Automatic staleness invalidation (`StaleBlocked`), scoped 1–4 file rules, no self-review, hard budget & turn caps
- [x] Exhaustive `pkg/verify` proofs (`solve_verify_tests.blood`):
  - Folded + exact safety (`112` states / `259` edges), temporal liveness (`112` / `259`), real-engine conformance (`112` / `259`), auxiliary `blind`/`debate`/lease safety (`54` / `110`), and negative mutant controls

### Stage A2 — Persistent Storage & Evidence Diff Engine (`pkg/bsqlite` + `pkg/diff`)
- [x] Single-owner embedded SQLite store (`store.blood`) with SHA-256-verified additive migrations (`v1`–`v4`):
  - Rooms, `/solve` cards + full state snapshots, revisions, citations, exclusive TTL file leases, budget events, room chat (`room_messages`), and room-scoped FTS5 decision history
- [x] Read-only Git commit diff & citation staleness engine (`evidence.blood`) with `Fresh`/`Shifted`/`Stale` classification and binary/invalid-UTF-8 guards

### Stage A3 & A4 — Loopback MCP Hub & Native Orchestrator TUI
- [x] Loopback `127.0.0.1` HTTP-MCP server (`mcp_hub.blood`, `mcp_transport.blood`) supporting dual-era MCP (`2025-11-25` and `2026-07-28`), constant-time `std.Redacted` Bearer auth, DNS-rebinding `Host`/`Origin` guards, single-hop `--mcp-proxy`, and standalone `--mcp-stdio`
- [x] Single-owner `--hub-tui` sharing one `RoomStore` across HTTP-MCP and native `pkg/tui` with `terminal.WakeChannel` live refreshes and deterministic Windows `LockFileEx` cleanup

### Release `v0.2.0` — Live Room Chat, Symbol Anchors, Chaos Simulator & Cross-Platform Releases
- [x] Migration `v4` (`room_messages`), `@mention` routing, MCP tools `room_post`, `room_messages`, `solve_cancel`, `--mcp-config`, and `--call`
- [x] 6-language lexer-backed structural symbol-anchor staleness (`symbol_anchor.blood`) wired into `evidence.blood`, `--symbol-check`, and MCP `evidence_symbol_check`
- [x] Seeded deterministic multi-agent chaos simulator (`sim.blood`), `SimHost`/`Tasks.Deterministic` isolation, TTL lease linearizability proof (`verify.linearizable`), `--sim-seed`, and MCP `room_simulate`
- [x] MIT `LICENSE`, `CONTRIBUTING.md`, Ubuntu + Windows x86-64 CI matrix, and automated portable (`BLOOD_CPU=generic`) GitHub Releases with `SHA256SUMS.txt`

### Release `v0.3.0` — Built-in Web UI, Redesigned 5-Tab TUI & Stdin CLI Bridge
- [x] Self-contained offline dark-mode Web UI (`web_ui.blood`) served directly from `--web` / `--hub-tui` (`GET /`, `/api/overview`, `/api/history`, `/api/check-stale`) with strict CSP, XSS-safe DOM rendering, citation jump, and `sessionStorage` Bearer unlock
- [x] Redesigned 5-tab TUI (`tui_orchestrator.blood`, `tui_render.blood`) with framed panels, theme colors for syntax/diff/statuses/chat, clickable tabs and files, arrow & PageUp/PageDown keys, framed input composers, and 3 budget gauges
- [x] `--call <url> <tool> -` / `--stdin` / `--file <path>` (UTF-8 BOM stripping for Windows PowerShell 5.1)

### Release `v0.4.0` — Zero-Friction Start, Full MCP Surface, macOS Arm64 & Full Verification
- [x] 1-word startup (`ai_room` / `ai_room start [repo_path] [--port <PORT>] [--tui]`) placing SQLite outside the repo (`<TEMP>/blood_ai_room/<slug>_<hash>.db`), `--version` / `-V`, strict unknown-option exit `2`, and deduplicated startup banner
- [x] Full MCP surface across HTTP and stdio: added `solve_debate` and `solve_synthesize`, rich `initialize` `instructions`, 4 built-in Prompts (`prompts/list`, `prompts/get`), 2 Resources (`resources/list`, `resources/read` for `airoom://room/status` and `airoom://room/workflow`), 5-minute default lease TTL, and fail-closed `AI_ROOM_MAX_CALLS` / `AI_ROOM_MAX_COST_MICRO_USD` env overrides
- [x] 5-tab pure copy-paste `Copy MCP Config` modal (Claude Code, Cursor / HTTP, Codex TOML, Stdio Proxy, CLI `--call`; zero `"clients"`, auth-conditional headers), neutral & dynamic `@author` room presets, debate UI controls, TUI header `WEB http://127.0.0.1:<port>/` indicator, and `Approve Plan A` / `Approve Plan B` buttons
- [x] Tier-1 **macOS Apple Silicon (`macos-arm64`)** CI and automated release archive packaging alongside Ubuntu x86-64 and Windows x86-64
- [x] Complete real-engine formal proofs (`solve_extended_verify_tests.blood`: `verify.conform` + `verify.liveness` + mutant controls for `blind`, `debate`, and `exact_solo`) + 7 shrinking PBT security fuzz suites (`pbt_fuzz_tests.blood`)
- [x] Zero-dependency live demo scripts (`examples/live_demo.sh`, `examples/live_demo.ps1`), `SECURITY.md`, GitHub Issue/PR templates, and populated `docs/web-ui.png` + `docs/tui.png` showcase screenshots

### Release `v0.4.1` — Offline SVG Agent Avatars, Web UI A11y Polish & TUI Card-List Fit
- [x] Pure-DOM offline brand-tinted SVG agent avatars (`createElementNS`, zero `innerHTML`, zero external URLs) across Conversation, Card Assignment, and Active Leases with deterministic custom-agent fallback monograms
- [x] Web UI craft & accessibility polish: inline SVG favicon, dynamic tab title, click-to-copy commit SHA, ISO timestamp tooltips, modal/`#unlock` keyboard focus trap + trigger restore, explicit `htmlFor`/`id` form label wiring, and responsive header/board refinements
- [x] UTF-8-safe TUI left card-list row fitting (`format_card_list_row`) preserving complete `[status]` brackets at `80x24`–`160x40`, plus case-sensitive lease check (`-ccontains`) in `examples/live_demo.ps1` and refreshed `docs/web-ui.png` + `docs/tui.png`

### Release `v0.5.0` — Daily Utility Core Upgrade (Persistent Data Dir, True Blind Plans, Stale Recovery, 32-File Scope)
- [x] **Persistent OS Data Directory (`main.blood`):** Replaced `%TEMP%` default storage with OS-appropriate persistent room storage (`AI_ROOM_DATA_DIR` -> `LOCALAPPDATA` -> `XDG_DATA_HOME` -> `HOME/.local/share` -> temp fallback), printing `Room DB: <path>` on startup so FTS5 history survives reboots
- [x] **True Blind Planning & Side-by-Side Comparison (`solve.blood`, `mcp_hub.blood`, `web_ui.blood`, `tui_orchestrator.blood`):** Added real `plan_text` bodies (`<= 32 KiB`) with backward-compatible snapshot hydration, pre-reveal masking of Plan A hash/body/edge cases during `blind_planning` across `room_status`, `/api/overview`, and TUI, a 2-column `.dialog.wide` Side-by-Side Blind Plan Comparison modal in Web UI, and TUI `Card Detail` plan previews
- [x] **Daily Workflow Unblocking (`solve.blood`, `solve_store.blood`, `provider.blood`, `mcp_hub.blood`):** Raised validated scope to **1–32 files** with live search filter (`#new-card-scope-filter`) in Web UI, added **`StaleBlocked -> Resubmit`** recovery without canceling cards, raised default rework/submission/turn ceilings (`max_reworks: 5`, `max_submissions: 6` / `4` ExactSolo, `max_turns: 12` / `4` ExactSolo), closed the blind arbitration `edge_cases_checked` loophole, made `solve_submit` citations optional (`citations: []`), and forbade empty/whitespace quote bypasses in `verify_citations`
- [x] **Zero-Theater Web UI & Formal Re-Proof (`web_ui.blood`, `solve_verify_tests.blood`, `solve_extended_verify_tests.blood`):** Trimmed Web UI to the 3 daily tabs (`Card Details`, `Code & Diff`, `History Search`), replaced empty zero budget bars with clean usage empty state, and re-proved safety, liveness, real-engine conformance, and negative mutants across all 4 modes including `StaleBlocked -> Resubmit` and blind arbitration edge-case gating
- [x] **Working-Tree Diff & Isolated Worktree Engine Foundation (`working_diff.blood`, `worktree_runner.blood`, `worktree_verify_tests.blood`):** Added read-only staged/unstaged working-tree diff (`pkg/git`, zero `.Process`), isolated direct-argv `git worktree` + SHA-256 `--test-cmd` runner, and exhaustive `WorktreeCoordinator` `pkg/verify` proofs

### Release `v0.6.0` — Isolated Per-Card Worktrees, Machine-Verified `--test-cmd` Gate & Live Working-Tree Diff
- [x] **Additive SQLite `v5` Storage (`store.blood`):** Added SHA-256-verified migration `0005_worktrees_and_test_runs` (`card_worktrees` + `card_test_runs` tables) with strict `upsert_card_worktree` duplicate active-branch protection and bounded sanitized test output tails
- [x] **Working-Tree Diff & CLI/MCP Plumbing (`main.blood`, `mcp_hub.blood`, `web_ui.blood`, `tui_orchestrator.blood`):** Wired `--working-diff`, `--worktrees-dir`, `--test-cmd`, read-only `evidence_working_diff` (with optional `card_id` targeting active worktrees), Web UI 3-mode `Code & Diff` + post-approval `View Plans`, and TUI `2:Evidence` `w` Working Tree diff
- [x] **5 Worktree & Verification MCP Tools + Real `--test-cmd` Gate (`mcp_hub.blood`, `main.blood`, `mcp_transport.blood`, `worktree_runner.blood`):** Added zero-config default out-of-repo worktrees root (`<data_root>/worktrees/<slug>_<sha256_12>`), worktree-aware `card_effective_repo_path` across `solve_submit`/`solve_review`/`solve_arbitrate`/`web_check_stale`/`--check-stale`/`evidence_list`/`evidence_read`/`evidence_working_diff`, MCP tools `worktree_create`, `worktree_status`, `worktree_test`, `worktree_merge`, `worktree_cleanup` (3-phase HTTP dispatch releasing `Mutex<McpHttpState>` across subprocesses, idempotent missing-worktree cleanup, detached-HEAD/state-head merge guards), unconditional commit-binding on accept & merge, production-wired `WorktreeCoordinator` proofs, and fail-closed `TestGateFailed` acceptance enforcement on `exact_solo`, `solve_review`, and `solve_arbitrate`
- [x] **Web UI & TUI Worktree/Test Surfaces + Full Verification (`web_ui.blood`, `tui_orchestrator.blood`):** Added `Worktree & Verification` card surface (`Create Worktree`, `Run Tests`, `Merge & Cleanup` strictly gated on `accepted`, `Cleanup Worktree`, `Copy Path`, `PASS`/`FAIL` test receipt + `View Output` modal + stale receipt warning), worktree-aware Web UI & TUI `Commit Diff` / `Working Tree` / `File` inspection, TUI `1:/solve` `Worktree:` and `Tests: PASS|FAIL` lines across `80x24..160x40` + live HEAD refresh, real-Git E2E & concurrency tests, and refreshed `v0.6.0` showcase screenshots

---

### Release `v1.0.0` — Cross-Vendor Auto-Solve and Agent Identity
- Opt-in worker/reviewer orchestration with bounded reworks, independent blind planning, human approval, scope checks and test receipts.
- Per-agent HTTP bearer identity, role-aware CLI invocation, configurable test timeout and post-test cleanliness checks.
- Nonce-based script CSP, auto-solve Web controls, TUI pipeline status, and independent transition-model verification.
- The local Windows verification suite covers **172 tests**. The tool catalog contains 30 MCP tools. The lint gate requires zero findings. Runtime provider availability depends on local CLI installations.

### Release candidate `v1.1.0` — Evidence-bound verification and durable automation

- Command-bound test receipts (additive migration v6), explicit unknown/partial usage reporting and attempt-fence storage (v7), and stricter per-card escalation authorization.
- Additive migration v8 persists each card’s target branch and concluded debate decisions; the handoff distinguishes a code revision from a discussion outcome.
- Background auto-solve progress, durable interrupted-attempt fences, lease revalidation and resume of an already submitted revision without silently rerunning its worker.
- Worker-only execution for explicitly machine-checked `exact_solo`; independent normal/blind automation remains a separate two-role workflow.
- Ubuntu 22.04 Linux release target and packaged GLIBC_2.35 ceiling. Archived offline examples include the scripted CSV replay and are smoke-tested from extracted release content by the platform workflows.
- [Operations and recovery](docs/operations.md) documents the operator workflow and limits. Promotion of this candidate requires the current check/lint/test/build gates and successful platform release jobs. No live model-quality or token-savings benchmark is inferred from scripted tests.

## Planned

- [ ] **Multi-platform expansion:** `linux-arm64` release archive and native `windows-arm64` once Blood CI supports it.

---

## Known External Boundaries

- **Remote Git (`clone`/`fetch`/`pull`/`push`):** `pkg/git` is read-only local Git only; remote operations stay in your external `git` CLI.
- **Public-network TLS:** Blood's `pkg/tls` and `std.crypto` are unaudited pre-alpha; `ai_room` binds strictly to loopback `127.0.0.1` and relies on external agents or an audited reverse proxy for outbound TLS.
- **Windows pre-alpha:** Blood `0.x` has no backward-compatibility guarantee before `1.0` and enforces exclusive `LockFileEx` SQLite locking on Windows (one owner process per `.db` file).
