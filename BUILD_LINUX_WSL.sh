#!/usr/bin/env bash
set -Eeuo pipefail

say() { printf '\n[SOH Linux] %s\n' "$*"; }
die() { say "ERROR: $*" >&2; exit 1; }

# Called by BUILD_LINUX_WSL.cmd. Argument is the path to the Windows-side
# checkout expressed as /mnt/<drive>/... by wslpath.
src="${1:-}"
[[ -n "$src" && -f "$src/CMakeLists.txt" ]] || die "Missing Windows source repository or CMakeLists.txt."
command -v git >/dev/null 2>&1 || die "Git is missing inside Ubuntu. Run: sudo apt-get update && sudo apt-get install -y git"
command -v python3 >/dev/null 2>&1 || die "Python3 is missing inside Ubuntu. Run: sudo apt-get install -y python3"

# Always build on the Linux filesystem, separate from the Windows checkout.
dest="$HOME/SOH_EXTREME-Extreme-buildcopy"
remote="${SOH_EXTREME_SOURCE_REMOTE:-https://github.com/Mikemik444/SOH_EXTREME-Extreme.git}"

if [[ ! -d "$dest/.git" ]]; then
    [[ ! -e "$dest" ]] || die "The destination $dest already exists but is not a Git checkout. Not overwriting it."
    say "Cloning SOH-EXTREME into $dest"
    git clone --recurse-submodules "$remote" "$dest"
else
    say "Refreshing the dedicated Linux checkout from origin/main"
    # Do not reset anything in the user's Windows checkout.
    git -C "$dest" fetch origin main
    git -C "$dest" reset --hard origin/main
    git -C "$dest" submodule update --init --recursive
fi

[[ -f "$dest/CMakeLists.txt" ]] || die "Cloned repository is missing CMakeLists.txt."
[[ -f "$dest/build-linux.sh" ]] || die "Cloned repository is missing build-linux.sh."

# WSL builds from an independent GitHub checkout, so repository-local
# replacement CMake files must be copied AFTER git reset. This does not
# modify the Windows build or reapply source patches.
for rel in CMake/Utils.cmake Cmake/SohExtremeCrashStack.cmake; do
    [[ -f "$src/$rel" ]] || die "Missing source replacement file: $src/$rel. Extract the source ZIP to the Windows repository root first."
    mkdir -p -- "$(dirname -- "$dest/$rel")"
    cp -f -- "$src/$rel" "$dest/$rel"
done
say "Installed complete Linux CMake compatibility files into the dedicated checkout."


# A previous build-linux cache may have been copied from E:\test\bb or a
# different Ubuntu checkout. CMake will reject it because CMAKE_HOME_DIRECTORY
# and/or CMAKE_CACHEFILE_DIR contain the old absolute directory. git reset
# does not remove untracked build directories, so explicitly check here.
build_dir="$dest/build-linux"
cache="$build_dir/CMakeCache.txt"
if [[ -L "$build_dir" ]]; then
    die "Refusing to delete a symlinked build directory: $build_dir"
fi
if [[ -f "$cache" ]]; then
    cached_source="$(sed -n 's/^CMAKE_HOME_DIRECTORY:INTERNAL=//p' "$cache" | head -n 1)"
    cached_build="$(sed -n 's/^CMAKE_CACHEFILE_DIR:INTERNAL=//p' "$cache" | head -n 1)"
    # Some CMake versions omit CMAKE_CACHEFILE_DIR; that is fine.
    if [[ "$cached_source" != "$dest" ]] ||
       { [[ -n "$cached_build" ]] && [[ "$cached_build" != "$build_dir" ]]; }; then
        say "Removing stale Linux-only CMake build cache (old source: ${cached_source:-unknown})"
        say "Clearing $build_dir; the Windows build and source files are untouched."
        rm -rf -- "$build_dir"
    else
        say "Existing Linux CMake build cache matches this checkout; keeping it."
    fi
fi

# Required on Ubuntu when Vorbis/Ogg/Opus are available via pkg-config but
# the distribution does not provide *Config.cmake package files.
if [[ -f "$dest/install-audio-cmake-fix.sh" ]]; then
    say "Enabling pkg-config discovery for Ogg, Vorbis, Opus, and OpusFile"
    (cd "$dest" && bash install-audio-cmake-fix.sh)
else
    say "WARNING: Audio CMake discovery helper is missing from this revision."
fi

say "Building native Linux executable"
(cd "$dest" && bash build-linux.sh)

say "Finished. Linux build output: $dest/artifacts/linux/"
