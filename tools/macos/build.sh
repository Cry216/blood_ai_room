#!/usr/bin/env bash
# Run on Apple Silicon; the pinned Blood installer has no Intel-host compiler.
set -euo pipefail
die() { printf 'macOS build: %s\n' "$*" >&2; exit 1; }
[[ $# == 2 ]] || die 'usage: bash tools/macos/build.sh arm64|x86_64 /absolute/path/to/ai_room'
case "$1" in arm64) target=macos-arm64 ;; x86_64) target=macos-x64 ;; *) die 'unsupported architecture';; esac
arch_name=$1; output=$2
[[ "$output" == /* && -d "$(dirname "$output")" && ! -e "$output" && ! -L "$output" ]] || die 'use a new absolute output file in an existing directory'
[[ $(uname -s) == Darwin && $(uname -m) == arm64 ]] || die 'build on a native Apple Silicon Mac with Xcode Command Line Tools'
case "$(blood --version)" in 'blood 0.0.25 ('* | 'blood 0.0.25') ;; *) die 'Blood 0.0.25 required';; esac
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
root=$(CDPATH= cd -- "$script_dir/../.." && pwd -P)
stage=$(mktemp -d "$(dirname "$output")/.ai-room-mac.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
export MACOSX_DEPLOYMENT_TARGET=15.0 BLOOD_CPU=generic
(cd "$root"; blood --frozen build ai_room.main --release --target "$target" -o "$stage/ai_room")
chmod 0755 "$stage/ai_room"
# Identity "-" is ad hoc integrity only; do not imply Developer ID or notarization.
/usr/bin/codesign --force --sign - --timestamp=none --identifier ai_room "$stage/ai_room"
bash "$script_dir/verify.sh" "$arch_name" "$stage/ai_room" --metadata-only
# Same-filesystem atomic, no-clobber publication into the caller's staging area.
ln "$stage/ai_room" "$output"
