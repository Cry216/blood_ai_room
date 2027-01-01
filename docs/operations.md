# Operating Blood AI Room

This guide describes v1.1 coordination behavior. Use the release appropriate to your operating system and keep a backup of the room database before upgrading. The SQL schema changes are additive; upgrading a copy first is the safest way to check old data. Keep the room, database, and any local test outputs private.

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
- An ordinary review failure or provider error leaves the stored submission available. Resume from the same submitted commit after checking that the worktree and evidence still match. If the implementation itself needs modification, inspect the card state and explicitly rework or resubmit rather than pretending the old verdict applies.
- The pipeline does not merge. Inspect the actual diff and **PR Summary**. An operator may merge an accepted revision, and may choose cleanup, only after checking that the original checkout is clean and on the branch recorded when the card was created, and that the current test gate is satisfied. The confirmation names the source and target branches. A card with no recorded target cannot be merged through this action. Preserve changes you need before cleanup. Reviewers cannot establish merge readiness merely by saying "PASS".

## What a receipt establishes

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

The [CSV walkthrough](../examples/README.md#five-minute-csv-repair-scripted-replay-real-evidence) requires Git 2.28+ and Python 3, starts a temporary room, reproduces a parser defect and rework, and verifies the final real Git commit and test receipt. It needs no model calls, account, external network, or working project. It is a scripted replay, not a benchmark of three agents against one.

### Reading tracked working changes

The working diff compares tracked index and worktree paths, not untracked files. For ordinary text it applies repository-local `core.autocrlf`, `text`, `text=auto`, `-text`, and `eol=lf|crlf` rules (root, nested, then `.git/info/attributes`). EOL-only raw differences remain visible as a count with up to 32 example paths, even when the repository-local rules yield no content change. This is not a clean-tree verdict. External/global attributes, user/system Git config, clean filters, and unsupported attribute syntax are not executed or followed; ambiguous changed CRLF content is displayed as raw evidence. For exact Git behavior with external policy, or an unsupported split index, compare `git diff`, `git diff --cached`, and `git status` locally. This read-only view never authorizes a merge.

### An older room opens read-only

If the stored checkout differs from the one you opened, the room refuses to record work or update a card's staleness. Reopen the original checkout. Some older offline TUI rooms recorded only a relative path such as `.`; without the original working directory that path cannot establish ownership. Keep the old database for history (`ai_room --history <db_path> <query>`). For new work, use `ai_room start <absolute-repo-path>` with a fresh room database, or pass a separate unused database path to `--web`. Do not edit the old database or delete its history to clear this warning.


### Opening a room created with an older spelling of the checkout

Older versions could calculate different default database filenames for alternate spellings of the same actual directory (especially on case-insensitive Windows volumes). A new default `start` may choose the canonical file. Existing databases remain separate; inspect the old file with `--status <db>`, stop any room using it, then open the exact older database and its original checkout with `--web <db> <repo>` (or `--mcp-http <db> <repo>`). Quote paths containing spaces. Do not rename or combine database files or delete their history.

Within an explicit database, an older room ID for the same actual checkout is retained. If one matching room has history and another is empty, the populated room is selected; if multiple matching rooms have history, the app refuses implicit selection rather than hiding or merging one. Inspect the unchanged database with `--status <db>` or `--tui <repo> --db <db>` (offline, with all server processes stopped), which show stored historical rooms and their cards/messages. Existing card IDs stay addressable for checkout-checked staleness operations. For a new independent conversation, use another unused database path. Do not delete old room rows to clear an ambiguity.
