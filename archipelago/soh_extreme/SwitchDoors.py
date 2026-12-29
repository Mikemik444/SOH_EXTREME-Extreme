"""Physical shutter/scene-switch dependencies shared by every access layer.

Door_Shutter (actor 0x002e) type 2 uses a 6-bit scene switch flag in
its lower params.  Build the mapping from the *actual* door and switch
placement catalogs; do not guess by dungeon, room name, or actor proximity.

The door catalog identifies side 1 as the switch-barred front side of type 2;
side 0 is the physically free back side. Only gate the actual barred approach.
Preserve existing abilities/keys/combat as additional requirements. A manual
switch item permits operation but does not itself press the switch.
"""
from __future__ import annotations

from importlib.resources import files
import json

from .InteractionLocations import (
    SWITCH_EFFECT_NAMES_BY_KEY,
    MANUAL_SWITCH_EFFECT_NAMES_BY_KEY,
)

_SHUTTER_ACTOR = 0x002E
_SWITCH_DOOR_TYPE = 2

_doors = json.loads(files(__package__).joinpath('EntranceCatalog.json').read_text(encoding='utf-8'))
_switch_items = SWITCH_EFFECT_NAMES_BY_KEY | MANUAL_SWITCH_EFFECT_NAMES_BY_KEY

# An entrance identity is physical; it is NOT a destination-specific item.
GATE_BY_ID: dict[int, tuple[int, int]] = {}
GATE_BY_PAIR: dict[tuple[str, str], tuple[int, int]] = {}
GATED_DOOR_INDICES: set[tuple[int, int]] = set()
for _entry in _doors:
    if (_entry.get('door', -1) < 0 or _entry.get('side') != 1
            or _entry.get('actor') != _SHUTTER_ACTOR
            or ((_entry.get('params', 0) >> 6) & 0x0F) != _SWITCH_DOOR_TYPE):
        continue
    _key = (_entry['source_scene'], _entry['params'] & 0x3F)
    if _key not in _switch_items:
        continue
    _pair = (_entry['source'], _entry['target'])
    if _pair in GATE_BY_PAIR and GATE_BY_PAIR[_pair] != _key:
        # Parallel alternative doors must not be accidentally turned into AND.
        raise ValueError(f'Ambiguous switch shutters from {_pair}: {_key}')
    GATE_BY_ID[_entry['id']] = _key
    GATE_BY_PAIR[_pair] = _key
    GATED_DOOR_INDICES.add((_entry['source_scene'], _entry['door']))


def effect_name(key: tuple[int, int]) -> str:
    """There must be exactly one registered flag-effect item per gate."""
    try:
        return _switch_items[key]
    except KeyError as exc:
        raise ValueError(f'Missing switch effect for physical gate {key}') from exc


# Scene 1 transition actor 20 (0x00A0) bars room 7 -> 16. It is
# intentionally absent from the shuffle pool. The public graph calls
# BOSS_AREA "BOSS_REGION". These are two names for the same approach.
FIXED_SHUTTERS = {
    ('RR_DODONGOS_CAVERN_BOSS_AREA', 'RR_DODONGOS_CAVERN_BOSS_ENTRYWAY'): (1, 32),
    ('RR_DODONGOS_CAVERN_BOSS_REGION', 'RR_DODONGOS_CAVERN_BOSS_ENTRYWAY'): (1, 32),
}

# A shutter, flame curtain or lift can block a route *within* one room.
# Apply only on the corresponding physical approach. A shuffled destination
# and the return trip do not inherit the source's switch.
ROUTE_SWITCHES = {
    ('RR_SPIRIT_TEMPLE_SHORTCUT', 'RR_SPIRIT_TEMPLE_FOYER'): (6, 11),
    ('RR_WATER_TEMPLE_BLOCK_ROOM', 'RR_WATER_TEMPLE_BLOCK_ROOM_STAIRS'): (5, 24),
    # All three spouts in Room 15 use 62. The plate itself is on the
    # entry bank. Do not gate an independent approach from the canal.
    ('RR_WATER_TEMPLE_3_JETS_SWITCH', 'RR_WATER_TEMPLE_3_JETS_NO_SWITCH'): (5, 62),
    ('RR_FOREST_TEMPLE_BLOCK_PUSH_ROOM_TOP', 'RR_FOREST_TEMPLE_NW_HALLWAY_STRAIGHTENED'): (3, 32),
    ('RR_FOREST_TEMPLE_FROZEN_EYE_ROOM', 'RR_FOREST_TEMPLE_NE_HALLWAY_TWISTED'): (3, 33),
    ('RR_DODONGOS_CAVERN_FIRST_SLINGSHOT_ROOM', 'RR_DODONGOS_CAVERN_UPPER_LIZALFOS'): (1, 56),
    ('RR_FIRE_TEMPLE_SHORTCUT_ROOM', 'RR_FIRE_TEMPLE_SHORTCUT_ROOM_3F'): (4, 35),
    ('RR_FIRE_TEMPLE_FIRE_MAZE_SWITCH', 'RR_FIRE_TEMPLE_FIRE_MAZE_PAST_WALL'): (4, 57),
    ('RR_FIRE_TEMPLE_SWITCH_CLIMB_4F', 'RR_FIRE_TEMPLE_SWITCH_CLIMB_5F'): (4, 36),
    ('RR_WATER_TEMPLE_2F_CENTRAL_LM', 'RR_WATER_TEMPLE_BLOCK_LOOP'): (5, 19),
    ('RR_WATER_TEMPLE_3F_CENTRAL_LM', 'RR_WATER_TEMPLE_BLOCK_LOOP'): (5, 19),
    # Room 3: the plate is on the steps. Flag 26 raises the pool and
    # Hookshot target. Flag 39 opens the bars on the far side.
    ('RR_WATER_TEMPLE_NEAR_CAGE_STEPS', 'RR_WATER_TEMPLE_NEAR_CAGE'): (5, 26),
    ('RR_WATER_TEMPLE_NEAR_CAGE', 'RR_WATER_TEMPLE_GS_CAGE'): (5, 39),
    ('RR_WATER_TEMPLE_TOGGLE_SWITCH', 'RR_WATER_TEMPLE_LIKE_LIKE_SPIKES'): (5, 49),
    ('RR_WATER_TEMPLE_RIVER_PLATFORM', 'RR_WATER_TEMPLE_ABOVE_DRAGON'): (5, 58),
}


def item_for_endpoint(entry) -> str | None:
    """Entrance, door check, or age-specific door check; never a destination."""
    key = GATE_BY_ID.get(entry.get('id'))
    if key is None and entry.get('door', -1) >= 0:
        # DungeonDoorCatalog reuses the physical actor but has distinct check IDs.
        if (entry.get('side') == 1 and entry.get('actor') == _SHUTTER_ACTOR and
                ((entry.get('params', 0) >> 6) & 0x0F) == _SWITCH_DOOR_TYPE):
            key = (entry['source_scene'], entry['params'] & 0x3F)
            if key not in _switch_items:
                key = None
    # An explicit endpoint condition can replace the graph edge. Carry
    # over the in-room obstacle in that case too.
    if key is None:
        key = ROUTE_SWITCHES.get((entry.get('source'), entry.get('target')))
    return effect_name(key) if key else None


def item_for_pair(source, target) -> str | None:
    """Accept native RR tokens or stock Region enum values/names."""
    def normalize(value):
        value = value.name if hasattr(value, 'name') else str(value)
        return value if value.startswith('RR_') else 'RR_' + value
    pair = (normalize(source), normalize(target))
    key = GATE_BY_PAIR.get(pair) or FIXED_SHUTTERS.get(pair) or ROUTE_SWITCHES.get(pair)
    return effect_name(key) if key else None

