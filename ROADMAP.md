# AI Room (Blood) — Vector A Roadmap & Execution Plan

**Strategic Direction (Vector A — Blood-Centric):**
Build **AI Room** as a single-binary, formally verified, capability-sandboxed **Evidence-First MCP + `/solve` Hub** with Blood as the core engine.

No fragile PTY keystroke injection (`SendInput` / `wm_setfocus`). External coding agents (Claude Code, Codex, Gemini CLI, Antigravity, Cursor) connect cleanly as standard MCP clients; the human orchestrates through a native Blood TUI (`pkg/tui`).

---

## Core Differentiators Powered by Blood (`0.0.25`)

1. **Formally Verified Protocol (`pkg/verify`):** Exhaustive state-space model checking (`explore`), deadlock/infinite-loop elimination (`liveness` with Lasso witnesses), concurrent file-lease linearizability (`linearizable`), and real-engine conformance (`conform`) running directly inside `blood test`.
2. **Compiler-Enforced Read-Only Evidence Sandbox (`caps`):** Code inspection and citation verification packages statically omit `.Process` and `.Net` — the compiler refuses any transitive subprocess execution or network call.
3. **Deterministic Multi-Agent Simulation (`Tasks.Deterministic` + `SimClock` + `MemFs`):** Reproducible seed/replay simulations of agent timeouts, crashes, concurrent submissions, and `HEAD` drift in milliseconds.
4. **Pure-Blood Git, Diff, Syntax & SQLite (`pkg/git`, `pkg/diff`, `pkg/syntax`, `pkg/tree_sitter`, `pkg/bsqlite`):** Single ~3–5 MB native binary with zero Python/Node runtime, 1-based line + commit OID + AST-aware `stale` detection, and FTS5 history search.
5. **Single-Owner DB Architecture (Windows-Safe):** Because `pkg/bsqlite` enforces exclusive `LockFileEx` locking on Windows (rejecting multi-process shared WAL), a single local Blood daemon owns the SQLite database and serves concurrent agents via local `127.0.0.1` HTTP-MCP (plus an optional thin `stdio` proxy).

---

## Staged Delivery Plan

### Stage A0 — Clean Repo Foundation (`v0.1`, delivered)
- [x] Blood `0.0.25` pinned in `package.blood` (`toolchain: "0.0.25"`) and `package.lock` (BLAKE3 verified)
- [x] Read-only Git `HEAD` tree/blob reader (`repo.blood`) with 1-based line numbers & binary/UTF-8 guards
- [x] Interactive `pkg/tui` viewer (`screen.blood`) with viewport windowing, terminal escape sanitization, and headless `tui.TestApp` tests
- [x] `service ModelProvider` + deterministic stub + JSON parser + citation verifier + `BudgetPolicy`/`BudgetLedger` (`provider.blood`)
- [x] Self-contained pure-Blood Git test fixture builder (`fixture_tests.blood`, zero external repo dependency, zero `.Process`)
- [x] `ROADMAP.md`, `README.md`, `AGENTS.md` (Devin + local Blood rules), and GitHub Actions CI (`.github/workflows/ci.yml`)
- [x] Push clean `v0.1` checkpoint to `https://github.com/Cry216/blood_ai_room.git`

### Stage A1 — `/solve` State Machine & Formal Verification (`pkg/verify`, delivered)
- [x] Pure state machine (`solve.blood`, `caps: []`) + SQLite persistence bridge (`solve_store.blood`):
  - Modes: `normal`, `exact_solo` (machine checks / SHA-256), `blind` (two independent plans + hash approval), `debate` (bounded rounds), `arbiter` (triggered only on `dispute: true` with a falsifiable `discriminating_test`)
  - Revision staleness: file/HEAD change invalidates prior acceptance (`stale`)
  - Scoped advisory file leases (`1..4` relative paths, zero overlapping writers)
  - Hard `BudgetPolicy` / `BudgetLedger` enforcement integrated into every transition
- [x] Formal finite `verify.Model<S, A>` + `Symmetric<S>` proving:
  - `verify.explore` -> `Proof.Proved` (folded + exact safety: no stale acceptance, no double lease, no budget bypass)
  - `verify.liveness` -> `Proof.Proved` (no deadlock or unbounded dispute cycle)
  - `verify.conform` -> real state engine matches formal spec (plus auxiliary Blind/Debate/lease safety proof and negative mutant controls)
- [ ] Optional post-v1.0: CLI `--seed` / `--replay` runner under `Tasks.Deterministic` + `SimClock`

### Stage A2 — Persistent Storage & Evidence Diff Engine (`pkg/bsqlite` + `pkg/diff`, delivered)
- [x] Embedded SQLite store (`store.blood`) via `pkg/bsqlite` with SHA-256-verified migrations (`v1`–`v3`):
  - Rooms, `/solve` cards + full state snapshots, revision snapshots, verified citations, file leases, budget ledger, and FTS5 searchable history (`decisions_index` + `decisions_fts`)
  - Explicit `set_clock_wall_ns`, proper linear `Statement.finish`, WAL checkpoint discipline (`< 262,144` frames)
- [x] Revision & diff verifier (`evidence.blood`):
  - `pkg/git` (`git.diff`) + `pkg/diff` unified hunks with binary & invalid UTF-8 guards
  - Automatic `stale` / `shifted` / `fresh` detection on touched paths/ranges (optional `pkg/tree_sitter` symbol anchors deferred post-v1.0)
- [x] Full Windows `LockFileEx` + Linux test coverage

### Stage A3 — Multi-Agent MCP Hub (`pkg/mcp` + `pkg/http` loopback, delivered)
- [x] Single-owner local HTTP-MCP daemon on `127.0.0.1` (`pkg/http` + `pkg/mcp`, protocols `2025-11-25` and `2026-07-28`; localhost only, avoiding unaudited `pkg/tls`)
- [x] Thin loopback `stdio` bridge (`--mcp-proxy`) forwarding to the single local daemon (plus standalone `--mcp-stdio`) so multiple `stdio` agents never contend on Windows `bsqlite` locks
- [x] 14 MCP tools:
  - `room_status`, `solve_create`, `solve_plan`, `solve_approve`, `solve_submit`, `solve_review`, `solve_dispute`, `solve_arbitrate`
  - `evidence_list`, `evidence_read` (1-based numbered lines @ `HEAD`), `evidence_diff`
  - `lease_acquire`, `lease_release`, `budget_status`
- [x] Concurrency & security tests: constant-time `Redacted` bearer token auth fence, DNS-rebinding `Host`/`Origin` guard, loopback IPv4 pinning, `3xx` redirect refusal, bounded payloads, zero trap-induced crashes

### Stage A4 — Native Orchestrator TUI (`v1.0` prototype; `pkg/tui` + `pkg/syntax` + `pkg/md`)
- [x] Backward-compatible read-only `--tui`, optional single-owner DB TUI, and single-process `--hub-tui` loopback MCP/TUI with channel + `terminal.WakeChannel` refresh, graceful stop/join and store release.
- [x] Four tabs: `/solve` with confirmed blind-plan approval and stale check; read-only syntax-highlighted source/selected-card diff; lease/budget ledger; FTS5 decision history with sanitized Markdown.
- [x] Portable headless TUI layout, source escaping, real RoomStore/FTS and authenticated shared-store MCP refresh regression tests (alongside existing real TCP MCP tests).
- [ ] Manual Windows Terminal UI/keyboard review and independent security review before production use; no unaudited public-network TLS.

---

## Execution Split (Devin / Opus vs. Local Windows)

To protect budget and maximize velocity while keeping Blood `0.0.25` syntax 100% accurate:

| Stage | Primary Owner | Rationale |
|---|---|---|
| **A0** | Local (Antigravity, Windows) | Zero Devin cost; already built and verified locally on Windows 11 |
| **A1** | Devin (Opus, Linux container) | Hardest formal modeling (`pkg/verify` state-space abstraction, `Symmetric<S>`, liveness/conformance); Linux container runs `blood test --engine vm` fast |
| **A2** | Local (Antigravity, Windows) | Needs direct Windows `bsqlite` `LockFileEx` verification; straightforward CRUD/FTS5/diff |
| **A3** | Devin (Opus) + Local Windows smoke | Complex MCP protocol + concurrency + security review in Devin; final Windows loopback/lock verification locally |
| **A4** | Local (Antigravity, Windows) | Requires real Windows Terminal testing alongside headless `tui.TestApp` checks |

**Mandatory Devin Bootstrap Rule:** Every Devin session must install pinned Blood `0.0.25` first (`curl -fsSL https://raw.githubusercontent.com/anomalyco/blood/v0.0.25/tools/install/install.sh -o /tmp/blood-install.sh && sh /tmp/blood-install.sh --version 0.0.25`), read `AGENTS.md` and Blood's `SKILL.md`, and inspect package signatures with `blood show` / `blood map` before writing code.

---

## Known External Boundaries (Honest Limits of Blood `0.x`)

- **Remote Git (`clone`/`fetch`/`pull`):** `pkg/git` is read-only local Git only (no transport, no MIDX/reftable/split-index). Remote repo fetching stays in an isolated external `git` CLI step.
- **Direct Outbound HTTPS to Paid LLM APIs:** Blood's `pkg/tls` and `std.crypto` are unaudited pre-alpha. Production outbound API calls must route through an audited local TLS proxy (e.g., Caddy/Envoy) or audited native TLS library; in Vector A, external CLI agents handle their own provider TLS.
- **Pre-Alpha & Windows Risk:** Blood has no backward compatibility before `1.0`; Windows is experimental (`blood rewrite` and `blood toolchain install` are POSIX-only). Keep `toolchain: "0.0.25"` pinned until intentional upgrades on Linux/CI.
