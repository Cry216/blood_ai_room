#!/usr/bin/env bash
# CI only; run Linux package installs in the ephemeral, digest-pinned Jammy container.
set -euo pipefail
: "${GITHUB_PATH:?run only in CI}" "${GITHUB_ENV:?run only in CI}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
if [[ "$(uname -s)" == Linux ]]; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get -q update
  apt-get -qy install --no-install-recommends file curl ca-certificates gnupg binutils build-essential git python3 xz-utils
  arch="$(dpkg --print-architecture)"
  case "$arch" in amd64|arm64) ;; *) echo "unsupported architecture: $arch" >&2; exit 1;; esac
  export GNUPGHOME="$tmp/gnupg"; mkdir -m 700 "$GNUPGHOME"
  fingerprint=6084F3CF814B57C1CF12EFD515CF4D18AF4F7421
  curl --proto '=https' -fsSL --retry 3 https://apt.llvm.org/llvm-snapshot.gpg.key -o "$tmp/signing.asc"
  gpg --batch --import "$tmp/signing.asc"
  gpg --batch --export "$fingerprint" > "$tmp/llvm.gpg"
  test -s "$tmp/llvm.gpg"
  actual="$(gpg --batch --with-colons --show-keys "$tmp/llvm.gpg" | awk -F: '$1=="fpr"&&!found{print $10;found=1}')"
  [[ "$actual" == "$fingerprint" ]]
  install -m 0644 "$tmp/llvm.gpg" /usr/share/keyrings/ai-room-llvm.gpg
  echo "deb [arch=$arch signed-by=/usr/share/keyrings/ai-room-llvm.gpg] https://apt.llvm.org/jammy/ llvm-toolchain-jammy-18 main" > /etc/apt/sources.list.d/ai-room-llvm.list
  apt-get -q update
  apt-get -qy install --no-install-recommends clang-18
  /usr/lib/llvm-18/bin/clang --version
  echo /usr/lib/llvm-18/bin >> "$GITHUB_PATH"
  echo BLOOD_CC=/usr/lib/llvm-18/bin/clang >> "$GITHUB_ENV"
else
  [[ "$(uname -s)-$(uname -m)" == Darwin-arm64 ]] || { echo "Blood requires an Apple Silicon macOS build host" >&2; exit 1; }
  xcrun --find clang
fi
rev=427981f4d5a53da52eaa1f70b75170bd23c2de46
curl --proto '=https' --retry 3 -fsSL "https://raw.githubusercontent.com/anomalyco/blood/$rev/tools/install/install.sh" -o "$tmp/install.sh"
expected=274a4dcb8b763c0f565110f77aa764f26b1d46dd071cbed569ecf195ede8adb3
if [[ "$(uname -s)" == Linux ]]; then got="$(sha256sum "$tmp/install.sh")"; else got="$(shasum -a 256 "$tmp/install.sh")"; fi
[[ "${got%% *}" == "$expected" ]]
sh "$tmp/install.sh" --version 0.0.25
echo "$HOME/.blood/bin" >> "$GITHUB_PATH"
"$HOME/.blood/bin/blood" --version
