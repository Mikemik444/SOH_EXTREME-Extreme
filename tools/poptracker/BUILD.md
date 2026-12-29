# Building the PopTracker pack

Run `python build.py` with Pillow installed. The checked-in catalog contains APWorld item and location names, option enumerations, song lengths, check metadata, physical room and source-region associations. It contains no placement data. Update these JSON tables when the AP catalog changes. The original badge textures are in art. The map labels need Segoe UI, DejaVu Sans or the POP_FONT and POP_FONT_BOLD environment variables.

Run `python verify.py SOH-EXTREME-PopTracker.zip` for structural validation. The pack should load with a server-only active list, including on earlier SOH-EXTREME 4.0 slots. Loading an unrecognized AP number should leave it visible under Other checks. Test a new slot, a repeated receipt, world and age filters, a scene transition, an expired packet, and a reconnect before distributing a change.

See README.md for the local map conversion, launcher, and APWorld integration. Only distribute the base ZIP. Do not include any local game archive, private configuration, screenshots or converted map resources.


## Area maps

The area indices in regional_maps.py match atlas_map.points. Each of the 34 areas has a base 860 by 400 diagram under art/plans and nine overlapping 2x views. The source survey.json maps decimal AP location IDs to [x,y,kind,room] in the base diagram, with -1 for an unknown room. Kind 1 records the object, 2 the entrance to its area, 3 an actor spawn or game host and 4 a room estimate. The file includes separate location IDs for age and world variants. Check the scene for the ID in the native shuffle tables or the APWorld catalogs before adding a position. Leave unsupported IDs out of the survey to retain them in Unpinned.

The build packs the four values into an integer per ID. atlas.lua projects the active markers into a shared 43 by 20 grid of Lua items from cells.lua. A zoom view numbered z from 1 to 9 uses (2x - 430 * ((z-1) % 3), 2y - 200 * floor((z-1)/3)). Keep the diagram and the survey aligned when changing map bounds. The plan overlays do not use local game textures.

## Button input and redraws

Navigation controls use Lua click callbacks. The builder exports button codes and their images in scripts/buttons.lua. Load the definitions and cells.lua before layouts so every item is registered. Keep toggle items for received equipment. Use SOHSetButton to update a navigation highlight without triggering a click.

After building, run `python test_logic.py` with Lua 5.4 available or set LUA54_DLL to the shared library. The suite exercises repeated clicks, pan boundaries, marker selection and overview updates. In PopTracker, test World on a slot with several worlds and check for execution limits when receiving a large inventory. The overview cache is rebuilt in batches, keyed by world, age, logic result, online state and completion count.

## Standalone rules

New normally generated seeds carry poptracker_logic in the player slot. The APWorld compiles the graph after seed validation. It uses the existing per-slot graph and resolved options. It never includes item placements. The graph's g field is a semicolon-separated list of integer gates. Gate 0 is false, 1 is true and -1 is unknown. An i gate tests a received item ID and quantity. The a, o and t gates represent all, any and a threshold. The c field maps a check ID to child and adult output gates. Cyclic region and event dependencies are settled from the least fixed point. A second pass with unknown inputs enabled distinguishes unresolved checks from blocked checks.

For legacy rooms, profiles.lua contains generated gates with additional inputs for clock, bridge, prices and shuffled vanilla shelf contents. Use a development Archipelago environment with the matching world's sources and PopLogic.py on its package path. Run `python profiles.py slot.json rules.profile` on an offline test slot, then `python profilesdata.py first.profile second.profile` with all profiles to refresh profiles.lua. Build normally. Only standard, unshuffled entrance configurations should be added as legacy profiles. Check the options against another roll and compare outputs against NativeFinder. Never publish server connection details, slot snapshots, player YAMLs or placed items.

For offline testing, run `python test_logic.py` with a Lua 5.4 library installed and the pack built. Set LUA54_DLL to a library file if needed. The tests simulate the AP callbacks without the game or a server. They check active and inactive Boss Key conditions, shuffled shop stock and the seven 4.0 locations in Saria's House.
