# Blood AI Room — Roadmap & Milestone History

**Architecture:** A single-binary, formally verified, capability-sandboxed **Evidence-First `/solve`, Room Chat, and Loopback MCP Hub** written in native [Blood](https://github.com/anomalyco/blood) (`0.0.25`).

External coding agents (Claude Code, Cursor, Antigravity, Codex, DeepSeek, or shell scripts) connect over standard MCP (`127.0.0.1` HTTP, `--mcp-proxy`, or `--call`); humans coordinate through the built-in dark-mode Web UI (`http://127.0.0.1:<port>/`) or the 5-tab native TUI (`pkg/tui`).

---

## Delivered Milestones (`v0.1` -> `v0.4.1`)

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

### Stage A3 & A4 — Loopback MCP Hub & Native Orchestrator TUI (`v1.0`)
- [x] Loopback `127.0.0.1` HTTP-MCP server (`mcp_hub.blood`, `mcp_transport.blood`) supporting dual-era MCP (`2025-11-25` and `2026-07-28`), constant-time `std.Redacted` Bearer auth, DNS-rebinding `Host`/`Origin` guards, single-hop `--mcp-proxy`, and standalone `--mcp-stdio`
- [x] Single-owner `--hub-tui` sharing one `RoomStore` across HTTP-MCP and native `pkg/tui` with `terminal.WakeChannel` live refreshes and deterministic Windows `LockFileEx` cleanup

### Release `v0.2.0` — Live Room Chat, Symbol Anchors, Chaos Simulator & Cross-Platform Releases
- [x] Migration `v4` (`room_messages`), `@mention` routing, MCP tools `room_post`, `room_messages`, `solve_cancel`, `--mcp-config`, and `--call`
- [x] 6-language lexer-backed structural symbol-anchor staleness (`symbol_anchor.blood`) wired into `evidence.blood`, `--symbol-check`, and MCP `evidence_symbol_check`
- [x] Seeded deterministic multi-agent chaos simulator (`sim.blood`), `SimHost`/`Tasks.Deterministic` isolation, TTL lease linearizability proof (`verify.linearizable`), `--sim-seed`, and MCP `room_simulate` (19 MCP tools total)
- [x] MIT `LICENSE`, `CONTRIBUTING.md`, Ubuntu + Windows x86-64 CI matrix, and automated portable (`BLOOD_CPU=generic`) GitHub Releases with `SHA256SUMS.txt`

### Release `v0.3.0` — Built-in Web UI, Redesigned 5-Tab TUI & Stdin CLI Bridge
- [x] Self-contained offline dark-mode Web UI (`web_ui.blood`) served directly from `--web` / `--hub-tui` (`GET /`, `/api/overview`, `/api/history`, `/api/check-stale`) with strict CSP, XSS-safe DOM rendering, citation jump, and `sessionStorage` Bearer unlock
- [x] Redesigned 5-tab TUI (`tui_orchestrator.blood`, `tui_render.blood`) with framed panels, theme colors for syntax/diff/statuses/chat, clickable tabs and files, arrow & PageUp/PageDown keys, framed input composers, and 3 budget gauges
- [x] `--call <url> <tool> -` / `--stdin` / `--file <path>` (UTF-8 BOM stripping for Windows PowerShell 5.1) and `93/93` passing tests

### Release `v0.4.0` — Zero-Friction Start, Full MCP Surface, macOS Arm64 & Full Verification
- [x] 1-word startup (`ai_room` / `ai_room start [repo_path] [--port <PORT>] [--tui]`) placing SQLite outside the repo (`<TEMP>/blood_ai_room/<slug>_<hash>.db`), `--version` / `-V`, strict unknown-option exit `2`, and deduplicated startup banner
- [x] Full MCP surface across HTTP and stdio: 21 tools (adding `solve_debate` and `solve_synthesize`), rich `initialize` `instructions`, 4 built-in Prompts (`prompts/list`, `prompts/get`), 2 Resources (`resources/list`, `resources/read` for `airoom://room/status` and `airoom://room/workflow`), 5-minute default lease TTL, and fail-closed `AI_ROOM_MAX_CALLS` / `AI_ROOM_MAX_COST_MICRO_USD` env overrides
- [x] 5-tab pure copy-paste `Copy MCP Config` modal (Claude Code, Cursor / HTTP, Codex TOML, Stdio Proxy, CLI `--call`; zero `"clients"`, auth-conditional headers), neutral & dynamic `@author` room presets, debate UI controls, TUI header `WEB http://127.0.0.1:<port>/` indicator, and `Approve Plan A` / `Approve Plan B` buttons
- [x] Tier-1 **macOS Apple Silicon (`macos-arm64`)** CI and automated release archive packaging alongside Ubuntu x86-64 and Windows x86-64
- [x] Complete real-engine formal proofs (`solve_extended_verify_tests.blood`: `verify.conform` + `verify.liveness` + mutant controls for `blind`, `debate`, and `exact_solo`) + 7 shrinking PBT security fuzz suites (`pbt_fuzz_tests.blood`), reaching **`112/112`** passing tests
- [x] Zero-dependency live demo scripts (`examples/live_demo.sh`, `examples/live_demo.ps1`), `SECURITY.md`, GitHub Issue/PR templates, and populated `docs/web-ui.png` + `docs/tui.png` showcase screenshots

### Release `v0.4.1` — Offline SVG Agent Avatars, Web UI A11y Polish & TUI Card-List Fit
- [x] Pure-DOM offline brand-tinted SVG agent avatars (`createElementNS`, zero `innerHTML`, zero external URLs) across Conversation, Card Assignment, and Active Leases with deterministic custom-agent fallback monograms
- [x] Web UI craft & accessibility polish: inline SVG favicon, dynamic tab title, click-to-copy commit SHA, ISO timestamp tooltips, modal/`#unlock` keyboard focus trap + trigger restore, explicit `htmlFor`/`id` form label wiring, and responsive header/board refinements
- [x] UTF-8-safe TUI left card-list row fitting (`format_card_list_row`) preserving complete `[status]` brackets at `80x24`–`160x40`, plus case-sensitive lease check (`-ccontains`) in `examples/live_demo.ps1` and refreshed `docs/web-ui.png` + `docs/tui.png`

---

## Planned (`v0.5+`)

- [ ] **Blind arbitration edge-case gate:** carry explicit `edge_cases_checked` verification into `SolveEvent.Arbitrate` for `blind` cards and tighten the formal model accordingly.
- [ ] **Side-by-side plan & citation comparison UI:** richer diff/plan comparison modal in the built-in Web UI for `blind` and `debate` cards.
- [ ] **Multi-platform expansion:** `linux-arm64` release archive and native `windows-arm64` once Blood CI supports it.

---

## Known External Boundaries

- **Remote Git (`clone`/`fetch`/`pull`/`push`):** `pkg/git` is read-only local Git only; remote operations stay in your external `git` CLI.
- **Public-network TLS:** Blood's `pkg/tls` and `std.crypto` are unaudited pre-alpha; `ai_room` binds strictly to loopback `127.0.0.1` and relies on external agents or an audited reverse proxy for outbound TLS.
- **Windows pre-alpha:** Blood `0.x` has no backward-compatibility guarantee before `1.0` and enforces exclusive `LockFileEx` SQLite locking on Windows (one owner process per `.db` file).
