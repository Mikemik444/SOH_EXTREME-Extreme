SOH-EXTREME TARGETED GAME / APWORLD LOGIC REPAIR
==============================================

This update corrects SEVEN original C++ and Python source files, including:
1. Receiving a permanent switch-effect item no longer submits a physical switch AP check.
2. Standing on a floor switch or physically striking an eye/crystal switch still submits the corresponding On check, even if the switch flag is already set.
3. Song spots submit an AP check on real performance of their song, independently from receipt of the shuffled effect item.
4. Prevent repeated switch/song submissions for already-reported checks.
5. Hammer is a valid break method in the APWorld for authored breakable wall/floor checks (the special DMT entrance boulder keeps its explosion rule).
6. Exact-identity Graveyard Shield Grave breakable wall check (NEW ID 9820030); requires a new seed.
7. Raise Dodongo's Cavern 2F Floor 2 from the ground-floor lobby region to its upstairs room path (further physical validation advised).
8. Fix a missing physical destruction-report callback for Bg_Bombwall actors.
9. Later diving rounds are gated by earlier round reachability, not by owning the randomly placed Silver Scale item.

Install:
 - Extract ZIP into the root of E:\test\bb (alongside build.cmd).
 - Run APPLY_LOGIC_FIX.cmd once (requires Python 3).
 - The script checks ALL source anchors before writing, creates backups in
   SOH_LOGIC_BACKUP_20261209 and writes FULL source replacement files to
   SOH_EXTREME_FULL_LOGIC_REPLACEMENT_FILES.zip.
 - Build your Windows game from the modified checkout.
 - Recreate archipelago/soh_extreme.apworld using your existing clean packager.
 - Generate a new AP seed for the new Graveyard check.

This is not a full game-wide logic certification. Runtime checks, odd room
geometry, seed beatability, mixed entrance/door combinations and Linux builds
still require separate actual tests. It is intentionally fail-closed: unknown
source revisions halt rather than applying guesswork.

No .ps1, .patch, or binary executable files are included.

Automatic APWorld packaging is included:
- The Windows command script runs package_soh_extreme.py after source checks.
- Output: archipelago/soh_extreme.apworld (valid single lowercase directory).
- Also writes repository-root soh_extreme.apworld for the Linux build script.
- Ubuntu/Linux: run `bash APPLY_LOGIC_FIX.sh` from the repository root.
- The package only contains two Python programs, the source application
  commands and this README. It generates full replacement sources from the
  repository's actual revision; there is no .patch or .ps1 file.
