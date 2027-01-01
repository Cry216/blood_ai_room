# macOS: choose the correct download

Look at **Apple menu → About This Mac**. Apple M-series chips need the `macos-arm64` archive; Intel processors need `macos-x86_64`. Both targets require **macOS 15 or newer**. Choose by chip, not the name of your MacBook or the architecture reported by a Terminal running under Rosetta. Use only assets present for the **same release**: an arm64 archive will not run on an Intel Mac. Do not rename archives to switch architectures.

1. From the release page download the archive for your chip and the associated `SHA256SUMS.txt`. Run `shasum -a 256 "/path/to/downloaded.tar.gz"` and compare the full digest with the entry for that exact filename. A checksum detects a damaged or substituted download relative to the manifest, but does not prove who built it.
2. Extract it into its own folder. From Terminal in the extracted folder, run `./ai_room --version`. The v1.1.0 binary reports `blood-ai-room 1.1.0 (blood 0.0.25)`. If extraction lost the executable bit, use `chmod u+x ./ai_room`.
3. Run `./ai_room start "/absolute/path/to/your/git-repo"` and open **the loopback URL it prints**. Use an existing repository with at least one commit. The room is a native executable, not an app to drag into Applications. Ctrl-C stops the room; stopping it does not erase its history.
4. Git is required for worktrees. The optional CSV repair replay also needs Python 3 and exercises real Git worktrees and test receipts without a model account; see [the replay](../examples/README.md). Running real model agents additionally requires the particular CLIs and their normal authorization.

**If macOS blocks the download:** the proposed release build uses an *ad hoc* signature, not an Apple Developer ID or notarization. Apple may block quarantined downloads. Do not disable Gatekeeper or remove quarantine globally. Verify the release source and digest; on a managed Mac ask the administrator, or build from reviewed source on Apple Silicon. See [Apple’s guidance for blocked apps](https://support.apple.com/en-us/102445). A successful code-signature integrity check by itself does not prove publisher identity.

## Build or validate from source

The pinned [Blood 0.0.25 targets](https://github.com/anomalyco/blood/blob/427981f4d5a53da52eaa1f70b75170bd23c2de46/docs/targets.md) include both Mac architectures; its distributed Mac **compiler** runs on Apple Silicon. To build an Intel executable, use that compiler on an Apple Silicon Mac, not in an Intel terminal. Use a native macOS 15+ arm64 shell, Xcode Command Line Tools with a macOS 15+ SDK, and Blood 0.0.25. In the source repository:

```sh
blood pkg fetch
mkdir -p "$PWD/dist/mac-arm" "$PWD/dist/mac-intel"
bash tools/macos/build.sh arm64 "$PWD/dist/mac-arm/ai_room"
bash tools/macos/build.sh x86_64 "$PWD/dist/mac-intel/ai_room"
```

The build script requires a **new output file**, checks target metadata and signs ad hoc. Never substitute an x86_64 process running under Rosetta for a native Intel acceptance run. On a matching Mac, run `bash tools/macos/verify.sh arm64 "/full/path/to/extracted/ai_room"` (or `x86_64` on Intel); use the same extracted executable to start a room and run the CSV replay. This checks the matching hardware, Mach-O architecture, deployment floor, system-library imports, signature integrity and runtime version. A successful cross-build or static inspection alone is **not** evidence that a release ran natively; consult the actual run for the release you download.

## Case-sensitive and case-insensitive volumes

Scopes name Git paths, not filesystem objects. Automatic work and recovery conservatively **refuse** potentially overlapping paths (including case-only variants and ambiguous Unicode components), even on a case-sensitive Mac volume. If two intended tasks are serialized, finish or recover the older one, then retry the other. No spelling is rewritten or used to expand a card's allowed changes. This is coordination between cooperative client processes, not an isolation sandbox or a promise to detect arbitrary symlink/hardlink aliases. For a failed or interrupted operation, follow [offline recovery](operations.md#interruptions-cancellation-and-operator-recovery); do not merely delete the fence or wait for a lease to expire.
