# SOH-EXTREME v4.0 changelog

[Published v3.5 release](https://github.com/Mikemik444/SOH_EXTREME-Extreme/releases/tag/v3.5) · [17 commits through `1b1be78`](https://github.com/Mikemik444/SOH_EXTREME-Extreme/compare/v3.5...1b1be7800b4dd7efcf9ab264bd1ea8feb5b2e1dc)

The SoH client and APWorld now report **4.0.0**. The published v3.5 APWorld identified itself as **1.8.22**. This release adds **11 settings** and expands **10 existing settings**. All 11 new settings default to off. Location counts below are before age splits and seed-specific exclusions.

## New settings

For settings marked **Shared or by age**, choose `false` to disable, `true` for a shared reward or unlock, or `age_dependent` to separate Child and Adult. The check count depends on which ages can use the location.

| YAML setting | Choices | What it changes |
| --- | --- | --- |
| `age_dependent_chests` | `off`, `overworld`, `dungeons`, `all` | Gives each eligible age its own chest reward and opened state. Treasure Chest Game prizes stay separate. |
| `song_check_locations` | `false`, `true` | Adds 20 song locations and 20 corresponding Song Effect items. Playing the song earns the check even if the effect is already unlocked. |
| `switch_sends_check` | Shared or by age | Adds checks for operating 76 physical switches. Six also have a separate Off action, for 82 possible actions. |
| `switch_flag_item` | Shared or by age | Shuffles 74 distinct switch unlocks before age splitting. Multiple switches can control the same flag. |
| `gossip_stone_read_checks` | Shared or by age | Adds 40 Gossip Stone reads, independent of hint text, NPC speech and fairy checks. |
| `breakable_sign_checks` | Shared or by age | Adds 35 wooden signs in the standard layout. A piece must actually break. Reading a sign has its own setting. |
| `shuffle_diving_game_rupees` | `false`, `true` | Adds 32 checks in total, with 5, 10 and 15 rupee checks across three rounds in Zora’s Domain, plus win checks for rounds two and three. Round one keeps its original Silver Scale reward. |
| `bombable_wall_checks` | `off`, `overworld`, `dungeons`, `all` | Awards checks for destroying 28 walls and floors plus the Child-only Dodongo’s Cavern entrance boulder. |
| `web_destruction_checks` | `false`, `true` | Adds seven Deku Tree web checks. Burn or break each web to collect it. |
| `shuffle_adult_link_ability_to_crawl` | `false`, `true` | Adds Adult Link Crawl as a progression item. The regular Crawl ability is still required when shuffled. |
| `shuffle_wallmaster_pickups` | `false`, `true` | Experimental. A grab at one of 11 Wallmaster sources sends you to a fixed one-way destination for that seed. Requires `shuffle_one_way_entrances`. Defeating the enemy is a separate check. |

### Switches and song effects

Switch checks and switch flags are independent. For example, this gives Child and Adult separate checks while letting both use the same unlock.

```yaml
switch_sends_check: age_dependent
switch_flag_item: true
```

Set both to `age_dependent` for separate checks **and** unlocks. Stepping on a plate can send its check before you own the flag. Receiving the flag applies its effect in the scene or on entry, without awarding the physical check. Timers, toggles and pressure plates then resume normal behavior. Age-specific flags stay with the correct age when saving or switching ages.

Song Effects work independently of Song Notes. Owned effects apply on scene entry or receipt in the scene. The Door of Time now opens visually along with its collision. The six Great Fairy fountains have separate identities. For Water Temple levels, approach an unlocked emblem to select the level. The Shadow Temple boat waits until you board.

## Expanded settings

- **Five more interactions can split by age.** `shuffle_grass`, `shuffle_rocks`, `shuffle_signs`, `npc_speech_sanity` and `shuffle_fountain_fairies` accept `false`, `true` and `age_dependent`. Hand-written YAML also accepts `age-dependent`. Grass and sign reading retain their previous area choices. Opening the Royal Family’s Tomb stays shared.
- **Four more Soul types support regions.** `shuffle_npc_soul`, `shuffle_pot_soul`, `shuffle_rock_soul` and `shuffle_boulder_soul` accept `false`, `true`, `regions` and `regions_and_global`. The last mode lets either a matching regional Soul or the global Soul satisfy the requirement.
- **Grass Souls** gain `regions_and_global` in `shuffle_grass_soul` alongside the existing regional and section options.

Regional Soul generation skips empty regions and accounts for objects that block progress even when the corresponding checks are off. Small rocks and the different boulder types have separate handling for Souls and strength. NPC Soul pickup text names the region, and grotto interactions use the region they came from.

## Check Finder, Item Tracker and multiplayer

- The default built-in Check Finder uses APWorld rules and items already applied to the save. Select **Use Universal Tracker (Archipelago)** to use the optional tracker and server-delivered inventory.
- Both modes use the active slot’s check IDs, including Archipelago-only checks. The list stays visible during recalculation, reducing the flicker when an item arrives. Startup and refreshes do less repeated work.
- Filter by age, scene or reachability, prioritize the current area, search by region, or show all unchecked locations. Technical room and door IDs and the advanced Check ID ledger help identify individual checks.
- Song Notes, Song Effects, Switch Flags and Abilities now have separate display controls. Show them in the main tracker, move them to separate windows or hide them. Individual song displays show button order and progress. Soul portraits and cross-age equipment icons have been refreshed.
- Change **DeathLink** from the connection menu. The override applies immediately and persists across reconnects. Choose **Use slot setting** to restore the seed’s setting.
- Fixed duplicate processing on reconnect and replay, slot-specific save handling, and shop entries that showed “No Item” or blocked valid purchases.

> **Manual collection affects the multiworld.** While connected, hold **Left Ctrl + Left Shift** and **left-click** an unchecked location in either tracker mode. This sends a real location check to Archipelago and can deliver the assigned item to another player.

## Reachability and gameplay fixes

### Dungeons

- **Deku Tree** — Basement Room 3 now checks the torch state. Flag 02 lights the torch and clears Web 5. Clearing Web 5 directly leaves the torch unlit. Using a stick or ordinary arrow for Web 4 requires a lit source. Usable direct fire is an alternative. The basement chest, floor web and both directions of the scrub room door have corrected requirements.
- **Dodongo’s Cavern** — Room 5’s switch now accounts for age, Climb and Grab. Eye switches require a usable projectile. Boss access respects the relevant flags, with corrected return routes after entering the boss area.
- **Ice Cavern** — Near-end ice checks now respect the room with four Freezards and the Silver Rupee gate. Blue Fire logic checks whether a refill is reachable, including the route past the stalagmites in the Water Trial in Ganon’s Castle.
- **Jabu-Jabu and Bottom of the Well** — Corrected Ruto escort and Big Octo door routes, Adult access to the well and crawl requirements.
- **Temples, Gerudo Training Ground and Ganon’s Castle** — Corrected switch-controlled shutters, including doors barred from only one side, shuffled room connections, key counts, damage requirements and Silver Rupee gates.

### Overworld and age rules

- **Age-specific obstacles** — Adult Link bypasses the missing Dodongo’s Cavern entrance boulder and Zora’s River boulders. Goron City’s bombable shop wall is Child-only. Adult Link opens the shop through the rolling Goron.
- **Cross-age equipment** — The existing `shuffle_cross_age_equipment` setting now has updated models, tracker levels and route checks. Level one lets Child use adult equipment. Level two also lets Adult use child equipment. You still need the item, ammunition or magic where applicable, and a route that works at your age.
- **Kokiri Forest and waterways** — Bean platform rupees require a planted bean or a valid alternate pickup route. Swimming, diving depth, Iron Boots and cross-age gear are checked on submerged routes around the Lost Woods, Zora’s River and Lake Hylia.
- **Grottos and Gossip Stones** — Corrected grotto return paths and stone identification, including Hyrule Field Open Grotto, both Zora’s Fountain stones and Temple of Time paths.
- **Other routes** — Corrected Gerudo guards, jail and membership access, heat and ledges after warping to Death Mountain Crater, Royal Family’s Tomb room access, Sacred Forest Meadow checks and nighttime access to the Treasure Chest Game. New seeds exclude unreachable conversations and guard crossings when skipping Child Zelda.

## Generation, downloads and upgrading

Generation reuses more reachability work on large seeds, validates location rules and excludes impossible age variants. On Windows, `Generate-SOH-Fast.cmd` uses the standard Archipelago installation and `--spoiler 1` to keep the item list while skipping the detailed playthrough.

| Download | Use |
| --- | --- |
| `SOH-EXTREME-v4.0-Windows-x64.zip` | Keep `soh.exe`, `APCpp.dll` and `soh.o2r` together. |
| `SOH-EXTREME-v4.0-Linux-x86_64.tar.gz` | Run `./launch.sh` with the included `libAPCpp.so` and `soh.o2r`. Older distributions may need a source build. |
| `soh_extreme.apworld` | Install this matching world in Archipelago and restart Archipelago and any trackers. |
| `SHA256SUMS-v4.0.txt` | Verify the release downloads. |

Supply your own `oot.o2r` or `oot.otr`. Linux users can point `SOH_EXTREME_AP_PATH` at their Archipelago installation or source checkout. Build helpers are available for Linux, WSL and macOS.

Generate a new seed for changed item or location settings. Existing seeds retain their original placements. The number of checks varies with the settings and layout.
