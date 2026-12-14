SOH-EXTREME for Linux

Extract the full tar.gz into a writable directory. Leave libAPCpp.so and
soh.o2r beside soh.elf. Run ./launch.sh from a terminal. The launcher sets
the game directory and passes through any arguments.

Place your own compatible oot.o2r or oot.otr beside launch.sh. The package only
includes the port resources. Keep a backup of your saves and settings when
moving from a different build.

Archipelago and the built-in tracker

Install the included soh_extreme.apworld in your Archipelago custom_worlds
directory and restart Archipelago. Use the matching version for generation
and tracking. For a source installation, set SOH_EXTREME_AP_PATH to the
directory containing Launcher.py. For a native launcher, point it at
ArchipelagoLauncher or its directory. A source install uses .venv/bin/python3
if present. SOH_EXTREME_AP_PYTHON can override that interpreter.

Example for a source installation

    SOH_EXTREME_AP_PATH="$HOME/Archipelago" ./launch.sh

The worker runs when an authenticated Archipelago gameplay save is loaded.
The Linux launcher needs the same tracker support as your Archipelago install.
A Windows ArchipelagoLauncher.exe cannot serve as the native Linux launcher.

Linux requirements

The provided x86_64 binary was built on Ubuntu 26.04 with glibc 2.43 and
requires GLIBCXX_3.4.32. Older distributions should build from source.
Runtime dependencies include SDL2, SDL2_net, OpenGL, libzip, tinyxml2,
spdlog, fmt, zlib, bzip2, Ogg, Vorbis and OpusFile. Use a working OpenGL
driver. For Archipelago 0.6.8 use a supported Python such as 3.12.

Diagnostics

    sha256sum --quiet -c SHA256SUMS
    ldd ./soh.elf

The libAPCpp.so line should point inside this directory. If any host libraries
are missing, install their Linux packages or rebuild for your distribution.
A newer glibc or libstdc++ may be required on older distributions.
