# Security policy

## Supported versions

| Version | Security updates |
| --- | --- |
| 0.4.x / latest release | Supported |
| Earlier pre-alpha builds | Unsupported; upgrade to the latest release |

## Report a vulnerability privately

Please **do not open a public issue** or post an exploit. Use [GitHub's private vulnerability reporting](https://github.com/Cry216/blood_ai_room/security/advisories/new) for `Cry216/blood_ai_room` and include affected version, reproduction steps, impact, and a proposed fix if available. Expect an initial acknowledgment within **72 hours**; this is a target, not a guarantee. If the private reporting form is unavailable, contact the repository maintainers privately before disclosing details.

## Threat model and limits

The single-owner `ai_room` server binds to **127.0.0.1**, and checks loopback `Host` and `Origin` headers against DNS rebinding. When `AI_ROOM_TOKEN` is set, an invalid or empty token fails closed and Bearer tokens are compared in constant time. The built-in Web UI uses a restrictive Content Security Policy beginning with `default-src 'none'`. The `ai_room.*` core must not use `std.sys.Process`, `pkg/tls`, or `unsafe` to inspect repositories or connect to public services.

**Out of scope / not security boundaries:** Do not expose the room directly to the public internet; use an independently audited TLS reverse proxy if remote access is needed. File leases are advisory coordination among cooperative agents, not operating-system locks or access control. Without `AI_ROOM_TOKEN`, other processes and users on the local machine can access the loopback room; do not assume untrusted local peers are isolated.
