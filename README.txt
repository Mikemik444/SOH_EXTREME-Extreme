SOH-EXTREME — vendored libultraship CMake path fix
Based on GitHub main commit 6cd4180cd83fa619a90e7224dbc9f35b0b3571b7.

The current repo already has the full libultraship/ folder.
This patch updates 2 build-source files to use bb/libultraship instead of bb/../libultraship.

From your bb repository root, run:
  git apply --check libultraship-path-fix.patch
  git apply libultraship-path-fix.patch

Then reconfigure your CMake build directory before compiling; existing build-vs caches may still contain references to the old dependency location.

This is a standard git diff, not a script; no runtime, game logic or assets are modified.
The change is untested as a full Windows/Linux/macOS build.
