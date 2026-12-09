#!/usr/bin/env bash
set -Eeuo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$root"
[[ -f CMakeLists.txt && -f build-linux.sh ]] || {
  echo 'ERROR: Place this file in the SOH-EXTREME repository root.' >&2
  exit 1
}
if [[ -f install-audio-cmake-fix.sh ]]; then
  bash install-audio-cmake-fix.sh
fi
bash build-linux.sh
