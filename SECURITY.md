# Blood AI Room security policy

## Supported versions

| Version | Security updates |
| --- | --- |
| Latest published release | Supported |
| Earlier versions | Unsupported; upgrade to the latest release |

## Report a vulnerability privately

Please **do not open a public issue** or post an exploit. Use [GitHub's private vulnerability reporting](https://github.com/Cry216/blood_ai_room/security/advisories/new) for `Cry216/blood_ai_room` and include affected version, reproduction steps, impact, and a proposed fix if available. Expect an initial acknowledgment within **72 hours**; this is a target, not a guarantee. If the private reporting form is unavailable, contact the repository maintainers privately before disclosing details.

## Threat model and limits

The single-owner `ai_room` server binds to **127.0.0.1**, and checks loopback `Host` and `Origin` headers against DNS rebinding. When `AI_ROOM_TOKEN` is set, an invalid or empty token fails closed and Bearer tokens are compared in constant time. The built-in Web UI uses a restrictive Content Security Policy beginning with `default-src 'none'`, a fresh `script-src 'nonce-…'` matching the script tag on each response, and zero `innerHTML`. Subprocess execution (`std.sys.command` / `std.sys.run_bytes`) is strictly isolated to `worktree_runner.blood` and `agent_runner.blood` using direct argv (zero shell invocation) with strict card-ID, branch, revision, and argv validation for opt-in per-card `git worktree` and `--test-cmd` operations; all read-only repository inspection (`repo.blood`, `evidence.blood`, `working_diff.blood`, `symbol_anchor.blood`) and core coordination/UI modules never invoke subprocesses, `pkg/tls`, or `unsafe`.

**Out of scope / not security boundaries:** Do not expose the room directly to the public internet; use an independently audited TLS reverse proxy if remote access is needed. File leases are advisory coordination among cooperative agents, not operating-system locks or access control. With both token variables unset, other processes and users on the local machine can access the loopback room; do not assume untrusted local peers are isolated.

The compiler checks the effect signatures of locked preparation and commit helpers. These omit `std.sys.Process`. The HTTP worker releases `Mutex<McpHttpState>` for process execution and waits, then reacquires it for persistence. Evidence, storage, and Web rendering modules have no Process effect.

## Agent identity and execution

Set `AI_ROOM_AGENT_TOKENS` to comma-separated `agent=token` pairs to bind HTTP requests to individual identities. Use independently generated high-entropy secrets. Invalid entries, duplicate names and duplicate secrets fail startup. The server stores credentials in `std.Redacted` and uses `eq_str` for constant-time comparisons. Supplying a shared token does not enable a fallback when a per-agent map is present. Give each client just its own secret via a Bearer header or the client's `AI_ROOM_TOKEN`. Use `--mcp-proxy` for stdio clients in this mode. Reserve `human` and `orchestrator` credentials for trusted operators. Shared `AI_ROOM_TOKEN` authentication and unauthenticated loopback access do not establish individual agent identity. In per-agent mode dispute escalation requires an authenticated authorized participant of the specific card or an operator; the nominated arbiter must be independent of both reviewer and author.

Auto-solve is opt-in. Configure separate worker and reviewer vendors with `--auto-worker` and `--auto-reviewer` for independent implementation and review. Explicit `exact_solo` can use a worker alone, with machine-checkable criteria and a configured test command; it is not independent review. The worker cannot override its submission scope. Claude uses plan permissions for planning and review, Codex uses a read-only sandbox, and Ollama is advisory only. OpenCode and Antigravity have no dedicated read-only switch in these presets. Automated advisory roles require an explicitly configured adapter that enforces read-only execution. The server checks for an explicit binary and trusts the operator to enforce the restriction. These controls and Git worktrees do not provide OS isolation. Test commands, Git hooks, and configured agent executables run with the server user's privileges. Review their configuration and use an OS sandbox for untrusted repositories or agents.

Test and agent worktrees must permit Git to check every tracked file. The room rejects assume-unchanged and skip-worktree entries, including sparse checkouts using those flags. A post-run Git inspection catches changes to the branch, commit, tracked files and untracked files visible to Git. It cannot detect transient writes, ignored files, or writes outside the worktree.

A test receipt binds the observed exit/output to the tested commit and configured argument vector. A successful receipt under a different command, or a historical receipt without a matching command hash, is not evidence for the current configured gate. The receipt is not a guarantee of test quality, an immutable environment, or OS isolation; keep raw test output free of secrets.

Asynchronous dispatch uses a durable attempt fence and checks lease ownership before accepting the returned work. Expired leases alone do not prove an interrupted child has stopped. Do not clear a fence or issue overlapping operations until a trusted operator has inspected the worktree and established that previous subprocesses are no longer active. Follow the [offline recovery procedure](docs/operations.md#interruptions-cancellation-and-operator-recovery).

Usage figures depend on provider output and may be incomplete. The server records dispatched calls and separately tracks token/cost reporting; missing reports are unknown, not a zero charge. Manual submissions can still report usage cooperatively. Keep tokens and the room database private.
