#!/usr/bin/env bash
set -Eeuo pipefail

platform="${1:-}"
case "$platform" in linux|macos) ;; *) echo "Usage: bash tools/build-unix.sh linux|macos" >&2; exit 2 ;; esac
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
case "${platform}:$(uname -s)" in linux:Linux|macos:Darwin) ;; *)
    echo "[SOH build] ERROR: Build $platform on its corresponding native OS." >&2; exit 1 ;;
esac

say() { printf '\n[SOH build] %s\n' "$*"; }
die() { say "ERROR: $*"; exit 1; }
[[ -f "$root/libultraship/CMakeLists.txt" ]] || die "Missing internal libultraship source."

# These are the native prerequisite packages for the current project's CMake
# dependency declarations. Git-fetched dependencies are handled by CMake.
if [[ "$platform" == linux ]]; then
    command -v apt-get >/dev/null || die "Automatic Linux install currently supports Ubuntu/Debian (APT)."
    command -v dpkg-query >/dev/null || die "dpkg-query unavailable."
    packages=(
        build-essential cmake ninja-build git curl pkg-config python3 python3-venv
        libsdl2-dev libsdl2-net-dev libgl1-mesa-dev libglu1-mesa-dev libglew-dev
        libpulse-dev libasound2-dev zlib1g-dev libbz2-dev libzip-dev
        nlohmann-json3-dev libtinyxml2-dev libspdlog-dev
        libogg-dev libvorbis-dev libopus-dev libopusfile-dev
    )
    missing=()
    for p in "${packages[@]}"; do
        if ! dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -qx 'install ok installed'; then
            missing+=("$p")
        fi
    done
    if ((${#missing[@]})); then
        say "Installing missing Ubuntu/Debian packages: ${missing[*]}"
        if ((EUID == 0)); then apt-get update && apt-get install -y "${missing[@]}"
        else
            command -v sudo >/dev/null || die "sudo is needed to install dependencies."
            sudo apt-get update
            sudo apt-get install -y "${missing[@]}"
        fi
    else
        say "All required Ubuntu/Debian system packages are installed."
    fi
else
    command -v xcode-select >/dev/null || die "Xcode Command Line Tools required."
    xcode-select -p >/dev/null 2>&1 || die "Run 'xcode-select --install' and complete setup."
    command -v brew >/dev/null || die "Install Homebrew from https://brew.sh/ before building."
    # Homebrew formula names are not identical to CMake package names.
    packages=(cmake ninja git pkg-config sdl2 sdl2_net glew libzip nlohmann-json tinyxml2 spdlog libogg libvorbis opus opusfile bzip2)
    missing=()
    for p in "${packages[@]}"; do
        if ! brew list --versions "$p" 2>/dev/null | grep -q '[0-9]'; then missing+=("$p"); fi
    done
    if ((${#missing[@]})); then
        say "Installing missing Homebrew packages: ${missing[*]}"
        brew install "${missing[@]}"
    else
        say "All required Homebrew formulae are installed."
    fi
fi

# Guarantee a suitable CMake on Linux even if the distro ships an old version.
get_cmake_version() {
    command -v cmake >/dev/null 2>&1 || return 1
    cmake --version | sed -n '1s/.*version //p'
}
version_at_least() {
    local v="$1" required="$2" first
    first="$(printf '%s\n%s\n' "$required" "$v" | sort -V | head -n 1)"
    [[ "$first" == "$required" ]]
}
cmake_ver="$(get_cmake_version || true)"
if [[ -z "$cmake_ver" ]] || ! version_at_least "$cmake_ver" "3.26.0"; then
    if [[ "$platform" == linux ]]; then
        say "Installing CMake >=3.26 in an isolated local Python environment."
        command -v python3 >/dev/null || die "Python3 is missing."
        python3 -m venv "$root/.soh-build-tools"
        "$root/.soh-build-tools/bin/python" -m pip install --upgrade 'cmake>=3.26,<5'
        export PATH="$root/.soh-build-tools/bin:$PATH"
    else
        brew upgrade cmake || brew install cmake
    fi
fi
command -v cmake >/dev/null || die "CMake is still unavailable."
cmake_ver="$(get_cmake_version)"
version_at_least "$cmake_ver" "3.26.0" || die "CMake >=3.26 required, found $cmake_ver."
command -v ninja >/dev/null || die "Ninja unavailable."
command -v git >/dev/null || die "Git unavailable."

# On macOS, Homebrew's prefix may not be included in CMake's default search.
if [[ "$platform" == macos ]]; then
    brew_prefix="$(brew --prefix)"
    export CMAKE_PREFIX_PATH="${brew_prefix}${CMAKE_PREFIX_PATH:+;$CMAKE_PREFIX_PATH}"
fi

# Check actual package discovery before expensive fetch/build operations.
# The probe uses CMake configure mode because find_package() is not reliable
# for all imported-target packages in cmake -P script mode.
probe_src="$(mktemp -d "${TMPDIR:-/tmp}/soh-dependency-probe.XXXXXX")"
trap 'rm -rf "$probe_src"' EXIT
cat >"$probe_src/CMakeLists.txt" <<'CMAKE'
cmake_minimum_required(VERSION 3.26)
project(SohDependencyProbe LANGUAGES C CXX)
find_package(Python3 REQUIRED COMPONENTS Interpreter)
find_package(ZLIB REQUIRED)
find_package(BZip2 REQUIRED)
find_package(OpenGL REQUIRED)
find_package(SDL2 REQUIRED)
find_package(libzip CONFIG REQUIRED)
find_package(nlohmann_json CONFIG REQUIRED)
find_package(tinyxml2 CONFIG REQUIRED)
find_package(spdlog CONFIG REQUIRED)
find_package(Ogg REQUIRED)
find_package(Vorbis REQUIRED)
find_package(Opus REQUIRED)
find_package(OpusFile REQUIRED)
find_package(GLEW REQUIRED)
message(STATUS "SOH native dependency preflight passed")
CMAKE
say "Verifying CMake can discover required development libraries..."
cmake -DCMAKE_PROJECT_TOP_LEVEL_INCLUDES="$root/tools/cmake/unix-audio-modules.cmake" -S "$probe_src" -B "$probe_src/build" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  || die "CMake dependency probe failed; see the missing package immediately above."
say "Using CMake $cmake_ver on $(uname -s) $(uname -m)"

# Main build: separate caches for Windows, Linux and macOS.
build_dir="$root/build-$platform"
if [[ "$platform" == linux ]]; then
    build_dir="${SOH_LINUX_BUILD_DIR:-$build_dir}"
    if [[ -f "$build_dir/CMakeCache.txt" ]] &&
       ! grep -Fxq "CMAKE_HOME_DIRECTORY:INTERNAL=$root" "$build_dir/CMakeCache.txt"; then
        say "Leaving a different checkout's build cache alone."
        build_dir="$root/build-linux-$(printf '%s' "$root" | sha256sum | cut -c1-12)"
    fi
    export SOH_LINUX_BUILD_DIR="$build_dir"
fi
dist="$root/artifacts/$platform"
mkdir -p "$dist"
cmake -DCMAKE_PROJECT_TOP_LEVEL_INCLUDES="$root/tools/cmake/unix-audio-modules.cmake" -S "$root" -B "$build_dir" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
cmake --build "$build_dir" --target GenerateSohOtr --parallel 4
cmake --build "$build_dir" --target soh --parallel 4

if [[ "$platform" == linux ]]; then
    bash "$root/tools/package-linux.sh"
    exit 0
fi
assets="$build_dir/soh/soh.o2r"
[[ -s "$assets" ]] || die "Generated soh.o2r missing: $assets"
exe=""
for candidate in "$build_dir/soh.elf" "$build_dir/soh-macos" "$build_dir/soh" \
 "$build_dir/soh/soh.elf" "$build_dir/soh/soh-macos" "$build_dir/soh/soh"; do
    if [[ -f "$candidate" && -x "$candidate" ]]; then exe="$candidate"; break; fi
done
[[ -n "$exe" ]] || die "Game executable not found in build output."
cp -f "$assets" "$dist/soh.o2r"
cp -f "$exe" "$dist/$(basename "$exe")"
if [[ -f "$root/soh_extreme.apworld" ]]; then
    cp -f "$root/soh_extreme.apworld" "$dist/"
fi
say "Native build output: $dist"
say "Check external runtime dependencies before distributing this directory."
