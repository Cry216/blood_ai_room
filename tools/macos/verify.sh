#!/usr/bin/env bash
# Native, fail-closed checks on the *extracted* product, not the checkout.
set -euo pipefail
die() { printf 'macOS verification: %s\n' "$*" >&2; exit 1; }
[[ $# == 2 || ( $# == 3 && "${3:-}" == --metadata-only ) ]] || die 'usage: bash tools/macos/verify.sh arm64|x86_64 /absolute/path/to/ai_room [--metadata-only]'
arch_name=$1; bin=$2
case "$arch_name" in arm64|x86_64) ;; *) die 'unsupported architecture';; esac
[[ $(uname -s) == Darwin ]] || die 'a real macOS host is required; no native result recorded'
[[ "$bin" == /* && -f "$bin" && ! -L "$bin" && -x "$bin" ]] || die 'expected an extracted executable at an absolute path'
[[ $(/usr/bin/lipo -archs "$bin") == "$arch_name" ]] || die 'wrong Mach-O slice(s)'
/usr/bin/otool -l "$bin" | awk '
    $1=="cmd" { cmd=$2; if(cmd=="LC_RPATH") rpath=1; if(cmd=="LC_BUILD_VERSION") build++ }
    cmd=="LC_BUILD_VERSION" && $1=="platform" && ($2=="1" || toupper($2)=="MACOS") { mac++ }
    cmd=="LC_BUILD_VERSION" && $1=="minos" && $2 ~ /^15\.0(\.0)?$/ { floor_ok++ }
    END { exit !(build==1 && mac==1 && floor_ok==1 && !rpath) }' || die 'expected macOS deployment target 15.0 and no runtime search paths'
/usr/bin/otool -L "$bin" | awk '
    NR==1 { next }
    { line=$0; sub(/^[[:space:]]+/, "", line);
      sub(/ \(compatibility version .*/, "", line);
      if(line !~ /^\/usr\/lib\// && line !~ /^\/System\/Library\//) bad=1;
      if(line ~ /^\/usr\/lib\/libSystem(\.B)?\.dylib$/) libsystem=1 }
    END { exit !(libsystem && !bad) }' || die 'unexpected non-system or missing runtime dependency'
/usr/bin/codesign --verify --strict --verbose=2 "$bin"
if [[ "${3:-}" == --metadata-only ]]; then
    echo "metadata verified for $arch_name; executable not run"
    exit 0
fi
[[ $(uname -m) == "$arch_name" ]] || die 'hardware/runner does not match this archive'
translated=$(/usr/sbin/sysctl -in sysctl.proc_translated)
[[ "${translated:-0}" == 0 ]] || die 'Rosetta execution does not count as native Intel verification'
version=$("$bin" --version)
[[ "$version" == 'blood-ai-room 1.1.0 (blood 0.0.25)' ]] || die "unexpected executable version: $version"
printf 'native %s | macOS %s | %s\n' "$arch_name" "$(/usr/bin/sw_vers -productVersion)" "$version"
