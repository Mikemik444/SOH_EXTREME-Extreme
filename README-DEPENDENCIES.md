# SOH-EXTREME native prerequisites (audited from GitHub CMake files)

## Native Linux (Ubuntu/Debian)
Run `bash build-linux.sh` in the repository root. The script detects missing
APT development packages and installs only missing packages with sudo.
CMake 3.26+ is enforced and bootstrapped in `.soh-build-tools` if needed.
It then runs an actual configure-mode CMake dependency discovery probe.

## Native macOS
Run `bash build-macos.sh`. Apple's Xcode Command Line Tools and Homebrew must
already be installed. Missing Homebrew formulae are installed automatically.
For Homebrew setup, see https://brew.sh/.

## What is checked?
- C/C++ build tools, Ninja, Git, Python and CMake 3.26+
- SDL2 and SDL2_net, OpenGL/GLEW/GLU, audio development packages
- zlib, BZip2, libzip, nlohmann-json, tinyxml2, spdlog
- Ogg, Vorbis, Opus and OpusFile
- Vendor dependencies downloaded by CMake FetchContent (ImGui, StormLib,
  APCpp, prism, monocypher and others) are managed during full configure.

The script does NOT automatically fix incompatible C++ source code, patch
mismatches, missing private assets or incomplete packaged runtime libraries.
The real application is not certified until native builds and runtime tests
succeed on both operating systems.

Extract the ZIP over the repository root. Existing Windows build.cmd is
untouched. The existing Windows WSL launcher calls tools/build-unix.sh,
so it benefits from the preflight update as well.
