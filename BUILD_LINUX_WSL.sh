#!/usr/bin/env bash
# Build the local working tree on ext4. This cache is private to this script.
set -Eeuo pipefail
src="$(realpath -e -- "${1:-$(dirname -- "${BASH_SOURCE[0]}")}")"
[[ -f "$src/CMakeLists.txt" && -f "$src/build-linux.sh" && -f "$src/libultraship/CMakeLists.txt" ]] || {
    echo "Expected a complete SOH-EXTREME source tree at $src" >&2
    exit 1
}
if ! command -v rsync >/dev/null; then
    echo "Install rsync in Ubuntu first with sudo apt-get install rsync" >&2
    exit 1
fi
key="$(printf '%s' "$src" | sha256sum | cut -c1-16)"
cache="${XDG_CACHE_HOME:-$HOME/.cache}/soh-extreme/wsl-$key"
dest="$cache/source"
mkdir -p -- "$cache"
exec 9>"$cache/build.lock"
flock -n 9 || { echo "A build is already using $cache" >&2; exit 1; }
if [[ ! -e "$dest" && ! -L "$dest" ]]; then
    mkdir "$dest"
    printf '%s\n' "$src" > "$cache/source.path"
fi
[[ -d "$dest" && ! -L "$dest" && -f "$cache/source.path" &&
   "$(cat "$cache/source.path")" == "$src" && ! -e "$dest/.git" ]] || {
    echo "Refusing to update unrecognized cache at $dest" >&2
    exit 1
}
# Only mirror the build inputs. Excluded build products stay in the cache.
echo "Syncing $src to $dest"
rsync -rlt --delete --exclude='.git' --exclude='__pycache__' --exclude='.venv' \
    --exclude='*.pyc' --exclude='*.apworld' --exclude='oot.o2r' --exclude='oot.otr' \
    --include='/archipelago/' --include='/archipelago/soh_extreme/***' --exclude='/archipelago/*' \
    --include='/C[Mm]ake/***' --include='/libultraship/***' --include='/Torch/***' \
    --include='/assets/***' --include='/include/***' --include='/licenses/***' \
    --include='/macosx/***' --include='/platform/***' --include='/soh/***' --include='/src/***' --include='/tools/***' \
    --include='/CMakeLists.txt' --include='/properties.h.in' --include='/LICENSE*' \
    --include='/package_soh_extreme.py' --include='/build-linux.sh' --exclude='/*' \
    "$src/" "$dest/"
# A Windows checkout may have CRLF even in scripts and third-party patches.
sed -i 's/\r$//' "$dest/build-linux.sh" "$dest/tools/build-unix.sh" "$dest/tools/package-linux.sh"
find "$dest/libultraship" -type f -name '*.patch' -exec sed -i 's/\r$//' {} +
bash "$dest/build-linux.sh"
name="SOH-EXTREME-linux-$(uname -m).tar.gz"
mkdir -p "$src/artifacts/linux"
cp "$dest/artifacts/linux/$name" "$src/artifacts/linux/$name.tmp"
cmp "$dest/artifacts/linux/$name" "$src/artifacts/linux/$name.tmp"
mv -f -- "$src/artifacts/linux/$name.tmp" "$src/artifacts/linux/$name"
echo "Windows workspace package ready at $src/artifacts/linux/$name"
