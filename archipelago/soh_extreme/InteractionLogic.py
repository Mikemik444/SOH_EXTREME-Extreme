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
from ._vendor_oot_soh.Enums import Regions, Items, Locations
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
    98: 'GORON_CITY',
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
    # Fixed actor identities for every plate, eye and crystal. The middle
    # eye is below the corridor eye. The eastern statue plate is reached
    # from the hand or east ledge, not the bottom of the statue room.
    9760000: (3, 2, 17, 37, 'RR_FOREST_TEMPLE_LOBBY', (647, 580, -1966)),
    9760002: (3, 11, 11, 15, 'RR_FOREST_TEMPLE_MIDDLE_BLOCK_PUSH_ROOM', (-1647, 1047, -1251)),
    9760003: (3, 11, 13, 32, 'RR_FOREST_TEMPLE_BLOCK_PUSH_ROOM_TOP', (-1760, 1401, -1794)),
    9760004: (3, 14, 4, 33, 'RR_FOREST_TEMPLE_FROZEN_EYE_ROOM', (1519, 1303, -1322)),
    9760005: (3, 15, 6, 43, 'RR_FOREST_TEMPLE_FALLING_ROOM', (1831, 403, -2678)),
    9760006: (3, 17, 5, 16, 'RR_FOREST_TEMPLE_BASEMENT', (797, -779, -1566)),
    9760007: (3, 17, 7, 17, 'RR_FOREST_TEMPLE_BASEMENT', (119, -779, -889)),
    9760008: (3, 17, 9, 18, 'RR_FOREST_TEMPLE_BASEMENT', (-346, -779, -2030)),
    9760015: (4, 6, 3, 60, 'RR_FIRE_TEMPLE_NARROW_PATH_ROOM', (1353, 3069, 190)),
    9760016: (4, 8, 3, 56, 'RR_FIRE_TEMPLE_5F_RUINS', (1148, 4400, -294)),
    9760020: (4, 12, 1, 36, 'RR_FIRE_TEMPLE_SWITCH_CLIMB_4F', (-2651, 4000, 243)),
    9760021: (4, 13, 15, 58, 'RR_FIRE_TEMPLE_NARROW_STAIRS', (-2005, 4500, -331)),
    9760022: (4, 14, 9, 61, 'RR_FIRE_TEMPLE_TOP_OF_COLLAPSING_STAIRS', (-1342, 3680, -258)),
    9760023: (4, 17, 5, 9, 'RR_FIRE_TEMPLE_LOOP_CAGE_SWITCH', (-280, 0, -580)),
    9760024: (4, 20, 2, 1, 'RR_FIRE_TEMPLE_1F_CURVED_CAGE', (1740, 100, -1860)),
    9760025: (4, 22, 5, 2, 'RR_FIRE_TEMPLE_STRAIGHTFORWARD_CAGE', (1560, 200, 1900)),
    9760026: (4, 23, 4, 5, 'RR_FIRE_TEMPLE_3F_CURVED_CAGE', (1600, 2800, -1800)),
    9760027: (5, 0, 19, 19, 'RR_WATER_TEMPLE_2F_CENTRAL_LM', (-182, 417, 440)),
    9760031: (5, 4, 5, 8, 'RR_WATER_TEMPLE_JET_CHEST_ROOM', (1134, 800, -965)),
    9760032: (5, 6, 8, 49, 'RR_WATER_TEMPLE_TOGGLE_SWITCH', (-3160, 760, -540)),
    # The crystal is on the U-bend bank at z=-1034. The jet is at
    # z=-1265 and the Tektite and door are on the opposite bank.
    9760035: (5, 9, 2, 61, 'RR_WATER_TEMPLE_BLOCK_U_BEND', (-1011, 60, -1034)),
    9760037: (5, 14, 10, 24, 'RR_WATER_TEMPLE_BLOCK_ROOM', (0, -320, -3670)),
    9760049: (13, 6, 14, 55, 'RR_GANONS_CASTLE_FOREST_TRIAL_BEAMOS_ROOM', (1821, -50, 1919)),
    9760052: (13, 18, 15, 21, 'RR_GANONS_CASTLE_SPIRIT_TRIAL_BEFORE_SWITCH', (-1620, 150, 786)),
    9760053: (13, 18, 17, 26, 'RR_GANONS_CASTLE_SPIRIT_TRIAL_BEFORE_SWITCH', (-1656, 150, 984)),
    9760054: (6, 0, 9, 14, 'RR_SPIRIT_TEMPLE_ADULT_SIDE_HUB', (1070, 270, -290)),
    9760055: (6, 3, 2, 3, 'RR_SPIRIT_TEMPLE_SWITCH_BRIDGE_NORTH', (-1570, 30, -1124)),
    9760056: (6, 4, 9, 18, 'RR_SPIRIT_TEMPLE_SUN_ON_FLOOR_2F', (-990, 625, -638)),
    9760057: (6, 5, 1, 7, 'RR_SPIRIT_TEMPLE_SHORTCUT_SWITCH', (688, 813, -1537)),
    9760058: (6, 5, 2, 8, 'RR_SPIRIT_TEMPLE_STATUE_ROOM', (-610, 333, -1018)),
    9760059: (6, 6, 0, 11, 'RR_SPIRIT_TEMPLE_SHORTCUT', (-70, 463, -126)),
    9760060: (6, 17, 6, 58, 'RR_SPIRIT_TEMPLE_BEAMOS_PITS', (1655, 843, -116)),
    9760061: (6, 18, 7, 47, 'RR_SPIRIT_TEMPLE_4_ARMOS', (2079, 843, 95)),
    9760062: (6, 22, 14, 55, 'RR_SPIRIT_TEMPLE_FAKE_DOORS_ROOM', (688, 1804, -1620)),
    9760063: (6, 22, 15, 1, 'RR_SPIRIT_TEMPLE_FAKE_DOORS_ROOM', (500, 1684, -1673)),
    9760066: (6, 27, 3, 57, 'RR_SPIRIT_TEMPLE_1F_ANUBIS', (-1050, 30, -1418)),
    9760067: (11, 0, 5, 26, 'RR_GERUDO_TRAINING_GROUND_LOBBY', (-64, 201, -6)),
    9760068: (11, 3, 9, 15, 'RR_GERUDO_TRAINING_GROUND_HEAVY_BLOCK_ROOM', (-930, 239, -2745)),
    9760069: (11, 5, 17, 16, 'RR_GERUDO_TRAINING_GROUND_HAMMER_ROOM', (1737, -100, -2867)),
    9760070: (11, 5, 19, 25, 'RR_GERUDO_TRAINING_GROUND_HAMMER_ROOM', (1563, 69, -3066)),
    9760071: (11, 6, 16, 60, 'RR_GERUDO_TRAINING_GROUND_LAVA_ROOM', (1081, -239, -1375)),
    9760073: (0, 4, 5, 4, 'RR_DEKU_TREE_BASEMENT_SCRUB_ROOM', (-314, -759, 960)),
    9760075: (0, 10, 11, 61, 'RR_DEKU_TREE_COMPASS_ROOM', (-739, 800, -147)),
    # High bridge switch extends the elevator/lift back to 2F. Merely entering
    # the ground-floor lobby does not reach this elevated (Y=531) platform.
    9760040: (1, 0, 21, 10, 'RR_DODONGOS_CAVERN_FAR_BRIDGE', (955, 531, -922)),
    # Lobby side ledge (Y=80) reached by Adult or ground-jump from the lobby,
    # or by other genuinely usable incoming routes. It controls the stairs door.
    9760041: (1, 0, 26, 25, 'RR_DODONGOS_CAVERN_LOBBY_SWITCH', (955, 80, -919)),
    # Statue/blue-floor-switch before the lower Lizalfos shutter. The nearest
    # enemy is on the OTHER side of the shutter, so it is not a valid anchor.
    9760042: (1, 1, 19, 54, 'RR_DODONGOS_CAVERN_SE_CORRIDOR', (3564, 40, -331)),
    9760010: (4, 2, 4, 8, 'RR_FIRE_TEMPLE_NEAR_BOSS_ROOM', (-1384, 200, 720)),
    9760011: (4, 4, 4, 4, 'RR_FIRE_TEMPLE_SHORTCUT_ROOM', (2270, 2080, -30)),
    9760012: (4, 4, 9, 35, 'RR_FIRE_TEMPLE_SHORTCUT_ROOM', (2126, 2260, 339)),
    9760013: (4, 5, 16, 3, 'RR_FIRE_TEMPLE_BOULDER_MAZE_LOWER', (2320, 2800, 940)),
    9760014: (4, 5, 21, 10, 'RR_FIRE_TEMPLE_BOULDER_MAZE_UPPER', (2449, 2940, -346)),
    9760028: (5, 2, 10, 60, 'RR_WATER_TEMPLE_PILLAR_B1', (418, -500, 247)),
    9760029: (5, 3, 8, 26, 'RR_WATER_TEMPLE_NEAR_CAGE_STEPS', (-1272, 135, 864)),
    9760030: (5, 3, 11, 39, 'RR_WATER_TEMPLE_NEAR_CAGE', (-2214, 320, 857)),
    9760033: (5, 8, 6, 27, 'RR_WATER_TEMPLE_DRAGON_ROOM', (-2125, 60, -1886)),
    9760034: (5, 8, 7, 27, 'RR_WATER_TEMPLE_DRAGON_ROOM', (-1463, -212, -1833)),
    9760043: (1, 5, 10, 34, 'RR_DODONGOS_CAVERN_ARMOS_ROOM', (-1960, 631, -317)),
    9760044: (1, 7, 5, 32, 'RR_DODONGOS_CAVERN_BOSS_AREA', (0, -44, -2774)),
    9760045: (1, 10, 5, 56, 'RR_DODONGOS_CAVERN_FIRST_SLINGSHOT_ROOM', (3218, 731, -320)),
    9760046: (1, 12, 2, 57, 'RR_DODONGOS_CAVERN_SECOND_SLINGSHOT_ROOM', (2688, 731, -920)),
    9760047: (1, 12, 4, 58, 'RR_DODONGOS_CAVERN_SECOND_SLINGSHOT_ROOM', (3088, 593, -608)),
    9760072: (0, 3, 14, 2, 'RR_DEKU_TREE_BASEMENT_LOWER', (-150, -845, -289)),
    9760074: (0, 5, 9, 62, 'RR_DEKU_TREE_BASEMENT_WATER_ROOM_FRONT', (-835, -1020, 1264)),
    # Use the side that operates the puzzle. Several are separated from
    # the nearest enemy by a locked door, height change or one-way drop.
    9760001: (3, 7, 10, 38, 'RR_FOREST_TEMPLE_NE_COURTYARD_SWITCH', (913, 800, -3095)),
    9760009: (7, 10, 7, 4, 'RR_SHADOW_TEMPLE_STONE_UMBRELLA_UPPER', (738, -1183, 4067)),
    9760017: (4, 10, 60, 57, 'RR_FIRE_TEMPLE_FIRE_MAZE_SWITCH', (-2157, 2800, -1049)),
    9760018: (4, 10, 61, 59, 'RR_FIRE_TEMPLE_FIRE_MAZE_PLATFORMS', (-1326, 2980, -73)),
    9760019: (4, 11, 1, 11, 'RR_FIRE_TEMPLE_SOT_CAGE_SWITCH', (-2030, 2980, -1)),
    9760036: (5, 10, 5, 59, 'RR_WATER_TEMPLE_JET_LIFT_2F', (-1080, 460, -290)),
    9760038: (5, 15, 5, 62, 'RR_WATER_TEMPLE_3_JETS_SWITCH', (-1007, 120, -3697)),
    9760039: (5, 21, 18, 58, 'RR_WATER_TEMPLE_RIVER_PLATFORM', (-1818, 368, -2431)),
    9760048: (13, 3, 4, 28, 'RR_GANONS_CASTLE_WATER_TRIAL_BLOCK_ROOM_SWITCH', (2914, -120, -1488)),
    9760050: (13, 12, 4, 5, 'RR_GANONS_CASTLE_SHADOW_TRIAL_LOWER_SWITCH', (2107, -10, -3901)),
    9760051: (13, 12, 7, 27, 'RR_GANONS_CASTLE_SHADOW_TRIAL_RUSTED_SWITCH', (1529, 150, -4116)),
    9760064: (6, 25, 3, 19, 'RR_SPIRIT_TEMPLE_BIG_MIRROR_ROOM', (17, 1735, -660)),
    9760065: (6, 26, 9, 19, 'RR_SPIRIT_TEMPLE_BIG_MIRROR_CAVE', (17, 1735, -660)),
}

_PHYSICAL_SONG_ANCHORS = {
    9770001: (8, 0, 11, 3, 'RR_BOTW_PERIMETER', (10, -10, -1528)),
    9770007: (6, 14, 1, 49, 'RR_SPIRIT_TEMPLE_SAND_PIT', (373, 30, -872)),
    9770008: (6, 24, 0, 53, 'RR_SPIRIT_TEMPLE_4F_CENTRAL', (679, 1633, -816)),
    9770000: (7, 21, 0, 56, 'RR_SHADOW_TEMPLE_DOCK', (4670, -1160, -2005)),
    9770002: (5, 0, 22, 30, 'RR_WATER_TEMPLE_HIGH_EMBLEM', (-690, 860, 342)),
    9770003: (5, 1, 4, 29, 'RR_WATER_TEMPLE_PILLAR_2F', (-300, 380, -7)),
    9770004: (5, 17, 6, 28, 'RR_WATER_TEMPLE_LOW_EMBLEM', (999, 780, 338)),
    9770005: (13, 9, 17, 17, 'RR_GANONS_CASTLE_LIGHT_TRIAL_TRIFORCE_ROOM', (-2179, -236, -842)),
    9770006: (6, 5, 6, 51, 'RR_SPIRIT_TEMPLE_INNER_LEFT_HAND', (445, 674, -1265)),
}


def anchor(c):
    """Resolve the exact activation region, never an arbitrary same-scene actor."""
    a = c.actor
    verified = (_PHYSICAL_SWITCH_ANCHORS if c.category == 'switch' else _PHYSICAL_SONG_ANCHORS).get(c.id)
    if verified is not None:
        scene, room, index, flag, token, position = verified
        if ((a['scene_id'], a['room'], a['actor_index'], a['switch_flag']) !=
                (scene, room, index, flag) or tuple(a['pos']) != position):
            raise OptionError('Physical switch identity changed; review its access rule: ' + c.name)
        return token, '', 'verified_physical_' + c.category

    if c.category == 'switch' or a['scene_id'] in DUNGEON_PARENTS:
        raise OptionError('Missing authored dungeon interaction route for ' + c.name)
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
    from .AgeInteractions import include_source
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
        if include_source(world, c.id):
            loc = SohExtremeLocation(world.player, c.name, c.id, region)
            region.locations.append(loc)
            world._extreme_interactions[c.name] = c
            world._extreme_interaction_anchors[c.name] = (token, condition, quality)
        if c.opposite_name and include_source(world, c.opposite_id):
            opposite = SohExtremeLocation(world.player, c.opposite_name, c.opposite_id, region)
            region.locations.append(opposite)
            world._extreme_interactions[c.opposite_name] = c
            world._extreme_interaction_anchors[c.opposite_name] = (token, condition, quality)


def song_rule(world, c, region):
    a = c.actor
    song_type = a['song_tag_type']
    songs = (Items.SARIAS_SONG, Items.EPONAS_SONG, Items.ZELDAS_LULLABY,
             Items.SUNS_SONG, Items.SONG_OF_TIME, Items.SONG_OF_STORMS)
    if c.id == 9770000:
        # The dock also contains pickups below the boarding platform.
        return world._extreme_room_compiler.expr(
            '((IsAdult && ((HasItem(RG_GORONS_BRACELET) && HasItem(RG_CLIMB)) || Trick(RT_UNINTUITIVE_JUMPS)))'
            ' || (Trick(RT_HOOKSHOT_LADDERS) && CanUse(RG_HOOKSHOT)))',
            'RR_SHADOW_TEMPLE_DOCK') & H.can_play_song(Items.ZELDAS_LULLABY, (region, world))
    if c.id == 9770003:
        return H.can_play_song(Items.ZELDAS_LULLABY, (region, world)) & world._extreme_room_compiler.expr(
            'WaterLevel(WL_LOW_OR_MID)', 'RR_WATER_TEMPLE_PILLAR_2F')
    if song_type == 2:
        return H.is_child((region, world)) & H.can_play_song(Items.SONG_OF_STORMS, (region, world))
    if song_type == 1 or song_type == 6:
        song = Items.ZELDAS_LULLABY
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
    if c.id == 9760043:
        # Reaching the Armos room or owning flag 34 is not a pillar visit.
        # Child must move the statue and climb. Equipment age overrides
        # do not change Link's height or grant either movement ability.
        return H.is_adult(b) | (H.can_grab(b) & H.can_climb(b))
    if c.id == 9760074:
        # The spiked-log control is submerged on the entry side.
        return H.can_swim(b) | H.can_use(Items.IRON_BOOTS, b)
    if c.id == 9760028:
        return H.can_use(Items.IRON_BOOTS, b) & H.can_use(Items.HOOKSHOT, b)
    if c.id == 9760030:
        # A generic hit on an exposed crystal doesn't reach through the bars.
        # Use the native through-gate attack, without requiring this check's
        # own flag. An already open gate also permits an ordinary direct hit.
        from .EnemyRoomLogic import GRAPH
        from .SwitchDoors import effect_name
        rr = _PHYSICAL_SWITCH_ANCHORS[c.id][4]
        condition, = (e['condition'] for e in GRAPH[rr]['exits']
                      if e['target'] == 'RR_WATER_TEMPLE_GS_CAGE')
        expr = world._extreme_room_compiler.expr
        hit = expr(condition, rr)
        if world.options.switch_flag_item.value:
            hit |= H.SwitchHas(effect_name((5, 39))) & expr('CanHitSwitch()', rr)
        return hit
    if c.id == 9760034:
        return H.can_use(Items.IRON_BOOTS, b) & H.can_use(Items.HOOKSHOT, b)
    if c.id == 9760033:
        # The second dragon switch is on the chest side of the shutter.
        from .SwitchDoors import effect_name
        access = H.SwitchHas(effect_name((5, 27))) if world.options.switch_flag_item.value else True_()
        return access & H.can_use(Items.IRON_BOOTS, b) & H.can_use(Items.HOOKSHOT, b)
    if c.id == 9760037:
        # The block-room pressure plate lies 150 units below the initial water.
        return H.can_use(Items.IRON_BOOTS, b)
    if c.id == 9760069:
        # The floor plate is underneath the southern hammer totem.
        return H.can_use(Items.MEGATON_HAMMER, b)
    if c.id == 9760027:
        # Eye below the central ledge. High water covers the line of fire.
        return H.can_hit_eye_targets(b) & world._extreme_room_compiler.expr(
            'WaterLevel(WL_LOW_OR_MID)', 'RR_WATER_TEMPLE_2F_CENTRAL_LM')
    if c.id == 9760031:
        return H.can_use_projectile(b)
    if c.id == 9760047 and world.options.switch_flag_item.value:
        # The side eye is at the first flame column. Allow the backwards
        # approach and explicit skips as well as lowering curtain 57.
        from .SwitchDoors import effect_name
        from .EnemyRoomLogic import NativeEnemyRegions
        rr = 'RR_DODONGOS_CAVERN_SECOND_SLINGSHOT_ROOM'
        bypass = world._extreme_room_compiler.expr(
            'Trick(RT_DC_SLINGSHOT_SKIP) || (IsAdult && CanGroundJump()) || '
            'CanRecoilHover(RECOIL_SWORD_AND_SHIELD) || BunnyHovers()', rr)
        back = PhysicalInteractionRegion(str(NativeEnemyRegions['RR_DODONGOS_CAVERN_BOMB_ROOM_UPPER']))
        return H.can_hit_eye_targets(b) & (H.SwitchHas(effect_name((1, 57))) | back | bypass)
    if c.id in (9760012, 9760020, 9760052, 9760053):
        # Test the hit on the physical side of the obstacle. Do not depend
        # on the same check's reward to make the forward hit possible.
        from .EnemyRoomLogic import NativeEnemyRegions
        rr = _PHYSICAL_SWITCH_ANCHORS[c.id][4]
        expr = world._extreme_room_compiler.expr
        if c.id in (9760012, 9760020):
            return expr('CanHitSwitch(ED_BOMB_THROW)', rr)
        far = 'RR_GANONS_CASTLE_SPIRIT_TRIAL_AFTER_SWITCH'
        behind = PhysicalInteractionRegion(str(NativeEnemyRegions[far])) & expr('CanHitSwitch()', far)
        if c.id == 9760052:
            return behind | expr('CanJumpslash() || HasExplosives() || CanUse(RG_GIANTS_KNIFE)', rr)
        return behind | expr('CanUse(RG_BOMBCHU_5) || (Trick(RT_ITEM_EXTENSION) && CanHitEyeTargets())', rr)
    if c.id == 9760048:
        # Red ice covers the plate. The hammer is for its effect, not contact.
        return world._extreme_room_compiler.expr(
            'BlueFire() || Trick(RT_VISIBLE_COLLISION)', 'RR_GANONS_CASTLE_WATER_TRIAL_BLOCK_ROOM_SWITCH')
    if c.id == 9760004:
        # Shoot through the torch or melt the frozen eye with Din's Fire.
        return H.can_use(Items.FAIRY_BOW, b) | H.can_use(Items.DINS_FIRE, b)
    if c.id == 9760070:
        return H.can_use(Items.MEGATON_HAMMER, b) & H.can_use(Items.FAIRY_BOW, b)
    if c.id in (9760064, 9760065):
        # The two actors share a flag, but the barred side needs explosives.
        from .EnemyRoomLogic import GRAPH
        rr = _PHYSICAL_SWITCH_ANCHORS[c.id][4]
        condition, = (e['condition'] for e in GRAPH[rr]['events'] if e['event'] == 'LOGIC_SPIRIT_4F_SWITCH')
        return world._extreme_room_compiler.expr(condition, rr)
    if c.id in (9760036, 9760054, 9760056):
        # Use the physical reach requirement, without demanding the effect
        # item or the AnyAgeTime latch for the traversal this hit unlocks.
        rr, expression = {
            9760036: ('RR_WATER_TEMPLE_JET_LIFT_2F',
                      '(WaterLevel(WL_LOW_OR_MID) && CanHitSwitch(ED_BOMB_THROW)) || '
                      '(CanUse(RG_IRON_BOOTS) && CanHitSwitch(ED_BOMB_THROW, true))'),
            9760054: ('RR_SPIRIT_TEMPLE_ADULT_SIDE_HUB',
                      'CanHitSwitch(IsAdult && Trick(RT_SPIRIT_LOWER_ADULT_SWITCH) ? ED_BOMB_THROW : ED_BOOMERANG)'),
            9760056: ('RR_SPIRIT_TEMPLE_SUN_ON_FLOOR_2F', 'CanHitSwitch(ED_BOMB_THROW)'),
        }[c.id]
        return world._extreme_room_compiler.expr(expression, rr)
    if kind in (0, 1):
        return True_()
    if kind == 2:
        return H.can_hit_eye_targets(b)
    if kind in (3, 4):
        rr = _PHYSICAL_SWITCH_ANCHORS[c.id][4]
        return world._extreme_room_compiler.expr('CanHitSwitch()', rr)
    raise OptionError('Unhandled switch type for ' + c.name)


def set_rules(world, add_rule):
    for name, c in world._extreme_interactions.items():
        token, condition, quality = world._extreme_interaction_anchors[name]
        region = Regions[token] if token in Regions.__members__ else resolve_enemy_region(token)
        loc = world.get_location(name)
        b = (region, world)
        action = song_rule(world, c, region) if c.category == 'song' else switch_rule(world, c, region)
        if (c.category == 'switch' and name == c.opposite_name and
                world.options.switch_flag_item.value):
            action &= H.SwitchHas(c.effect_item)
        if condition:
            action &= world._extreme_room_compiler.expr(condition, token)
        # This is the essential rule. The parent may intentionally be the
        # dungeon's public display region, but the check is only accessible
        # when the EXACT physical micro-region can be reached with the active
        # age, Souls, switch effects, and shuffled door/entrance topology.
        if loc.parent_region.name != str(region):
            action &= PhysicalInteractionRegion(str(region))
        add_rule(loc, action, register_indirects=True)


def gate_castle_barrier(world, add_rule):
    """The barrier precedes the scene transition, including its AP check."""
    if not world.options.add_dark_world.value or not world.ganons_trials:
        return
    from .EnemyRoomLogic import NativeEnemyRegions, event_item
    from ._vendor_oot_soh.Enums import GanonsTrials
    from . import SceneTransitions
    from rule_builder.rules import HasAll

    clears = [event_item('LOGIC_' + trial.name + '_CLEAR') for trial in GanonsTrials
              if str(trial) in world.ganons_trials]
    if len(clears) != len(world.ganons_trials):
        raise OptionError("Unknown required castle trial")
    gate = HasAll(*clears, *('Dark World: ' + name for name in clears))
    for region in (Regions.GANONS_TOWER_ENTRYWAY, NativeEnemyRegions.RR_GANONS_TOWER_ENTRYWAY):
        for edge in world.get_region(str(region)).entrances:
            add_rule(edge, gate, register_indirects=True)
    transitions = {edge['id'] + offset for edge in SceneTransitions.CATALOG
                   if edge.get('source_scene') == 13 and edge.get('target_scene') == 10
                   for offset in (0, SceneTransitions.CHILD_CHECK_OFFSET, SceneTransitions.ADULT_CHECK_OFFSET)}
    for location in world.get_locations():
        if location.address in transitions:
            add_rule(location, gate)


def gate_dungeon_rooms(world, add_rule):
    """Keep ordinary collection rules, but require a route as the queried age.

    The public graph contracts multiple rooms into one display region.
    Native collection proxies already select the right room and action
    together. For other checks retain the local collection predicate and
    constrain it to the physical source(s) before copying adult chest rules.
    """
    from .EnemyRoomLogic import NativeEnemyRegions
    from .ForkLocations import FORK_LOCATIONS
    from .NativeRegionMap import FORK_NATIVE_REGIONS
    from rule_builder.rules import Or

    if EntranceRandomizer.enabled(world):
        return
    mapped = {loc.address: FORK_NATIVE_REGIONS[loc.rc] for loc in FORK_LOCATIONS
              if loc.rc in FORK_NATIVE_REGIONS}
    proxies = getattr(world, '_er_locations', {})
    for loc in world.get_locations():
        if loc.address is None or loc.name in proxies:
            continue
        sources = mapped.get(loc.address)
        if sources is None:
            routes = EntranceRandomizer.DUNGEON_ROUTES.get(str(loc.address), ())
            sources = tuple(dict.fromkeys(route['region'] for route in routes))
        if not sources or not all(rr in NativeEnemyRegions.__members__ for rr in sources):
            continue  # Overworld and grotto access use the public graph.
        rooms = [PhysicalInteractionRegion(str(NativeEnemyRegions[rr])) for rr in sources]
        add_rule(loc, rooms[0] if len(rooms) == 1 else Or(*rooms))

    # The final objective and events are not all network locations. The
    # native barrier checks only selected trials and includes their shutters,
    # silver puzzles and enemies. Keep the stock trial requirements as well.
    tower = world.get_region(str(Regions.GANONS_TOWER_ENTRYWAY))
    for edge in tower.exits:
        if edge.connected_region.name == str(Regions.GANONS_TOWER_FLOOR_1):
            add_rule(edge, PhysicalInteractionRegion(str(NativeEnemyRegions.RR_GANONS_TOWER_ENTRYWAY)),
                     register_indirects=True)


def gate_rewards(world, add_rule):
    """Apply after entrance rewiring and before the adult chest rules are copied."""
    effects = {}
    if world.options.song_check_locations.value:
        effects.update({
            Locations.GANONS_CASTLE_LIGHT_TRIAL_LULLABY_CHEST: 9770005,
            Locations.SPIRIT_TEMPLE_STATUE_ROOM_HAND_CHEST: 9770006,
            Locations.SPIRIT_TEMPLE_STATUE_ROOM_NORTHEAST_CHEST: 9770006,
            Locations.SPIRIT_TEMPLE_COMPASS_CHEST: 9770007,
        })
        if not EntranceRandomizer.enabled(world):
            effects[Locations.SPIRIT_TEMPLE_BOSS_KEY_CHEST] = 9770008
    if world.options.switch_flag_item.value:
        effects.update({
            Locations.SHADOW_TEMPLE_FALLING_SPIKES_SWITCH_CHEST: 9760009,
            Locations.FIRE_TEMPLE_HIGHEST_GORON_CHEST: 9760019,
            Locations.FOREST_TEMPLE_EYE_SWITCH_CHEST: 9760002,
            Locations.GANONS_CASTLE_SHADOW_TRIAL_GOLDEN_GAUNTLETS_CHEST: 9760050,
            Locations.GANONS_CASTLE_WATER_TRIAL_POT1: 9760048,
            Locations.GANONS_CASTLE_WATER_TRIAL_POT2: 9760048,
            Locations.GANONS_CASTLE_SHADOW_TRIAL_POT3: 9760051,
            Locations.GANONS_CASTLE_SHADOW_TRIAL_POT4: 9760051,
        })
    # Key by the original physical location. The AP age split copies
    # these predicates below, and entrance shuffles can reparent checks.
    by_address = {}
    if world.options.switch_flag_item.value:
        by_address = {
            # Fire Temple jail shutters (Bg_Hidan_Kousi), plus timed fire rings.
            227: 9760010, 230: 9760024, 231: 9760025, 232: 9760013,
            233: 9760026, 235: 9760011, 236: 9760014, 237: 9760016, 239: 9760021,
            # Prisoners are actual actors behind the bars too. En_Go2
            # encodes the release flag in its high six bits.
            10000032: 9760014, 10000033: 9760024, 10000035: 9760019,
            10000039: 9760025, 10000040: 9760013, 10000042: 9760011,
            10000044: 9760026, 10000048: 9760010, 10000050: 9760023,
            # Water Temple jet, submerged pillar and dragon shutters.
            254: 9760031, 259: 9760028, 263: 9760034,
            # Spawn flags recorded on the physical chest, plus the GTG fire ring.
            311: 9760056, 312: 9760056, 357: 9760067, 358: 9760067,
            368: 9760069, 409: 9760052,
        }
    if not effects and not by_address:
        return
    by_id = {check.id: check.effect_item for check in IL.CHECKS}
    for loc in world.get_locations():
        source = effects.get(loc.name, by_address.get(loc.address))
        if loc.address == 145 and world.options.switch_flag_item.value:
            # The small basement chest is behind Web 5, next to the torch.
            add_rule(loc, H.can_clear_deku_torch_web((Regions.DEKU_TREE_BASEMENT_LOWER, world)))
        if loc.address == 345 and world.options.switch_flag_item.value:
            # Spirit boss key needs the flame control and hook target.
            add_rule(loc, H.SwitchHas(by_id[9760062]) & H.SwitchHas(by_id[9760063]))
        if source is not None:
            add_rule(loc, H.SwitchHas(by_id[source]))

def trim_absent_switch_ages(world):
    """A receipt pulses on scene entry, even if its plate is on the far side
    of the locked door. Use dungeon access, never access to the plate itself.
    """
    if world.using_ut or world.options.switch_flag_item.value != 2:
        return
    from ._vendor_oot_soh.Enums import Ages
    state = world.multiworld.get_all_state(allow_partial_entrances=True)
    masks = {}
    unused = set()
    for age, label in ((Ages.CHILD, "Child"), (Ages.ADULT, "Adult")):
        mask = 0
        for scene, token in DUNGEON_PARENTS.items():
            if state._soh_extreme_can_reach_as_age(Regions[token], age, world.player):
                mask |= 1 << scene
        masks[label] = mask
        for c in IL.CHECKS:
            if c.category == "switch" and not mask & (1 << c.actor["scene_id"]):
                unused.add(f"{c.effect_item} [{label}]")
    world._switch_scene_masks = masks
    # Unused variants first remove provisional over-allocation. Replace only
    # the remainder with filler. Never touch other slots or locked locations.
    debt = getattr(world, "_pending_switch_slots", 0)
    pool = world.multiworld.itempool
    slots = [i for i, item in enumerate(pool)
             if item.player == world.player and item.name in unused]
    if len(slots) < debt and not world.options.add_dark_world.value:
        raise OptionError(f"Age-dependent switch flags need {debt - len(slots)} more checks. "
                          "Enable additional location shuffles or use shared switch flags.")
    for i in reversed(slots):
        item = pool[i]
        if debt:
            debt -= 1
            pool.pop(i)
            if item in world.item_pool:
                world.item_pool.remove(item)
        else:
            filler = world.create_item("Recovery Heart")
            pool[i] = filler
            if item in world.item_pool:
                world.item_pool[world.item_pool.index(item)] = filler
    # Dark World checks are created after this pass. Count those available
    # slots before rejecting a seed with more switch items than light checks.
    world._pending_switch_slots = debt
