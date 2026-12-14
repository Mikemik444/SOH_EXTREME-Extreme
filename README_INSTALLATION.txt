SOH_EXTREME: Zora River DOWNSTREAM parity + grotto Gossip Reads
================================================================
SOURCE: user's latest archipelago.zip, with the accumulated previous all-check
APWorld corrections; exact full native C++ source from the connected GitHub
Mikemik444/SOH_EXTREME-Extreme repository as of 2026-12-11.

CONTENTS -- COMPLETE REPLACEMENT FILES (no diffs, no .ps1)
 archipelago/soh_extreme/_vendor_oot_soh/location_access/overworld/zoras_river.py
 archipelago/soh_extreme.apworld
 soh/Enhancements/randomizer/location_access/overworld/zoras_river.cpp
 src/overlays/actors/ovl_En_Gs/z_en_gs.h
 archipelago/soh_extreme/tests/test_downstream_and_grotto_reporting.py

FIX 1: Zora's River -> ZR Front (downstream) no longer needs uphill boulders,
Adult age, Silver Scale, or Hover Boots. It requires Swim when shuffled; when
Shuffle Swim is off that ability is innate. The opposite (ZR Front -> upper
Zora's River) direction retains its original boulder/scale/age/hover gate.
This matches arriving from Lost Woods' underwater shortcut or Zora's Domain,
then descending the river to reach the Hyrule Field exit.

FIX 2: Grotto first-talk Gossip Read AP checks (11): include exact native
z_en_gs.h with accepted-talk callback, parameters, active/checked verification,
and durable AP report. A replacement APWorld alone cannot make an old native
executable send gossip checks. The 38 total Gossip Read IDs in the APWorld
have not been expanded. Gossip reads are distinct from song fairies/hints.

HOW TO INSTALL
 1. Close the game and Archipelago Launcher.
 2. Extract this ZIP into E:\test\bb preserving directory paths.
 3. Before overwriting either native source file, compare/backup if you have
    local uncommitted edits to those exact files; GitHub may be older.
 4. Install the included archipelago/soh_extreme.apworld into Archipelago
    Launcher. Restart Archipelago so the APWorld reloads.
 5. Rebuild SOH_EXTREME native Windows game by running `build` in E:\test\bb.
    The new `soh.exe` must actually be launched, not an older binary.
 6. Visit a first-time unreported grotto Gossip Stone with
    Gossip Stone Read Checks enabled in the seed.

AUTOMATED TESTS
 Python: py -3 -m unittest discover -s archipelago\soh_extreme\tests -p test_downstream_and_grotto_reporting.py -v
 This test suite uses the real AP region-edge lambdas (512 inventory/setting
 states), validates native directed parity, matches all 11 grotto ids/params,
 checks existing song/entrance expression retention, and compiles/runs the C
 accepted-talk wrapper with a simulated active/received AP session.

LIMITATIONS -- IMPORTANT
 These tests are focused, not exhaustive. They do NOT certify all 4,745
 active-seed checks, every random entrance pairing, every switch/song option,
 or live in-game reporting. Those still require seed and game-level tests.
 The user's last 'src/soh' upload was oot(1).o2r (assets), NOT a source ZIP.
 Consequently the native files come from GitHub and may differ from local
 uncommitted versions. Do not overwrite local source changes blindly.
