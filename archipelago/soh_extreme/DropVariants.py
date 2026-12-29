"""Physical drop slots. The original ID remains the shared/Child/day ID."""
from dataclasses import replace

from .EnemyDropLocations import ENEMY_DROP_LOCATIONS

NIGHT = 20_000_000
ADULT = 70_000_000


# Room numbers are per scene. Door_Shutter types 1 (side 1) and 7 (side 0),
# room-clear chests, ice shutters and room timers persist the enemy clear bit.
# Include rooms with dedicated clear controllers (Big Octo, Dark Link, Bow).
CLEAR_ROOMS = {
    0: {1, 9},                       # Deku Tree
    1: {15},                         # Dodongo's Cavern
    2: {6, 8, 9, 10, 11, 12},       # Jabu Jabu
    3: {6, 10, 18, 21},             # Forest Temple
    4: {3, 15, 24},                 # Fire Temple
    5: {2, 13, 18, 19},             # Water Temple
    6: {1, 10, 17, 20, 27},         # Spirit Temple
    7: {1, 4, 7, 11, 14, 16, 17, 19, 20},  # Shadow Temple
    8: {0, 4},                       # Bottom of the Well
    9: {1, 7},                       # Ice Cavern
    10: {0, 2, 4},                   # Ganon's Tower
    11: {1, 2, 3, 5, 7, 10},        # Training Ground
    13: {2, 3, 5, 8, 9},            # Ganon's Castle
    62: {2, 7},                      # Grottos
    65: {0},                         # Royal Family's Tomb
}

# Persistent switches, collectibles and scripted fights outside those rooms.
ONCE_PER_AGE = frozenset({
    *range(9800044, 9800048),  # Dodongo's Cavern Lizalfos pairs
    9800186,                   # Fire Temple switch-bound false door
    *range(9800450, 9800454),  # Fortress key guards
    9800485,                   # Nabooru
    9800536,                   # Sacred Forest Meadow gate Wolfos
    *range(9800729, 9800736),  # Well coffins stay open
    *range(9800566, 9800570),  # Poe Sisters (controller identities)
})

# Actor_Spawn only suppresses enemies on clear. Flying pots, wall spiders
# and ordinary false doors use prop, NPC or background actor categories.
TIME_SHARED = frozenset(
    e.address for e in ENEMY_DROP_LOCATIONS
    if e.address in ONCE_PER_AGE or (
        e.room in CLEAR_ROOMS.get(e.scene_id, ()) and e.actor_id not in (0x11D, 0x095, 0x1C1)
    )
)


def variants(source, mode, *, legacy=False):
    # Bits describe Child day/night and Adult day/night respectively. Never
    # create an extra reward for an age or time when the actor cannot spawn.
    available = source.spawn_mask
    if source.actor_id == 0x01D:
        available &= 5  # Buried Peahats only spawn larvae after dark.
    ages = (False, True) if mode in (2, 4) else (None,)
    split_time = mode in (3, 4) and (legacy or source.address not in TIME_SHARED)
    times = (False, True) if split_time else (None,)
    for adult in ages:
        for night in times:
            mask = available
            if adult is not None:
                mask &= 12 if adult else 3
            if night is not None:
                mask &= 10 if night else 5
            if not mask:
                continue
            address = source.address + (ADULT if adult else 0) + (NIGHT if night else 0)
            name = source.name + (' [Night]' if night else '') + (' [Adult]' if adult else '')
            yield address, name, mask, adult, night


# Keep every issued name/address registered even when new seeds omit it.
NAME_TO_ID = {name: address for e in ENEMY_DROP_LOCATIONS
              for address, name, *_ in variants(e, 4, legacy=True) if address != e.address}
for mode in (2, 3):
    for e in ENEMY_DROP_LOCATIONS:
        NAME_TO_ID.update({name: address for address, name, *_ in variants(e, mode, legacy=True)
                           if address != e.address})


def create(world, source, region):
    from . import SohExtremeLocation
    mode = world.options.shuffle_enemy_drops.value
    active = world.passthrough.get('extreme_active_locations') if world.using_ut else None
    # The server snapshot, never the installed client version, selects the rules.
    legacy = world.using_ut and not world.passthrough.get("extreme_soh_cvars", {}).get("EnemyDropRevision", 0)
    for address, name, mask, adult, night in variants(source, mode, legacy=legacy):
        if active is not None and address not in active:
            continue
        # A closed vanilla grave cannot be pulled by Child during the day.
        # Never require a local enhancement for a new seed. Retain previously
        # issued slots for trackers, and respect a shuffled physical entrance.
        if (source.scene_id == 0x3F and night is False and active is None
                and not world.options.shuffle_grotto_entrances.value):
            mask &= 0b1100
            if not mask:
                continue
        loc = SohExtremeLocation(world.player, name, address, region)
        region.locations.append(loc)
        # Keep the source's address for native room and encounter gates.
        world._enemy_checks.append((loc, replace(source, spawn_mask=mask), night))
        if mode > 1:
            world._split_drops.append(loc)
            label = source.name
            if night is not None:
                label += ' [Night]' if night else ' [Day]'
            if adult is not None:
                label += ' [Adult]' if adult else ' [Child]'
            world._drop_labels[address] = label


def install(world, add):
    from .EnemyDropRules import encounter_key, enemy_drop_rule
    encounters = {}
    for loc, source, night in world._enemy_checks:
        key = encounter_key(source), night
        if key not in encounters:
            encounters[key] = world._resolve_static(enemy_drop_rule(world, source, phase=night))
        add(loc, encounters[key], register_indirects=True)
    if world._drop_labels:
        if not hasattr(world, '_er_labels'):
            world._er_labels = {}
        world._er_labels.update(world._drop_labels)
