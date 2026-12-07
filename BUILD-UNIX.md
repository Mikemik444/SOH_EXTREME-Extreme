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

The asset archive `soh.o2r` and executable are copied only on successful
build. `soh_extreme.apworld` is copied if present; it is **not generated** by
these scripts. Runtime libraries and additional assets might still be needed.

## Known status / limitations

Both scripts use the repository's existing native CMake targets. They do not
prove that all current C++ code is portable to Linux/macOS. Platform-specific
compile/link errors or third-party dependency issues may still need source
changes. The scripts automatically normalize CRLF line endings in vendored
libultraship patch files to prevent the ImGui patch error previously seen on
WSL Windows-drive checkouts. The original Windows `build.cmd` is unchanged.

For a cloned repository, merge `.gitattributes` with any custom rules in your
existing file. It preserves LF for patches and shell scripts.
