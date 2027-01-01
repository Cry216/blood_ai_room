# Operating Blood AI Room

This guide describes v1.1 coordination behavior. Use the release appropriate to your operating system and keep a backup of the room database before upgrading. The SQL schema changes are additive; upgrading a copy first is the safest way to check old data. Keep the room, database, and any local test outputs private.

For a first run, start with [the offline CSV replay](../README.md#try-it-now-offline-no-account).
For reference: [CLI and MCP client setup](#connect-your-agents),
[all task modes](#task-modes-solve), [build from source](#build-from-source),
[receipts](#what-a-receipt-establishes), and [recovery](#interruptions-cancellation-and-operator-recovery).

## Start and connect

1. Unpack the archive and verify its checksum. The room itself does not require Python or a separate database service. Its release uses the target OS runtime; Git is needed for worktrees. Install the agent CLI and the tests you intend to use separately.
2. Open a trusted project with at least one Git commit. For independent implementation and review, start the room with a worker and reviewer preset. Put `--test-cmd` last; all remaining arguments form the test argv.

   ```sh
   /path/to/ai_room start . --port 8300 --auto-worker claude --auto-reviewer codex --test-cmd blood test
   ```

   On Windows substitute the full path to `ai_room.exe`. Choose a test executable available in your environment; do not assume that a configured preset is installed or authenticated.
3. Open `http://127.0.0.1:8300/`. Use **Copy MCP Config** if your existing agents connect as MCP clients instead of through auto-solve. These are two different workflows: attaching an MCP client does not itself make its CLI an available automatic worker. Configure per-agent credentials for authenticated individual identities; reserve human/operator credentials for the operator.
4. Create a `normal` card for ordinary changes, select a narrow 1–32 file scope and describe acceptance criteria. Use `blind` when two independent designs and a human choice are helpful. For a precisely machine-checkable task, explicitly choose `exact_solo`; it can run with only `--auto-worker`. Do not choose it for tasks needing an independent judgment.

The `auto_worker_probe` / `auto_reviewer_probe` indicators report local, bounded version probes of recognized official CLIs. Custom adapters are not probed; inspect their real configuration yourself. This does not verify account login, paid/quota access, connectivity, or model output. Always inspect the outcome of an actual task.

## Run, review and merge

- The **Run Auto-Solve** / **Auto-Generate Plans** buttons use an HTTP background job. Alternatively call MCP `solve_auto_run` with `{"card_id":"fix-parser","max_reworks":2,"async_run":true}` on an eligible card. The synchronous call remains available without that flag.
- One background pipeline is admitted at a time. Repeating the same card while it is running returns its current progress; do not send duplicate implementation requests. Inspect `room_status.auto_runs` (up to the latest 32 in-memory records), `active_auto_cards`, or use `room_wait` to wait for a card status transition. For example:

  ```sh
  ./ai_room --call http://127.0.0.1:8300/mcp room_status
  echo '{"card_id":"fix-parser","wait_for_statuses":["accepted","rework_requested","cancelled","plan_ready"],"timeout_ms":30000}' | ./ai_room --call http://127.0.0.1:8300/mcp room_wait -
  ```

  Use your actual port, card ID and client-specific authorization. A timeout from `room_wait` does not mean the job failed.
- In blind planning the room pauses until the operator compares and approves a submitted plan; a review must account for the plan's edge cases. In normal mode the independent reviewer may request rework or dispute escalation. In exact-solo mode only the selected worker and mechanical checks are used; there is no second opinion.
- An ordinary review failure or provider error leaves the stored submission available. `ReviewFormatInvalid` means the reviewer supplied no unambiguous, complete verdict: it is not a request for code rework. The room charges the invocation, stops without another worker or automatic reviewer retry, releases the attempt's leases and preserves the submitted revision. Configure the reviewer to return exactly one JSON object with boolean `accept` and `edge_cases_checked`, and string `feedback` (raw JSON or one complete outer Markdown JSON block); a positive verdict also requires checked edge cases. Extra prose, conflicting or incomplete verdicts are refused. After resolving the format, explicitly resume with `solve_auto_run` on the same card; the usual remaining budget, original-revision and current-test checks still apply. Resume from the same submitted commit after checking that the worktree and evidence still match. If the implementation itself needs modification, inspect the card state and explicitly rework or resubmit rather than pretending the old verdict applies.
- The pipeline does not merge. Inspect the actual diff and **PR Summary**. An operator may merge an accepted revision, and may choose cleanup, only after checking that the original checkout is clean and on the branch recorded when the card was created, and that the current test gate is satisfied. The confirmation names the source and target branches. A card with no recorded target cannot be merged through this action. If the recorded target and accepted card have diverged, and a test command is configured, the room tests their exact combined preview in a separate detached temporary checkout. A failed test returns `IntegrationTestFailed`. A compatible, passing preview returns `TargetDiverged`; the room history includes the preview receipt binding the card, target, result commit/tree and test profile; the room still does **not** update the original target. Without a test command, a diverged target returns `IntegrationTestRequired`. With a passing diverged preview, leave the old accepted card untouched. Create a new card with the same narrow scope on the current target and create its worktree. In that new worktree, reapply only the original scoped change (for one self-contained commit, review the diff and cherry-pick its exact SHA). Resolve any conflict deliberately. Run the configured test, submit the new SHA, obtain a fresh independent review, and then merge the new card. The old review does not authorize this new SHA. If no test command is configured, configure one and retest before attempting this workflow. For an exact fast-forward, the resulting commit and tree equal the accepted card: the room reuses its current passing receipt (including the output hash, evidence_source: accepted_card_test) instead of rerunning an identical build. It rechecks the target, card and stored receipt before applying. With no configured test, evidence_source: no_test_configured is not a machine-validated result. A newly executed detached test is labeled integration_test. Keep the target and card checkouts exclusive until the operation returns. Worktrees and room locks are not OS/editor sandboxes; if an operation is interrupted or either tree changed, inspect `git status` and preserve unfamiliar files. Do not reset, force-merge or delete unknown leftovers blindly. Preserve changes you need before cleanup. Reviewers cannot establish merge readiness merely by saying "PASS".

## What a receipt establishes

Tests must start and end with a clean worktree at the same HEAD and branch. A `DirtyWorktree` refusal distinguishes a dirty tree before the run from files or Git state changed by the test. It reports bounded Git-relative path samples and possible hidden-index flags. No receipt is recorded for a dirty run; inspect and preserve the files. For Python caches use `python3 -B -m unittest` (Windows: `python -B -m unittest`) or `PYTHONDONTWRITEBYTECODE=1`. Choose a deliberate project-specific ignore/output policy; nothing is automatically deleted or ignored.

A mechanical test receipt records the test outcome, tested commit (`commit_oid`), SHA-256 output hash (`output_hash`), command hash (`test_cmd_hash`) and a redacted command display (`test_cmd_display`). The current configured command hash is available in room status. It hashes the exact argument vector, including argument boundaries; the display shows a recognized executable name or "custom" and argument count, not raw arguments.

With a configured test command, accepting a review/arbitration, an exact-solo passing submission, or merging must use a passing receipt for both the relevant HEAD and the current test command. If the commit or argument vector changes, run `worktree_test` again. An old receipt without a command hash remains visible as historical evidence, but does not satisfy the current configured gate. An already accepted, unchanged revision in an active worktree can obtain a new receipt if the command changed; it does not need an invented new implementation to do so. In `solve_handoff_summary`, `head_commit_oid` and the legacy `test_receipt_matches_head` refer to the **handoff snapshot**. They stay unchanged when someone commits again in the worktree. For the checkout at inspection time, read `live_head_state` (`current`, `stale`, `missing`, `unavailable`, `closed`, or `not_applicable` for debate) and `live_head_oid` (empty when not observed). A passing receipt only covers the current revision and test profile when the state is `current`, `test_receipt_matches_live_head` is true, and `test_receipt_matches_cmd` is true. A closed worktree only has historical evidence. This check compares commit IDs; it does not certify a clean checkout or guarantee a merge. The merge action still checks independently.

For a frequent selected-card observation, `worktree_status` accepts the optional `head_only: true` argument. It reads only Git refs, returns `head_commit_oid` and `live_head_state` relative to the recorded revision, and reports `dirty_count: null` and `dirty_verified: false` even when the checkout appears current. Omit the argument (or use false) for the original full status including the worktree dirty count. A ref-only observation cannot establish cleanliness or merge readiness; inspect full status before merging.

This is local execution evidence, not a signed attestation by an external reviewer. It does not hash or freeze the test executable, its dependencies, environment, data, ignored files, kernel, or external services. A test that passes but checks the wrong requirement is not meaningful. Use trusted commands and inspect the test's adequacy. Avoid placing secrets in test argv or allowing secrets to appear in test output; display redaction does not make arbitrary child output confidential.

**Debate handoff** shows a discussion outcome, not a code patch. For a recorded decision, read the moderator, synthesis and closure commit. A legacy debate without a saved decision does not imply a code change or a verifiable snapshot.

In the connected TUI, **Retest required** means a recorded result does not match the registered worktree HEAD or the room’s current test command. An offline `--tui <repo> --db <file>` session has no current test profile to check: its last PASS/FAIL is historical, not authorization to accept or merge.

## Budget and usage

Call counters are charged on dispatch, including calls that do not successfully return. The token and cost totals are **reported subtotals**. A provider may omit one or both metrics. A confirmed reported zero is different from missing data; the absence of a reported cost must not be read as "free". Room/card budget reporting includes separate counts for token reports and cost reports (`tokens_reported_calls`, `cost_reported_calls`); automatic run results also include `tokens_reported_runs` and `cost_reported_runs`. Older ledgers can retain a nonzero subtotal without a reporting count. The Web UI and TUI show that amount as “historical subtotal; coverage unknown”, without inventing a report count. For a zero subtotal with no reports, the amount is unknown; if fewer calls reported it than were charged, its subtotal is incomplete. Inspect the coverage with the totals and compare with your provider's billing records. Budget thresholds apply to accounted usage, not a guarantee of never-incurred external costs. Manual agents must supply their own accurate usage where available.

## Interruptions, cancellation and operator recovery

**Cancellation is not rollback.** A cancellation lets the current bounded subprocess finish before dropping its leases. It does not forcibly clean a dirty worktree or merge. Closing a progress dialog does not cancel; inspect the actual card before deciding what to do.

File leases for automatic attempts normally expire after 15 minutes. Before each blocking command the owner renews them for the longer of 15 minutes or its timeout plus two minutes; test timeout is capped at 30 minutes. The longest remaining automatically renewed lease can therefore be 32 minutes after process loss. The durable attempt fence reserves the declared scope independently of lease expiry. On return from an external subprocess the hub checks the attempt and leases before accepting a result. An invalid or lost attempt is quarantined, not silently replayed. This protects coordinated room operations, not arbitrary filesystem or database writers outside the room.

**Interrupted is not failed.** A hard server kill can leave a child running. Restart discards the in-memory job list, not SQLite cards/receipts. `room_status.interrupted_auto_cards` and the Web card panel identify quarantined cards. New automation, submit, test, merge and cleanup for these cards fail closed until reconciliation; overlapping scopes are guarded, while disjoint cards remain usable. Ordinary provider errors and a completed graceful stop release their attempt fences. Do not restart in a loop or use a second DB owner to attempt recovery.

Recovery is a deliberate **offline operator procedure**:

1. Stop the room and identify the old agent, test, and descendant processes. Wait for them or arrange for them to stop safely. If you cannot establish that all relevant processes stopped, leave the card quarantined.
2. Back up the closed SQLite database and preserve the worktree. Inspect the original branch, HEAD, uncommitted changes, recorded revision, and receipts. Determine what actually happened. Do not delete a worktree containing unsaved work.
3. Only after reconciliation, use an offline SQLite session to inspect the specific guard (the `auto_attempt_fences` table has `room_id`, `card_id`, and `attempt_id` columns). As the trusted operator, clear **only the exact inspected row** by matching all three values; never clear the table or other cards wholesale. Keep the backup and check that only the intended row changed. Clearing a fence does not accept work, restore a branch, remove a receipt, or prove that the child stopped.
4. Restart the one room process. Inspect the card again, and explicitly choose whether to submit verified existing changes, resume the original review, or cancel. Re-run required tests against the current command. Nothing is automatically replayed by restart.

Windows uses a single-owner SQLite lock. Do not open a live database with a competing tool. See [Security and trust limits](../SECURITY.md) for the distinction between Git isolation, advisory controls, and actual OS process isolation.

## Try an offline demonstration

The [CSV walkthrough](../examples/README.md#five-minute-csv-repair-scripted-replay-real-evidence) requires current Git and Python 3, starts a temporary room, reproduces a parser defect and rework, and verifies the final real Git commit and test receipt. It needs no model calls, account, external network, or working project. It is a scripted replay, not a benchmark of three agents against one.

### Reading tracked working changes

The working diff compares tracked index and worktree paths, not untracked files. For ordinary text it applies repository-local `core.autocrlf`, `text`, `text=auto`, `-text`, and `eol=lf|crlf` rules (root, nested, then `.git/info/attributes`). EOL-only raw differences remain visible as a count with up to 32 example paths, even when the repository-local rules yield no content change. This is not a clean-tree verdict. External/global attributes, user/system Git config, clean filters, and unsupported attribute syntax are not executed or followed; ambiguous changed CRLF content is displayed as raw evidence. For exact Git behavior with external policy, or an unsupported split index, compare `git diff`, `git diff --cached`, and `git status` locally. This read-only view never authorizes a merge.

### An older room opens read-only

If the stored checkout differs from the one you opened, the room refuses to record work or update a card's staleness. Reopen the original checkout. Some older offline TUI rooms recorded only a relative path such as `.`; without the original working directory that path cannot establish ownership. Keep the old database for history (`ai_room --history <db_path> <query>`). For new work, use `ai_room start <absolute-repo-path>` with a fresh room database, or pass a separate unused database path to `--web`. Do not edit the old database or delete its history to clear this warning.


### Opening a room created with an older spelling of the checkout

Older versions could calculate different default database filenames for alternate spellings of the same actual directory (especially on case-insensitive Windows volumes). A new default `start` may choose the canonical file. Existing databases remain separate; inspect the old file with `--status <db>`, stop any room using it, then open the exact older database and its original checkout with `--web <db> <repo>` (or `--mcp-http <db> <repo>`). Quote paths containing spaces. Do not rename or combine database files or delete their history.

Within an explicit database, an older room ID for the same actual checkout is retained. If one matching room has history and another is empty, the populated room is selected; if multiple matching rooms have history, the app refuses implicit selection rather than hiding or merging one. Inspect the unchanged database with `--status <db>` or `--tui <repo> --db <db>` (offline, with all server processes stopped), which show stored historical rooms and their cards/messages. Existing card IDs stay addressable for checkout-checked staleness operations. For a new independent conversation, use another unused database path. Do not delete old room rows to clear an ambiguity.

---

### Room startup and custom DB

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

Use `chmod u+x ./ai_room` if extraction on Unix lost the executable bit. Release archives contain the examples and their documentation. Verify the downloaded archive against the corresponding entry in `SHA256SUMS.txt`.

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

### Scripted live-room demo

Open **`http://127.0.0.1:8300/`** in your browser.

No login or token is required on `127.0.0.1` by default (optional `AI_ROOM_TOKEN` setup is in [Security & Limits](#security--honest-limits)).

Want to see two agents collaborate live right away without connecting API keys? Open a second terminal in the unpacked release directory (or cloned repo) and run the scripted live-room demo (no model CLI or Python needed) ([examples/README.md](../examples/README.md); pass the binary path or set `AI_ROOM_BIN` if `ai_room` is elsewhere):
```sh
./examples/live_demo.sh         # Linux / macOS
.\examples\live_demo.ps1        # Windows PowerShell 5.1 / 7+
```

The live demo writes example cards and simulated usage (1,550 tokens / $0.0042) to the selected room; no provider is called or billed. It runs only in a room without a test gate. If you started the room with `--test-cmd`, keep your gate enabled and use the CSV replay instead. For a stronger, self-contained demonstration of real Git worktree editing, a failing test, rework and a successful test receipt, run the optional [CSV repair replay](../examples/README.md#five-minute-csv-repair-scripted-replay-real-evidence) from the extracted archive root. It needs Git and Python 3, uses a temporary room and repo, and does not alter your project.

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

![Blood AI Room v1.0.0 Native 5-Tab TUI](tui.png)

<details>
<summary>TUI Tabs & Keyboard Shortcuts</summary>

| Tab | What's inside | Keys |
|---|---|---|
| `1:/solve` | Task cards, `Worktree:` & `Tests: PASS\|FAIL` receipts, Markdown summary, citations, Approve / Check Stale / Cancel | `n` new normal card (goal, explicit scope), `x` cancel, `g` jump to citation |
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

CI checks, lints and tests on the available native Blood host toolchains. The candidate CI workflow defines generic release builds, packaging, verification of extracted archives on matching OS/CPU, startup from outside the repo, and the offline CSV replay. A successful run must actually complete on the exact revision; workflow definitions alone are not evidence. Both Mac binaries are built on Apple Silicon; a separate Intel Mac job is required to accept the x86-64 archive. Linux runs inside pinned Ubuntu 22.04 on current x64 and ARM64 hosts; its packaged ELF must not require a glibc symbol newer than 2.34. A successful compile or a previous version’s green run is not evidence for the current download. See the exact release run for actual platform results. The historical v1.0.0 suite contained 172 tests; all current verification gates must pass, including the new v1.1 regression tests.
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

**Linux x86-64/ARM64 or an Apple Silicon Mac (Clang 16+):** On an Intel Mac, use the Intel binary; the pinned language release does not distribute an Intel Mac compiler. To build for Intel on an Apple Silicon Mac, use the [macOS build instructions](macos.md).
```sh
tmp="$(mktemp -d)"
curl -fsSL https://raw.githubusercontent.com/anomalyco/blood/v0.0.25/tools/install/install.sh -o "${tmp}/install.sh"
sh "${tmp}/install.sh" --version 0.0.25
rm -rf "${tmp}"
export PATH="$HOME/.blood/bin:$PATH"

# Use an already extracted source snapshot of the intended revision,
# or clone and explicitly select the exact branch/tag/commit you intend to build.
# Do not build the default branch and assume it is this candidate.
# cd into that source directory before the next command.
blood pkg fetch
blood --frozen check --all-errors && blood --frozen lint && blood --frozen test --show-output && \
blood --frozen build ai_room.main --release -o ./ai_room
```

**Windows x86-64 (Clang 16+, `lld-link`, MSVC Build Tools, Windows SDK):**
```powershell
Invoke-WebRequest -UseBasicParsing -Uri "https://raw.githubusercontent.com/anomalyco/blood/v0.0.25/tools/install/install.ps1" -OutFile "$env:TEMP\blood-install.ps1"
pwsh -File "$env:TEMP\blood-install.ps1" -Version 0.0.25
$env:PATH = "$env:LOCALAPPDATA\Programs\Blood\bin;$env:PATH"

# Use an already extracted source snapshot of the intended revision,
# or clone and explicitly select the exact branch/tag/commit you intend to build.
# Do not build the default branch and assume it is this candidate.
# cd into that source directory before the next command.
blood pkg fetch
blood --frozen check --all-errors
if ($LASTEXITCODE -ne 0) { throw "Check failed" }
blood --frozen lint
if ($LASTEXITCODE -ne 0) { throw "Lint failed" }
blood --frozen test --show-output
if ($LASTEXITCODE -ne 0) { throw "Tests failed" }
blood --frozen build ai_room.main --release -o .\ai_room.exe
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

See [Operations and recovery](operations.md) for async progress, cancellation, command-bound test receipts, honest usage reporting, and what to do if the server is interrupted.

Claude uses `acceptEdits` for work and `plan` for advisory roles. Codex uses `workspace-write` and `read-only` respectively. To plan or review with OpenCode or Antigravity, supply a trusted read-only adapter using the corresponding binary flag. The room cannot verify an adapter's sandbox. Ollama needs an explicit model, for example `ollama:qwen2.5-coder:3b`.

Set `AI_ROOM_AGENT_TOKENS` to distinct, high-entropy secrets for your named agents and trusted operator identity to enforce HTTP identities. Give each client only its own secret as `AI_ROOM_TOKEN` (or configure its HTTP Bearer header). Creation, approval, cancellation, automation, merge and cleanup require `human` or `orchestrator` in this mode; dispute escalation is reserved for authorized card participants or operators. Shared-token and unauthenticated modes remain cooperative. See [SECURITY.md](../SECURITY.md) for execution and trust limits.

## Architecture Decisions

- Blood 0.0.25 exposes effects in function signatures. The process boundary is limited to the worktree and agent runners, and locked dispatch phases omit the process effect.
- SQLite has one owning process per database. Windows uses an exclusive `LockFileEx` lock. Other clients connect through the loopback hub.
- The small-scope hypothesis motivates exhaustive exploration of bounded task histories. `pkg/verify` compares an independent transition model with the production engine and checks safety and liveness. Negative mutants must fail. Real Git tests cover effects outside that model.
- A shared bearer token grants cooperative room access. Per-agent tokens bind identity-bearing HTTP calls to individual agents.
- Work roles may edit. Planning and review use the available vendor read-only controls. Ollama is advisory only. Vendor controls and worktrees do not provide OS isolation.

### Verify a downloaded Linux x64 candidate

From the matching source checkout, run the same native package gate used by CI:

    python3 tools/release/package.py verify --source . --label rc3 --target linux-x86_64 --archive /path/to/ai_room-rc3-linux-x86_64.tar.gz --native --report acceptance.json

Keep the supplied archive checksum file beside the download. Use the label and exact filename accompanying your candidate. The command verifies the payload, extracts into a temporary directory and exercises that executable: offline walkthrough, clean target, divergent merge and recovery, scoped card creation, test artifacts, reviewer responses and terminal interactions. The reviewer is simulated; these passes don't demonstrate a live model's quality or cost.


On each native target, the package verifier also runs the merge, card-ID, worktree-root containment and dirty-test regressions on the extracted executable. On POSIX it additionally runs an interactive PTY and a shebang-based simulated reviewer. These two fixtures are not Win32-native tests; the Windows job instead retains its native PowerShell 5.1/7 walkthroughs. A configured CI job or a cross-compiled executable is not evidence that that job ran on the corresponding operating system.


Worktree roots must be verifiably outside the inspected Git repository. The boundary checks filesystem directory identities through the existing ancestors, including Windows directory aliases and symlinks. Missing trailing components are allowed only when their existing ancestry is verified. Permission or resolution failures are refused; select an accessible external directory. On Windows choose a full or unambiguous relative path without parent (`..`) segments, drive-relative names or opaque device paths. The execution path checks the native Git top-level before creating a worktree and rechecks the resulting physical directory before invoking Git. On Windows the opened directory spelling is used for discovery and creation rather than a reparse point’s advisory print name. This is a cooperative guard, not protection against another process swapping a directory while work is starting.
