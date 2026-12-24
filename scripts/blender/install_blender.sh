#!/usr/bin/env bash
# Install exactly the requested Blender release; never run an unverified archive.
set -euo pipefail
version="${BLENDER_VERSION:-4.5.0}"
[[ "$version" =~ ^4\.5\.[0-9]+$ ]] || { echo "Unsupported Blender version: $version" >&2; exit 1; }
archive="blender-${version}-linux-x64.tar.xz"
checksum="blender-${version}.sha256"
runner_tmp="${RUNNER_TEMP:-${TMPDIR:-/tmp}}"
cache="${BLENDER_CACHE_DIR:-$runner_tmp/blender-downloads}"
install="$runner_tmp/blender"
mkdir -p "$cache" "$install"
cd "$cache"
verify() {
  [[ -s "$archive" && -s "$checksum" ]] || return 1
  local digest
  digest="$(awk -v name="$archive" '$2==name || $2=="*"name {print $1}' "$checksum")"
  [[ "$digest" =~ ^[0-9a-fA-F]{64}$ ]] || return 1
  printf '%s  %s\n' "$digest" "$archive" | sha256sum --check --strict
}
fetch() {
  curl --fail --location --silent --show-error --retry 2 --retry-all-errors \
    --retry-delay 2 --connect-timeout 15 --max-time 240 \
    --proto '=https' --proto-redir '=https' "$1" -o "$2"
}
if ! verify; then
  rm -f "$archive" "$checksum"
  # Official mirror service first, then the original origin and listed mirrors.
  bases=(
    "https://mirror.blender.org/release/Blender4.5"
    "https://download.blender.org/release/Blender4.5"
    "https://ftp.nluug.nl/pub/graphics/blender/release/Blender4.5"
    "https://mirror.clarkson.edu/blender/release/Blender4.5"
  )
  ok=0
  for base in "${bases[@]}"; do
    echo "Attempting Blender ${version}: $base"
    rm -f "$archive" "$checksum" "$archive.part" "$checksum.part"
    if fetch "$base/$checksum" "$checksum.part" &&
       fetch "$base/$archive" "$archive.part"; then
      mv "$checksum.part" "$checksum"
      mv "$archive.part" "$archive"
      if verify; then ok=1; echo "Verified download: $base"; break; fi
    fi
    echo "::warning::Download or checksum verification failed: $base"
  done
  rm -f "$archive.part" "$checksum.part"
  if [[ "$ok" != 1 ]]; then
    rm -f "$archive" "$checksum"
    echo "::error::All Blender download sources failed; refusing to run unverified Blender."
    exit 1
  fi
else
  echo "Using checksum-verified cached archive"
fi
bin="$install/blender-${version}-linux-x64"
if [[ ! -x "$bin/blender" ]]; then
  tar -xJf "$archive" -C "$install"
fi
"$bin/blender" --version | tee "$runner_tmp/blender-version.txt"
grep -Fqx "Blender $version" <(head -n 1 "$runner_tmp/blender-version.txt")
[[ -n "${GITHUB_PATH:-}" ]] && echo "$bin" >> "$GITHUB_PATH" || true
