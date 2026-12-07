"""AP region and skill rules for physical song tags and dungeon switches.

This deliberately uses the native room graph, rather than declaring every
interaction reachable from a dungeon's entrance. Physical spawn identities
and item IDs come from InteractionLocations's shared source catalog.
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
    """Resolve a room for the specific Child/Adult query, not a cached other age.

    SohLocation.can_reach_as_age tests both ages in succession. Native room
    access may differ between them after shuffled dungeon doors/entrances.
    The default CanReachRegion cache is not keyed by Link's current age.
    """
    class Resolved(CanReachRegion.Resolved):
        force_recalculate = True
from Options import OptionError

SCENE_REGIONS = {
    65: 'GRAVEYARD_COMPOSERS_GRAVE',
    72: 'KAK_WINDMILL',
    83: 'THE_GRAVEYARD',
    84: 'ZORA_RIVER',
    # spot18 is Desert Colossus, NOT Kakariko Village.
    93: 'DESERT_COLOSSUS',
    67: 'TEMPLE_OF_TIME',
}
# The stock AP region is the presentation/parent region.  The actual
# interaction still requires its *native physical room* via CanReachRegion;
# otherwise a public dungeon entrance would make deep-room switches free.
# This mapping deliberately does not replace the native traversal graph.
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

# Rooms without enemy actors still have physically authored door endpoints.
# Their source micro-regions are more reliable than the nearest enemy in a
# completely different room (which may be separated by keys/doors/Souls).
_DOORS_BY_SCENE_ROOM = defaultdict(list)
for _door in json.loads(files(__package__).joinpath('DungeonDoorCatalog.json').read_text()):
    if _door.get('position') is not None:
        _DOORS_BY_SCENE_ROOM[(_door['source_scene'], _door['room_from'])].append(_door)


def anchor(c):
    """Resolve a real AP region from the physically nearest cataloged actor."""
    a = c.actor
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
        # Legacy fallback retained only for scenes with neither native actor
        # nor dungeon door metadata.  Its position is *not* a verified path.
        candidates = _BY_SCENE[a['scene_id']]
        quality = 'nearest_other_room_unverified'
    if not candidates:
        raise OptionError(f"Interaction {c.name} lacks a native physical region")
    # Controller/alias entries in EnemyRoomMap intentionally have no authored
    # spawn_position.  They can identify a room, but cannot be used for a
    # Euclidean nearest-actor comparison.
    positioned = [other for other in candidates if other.get('spawn_position') is not None]
    if not positioned:
        # A same-room alias is usable only when *all* rows agree about both
        # the region and its access condition. Never guess across rooms.
        anchors = {(other['native_region'], other['condition']) for other in candidates}
        if quality == 'same_room' and len(anchors) == 1:
            token, condition = next(iter(anchors))
            return token, condition, 'same_room_unpositioned'
        raise OptionError(
            f"Interaction {c.name} has no position-verified native anchor "
            f"(scene {a['scene_id']}, room {a['room']}, {quality})"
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
            raise OptionError(f"Interaction physical region {token} not in active AP graph: {c.name}")

        scene_id = c.actor['scene_id']
        display_token = DUNGEON_PARENTS.get(scene_id)
        # With shuffled entrances, the native room may be reached without
        # traversing the stock AP dungeon entryway.  Do not introduce a false
        # entryway prerequisite just for display grouping in that mode.
        if display_token and not EntranceRandomizer.enabled(world):
            region = actual_regions.get(str(Regions[display_token]))
            if region is None:
                raise OptionError(f"Missing public dungeon region {display_token}: {c.name}")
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
    # Ocarina Tag's song nibble is offset from Saria's song (index zero).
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
    subtype = a['subtype']
    b = (region, world)
    if kind == 1: # Rusty floor switch: hammer it to depress.
        return H.can_use(Items.MEGATON_HAMMER, b)
    if kind == 2: # Eye switch: projectile (respect cross-age equipment).
        return H.can_hit_eye_targets(b)
    if kind in (3, 4): # Crystal switch: contact, projectile or explosives.
        return H.can_attack(b) | H.has_explosives(b)
    if kind == 0 and subtype in (2, 3):
        # These require a weight, i.e. a pushable block. A live region need
        # not prove the block can be moved while Grab is shuffled.
        return Has('Grab / Power Bracelet') if world.options.shuffle_grab.value else True_()
    return True_() # Floor switch pressed by Link's own weight.


def set_rules(world, add_rule):
    for name, c in world._extreme_interactions.items():
        token, condition, quality = world._extreme_interaction_anchors[name]
        region = Regions[token] if token in Regions.__members__ else resolve_enemy_region(token)
        loc = world.get_location(name)
        b = (region, world)
        action = song_rule(world, c, region) if c.category == 'song' else switch_rule(world, c, region)
        # An Off check on a true two-position toggle is impossible while its
        # unlock item is missing: physically pressing On only submits the
        # first check and must not change the vanilla switch flag. Requiring
        # the item prevents Full-accessibility seeds from placing its reward
        # behind a switch that cannot reach its Off state.
        if (c.category == 'switch' and name == c.opposite_name and
                world.options.switch_flag_item.value):
            action &= Has(c.effect_item)
        if condition:
            action &= world._extreme_room_compiler.expr(condition, token)
        # Locations in a public dungeon region still require reaching the
        # *exact* native micro-region, including every door, key, age, Soul,
        # traversal ability, water level, and switch item on its incoming
        # paths. The public parent only controls where the tracker lists it.
        if loc.parent_region.name != str(region):
            action &= PhysicalInteractionRegion(str(region))
        add_rule(loc, action, register_indirects=True)
