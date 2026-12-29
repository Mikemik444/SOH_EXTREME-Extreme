# Water Temple and switch logic audit

## Results for the current seed

Both the built-in finder and Universal Tracker reconstructed all 25,902 location IDs. I replayed the captured inventory offline, treating the reported checks as unchecked for the test. Both tracker snapshots returned the same statuses. No server checks were sent, and no save was modified.

| Child check | With Hover Boots and no Child Water Temple flags | Without Hover Boots | With flag 61 instead of boots | Boots and flag 62 |
| --- | --- | --- | --- | --- |
| Door 21, Outside Dragon Room to Dragon Room | Reachable | Blocked | Reachable | Reachable |
| Door 21, Dragon Room to Outside Dragon Room | Reachable | Blocked | Reachable | Reachable |
| Room 9 Tektite, night | Reachable | Blocked | Reachable | Reachable |
| Room 8 switch, actor 7 | Reachable | Blocked | Reachable | Reachable |
| Three Jets Tektite 1, night | Blocked | Blocked | Blocked | Reachable |
| Three Jets Tektite 2, night | Blocked | Blocked | Blocked | Reachable |
| Room 9 crystal, actor 2 | Reachable | Reachable | Reachable | Reachable |
| Three Jets floor plate | Reachable | Blocked | Blocked | Reachable |

The table holds the rest of this inventory constant. In this state Hover Boots also give access to the block room stairs. With the boots removed, flags 24 and 62 together restored both Three Jets checks. The Adult variants of 61 and 62 did not unlock their Child routes.

## Why the checks changed

- Room 9 has 260 units between the lips along the walls and 320 down the center. The player confirmed the Hover Boots route in-game. The Door 21 checks remain available by this route. The river approach also works with flag 58 and its traversal requirements. The shutter at the Dragon Chest has its own flag 27.
- The crystal at Z −1034 is on the approach side of the jet at Z −1265. Its check no longer requires first crossing the gap.
- Room 15 has three water jets controlled by flag 62. The gap between banks is at least 500 units. The near plate can be pressed before owning the flag. The two Tektite pickups now require access to the far bank. The alternate Adult canal approach still works.
- The in-game check tooltips describe these approaches. Location IDs, placements and the active server were left unchanged.

## Settings coverage

Each cell gives the number of generated checks with a route at full inventory. Zero were unreachable under the tested rules. Columns combine the cross-age equipment setting and the Dark World dungeon layout. All 36 configurations used Dark World, medallion effects, age and time enemy drops, and the same seed number and base player settings. Entrance shuffling and tricks were off.

| Switch flag items | Switch checks | Cross-age off, standard | Cross-age off, MQ | Cross-age on, standard | Cross-age on, MQ |
| --- | --- | ---: | ---: | ---: | ---: |
| Off | Off | 22,028 | 20,563 | 27,021 | 25,027 |
| Off | Shared | 22,250 | 20,817 | 27,243 | 25,281 |
| Off | Age-dependent | 22,281 | 20,857 | 27,397 | 25,450 |
| Shared | Off | 22,028 | 20,563 | 27,021 | 25,027 |
| Shared | Shared | 22,250 | 20,817 | 27,243 | 25,281 |
| Shared | Age-dependent | 22,281 | 20,857 | 27,397 | 25,450 |
| Age-dependent | Off | 22,028 | 20,563 | 27,021 | 25,027 |
| Age-dependent | Shared | 22,250 | 20,817 | 27,243 | 25,281 |
| Age-dependent | Age-dependent | 22,281 | 20,857 | 27,397 | 25,450 |

## Additional tests

- In each configuration I examined 40 directed switch routes for each age. This includes an optional bow trick route that remains disabled under these settings. I removed the queried age’s flags and checked the gates. With flag items off I compared against normal switch operation.
- In the age-dependent MQ configuration I removed and restored 133 normal-layout flag items and 163 MQ flag items individually. All 76 normal switch placements were represented. The 11 MQ layouts covered all 108 switch actors and 898 cataloged locations across both ages. None of those MQ switches required its own flag item to trigger.
- One complete 25,450-check generation passed placement and victory checks. The other configuration tests checked construction, IDs and full-inventory access without performing full item placement.
- 348 Python tests and 20 compiled tests passed. The Windows and Linux builds and the checksums for the Windows ZIP, Linux ZIP and Linux tarball were verified.

## Scope

These tests exercise rule evaluation, tracker output, and selected missing-item cases. Full inventory alone cannot demonstrate that every route works with partial inventory. The tests do not cover every combination of unrelated settings or physical pickup and network delivery of every check. The player verified the Dragon Room hover route in-game.
