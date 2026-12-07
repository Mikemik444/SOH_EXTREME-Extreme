#!/usr/bin/env bash
set -Eeuo pipefail

platform="${1:-}"
case "$platform" in
  linux|macos) ;;
  *) echo "Usage: bash tools/build-unix.sh linux|macos" >&2; exit 2 ;;
esac

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

case "$platform:$(uname -s)" in
  linux:Linux|macos:Darwin) ;;
  *) echo "ERROR: Selected $platform but running on $(uname -s)." >&2; exit 1 ;;
esac

for tool in cmake ninja git; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "ERROR: Missing $tool. Install the native build prerequisites first." >&2
    exit 1
  fi
done

cmake_version="$(cmake --version | head -n1)"
echo "Using $cmake_version"
echo "Building for $platform on $(uname -m)"

# Updated SOH-EXTREME repository vendors libultraship under its source root.
if [[ ! -f "$root/libultraship/CMakeLists.txt" ]]; then
  echo "ERROR: Vendored libultraship is missing at:" >&2
  echo "  $root/libultraship" >&2
  echo "Restore the libultraship directory from the updated repository." >&2
  exit 1
fi

build_dir="$root/build-$platform"
dist_dir="$root/artifacts/$platform"
mkdir -p "$dist_dir"

cmake -S "$root" -B "$build_dir" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON

# Match the Windows script: build game resources before the executable.
cmake --build "$build_dir" --target GenerateSohOtr --parallel 4
cmake --build "$build_dir" --target soh --parallel 4

assets="$build_dir/soh/soh.o2r"
if [[ ! -s "$assets" ]]; then
  echo "ERROR: Asset generation did not produce $assets" >&2
  exit 1
fi
cp -f "$assets" "$dist_dir/soh.o2r"

# CMake may place the executable under either the build root or a nested folder.
executable=""
for candidate in \
  "$build_dir/soh.elf" "$build_dir/soh-macos" \
  "$build_dir/soh" "$build_dir/soh/soh.elf" \
  "$build_dir/soh/soh-macos" "$build_dir/soh/soh"; do
  if [[ -f "$candidate" && -x "$candidate" ]]; then
    executable="$candidate"
    break
  fi
done

if [[ -z "$executable" ]]; then
  echo "ERROR: Compilation completed but the expected executable was not found." >&2
  exit 1
fi

cp -f "$executable" "$dist_dir/$(basename "$executable")"
echo
echo "Native executable and soh.o2r placed in: $dist_dir"
echo "NOTE: Extra shared libraries/runtime assets may also be required."
echo "NOTE: This does not package the Archipelago .apworld (Windows build.cmd handles it separately)."
