SOH_EXTREME Logic Audit Series - First Verified Source Corrections
================================================================

What is actually included
-------------------------
1. Complete replacement native game source:
   soh/Enhancements/randomizer/location_access/overworld/lost_woods.cpp
2. Complete replacement Archipelago source:
   archipelago/soh_extreme/_vendor_oot_soh/location_access/overworld/lost_woods.py
3. A read-only, dependency-free source audit:
   tools/audit_soh_extreme_logic.py

No patches, diffs, Powershell scripts, or copies of your save files are present.
No prebuilt .apworld is included: replacing it from an older snapshot would lose
newer source updates. Use the repository's existing official packager instead.

Corrected logic
---------------
The 8 Lost Woods submerged-shortcut rupee checks now allow one of two real
routes, while retaining the physical Child and Swim requirements:
  * Swim + Silver Scale;
  * Swim + Iron Boots usable by Child through Progressive Cross-Age Equipment.

The C++ native route checks Bronze Scale's swim-capability flag together with
Silver Scale, or usable Iron Boots. In the AP rule, can_swim() and can_use()
apply the equivalent Swim, Cross-Age and Iron Boots gates. Climb is not an
underwater rupee pickup method; it gates other ladders and climbs elsewhere.

Install on the Windows source checkout
--------------------------------------
A. Back up the SOH_EXTREME source tree and your original .apworld if needed.
B. Extract this ZIP into E:\test\bb, preserving paths and replacing the two
   source files. The auditor is a new file under tools/.
C. In Command Prompt in E:\test\bb, run the repository's existing packager:

      py -3 package_soh_extreme.py

   The official packager builds archipelago\soh_extreme.apworld from the CURRENT
   full source tree, not from an older snapshot. It also copies that to the
   repository root. Install the lowercase file in the Archipelago Launcher,
   then close/restart Archipelago to load the new world.
D. Build the Windows game using your existing working build command:

      build

E. Run the read-only audit against the complete current source checkout:

      py -3 tools\audit_soh_extreme_logic.py

   It creates soh-logic-audit-report.json and
   soh-logic-audit-report-coverage.csv in the current directory. The coverage
   CSV has one row per statically declared check ID, explicitly indicating
   whether a check has only structural coverage or a targeted matrix test.

   A mismatched .apworld will be flagged as APWORLD_SOURCE_DRIFT. If you see
   this after packaging, verify that the official lowercase .apworld was
   rebuilt and installed, not an older uppercase archive.

Verified locally, using an extracted APWorld snapshot + current GitHub source
-------------------------------------------------------------------------
* Native lost_woods.cpp source reconstructed exactly from current GitHub blob
  b77a22e508bc45dee63e831ad87c20a9344c8da6 before the intentional edits.
* AP lost_woods.py source byte-equivalent to GitHub blob
  b7522915cef980d5ae23683f10fc2e27a74251ab after normalizing CRLF.
* 152 Python modules parsed successfully.
* 2,416 declared stock vendor location enums, 451 regions, 282 item enums,
  76 EXTREME-specific option fields, 1,684 entries in the static vendor
  location catalog.
* 3,904 statically declared check IDs inventoried with no collisions.
* 1,536 AP and 1,536 native modeled age/item/Swim/Climb scenarios passed.
* Rebuilt an archive in the isolated test workspace, passed ZIP CRC and
  source-content comparison. No source drift after repack.

NOT VERIFIED AND NOT CLAIMED
----------------------------
* Every possible setting permutation across all EXTREME option fields.
* Every path between generated entrance-randomizer destinations.
* All dynamically generated scene/door/age variants in the live 4,745-check seed.
* Archipelago fill solvability, Universal Tracker live receipt/age state, or
  actual in-game check sending under your exact seed.
* A complete Windows or Linux C++ build in this environment.

The audit is a START to a tracked exhaustive audit, not proof that all game
logic is correct. Do not regard a STATIC_PASS result as a runtime certification.
