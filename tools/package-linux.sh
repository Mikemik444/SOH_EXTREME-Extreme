#!/usr/bin/env bash
# Package only release files. Personal game archives, preferences and saves
# never enter the staging directory.
set -Eeuo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
build="${SOH_LINUX_BUILD_DIR:-$root/build-linux}"
dist="$root/artifacts/linux"
arch="$(uname -m)"
bundle="SOH-EXTREME-linux-$arch"
mkdir -p "$dist"
stage="$(mktemp -d "$dist/.staging.XXXXXXXX")"
trap 'rm -rf -- "$stage"' EXIT
out="$stage/$bundle"
mkdir "$out"
install -m 755 "$build/soh.elf" "$build/libAPCpp.so" "$out/"
install -m 644 "$build/soh/soh.o2r" "$out/"
if [[ -s "$build/gamecontrollerdb.txt" ]]; then
    install -m 644 "$build/gamecontrollerdb.txt" "$out/"
fi
# Rebuild from this checkout so tracker logic and the client agree.
python3 -B "$root/package_soh_extreme.py"
install -m 644 "$root/soh_extreme.apworld" "$out/"
install -m 644 "$root/tools/linux-README.txt" "$out/README.txt"
if [[ -d "$build/assets" ]]; then
    cp -R "$build/assets" "$out/assets"
fi
if [[ -d "$root/licenses" ]]; then cp -R "$root/licenses" "$out/licenses"; fi
if [[ -f "$root/LICENSE" ]]; then cp "$root/LICENSE" "$out/"; fi
cat > "$out/launch.sh" <<'SH'
#!/usr/bin/env bash
set -e
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
exec ./soh.elf "$@"
SH
chmod 755 "$out/launch.sh"
(
    cd "$out"
    deps="$(env -u LD_LIBRARY_PATH ldd -r ./soh.elf 2>&1)"
    if [[ "$deps" == *"not found"* || "$deps" == *"undefined symbol"* ]] ||
       ! grep -Fq "libAPCpp.so => $PWD/libAPCpp.so " <<<"$deps"; then
        printf '%s\n' "$deps" >&2
        echo "The staged Linux runtime failed its dependency check." >&2
        exit 1
    fi
    find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS
)
tar -C "$stage" -czf "$stage/$bundle.tar.gz" "$bundle"
gzip -t "$stage/$bundle.tar.gz"
mv -f -- "$stage/$bundle.tar.gz" "$dist/$bundle.tar.gz"
# Preserve the direct-run layout used by the native build scripts.
cp -R "$out/." "$dist/"
echo "Linux release ready in $dist/$bundle.tar.gz"
