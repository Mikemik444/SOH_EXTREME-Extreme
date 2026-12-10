#!/usr/bin/env bash
set -Eeuo pipefail

say() { printf '\n[SOH Linux] %s\n' "$*"; }
die() { say "ERROR: $*" >&2; exit 1; }

# Called by BUILD_LINUX_WSL.cmd with the Windows checkout mapped to /mnt/<drive>/...
src="${1:-}"
[[ -n "$src" && -f "$src/CMakeLists.txt" ]] || die "Missing Windows source repository or CMakeLists.txt."
command -v git >/dev/null 2>&1 || die "Git is missing inside Ubuntu. Run: sudo apt-get update && sudo apt-get install -y git"
command -v python3 >/dev/null 2>&1 || die "Python3 is missing inside Ubuntu. Run: sudo apt-get install -y python3"

# Build in the Linux filesystem so that Windows compilation and caches are not affected.
dest="$HOME/SOH_EXTREME-Extreme-buildcopy"
remote="${SOH_EXTREME_SOURCE_REMOTE:-https://github.com/Mikemik444/SOH_EXTREME-Extreme.git}"

if [[ ! -d "$dest/.git" ]]; then
    [[ ! -e "$dest" ]] || die "The destination $dest already exists but is not a Git checkout. Not overwriting it."
    say "Cloning SOH-EXTREME into $dest"
    git clone --recurse-submodules "$remote" "$dest"
else
    say "Refreshing the dedicated Linux checkout from origin/main"
    # The hard reset is confined to the Linux build clone; no Windows files are reset.
    git -C "$dest" fetch origin main
    git -C "$dest" reset --hard origin/main
    git -C "$dest" submodule update --init --recursive
fi

[[ -f "$dest/CMakeLists.txt" ]] || die "Cloned repository is missing CMakeLists.txt."
[[ -f "$dest/build-linux.sh" ]] || die "Cloned repository is missing build-linux.sh."

# Critical: the fork's origin/main does not currently contain the libultraship
# debug module. The Windows checkout contains the four complete replacement files
# in this archive. Copy them AFTER the git reset and BEFORE CMake configure.
# This avoids requiring a push to GitHub just to build locally, and makes missing
# files fail immediately rather than after hundreds of compilation jobs.
debug_sources=(
    "libultraship/include/ship/debug/Console.h"
    "libultraship/include/ship/debug/CrashHandler.h"
    "libultraship/src/ship/debug/Console.cpp"
    "libultraship/src/ship/debug/CrashHandler.cpp"
)
say "Restoring the libultraship debug module from the Windows working tree"
for relative_path in "${debug_sources[@]}"; do
    windows_file="$src/$relative_path"
    linux_file="$dest/$relative_path"
    if [[ -f "$windows_file" ]]; then
        mkdir -p -- "$(dirname -- "$linux_file")"
        cp -f -- "$windows_file" "$linux_file"
    elif [[ -f "$linux_file" ]]; then
        # If upstream gains the missing module later, its tracked copy is fine.
        :
    else
        die "Missing $relative_path. Extract the replacement ZIP into your Windows repository root ($src), including the libultraship directory."
    fi
    [[ -s "$linux_file" ]] || die "Empty debug module file: $linux_file"
done
say "All four libultraship debug module files are present in the Linux build checkout."

# The Windows source has the corrected full Cmake/Utils.cmake. Main currently
# contains an accidentally overwritten compatibility wrapper, so restore the
# full original after resetting Linux's Git checkout.
utils="$src/Cmake/Utils.cmake"
[[ -f "$utils" ]] || die "Missing replacement Cmake/Utils.cmake in $src."
if ! grep -Fq 'macro(prepare_commands)' "$utils" ||
   ! grep -Fq 'function(add_custom_command_if)' "$utils" ||
   ! grep -Fq 'macro(use_props' "$utils"; then
    die "Cmake/Utils.cmake is still a broken wrapper; restore its complete version."
fi
mkdir -p -- "$dest/Cmake"
cp -f -- "$utils" "$dest/Cmake/Utils.cmake"
if [[ -L "$dest/CMake" ]]; then
    [[ "$(readlink -- "$dest/CMake")" == 'Cmake' ]] || die "Unexpected CMake symlink target; refusing to overwrite."
elif [[ -e "$dest/CMake" ]]; then
    [[ -d "$dest/CMake" ]] || die "CMake path exists but is not a directory: $dest/CMake"
    if [[ -f "$dest/CMake/Utils.cmake" ]] &&
       [[ "$(find "$dest/CMake" -mindepth 1 -maxdepth 1 | wc -l)" -eq 1 ]]; then
        rm -- "$dest/CMake/Utils.cmake"
        rmdir -- "$dest/CMake"
        ln -s Cmake "$dest/CMake"
    else
        cp -f -- "$utils" "$dest/CMake/Utils.cmake"
        for helper in "$dest/Cmake/"*.cmake; do
            [[ -f "$helper" ]] || continue
            name="$(basename -- "$helper")"
            [[ -e "$dest/CMake/$name" ]] || ln -s "../Cmake/$name" "$dest/CMake/$name"
        done
    fi
else
    ln -s Cmake "$dest/CMake"
fi

if [[ -f "$src/Cmake/SohExtremeCrashStack.cmake" ]]; then
    cp -f -- "$src/Cmake/SohExtremeCrashStack.cmake" "$dest/Cmake/SohExtremeCrashStack.cmake"
fi
say "Restored the original CMake utilities and corrected the case-sensitive Linux include."

# Invalidate only a stale Linux build cache, leaving Windows build files alone.
build_dir="$dest/build-linux"
cache="$build_dir/CMakeCache.txt"
if [[ -L "$build_dir" ]]; then
    die "Refusing to delete a symlinked build directory: $build_dir"
fi
if [[ -f "$cache" ]]; then
    cached_source="$(sed -n 's/^CMAKE_HOME_DIRECTORY:INTERNAL=//p' "$cache" | head -n 1)"
    cached_build="$(sed -n 's/^CMAKE_CACHEFILE_DIR:INTERNAL=//p' "$cache" | head -n 1)"
    if [[ "$cached_source" != "$dest" ]] ||
       { [[ -n "$cached_build" ]] && [[ "$cached_build" != "$build_dir" ]]; }; then
        say "Removing stale Linux-only CMake build cache (old source: ${cached_source:-unknown})"
        say "Clearing $build_dir; Windows build and source files are untouched."
        rm -rf -- "$build_dir"
    else
        say "Existing Linux CMake build cache matches this checkout; keeping it."
    fi
fi

# Fix Ubuntu's pkg-config discovery for the existing audio libraries.
if [[ -f "$dest/install-audio-cmake-fix.sh" ]]; then
    say "Enabling pkg-config discovery for Ogg, Vorbis, Opus, and OpusFile"
    (cd "$dest" && bash install-audio-cmake-fix.sh)
else
    say "WARNING: Audio CMake discovery helper is missing from this revision."
fi

say "Building native Linux executable"
(cd "$dest" && bash build-linux.sh)

say "Finished. Linux build output: $dest/artifacts/linux/"
