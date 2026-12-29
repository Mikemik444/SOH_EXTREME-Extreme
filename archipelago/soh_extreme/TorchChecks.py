"""Lightable Obj_Syokudai placements, merged across normal age/time headers.

Position uses the immutable home coordinates. The two Zora rooms share
the same boundary torch. Cutscenes, permanent flames and switch-only
golden stands are not player-ignitable placements.
"""
from .EnemyRoomLogic import resolve_enemy_region
from ._vendor_oot_soh import LogicHelpers as H
from ._vendor_oot_soh.Enums import Regions, Items

# Network ID, name, physical region, ignition rule, scene, x, y, z.
TORCHES = (
    (12100000, 'Light Torch: Deku Tree Basement Torch Room 1', 'RR_DEKU_TREE_BASEMENT_TORCH_ROOM', 'flame', 0, -1966, -760, 964),
    (12100001, 'Light Torch: Deku Tree Basement Torch Room 2', 'RR_DEKU_TREE_BASEMENT_TORCH_ROOM', 'flame', 0, -1743, -760, 965),
    (12100002, 'Light Torch: Deku Tree Compass Room 1', 'RR_DEKU_TREE_COMPASS_ROOM', 'flame', 0, -722, 800, 157),
    (12100003, "Light Torch: Dodongo's Cavern Dodongo Room 1", 'RR_DODONGOS_CAVERN_DODONGO_ROOM', 'flame', 1, 1759, 80, -848),
    (12100004, "Light Torch: Dodongo's Cavern Dodongo Room 2", 'RR_DODONGOS_CAVERN_DODONGO_ROOM', 'flame', 1, 1773, 80, -1238),
    (12100005, "Light Torch: Dodongo's Cavern Dodongo Room 3", 'RR_DODONGOS_CAVERN_DODONGO_ROOM', 'flame', 1, 1778, 80, -1572),
    (12100006, 'Light Torch: Water Temple Central Pillar 1', 'RR_WATER_TEMPLE_2F_CENTRAL_LM', 'pillar', 5, -135, 480, -412),
    (12100007, 'Light Torch: Water Temple East Tower 1', 'RR_WATER_TEMPLE_SIDE_TOWER_1F', 'water', 5, 1140, 20, 30),
    (12100008, 'Light Torch: Water Temple East Tower 2', 'RR_WATER_TEMPLE_SIDE_TOWER_1F', 'water', 5, 1140, 20, 330),
    (12100009, 'Light Torch: Spirit Temple Rupee Bridge 1', 'RR_SPIRIT_TEMPLE_RUPEE_BRIDGE_SOUTH', 'flame', 6, -677, 30, -778),
    (12100010, 'Light Torch: Spirit Temple Rupee Bridge 2', 'RR_SPIRIT_TEMPLE_RUPEE_BRIDGE_SOUTH', 'flame', 6, -515, 30, -778),
    (12100011, 'Light Torch: Spirit Temple Statue Room 1', 'RR_SPIRIT_TEMPLE_STATUE_ROOM', 'magic', 6, -66, 333, -1220),
    (12100012, 'Light Torch: Spirit Temple Statue Room 2', 'RR_SPIRIT_TEMPLE_STATUE_ROOM', 'magic', 6, 185, 333, -1220),
    (12100013, 'Light Torch: Spirit Temple Sun Block Room 1', 'RR_SPIRIT_TEMPLE_SUN_BLOCK_ROOM', 'sun', 6, -1561, 843, -391),
    (12100014, 'Light Torch: Spirit Temple Sun Block Room 2', 'RR_SPIRIT_TEMPLE_SUN_BLOCK_ROOM', 'sun', 6, -1326, 843, 378),
    (12100015, 'Light Torch: Spirit Temple Sun Block Room 3', 'RR_SPIRIT_TEMPLE_SUN_BLOCK_ROOM', 'sun', 6, -1007, 843, 9),
    (12100016, 'Light Torch: Bottom of the Well Coffin Room 1', 'RR_BOTW_CRYPT', 'flame', 8, -2285, 0, -960),
    (12100017, 'Light Torch: Bottom of the Well Coffin Room 2', 'RR_BOTW_CRYPT', 'flame', 8, -2285, 0, -520),
    (12100018, 'Light Torch: Bottom of the Well Coffin Room 3', 'RR_BOTW_CRYPT', 'flame', 8, -2085, 0, -520),
    (12100019, 'Light Torch: Bottom of the Well Coffin Room 4', 'RR_BOTW_CRYPT', 'flame', 8, -1885, 0, -960),
    (12100020, 'Light Torch: Bottom of the Well Coffin Room 5', 'RR_BOTW_CRYPT', 'flame', 8, -1885, 0, -520),
    (12100021, "Light Torch: Ganon's Castle Forest Trial 1", 'RR_GANONS_CASTLE_FOREST_TRIAL_WOLFOS_ROOM', 'magic', 13, 777, 116, 668),
    (12100022, "Light Torch: Ganon's Castle Forest Trial 2", 'RR_GANONS_CASTLE_FOREST_TRIAL_WOLFOS_ROOM', 'magic', 13, 857, 116, 807),
    (12100023, "Light Torch: Ganon's Castle Forest Trial 3", 'RR_GANONS_CASTLE_FOREST_TRIAL_WOLFOS_ROOM', 'magic', 13, 915, 116, 588),
    (12100024, "Light Torch: Ganon's Castle Forest Trial 4", 'RR_GANONS_CASTLE_FOREST_TRIAL_WOLFOS_ROOM', 'magic', 13, 996, 116, 727),
    (12100025, "Light Torch: Ganon's Castle Forest Trial 5", 'RR_GANONS_CASTLE_FOREST_TRIAL_WOLFOS_ROOM', 'high', 13, 1140, 310, 1133),
    (12100026, "Light Torch: Ganon's Castle Shadow Trial 1", 'RR_GANONS_CASTLE_SHADOW_TRIAL_START', 'ranged', 13, 1291, 150, -2259),
    (12100027, "Light Torch: Ganon's Castle Shadow Trial 2", 'RR_GANONS_CASTLE_SHADOW_TRIAL_POTS_PLATFORM', 'ranged', 13, 1980, 210, -4536),
    (12100028, 'Light Torch: Royal Family Tomb Entrance 1', 'GRAVEYARD_COMPOSERS_GRAVE', 'tomb', 65, -56, 120, 1208),
    (12100029, 'Light Torch: Royal Family Tomb Entrance 2', 'GRAVEYARD_COMPOSERS_GRAVE', 'tomb', 65, 55, 120, 1207),
    (12100030, 'Light Torch: Graveyard Shadow Temple Entrance 1', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 1896, 95, 80),
    (12100031, 'Light Torch: Graveyard Shadow Temple Entrance 2', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 1930, 95, -39),
    (12100032, 'Light Torch: Graveyard Shadow Temple Entrance 3', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 1930, 95, 199),
    (12100033, 'Light Torch: Graveyard Shadow Temple Entrance 4', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 1971, 95, 38),
    (12100034, 'Light Torch: Graveyard Shadow Temple Entrance 5', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 1972, 95, 121),
    (12100035, 'Light Torch: Graveyard Shadow Temple Entrance 6', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2011, 95, 197),
    (12100036, 'Light Torch: Graveyard Shadow Temple Entrance 7', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2015, 95, -127),
    (12100037, 'Light Torch: Graveyard Shadow Temple Entrance 8', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2015, 95, 284),
    (12100038, 'Light Torch: Graveyard Shadow Temple Entrance 9', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2016, 95, -41),
    (12100039, 'Light Torch: Graveyard Shadow Temple Entrance 10', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2093, 95, -86),
    (12100040, 'Light Torch: Graveyard Shadow Temple Entrance 11', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2093, 95, 245),
    (12100041, 'Light Torch: Graveyard Shadow Temple Entrance 12', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2136, 95, -158),
    (12100042, 'Light Torch: Graveyard Shadow Temple Entrance 13', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2136, 95, 318),
    (12100043, 'Light Torch: Graveyard Shadow Temple Entrance 14', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2178, 95, -84),
    (12100044, 'Light Torch: Graveyard Shadow Temple Entrance 15', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2180, 95, 245),
    (12100045, 'Light Torch: Graveyard Shadow Temple Entrance 16', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2254, 95, -127),
    (12100046, 'Light Torch: Graveyard Shadow Temple Entrance 17', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2256, 95, 288),
    (12100047, 'Light Torch: Graveyard Shadow Temple Entrance 18', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2259, 95, -38),
    (12100048, 'Light Torch: Graveyard Shadow Temple Entrance 19', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2260, 95, 200),
    (12100049, 'Light Torch: Graveyard Shadow Temple Entrance 20', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2294, 95, 39),
    (12100050, 'Light Torch: Graveyard Shadow Temple Entrance 21', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2302, 95, 123),
    (12100051, 'Light Torch: Graveyard Shadow Temple Entrance 22', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2343, 95, -39),
    (12100052, 'Light Torch: Graveyard Shadow Temple Entrance 23', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2343, 95, 199),
    (12100053, 'Light Torch: Graveyard Shadow Temple Entrance 24', 'GRAVEYARD_WARP_PAD_REGION', 'magic', 83, 2376, 95, 82),
    (12100054, "Light Torch: Zora's Domain Upper 1", 'ZORAS_DOMAIN', 'ice', 88, 462, 887, -1275),
    (12100055, "Light Torch: Zora's Domain Upper 2", 'ZORAS_DOMAIN', 'zora', 88, 644, 402, -157),
    (12100056, "Light Torch: Zora's Domain Upper 3", 'ZORAS_DOMAIN', 'ice', 88, 778, 887, -1275),
    (12100057, "Light Torch: Zora's Domain Lower 1", 'ZORAS_DOMAIN', 'zora', 88, -260, 8, -1030),
    (12100058, "Light Torch: Zora's Domain Lower 2", 'ZORAS_DOMAIN', 'zora', 88, -130, 8, -1030),
    (12100059, "Light Torch: Zora's Domain Lower 3", 'ZORAS_DOMAIN', 'shared', 88, 552, -20, -910),
    (12100060, "Light Torch: Zora's Domain Lower 4", 'ZORAS_DOMAIN', 'shared', 88, 586, 51, 204),
    (12100061, 'Light Torch: Haunted Wasteland Basement 1', 'HAUNTED_WASTELAND', 'magic', 94, 562, -500, -2458),
    (12100062, 'Light Torch: Haunted Wasteland Basement 2', 'HAUNTED_WASTELAND', 'magic', 94, 713, -500, -2460),
    (12100063, 'Light Torch: Goron City Main Chamber 1', 'GORON_CITY', 'goron', 98, -117, -3, 353),
    (12100064, 'Light Torch: Goron City Main Chamber 2', 'GORON_CITY', 'goron', 98, 17, -3, -309),
    (12100065, 'Light Torch: Goron City Main Chamber 3', 'GORON_CITY', 'goron', 98, 43, -3, 387),
    (12100066, 'Light Torch: Goron City Main Chamber 4', 'GORON_CITY', 'goron', 98, 180, 196, 510),
    (12100067, 'Light Torch: Goron City Main Chamber 5', 'GORON_CITY', 'goron', 98, 194, -3, -83),
    (12100068, 'Light Torch: Goron City Main Chamber 6', 'GORON_CITY', 'goron', 98, 340, 196, 444),
)

NAME_TO_ID = {row[1]: row[0] for row in TORCHES}


def create(world, regions):
    from . import SohExtremeLocation
    world._torches = []
    if not world.options.light_torches_checks.value:
        return
    active = world.passthrough.get('extreme_active_locations') if world.using_ut else None
    for address, name, token, rule, *_ in TORCHES:
        if active is not None and address not in active:
            continue
        region = resolve_enemy_region(token)
        parent = regions[str(region)]
        loc = SohExtremeLocation(world.player, name, address, parent)
        parent.locations.append(loc)
        world._torches.append((loc, region, token, rule))


def install(world, add):
    for loc, region, token, rule in world._torches:
        b = (region, world)
        fire = H.has_fire_source(b)
        bow = H.can_use(Items.FAIRY_BOW, b)
        sticks = H.can_use(Items.STICKS, b)
        arrow = H.can_use(Items.FIRE_ARROW, b)
        gate = fire
        if rule == 'flame':
            gate = fire | sticks
        elif rule == 'high':
            gate = arrow | (H.can_use(Items.HOOKSHOT, b) & H.can_use(Items.DINS_FIRE, b))
        elif rule == 'ranged':
            gate = arrow
        elif rule == 'sun':
            # The sun-block chamber's source flame is created by the silver puzzle.
            gate = fire | (sticks & world._extreme_room_compiler.expr(
                "HasItem(RG_SPIRIT_SILVER_SUN)", token))
        elif rule == 'pillar':
            # The high pool (765) covers the stand (480) and source flame
            # (455). At low/middle water use the same ignition methods as
            # the native central pillar entrance, including a lit arrow.
            gate = (fire | sticks | bow) & world._extreme_room_compiler.expr(
                "WaterLevel(WL_LOW_OR_MID)", token)
        elif rule == 'water':
            gate = (fire | sticks | bow) & world._extreme_room_compiler.expr(
                "WaterLevel(WL_LOW)", token)
        elif rule == 'tomb':
            gate = fire & H.can_use(Items.ZELDAS_LULLABY, (Regions.THE_GRAVEYARD, world))
        elif rule == 'zora':
            gate = H.is_child(b) & (fire | sticks)
        elif rule == 'shared':
            gate = fire | (H.is_child(b) & sticks)
        elif rule == 'ice':
            gate = H.is_adult(b) & fire
        elif rule == 'goron':
            gate = H.is_child(b) & (fire | (sticks & H.can_use(Items.ZELDAS_LULLABY, b)))
        add(loc, gate, register_indirects=True)
