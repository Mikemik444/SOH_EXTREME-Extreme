# SOH-EXTREME for PopTracker 0.36

## Connect and play

1. Put SOH-EXTREME-PopTracker.zip in PopTracker's packs folder. Keep one copy. Reload the SOH-EXTREME pack and check for version 1.2.1.
2. Use the AP button in PopTracker and enter your server and the player name assigned to your SOH-EXTREME slot. Add a password if needed. A green AP icon only confirms a connection. If the pack names another game, disconnect with AP and reconnect under the SOH-EXTREME player name on that server.
3. Choose Map, then click a green square. The list puts reachable checks first. Status can filter the list to just reachable checks.

The pack reads resolved settings, checked locations and item receipts from Archipelago. It runs the reachability rules inside PopTracker. You can play with SoH closed. No worker, Python installation, player YAML or launcher is required for tracking. The pack never sends checks.

## Where the logic comes from

**Slot logic** uses the check rules included in seeds generated with the updated APWorld and normal placement logic. Only the person generating a new seed needs to install that APWorld. An existing server keeps its original slot data.

**Pack logic** uses bundled rules for recognized earlier configurations, including the 3,249-check and 5,235-check 4.0 configurations. The pack compares settings that affect the rules. For example, Triforce Hunt ignores the randomized Boss Key thresholds. The server supplies the actual prices, time and bridge settings. You can reconnect to an existing async without changing the host.

**Unmatched slot** means an older slot does not match an included configuration, or the server has no supported rules. Unknown checks remain gold. The pack still shows receipts and completed checks. When a similar configuration exists, the header shows the first differing setting. You can review the server values under Settings. The PopTracker log lists the remaining differences.

The solver uses permanent progression and attainable conditions from the APWorld. Temporary conditions like current ammo and the exact in-game clock are not live inputs. A green square means you can reach a remaining check by an allowed route. It may require changing time or moving to another room. Use Age and World to narrow the route.

## Optional shortcuts

The bundled launcher can reuse the server and slot saved by SoH. Put the path to shipofharkinian.json in soh-config.path beside the launcher. Start SOH-EXTREME.cmd uses Python 3. On Linux run `python3 start_soh_tracker.py --exe /path/to/poptracker`. Use the AP button for a password-protected room.

Only Auto scene needs the optional SoH scene feed. Start the launcher and enable the in-game tracker with normal info logging to logs/Ship of Harkinian.log. When Auto scene is lit, a scene or room change opens Area maps and selects the matching area and room when known. Switch Auto scene off to browse freely. Shared interiors may only resolve to the previous area. The pack ignores any reachability lists sent with a scene update.

## Area maps

Open **Area maps** and pick a place such as Kokiri or Water. You can also choose a square on **Map** and click **Area maps >**. **All Hyrule** returns to the overview.

* A numbered square groups nearby checks in the current view. A single check has a plain square. A plus means more than 50. Green means at least one of the grouped checks is reachable. Click the square for individual names and statuses. Click it again to clear the selection.
* Right-click a spot or select a square and click **Zoom 2x**. While zoomed, use the four arrows or click empty map space near an edge or corner to move. Right-click near an edge to move even if a marker is in the way. Left-clicking a marker always shows its checks. The standalone pack uses clicks for panning. Holding and dragging is unavailable.
* Click **Zoom 2x** again to zoom out. **All checks** restores the full area while keeping your World, Age and Status filters.
* Click World, Age, Status, Room or Page repeatedly to cycle. A dim World button means this slot has one world. Dim Room or Page buttons mean the selected area and filters have no other room or page. Dim pan arrows show the boundaries of the map.
* Use **< Room** and **Room >** to distinguish stacked dungeon floors or interiors. Set Group to rooms to browse by room. **Unpinned** lists checks without a reliable position in this view. Use **Other** for global checks.
* The diagrams are north-up projections of the game areas. **Object** marks a recorded position. **Entrance** groups checks at the way in, **Spawn** marks a starting point and **Room** marks a room estimate. Markers snap to a grid. Floors can overlap and MQ uses the same overview with its own check records. Turn off **Auto scene** to keep browsing when Link moves.

## Map and Locations

Hover a square to see its name in the PopTracker status bar. Click a large square for an area or a little square for a house, shop, grotto or other subarea. Nearby squares are grouped around the area. They don't show the exact coordinates of every object. Global checks and warp songs are under Other checks. The list on the right gives the check name, status, room or place when known, and its AP number. Clicking squares and tabs never sends location checks.

Green means the local rules show at least one unchecked location is reachable. Gold means the answer is unknown. Red means nothing remaining there is in normal logic. Grey means no checks are left under the selected age and world. The white border shows your selection. The right side uses the chosen status filter. The Hyrule overview shows remaining checks. Area maps follow the current status filter. The counts on the location tabs give reachable and remaining checks when logic is available.

Use Locations to pick an area, room or building. All rooms restores the whole area. Floor cycles the available floor maps. Group switches between rooms and types. Age includes shared checks. World selects Light, Dark or an enabled medallion run. These are manual filters. The game log alone cannot establish the active world. Master Quest rooms keep their own list and do not use mismatched regular dungeon minimaps. Some checks have no published room. Look under Area only or All rooms.

## Use your own SoH maps

The distributable uses an original Hyrule diagram. For the game's maps and gear icons, run this command from the PopTracker folder with your own extracted resource archive.

```
python skin.py "/path/to/oot.o2r" packs/SOH-EXTREME-PopTracker.zip SOH-local.zip
```

Keep the original ZIP as a backup outside packs and move SOH-local.zip into packs. Keep the personalized ZIP private. The tool reads the archive without changing it.

## What the connection shares

The launcher writes a short-lived .soh-extreme-poptracker.json file in your home directory with the log path, server fingerprint and slot. It contains no password. The managed SoH worker reads the latest numeric scene and room and sends those numbers and logic results through Archipelago Bounce to the same slot. The AP server relays the data. Raw log text and the path stay on your machine. The launcher removes its subscription on normal exit. A stale subscription expires after 24 hours. Restart the launcher after changing servers.
