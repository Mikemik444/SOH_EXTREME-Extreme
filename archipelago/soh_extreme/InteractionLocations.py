"""Single, deterministic actor namespace for song and switch interactions.

Each row is a physical actor with room, params and original spawn coordinates,
not a generic 0..63 scene flag. Scene and room are necessary but insufficient:
multiple actors in a room can share a flag and must be independent checks.
"""
from dataclasses import dataclass
from importlib.resources import files
from collections import defaultdict
import json

CATALOG = json.loads(files(__package__).joinpath('SongSwitchPlacementCatalog.json').read_text())['placements']

SWITCH_BASE = 9760000
SONG_BASE = 9770000
SWITCH_EFFECT_BASE = 9505000
SONG_EFFECT_BASE = 9506000
# New item IDs reserved for manual (timed/toggle/blue) switches. The original
# 9505000..9505035 permanent-switch IDs must never change.
MANUAL_SWITCH_EFFECT_BASE = 9505100

@dataclass(frozen=True)
class Interaction:
    category: str
    name: str
    id: int
    actor: dict
    effect_item: str | None
    effect_id: int
    opposite_name: str | None = None
    opposite_id: int = 0

# Only an actor that actually waits for a played song is a song check.
# Tag type 5 is the Composer's Grave Sun's Song TEACHING dialogue.
_authored_song_actors = tuple(a for a in CATALOG if a['category'] == 'song' and a['song_tag_type'] != 5)
# The same pair of actor layouts is reused by SIX individual fairy fountains.
# Their entrance destinations are different, so they require independent
# checks and effect receipts. The native client distinguishes via entranceIndex.
FOUNTAIN_LABELS = {
    'daiyousei_izumi': ('DMT Great Fairy Fountain', 'DMC Great Fairy Fountain', 'OGC Great Fairy Fountain'),
    'yousei_izumi_yoko': ('ZF Great Fairy Fountain', 'HC Great Fairy Fountain', 'Colossus Great Fairy Fountain'),
}
_song_actors = tuple(
    dict(a, fountain_slot=slot, fountain_label=label)
    for a in _authored_song_actors
    for slot, label in (enumerate(FOUNTAIN_LABELS[a['scene_name']], 1)
                        if a['scene_name'] in FOUNTAIN_LABELS else ((0, None),))
)
_switch_actors = tuple(a for a in CATALOG if a['category'] == 'switch')

# The switch effect is a scene/flag, not a particular 3D actor. Both switches
# wired to a shared scene flag release the same effect and get independent checks.
_effect_keys = sorted({(a['scene_id'], a['switch_flag']) for a in _switch_actors if a['eligible_for_flag_item']})
_effect_index = {key: i for i,key in enumerate(_effect_keys)}
# Every cataloged switch is an AP item-gated physical interaction. Permanent
# flags still auto-apply on entry. Timed, toggle and pressure/blue switches
# only resume their normal operation when their item has been received.
_manual_effect_keys = sorted({(a['scene_id'], a['switch_flag']) for a in _switch_actors
                              if not a['eligible_for_flag_item']})
_manual_effect_index = {key: i for i, key in enumerate(_manual_effect_keys)}
assert not set(_manual_effect_keys).intersection(_effect_keys)

# Player-facing names shared by Archipelago's item registry, spoiler log,
# Universal Tracker, and native game pickup messages. Numeric IDs stay fixed.
SCENE_LABELS = {
    0: 'Deku Tree', 1: "Dodongo's Cavern", 3: 'Forest Temple',
    4: 'Fire Temple', 5: 'Water Temple', 6: 'Spirit Temple',
    7: 'Shadow Temple', 8: 'Bottom of the Well',
    11: 'Gerudo Training Ground', 13: "Ganon's Castle",
    67: 'Temple of Time', 72: 'Kakariko Windmill',
    83: 'Graveyard', 84: "Zora's River", 98: 'Goron City',
}

# An effect is stored as one scene/flag even when multiple physical switches
# share it. Its one AP item must mention all of those physical rooms.
_switch_effect_actors = defaultdict(list)
for _actor in _switch_actors:
    _switch_effect_actors[(_actor['scene_id'], _actor['switch_flag'])].append(_actor)


def switch_effect_name(scene: int, flag: int) -> str:
    rooms = '/'.join(str(room) for room in dict.fromkeys(
        actor['room'] for actor in _switch_effect_actors[(scene, flag)]))
    return f'Unlocked Switch: {SCENE_LABELS[scene]} Room {rooms} (Flag {flag:02d})'


SWITCH_EFFECT_NAMES_BY_KEY = {
    key: switch_effect_name(*key) for key in _effect_keys
}
# Manual-only items share the same descriptive name structure, but their
# switches return to vanilla behavior after one entry pulse.
MANUAL_SWITCH_EFFECT_NAMES_BY_KEY = {
    key: switch_effect_name(*key) for key in _manual_effect_keys
}
SWITCH_EFFECT_ITEMS = {
    **{SWITCH_EFFECT_NAMES_BY_KEY[key]: SWITCH_EFFECT_BASE + idx
       for key, idx in _effect_index.items()},
    **{MANUAL_SWITCH_EFFECT_NAMES_BY_KEY[key]: MANUAL_SWITCH_EFFECT_BASE + idx
       for key, idx in _manual_effect_index.items()},
}

FOUNTAIN_EFFECT_LABELS = {
    'daiyousei_izumi': (
        'Death Mountain Trail Great Fairy Fountain',
        'Death Mountain Crater Great Fairy Fountain',
        "Outside Ganon's Castle Great Fairy Fountain",
    ),
    'yousei_izumi_yoko': (
        "Zora's Fountain Great Fairy Fountain",
        'Hyrule Castle Great Fairy Fountain',
        'Desert Colossus Great Fairy Fountain',
    ),
}
SONG_EVENT_LABELS = {
    67: 'Temple of Time - Door of Time',
    72: 'Kakariko Windmill - Drain the Well',
    83: "Graveyard - Royal Family's Tomb",
    84: "Zora's River - Open the Waterfall",
}


def song_effect_name(actor: dict) -> str:
    if actor['fountain_slot']:
        label = FOUNTAIN_EFFECT_LABELS[actor['scene_name']][actor['fountain_slot'] - 1]
    elif actor['scene_id'] in SONG_EVENT_LABELS:
        label = SONG_EVENT_LABELS[actor['scene_id']]
    else:
        label = f'{SCENE_LABELS[actor["scene_id"]]} Room {actor["room"]}'
    return f'Song Effect: {label}'


SONG_EFFECT_ITEMS = {
    song_effect_name(actor): SONG_EFFECT_BASE + idx
    for idx, actor in enumerate(_song_actors)
}

CHECKS = []
for idx,a in enumerate(_switch_actors):
    key = (a['scene_id'], a['switch_flag'])
    if a['eligible_for_flag_item']:
        effect_name = SWITCH_EFFECT_NAMES_BY_KEY[key]
        effect_id = SWITCH_EFFECT_BASE + _effect_index[key]
    else:
        effect_name = MANUAL_SWITCH_EFFECT_NAMES_BY_KEY[key]
        effect_id = MANUAL_SWITCH_EFFECT_BASE + _manual_effect_index[key]
    toggle = a['subtype'] == 1 and a['switch_kind'] in (0,2,3)
    name = f'Switch: {a["scene_name"]} Room {a["room"]} Actor {a["actor_index"]} On'
    off_name = name[:-2] + 'Off' if toggle else None
    CHECKS.append(Interaction('switch', name, SWITCH_BASE + idx, a, effect_name,
                              effect_id, off_name,
                              SWITCH_BASE + 1000 + idx if toggle else 0))
for idx,a in enumerate(_song_actors):
    name = (f'Song Spot: {a["fountain_label"]}' if a['fountain_slot'] else
            f'Song Spot: {a["scene_name"]} Room {a["room"]} Actor {a["actor_index"]}')
    effect = song_effect_name(a)
    CHECKS.append(Interaction('song',name,SONG_BASE+idx,a,effect,SONG_EFFECT_BASE+idx))

NAME_TO_ID = {c.name:c.id for c in CHECKS}
NAME_TO_ID.update({c.opposite_name:c.opposite_id for c in CHECKS if c.opposite_id})
EFFECT_ITEMS = SWITCH_EFFECT_ITEMS | SONG_EFFECT_ITEMS
# Keep the shared namespace intact for old seeds and shared mode.
AGE_SWITCH_ITEMS = {
    f"{name} [{age}]": code + offset
    for name, code in SWITCH_EFFECT_ITEMS.items()
    for age, offset in (("Child", 10_000), ("Adult", 20_000))
}
assert len(set(AGE_SWITCH_ITEMS.values()) | set(EFFECT_ITEMS.values())) == len(AGE_SWITCH_ITEMS) + len(EFFECT_ITEMS)


assert len(NAME_TO_ID) == len(set(NAME_TO_ID.values()))
assert len(EFFECT_ITEMS) == len(set(EFFECT_ITEMS.values()))

def active_checks(world):
    enabled_song = bool(world.options.song_check_locations.value)
    enabled_switch = bool(world.options.switch_sends_check.value)
    active = set(world.passthrough.get('extreme_active_locations', ())) if world.using_ut else None
    if active is not None and world.options.switch_sends_check.value == 2:
        from .AgeInteractions import ADULT_OFFSET
        active.update({i - ADULT_OFFSET for i in active if i >= ADULT_OFFSET})
    return tuple(c for c in CHECKS if (c.category == 'song' and enabled_song or
                                       c.category == 'switch' and enabled_switch) and
                 (active is None or c.id in active or c.opposite_id in active))

def active_effect_items(world):
    names = []
    if world.options.switch_flag_item.value:
        names.extend(AGE_SWITCH_ITEMS if world.options.switch_flag_item.value == 2 else SWITCH_EFFECT_ITEMS)
    if world.options.song_check_locations.value:
        names.extend(SONG_EFFECT_ITEMS)
    return names
