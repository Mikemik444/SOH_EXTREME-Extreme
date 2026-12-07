SOH-EXTREME MULTIPLATFORM BUILD LAUNCHER - updated repository version

Extract into the repository root E:\test\bb and preserve the tools subfolder.
Double-click build-multiplatform.bat to choose Windows, Linux or macOS.

Windows runs the existing build.cmd.
Linux builds inside WSL2 Ubuntu; install native build dependencies first:
sudo apt update
sudo apt install -y build-essential ninja-build git pkg-config libsdl2-dev libsdl2-net-dev libgl1-mesa-dev libpulse-dev libasound2-dev
Ensure CMake >=3.26 (Ubuntu's default version may be older).

macOS runs through SSH to a real Mac with a checkout of the repository,
Xcode command line tools, CMake >=3.26 and Ninja. Local changes are not
automatically synced.

The UPDATED repository correctly vendors libultraship at bb/libultraship.
The Unix script now validates this internal path, not ../libultraship.

This is a build launcher, not a promise of tested Linux/macOS compatibility.
Dependencies, platform-specific source, runtime assets and .apworld packaging
may still require changes. Windows build.cmd retains its existing build flow.
