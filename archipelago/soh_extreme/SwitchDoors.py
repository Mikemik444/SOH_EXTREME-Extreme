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
    return effect_name(key) if key else None


def item_for_pair(source, target) -> str | None:
    """Accept native RR tokens or stock Region enum values/names."""
    def normalize(value):
        value = value.name if hasattr(value, 'name') else str(value)
        return value if value.startswith('RR_') else 'RR_' + value
    key = GATE_BY_PAIR.get((normalize(source), normalize(target)))
    return effect_name(key) if key else None

