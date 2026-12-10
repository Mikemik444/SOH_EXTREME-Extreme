"""AP region and skill rules for physical song tags and dungeon switches.

Switches are evaluated at their actual activation platform/door side. Rooms
can contain several elevations separated by shutters, lifts and item gates;
the nearest enemy must never override a verified physical switch source.
"""
from collections import defaultdict
from dataclasses import dataclass
import json
from importlib.resources import files
from math import dist
from . import InteractionLocations as IL
from .EnemyRoomLogic import ENEMY_ROOM_MAP, resolve_enemy_region
from ._vendor_oot_soh.Enums import Regions, Items
from . import EntranceRandomizer
from ._vendor_oot_soh import LogicHelpers as H
from rule_builder.rules import Has, Or, CanReachRegion, True_


@dataclass
class PhysicalInteractionRegion(CanReachRegion, game="SOH-EXTREME"):
    """Resolve a physical room separately for the currently queried age."""
    class Resolved(CanReachRegion.Resolved):
        force_recalculate = True


from Options import OptionError

SCENE_REGIONS = {
    65: 'GRAVEYARD_COMPOSERS_GRAVE',
    72: 'KAK_WINDMILL',
    83: 'THE_GRAVEYARD',
    84: 'ZORA_RIVER',
    93: 'DESERT_COLOSSUS',
    67: 'TEMPLE_OF_TIME',
}

DUNGEON_PARENTS = {
    0: 'DEKU_TREE_ENTRYWAY',
    1: 'DODONGOS_CAVERN_ENTRYWAY',
    3: 'FOREST_TEMPLE_ENTRYWAY',
    4: 'FIRE_TEMPLE_ENTRYWAY',
    5: 'WATER_TEMPLE_ENTRYWAY',
    6: 'SPIRIT_TEMPLE_ENTRYWAY',
    7: 'SHADOW_TEMPLE_ENTRYWAY',
    8: 'BOTTOM_OF_THE_WELL_ENTRYWAY',
    11: 'GERUDO_TRAINING_GROUND_ENTRYWAY',
    13: 'GANONS_CASTLE_ENTRYWAY',
}

FOUNTAINS = {
    'daiyousei_izumi': ('DMT_GREAT_FAIRY_FOUNTAIN', 'DMC_GREAT_FAIRY_FOUNTAIN', 'OGC_GREAT_FAIRY_FOUNTAIN'),
    'yousei_izumi_yoko': ('ZF_GREAT_FAIRY_FOUNTAIN', 'HC_GREAT_FAIRY_FOUNTAIN', 'COLOSSUS_GREAT_FAIRY_FOUNTAIN'),
}

_BY_SCENE_ROOM = defaultdict(list)
_BY_SCENE = defaultdict(list)
for _row in ENEMY_ROOM_MAP.values():
    _BY_SCENE_ROOM[(_row['scene'], _row['room'])].append(_row)
    _BY_SCENE[_row['scene']].append(_row)

_DOORS_BY_SCENE_ROOM = defaultdict(list)
for _door in json.loads(files(__package__).joinpath('DungeonDoorCatalog.json').read_text()):
    if _door.get('position') is not None:
        _DOORS_BY_SCENE_ROOM[(_door['source_scene'], _door['room_from'])].append(_door)


# Stable interaction ID -> (scene, engine room, actor index, switch flag,
#                           precise native region, physical spawn coordinates).
# The physical placement is corroborated by SongSwitchPlacementCatalog,
# Dodongo's Cavern's native entrance/event graph, and authored room door data.
# NEVER use a room-wide gate here: all three actors share a large room or a
# shutter room whose entry/exit has distinct physical access requirements.
_PHYSICAL_SWITCH_ANCHORS = {
    # High bridge switch extends the elevator/lift back to 2F. Merely entering
    # the ground-floor lobby does not reach this elevated (Y=531) platform.
    9760040: (1, 0, 21, 10, 'RR_DODONGOS_CAVERN_FAR_BRIDGE', (955, 531, -922)),
    # Lobby side ledge (Y=80) reached by Adult or ground-jump from the lobby,
    # or by other genuinely usable incoming routes. It controls the stairs door.
    9760041: (1, 0, 26, 25, 'RR_DODONGOS_CAVERN_LOBBY_SWITCH', (955, 80, -919)),
    # Statue/blue-floor-switch before the lower Lizalfos shutter. The nearest
    # enemy is on the OTHER side of the shutter, so it is not a valid anchor.
    9760042: (1, 1, 19, 54, 'RR_DODONGOS_CAVERN_SE_CORRIDOR', (3564, 40, -331)),
}


def anchor(c):
    """Resolve the exact activation region, never an arbitrary same-scene actor."""
    a = c.actor
    verified = _PHYSICAL_SWITCH_ANCHORS.get(c.id) if c.category == 'switch' else None
    if verified is not None:
        scene, room, index, flag, token, position = verified
        if ((a['scene_id'], a['room'], a['actor_index'], a['switch_flag']) !=
                (scene, room, index, flag) or tuple(a['pos']) != position):
            raise OptionError('Physical switch identity changed; review its access rule: ' + c.name)
        return token, '', 'verified_physical_switch'

    if a['scene_name'] in FOUNTAINS:
        return FOUNTAINS[a['scene_name']][a['fountain_slot'] - 1], '', 'fountain'
    if a['scene_id'] in SCENE_REGIONS:
        return SCENE_REGIONS[a['scene_id']], '', 'scene'

    direct = _BY_SCENE_ROOM[(a['scene_id'], a['room'])]
    if not direct:
        doors = _DOORS_BY_SCENE_ROOM[(a['scene_id'], a['room'])]
        if doors:
            selected_door = min(doors, key=lambda door: dist(a['pos'], door['position']))
            return selected_door['source'], '', 'same_room_door'
    if direct:
        candidates = direct
        quality = 'same_room'
    else:
        # Only a legacy compatibility fallback; this is NOT a verified
        # reachable route and must be audited against the real room geometry.
        candidates = _BY_SCENE[a['scene_id']]
        quality = 'nearest_other_room_unverified'
    if not candidates:
        raise OptionError(f'Interaction {c.name} lacks a native physical region')

    positioned = [other for other in candidates if other.get('spawn_position') is not None]
    if not positioned:
        anchors = {(other['native_region'], other['condition']) for other in candidates}
        if quality == 'same_room' and len(anchors) == 1:
            token, condition = next(iter(anchors))
            return token, condition, 'same_room_unpositioned'
        raise OptionError(
            f'Interaction {c.name} has no position-verified native anchor '
            f'(scene {a["scene_id"]}, room {a["room"]}, {quality})'
        )
    selected = min(positioned, key=lambda other: dist(a['pos'], other['spawn_position']))
    return selected['native_region'], selected['condition'], quality


def active(world):
    return IL.active_checks(world)


def create_locations(world, actual_regions):
    world._extreme_interactions = {}
    world._extreme_interaction_anchors = {}
    from . import SohExtremeLocation
    for c in active(world):
        token, condition, quality = anchor(c)
        rr = Regions[token] if token in Regions.__members__ else resolve_enemy_region(token)
        physical_region = actual_regions.get(str(rr))
        if physical_region is None:
            raise OptionError(f'Interaction physical region {token} not in active AP graph: {c.name}')

        scene_id = c.actor['scene_id']
        display_token = DUNGEON_PARENTS.get(scene_id)
        if display_token and not EntranceRandomizer.enabled(world):
            region = actual_regions.get(str(Regions[display_token]))
            if region is None:
                raise OptionError(f'Missing public dungeon region {display_token}: {c.name}')
        else:
            region = physical_region
        if not world.using_ut or c.id in world.passthrough.get('extreme_active_locations', (c.id,)):
            loc = SohExtremeLocation(world.player, c.name, c.id, region)
            region.locations.append(loc)
            world._extreme_interactions[c.name] = c
            world._extreme_interaction_anchors[c.name] = (token, condition, quality)
        if c.opposite_name and (not world.using_ut or
                c.opposite_id in world.passthrough.get('extreme_active_locations', (c.opposite_id,))):
            opposite = SohExtremeLocation(world.player, c.opposite_name, c.opposite_id, region)
            region.locations.append(opposite)
            world._extreme_interactions[c.opposite_name] = c
            world._extreme_interaction_anchors[c.opposite_name] = (token, condition, quality)


def song_rule(world, c, region):
    a = c.actor
    song_type = a['song_tag_type']
    songs = (Items.SARIAS_SONG, Items.EPONAS_SONG, Items.ZELDAS_LULLABY,
             Items.SUNS_SONG, Items.SONG_OF_TIME, Items.SONG_OF_STORMS)
    if song_type == 2:
        return H.is_child((region, world)) & H.can_play_song(Items.SONG_OF_STORMS, (region, world))
    if song_type == 1 or song_type == 6:
        song = Items.ZELDAS_LULLABY
    elif song_type == 2:
        song = Items.SONG_OF_STORMS
    elif song_type == 4:
        song = Items.SONG_OF_TIME
    else:
        index = (a['params'] >> 6) & 15
        song = songs[index] if index < len(songs) else Items.ZELDAS_LULLABY
    return H.can_play_song(song, (region, world))


def switch_rule(world, c, region):
    a = c.actor
    kind = a['switch_kind']
    b = (region, world)
    # All floor plates send their physical On AP check when actually stepped on.
    # Pressure/weight requirements still govern their *gameplay effect*.
    if kind in (0, 1):
        return True_()
    if kind == 2:
        return H.can_hit_eye_targets(b)
    if kind in (3, 4):
        return H.can_attack(b) | H.has_explosives(b)
    return True_()


def _gate_native_dodongo_switch_events(world, add_rule):
    """Match physical flag receipts to native route events.

    The original NativeRoomCompiler event rules said True for both the raised
    lobby shutter and the far-bridge elevator. With Switch Flag Items enabled,
    the actual game BLOCKS both flags until the corresponding AP effect item
    arrives; therefore a True AP event would invent a route and potentially
    make checks appear reachable (or place their own prerequisites beyond it).

    An effect item is a prerequisite for the puzzle effect only. It is NOT a
    prerequisite for pressing its physical switch and receiving that check.
    """
    if not world.options.switch_flag_item.value:
        return
    from .InteractionLocations import SWITCH_EFFECT_NAMES_BY_KEY

    graph = json.loads(files(__package__).joinpath('EnemyRoomGraph.json').read_text())
    gated = {
        ('RR_DODONGOS_CAVERN_FAR_BRIDGE', 'LOGIC_DC_LIFT_PLATFORM'): (1, 10),
        ('RR_DODONGOS_CAVERN_LOBBY_SWITCH', 'LOGIC_DC_STAIRS_ROOM_DOOR'): (1, 25),
    }
    for (token, event), effect_key in gated.items():
        effect = SWITCH_EFFECT_NAMES_BY_KEY.get(effect_key)
        if not effect:
            raise OptionError(f'Missing switch effect {effect_key} for {event}')
        matching = [i for i, row in enumerate(graph[token]['events'])
                    if row['event'] == event]
        if len(matching) != 1:
            raise OptionError(f'Expected one physical native event: {token} / {event}')
        event_name = f'EXTREME Native {token} event {matching[0]}'
        try:
            physical_event = world.get_location(event_name)
        except KeyError as exc:
            raise OptionError(f'Missing native room event {event_name}') from exc
        add_rule(physical_event, Has(effect), register_indirects=True)


def set_rules(world, add_rule):
    _gate_native_dodongo_switch_events(world, add_rule)
    for name, c in world._extreme_interactions.items():
        token, condition, quality = world._extreme_interaction_anchors[name]
        region = Regions[token] if token in Regions.__members__ else resolve_enemy_region(token)
        loc = world.get_location(name)
        b = (region, world)
        action = song_rule(world, c, region) if c.category == 'song' else switch_rule(world, c, region)
        if (c.category == 'switch' and name == c.opposite_name and
                world.options.switch_flag_item.value):
            action &= Has(c.effect_item)
        if condition:
            action &= world._extreme_room_compiler.expr(condition, token)
        # This is the essential rule. The parent may intentionally be the
        # dungeon's public display region, but the check is only accessible
        # when the EXACT physical micro-region can be reached with the active
        # age, Souls, switch effects, and shuffled door/entrance topology.
        if loc.parent_region.name != str(region):
            action &= PhysicalInteractionRegion(str(region))
        add_rule(loc, action, register_indirects=True)
