SOH-EXTREME Linux/macOS audio CMake discovery fix

Cause: Ubuntu installs the Vorbis/Opus libraries and pkg-config metadata, but
SOH-EXTREME calls find_package(Vorbis REQUIRED) etc. without bundled find modules.
Installing libraries again will not generate VorbisConfig.cmake.

HOW TO APPLY
1. Extract this ZIP into your SOH-EXTREME checkout, preserving folders.
2. On Ubuntu run from the checkout root:
   bash install-audio-cmake-fix.sh
   bash build-linux.sh

The installer backs up the existing tools/build-unix.sh before changing it.
It adds a CMAKE_PROJECT_TOP_LEVEL_INCLUDES option to every cmake -S invocation
(including the dependency probe). The injected file extends CMAKE_MODULE_PATH.
Four Find modules discover ogg, vorbis, vorbisenc, vorbisfile, opus and opusfile
through pkg-config, and expose the imported target names SOH uses.

Ubuntu/Debian prerequisites (your auto-installer should handle these):
  sudo apt install libogg-dev libvorbis-dev libopus-dev libopusfile-dev pkg-config

macOS prerequisites (Homebrew):
  brew install pkg-config libogg libvorbis opus opusfile

Do not overwrite your Windows build scripts or delete build-linux.
This is a CMake package discovery fix, not proof that all C++ code builds.
