## Summary

<!-- What changed, why, and any CLI, MCP, schema, or UI impact? -->

## Verification

- [ ] `blood --frozen check --all-errors` passes.
- [ ] `blood lint` reports 0 findings.
- [ ] `blood test --show-output` has 0 failed, skipped, or refused tests.
- [ ] `blood build ai_room.main -o ./ai_room` succeeds (or the Windows `.exe` equivalent).
- [ ] `ai_room.*` introduces no `std.sys.Process`, `0.0.0.0` binds, `pkg/tls`, or `unsafe`.
- [ ] Files are UTF-8 without BOM, LF-only, with no unintended control bytes.
- [ ] Ubuntu, Windows, and macOS arm64 CI checks pass before merging.
