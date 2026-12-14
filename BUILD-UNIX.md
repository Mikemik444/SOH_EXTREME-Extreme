# SOH-EXTREME — native Linux and macOS builds

## Linux (Ubuntu / Debian, including WSL2)

Run `bash build-linux.sh` in the repository root. The script checks required
system packages and uses `sudo apt-get` to install missing ones. It also
checks that CMake is at least 3.26. If necessary, it installs a separate CMake
copy in `.build-tools/cmake-venv`, leaving the system's CMake untouched.

The script requires an Ubuntu/Debian distribution with `apt-get` and
`dpkg-query`. `sudo` may ask for a password. Internet access is required for
missing packages and fetched build dependencies. It checks dependencies known
to be needed, but future/optional CMake requirements may still need additions.

For Windows with Ubuntu WSL2, run `BUILD_LINUX_WSL.cmd` in this checkout.
Install rsync in Ubuntu if missing. The helper mirrors local build inputs into
a generated directory under `~/.cache/soh-extreme` and copies the verified
tarball back to `artifacts/linux/`. Changes in the generated mirror are
overwritten by subsequent runs. The helper leaves your Git clones alone.
Use LF line endings for shell scripts.

## macOS (Intel or Apple Silicon)

Run `bash build-macos.sh` in the repository root. The script checks Xcode
Command Line Tools and requests installation through Apple's own installer if
missing; finish this process and rerun the script. It then checks Homebrew,
installs it using the official installer if necessary, and installs missing
CMake, Ninja, Git, pkg-config, SDL2, SDL2_net, and GLEW packages. The installer
may request administrator authorization. Native architecture is used.

## Outputs

- Linux: `artifacts/linux/`, build cache: `build-linux/`
- macOS: `artifacts/macos/`, build cache: `build-macos/`

The Linux build produces `SOH-EXTREME-linux-<architecture>.tar.gz` with
the executable, libAPCpp.so, soh.o2r, extractor resources, a matching
soh_extreme.apworld built from the current source, and a launcher. The
packager checks dynamic linking and writes SHA256SUMS. Extract it, place
your own compatible oot.o2r or oot.otr alongside launch.sh, then run
`./launch.sh`. See `tools/linux-README.txt` for tracker setup. Rebuild
locally if your distribution lacks the required runtime library versions.
Set SOH_LINUX_BUILD_DIR to an absolute path to override the build cache.

The macOS script copies an existing APWorld if present. Additional runtime
libraries may be required. The Windows build.cmd is unchanged.
