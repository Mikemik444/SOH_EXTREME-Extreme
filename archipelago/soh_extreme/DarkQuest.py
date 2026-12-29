"""Evaluate the native Master Quest graph using the matching SOH-EXTREME inventory."""
from collections import Counter
import re

from .QuestGraph import CHECKS, ROOTS, GRAPH, ENTRY_RULES, CHEST_SWITCHES
from .ForkLocations import FORK_LOCATIONS, BREAKABLE_SIGNS
from ._vendor_oot_soh import LogicHelpers as H
from ._vendor_oot_soh.Enums import Ages, Enemies, EnemyDistance, Items, Regions
from ._vendor_oot_soh.Locations import SohLocation
from ._vendor_oot_soh.Items import GroupTag, item_data_table
from Options import OptionError


DUNGEONS = ('DEKU_TREE', 'DODONGOS_CAVERN', 'JABU_JABUS_BELLY', 'FOREST_TEMPLE',
            'FIRE_TEMPLE', 'WATER_TEMPLE', 'SPIRIT_TEMPLE', 'SHADOW_TEMPLE',
            'BOTTOM_OF_THE_WELL', 'ICE_CAVERN', 'GERUDO_TRAINING_GROUND')
ENTRIES = tuple(Regions[k + '_ENTRYWAY'] for k in DUNGEONS)
TITLES = tuple(r.value.removesuffix(' Entryway') for r in ENTRIES)
MQ_POT_AREAS = frozenset(TITLES[d] for _, d, kind, _ in CHECKS.values() if kind == "Pot")
VANILLA_DUNGEON = {r.address for r in (*FORK_LOCATIONS,*BREAKABLE_SIGNS) if r.dungeon and r.region != Regions.GANONS_CASTLE_ENTRYWAY}
BOSS_ENEMIES = ('GOHMA','KING_DODONGO','BARINADE','PHANTOM_GANON','VOLVAGIA','MORPHA','TWINROVA','BONGO_BONGO')
SPECIAL = {20:(9,'RC_SHEIK_IN_ICE_CAVERN'),326:(6,'RC_SPIRIT_TEMPLE_SILVER_GAUNTLETS_CHEST'),
           344:(6,'RC_SPIRIT_TEMPLE_MIRROR_SHIELD_CHEST')}
SCENES = frozenset((*range(10), 11))
PREFIX = "Dark World: "
AGE_OFFSET = 10_000_000
SILVER = {
    'DODONGOS_CAVERN_MQ_SILVER': "Dodongo's Cavern Silver",
    'SHADOW_MQ_SILVER_INVISIBLE_BLADES': "Shadow Silver: Invisible Blades",
    'SPIRIT_MQ_SILVER_LOBBY': "Spirit Silver: Lobby",
    'SPIRIT_MQ_SILVER_BIG_WALL': "Spirit Silver: Big Wall",
    'SHADOW_SILVER_BLADES': "Shadow Silver: Blades", 'SHADOW_SILVER_PIT': "Shadow Silver: Pit",
    'SHADOW_SILVER_SPIKES': "Shadow Silver: Spikes", 'GTG_SILVER_SLOPE': "Training Ground Silver: Slope",
    'GTG_SILVER_LAVA': "Training Ground Silver: Lava", 'GTG_SILVER_WATER': "Training Ground Silver: Water",
}
EXTRA_SILVER = {name: (10 if 'Invisible' in name else 5)
                for k, name in SILVER.items() if '_MQ_' in k}
NAMES = {k: PREFIX + TITLES[d] + " " + label for k, (_, d, kind, label) in CHECKS.items()}
counts = Counter(NAMES.values())
for key, label in NAMES.items():
    if counts[label] > 1:
        NAMES[key] = label + ' (' + key.split('_MQ_')[-1].replace('_', ' ').title() + ')'

CHESTS = {'STANDARD', 'SMALL_KEY', 'BOSS_KEY', 'MAP', 'COMPASS'}
def chest(key):
    return CHECKS[key][2] in CHESTS and 'CHEST' in key

def free_rupee(key):
    return CHECKS[key][2] == 'FREESTANDING' and 'RUPEE' in key


REGISTRY = {name: CHECKS[k][0] for k, name in NAMES.items()}
REGISTRY.update({name + ' [Adult]': CHECKS[k][0] + AGE_OFFSET for k, name in NAMES.items()
                 if chest(k) or free_rupee(k) or CHECKS[k][2] in ('WonderItem', 'Grass', 'Sign', 'Pot', 'Crate', 'SmallCrate')})
assert len(set(REGISTRY.values())) == len(REGISTRY)

# Normal-world rooms, actors and door indices do not describe the MQ scene.
def replaces(source, address):
    from . import DarkWorld
    if address in VANILLA_DUNGEON or address in DarkWorld.MQ_SCENE_CHECKS:
        return True
    text = str(source.name).replace("'", "").lower()
    region = str(source.parent_region.name).replace("'", "").lower()
    for title in TITLES:
        base = title.lower()
        if region.startswith(base) or text.startswith((base+' ', 'extreme '+base+' ')):
            return True
    return text.startswith(('sheik in ice cavern', 'extreme gtg ', 'extreme dodongos cavern '))


# Vanilla prices used for old slots without explicit MQ prices.
MQ_SCRUB_PRICES = {
    'RC_DEKU_TREE_MQ_DEKU_SCRUB': 50,
    'RC_DODONGOS_CAVERN_MQ_DEKU_SCRUB_LOBBY_REAR': 15,
    'RC_DODONGOS_CAVERN_MQ_DEKU_SCRUB_LOBBY_FRONT': 40,
    'RC_DODONGOS_CAVERN_MQ_DEKU_SCRUB_STAIRCASE': 50,
    'RC_DODONGOS_CAVERN_MQ_DEKU_SCRUB_SIDE_ROOM_NEAR_LOWER_LIZALFOS': 40,
}


def wallet_tier(price):
    from ._vendor_oot_soh.Options import wallet_capacities
    if price == 0:
        return 0
    return next(i for i, cap in enumerate(wallet_capacities.values(), 1) if price <= cap)


def generate_scrub_prices(world):
    from ._vendor_oot_soh.ShopItems import create_random_price
    o = world.options
    if world.using_ut or not (o.add_dark_world and o.dark_world_master_quest and o.shuffle_scrubs.value == 2):
        return
    for key in MQ_SCRUB_PRICES:
        world.shop_prices[NAMES[key]] = create_random_price(
            o.shuffle_scrubs_minimum_price.value, o.shuffle_scrubs_maximum_price.value,
            o.scrub_affordable_prices, world)


def enabled(options, kind):
    if kind in CHESTS or kind == 'BOSS_HEART_OR_OTHER_REWARD':
        return True
    if kind in ('Pot', 'Crate', 'SmallCrate', 'Grass', 'Boulder', 'WonderItem', 'FREESTANDING', 'GSToken'):
        key = {'Pot':'pots', 'Crate':'crates', 'SmallCrate':'crates', 'Grass':'grass',
               'Boulder':'boulders', 'WonderItem':'wonder_items', 'FREESTANDING':'freestanding_items',
               'GSToken':'skull_tokens'}[kind]
        return getattr(options, 'shuffle_' + key).value in (1, 3, 4)
    if kind == 'SILVER':
        return options.shuffle_silver.value in (1, 2)
    if kind == 'Sign':
        return options.shuffle_signs.value in (1, 3, 4)
    if kind == 'SCRUB':
        # MQ sells consumables and shields. None of the three unique
        # vanilla upgrades in One Time Only is an MQ dungeon merchant.
        return options.shuffle_scrubs.value == 2
    key = {'COW':'cows', 'Icicle':'icicles', 'RedIce':'red_ice',
           'SongFairy':'song_fairies', 'StoneFairy':'stone_fairies'}[kind]
    return bool(getattr(options, 'shuffle_' + key).value)


def split(o, key):
    return ((chest(key) and o.age_dependent_chests.value in (2, 3)) or
            (free_rupee(key) and o.shuffle_freestanding_items.value == 4) or
            (CHECKS[key][2] == 'WonderItem' and o.shuffle_wonder_items.value == 4) or
            (CHECKS[key][2] == 'Pot' and o.shuffle_pots.value == 4) or
            (CHECKS[key][2] in ('Crate', 'SmallCrate') and o.shuffle_crates.value == 4) or
            (CHECKS[key][2] == 'Grass' and o.shuffle_grass.value == 4) or
            (CHECKS[key][2] == 'Sign' and o.shuffle_signs.value == 4))


from .QuestGraph import SWITCHES, DOORS, PHYSICAL_ROOMS
from . import InteractionLocations as I

# Scene index 10 is the tower. Training Ground is scene 11.
def scene(d):
    return d if d < 10 else 11

KEYS = {3:(5,6), 4:(8,5), 5:(6,2), 6:(5,7), 7:(5,6), 8:(3,2), 10:(9,3)}
SMALL = {d:PREFIX+TITLES[d]+' Small Key' for d in KEYS}
BOSS = {d:PREFIX+TITLES[d]+' Boss Key' for d in range(3,8)}
ITEMS = {name:410000000+scene(d) for d,name in SMALL.items()}
ITEMS.update({name:410000100+scene(d) for d,name in BOSS.items()})
# The castle trials keep their vanilla layout in both modes. Older seeds
# have only Light World receipts for these switches and the two small keys.
CASTLE_KEY = PREFIX + str(Items.GANONS_CASTLE_SMALL_KEY)
ITEMS[CASTLE_KEY] = 410000013
NORMAL_FLAGS = I.SWITCH_EFFECT_ITEMS
SWITCH_SCENES = {I.switch_effect_name(s,f):s for s,f in
                 (*I.SWITCH_EFFECT_NAMES_BY_KEY,*I.MANUAL_SWITCH_EFFECT_NAMES_BY_KEY)}
def flag_name(d,flag):
    return f'{PREFIX}Unlocked Switch: {TITLES[d]} MQ (Flag {flag:02d})'
def age_label(age):
    return ' [Adult]' if age == Ages.ADULT else ' [Child]' if age == Ages.CHILD else ''
MQ_FLAGS = {flag_name(d,f):420000000+64*scene(d)+f for d,r,f,actor,t in SWITCHES.values()}
SWITCH_NAMES = {code:f'{PREFIX}Switch: {TITLES[d]} MQ Room {room} Switch {code%1000+1}'
                for code,(d,room,f,actor,t) in SWITCHES.items()}
for code, name in SWITCH_NAMES.items():
    REGISTRY[name] = code
    REGISTRY[name+' [Adult]'] = code+AGE_OFFSET
for name,code in list(MQ_FLAGS.items()) + [(PREFIX+n,400000000+c) for n,c in NORMAL_FLAGS.items()]:
    ITEMS[name] = code
    ITEMS[name+' [Child]'] = code+10000
    ITEMS[name+' [Adult]'] = code+20000

def item_names(world):
    o=world.options
    mq=bool(o.dark_world_master_quest.value)
    for d,counts in KEYS.items():
        yield from [SMALL[d]]*counts[mq]
    yield from BOSS.values()
    yield from (CASTLE_KEY, CASTLE_KEY)
    if o.switch_flag_item.value:
        for base, scene_id in SWITCH_SCENES.items():
            if mq and scene_id in SCENES:
                continue
            if o.switch_flag_item.value == 2:
                for age in ('Child', 'Adult'):
                    if world._switch_scene_masks[age] & (1 << scene_id):
                        yield PREFIX + base + ' [' + age + ']'
            else:
                yield PREFIX + base
        if mq:
            for name in MQ_FLAGS:
                if o.switch_flag_item.value == 2:
                    yield name + ' [Child]'
                    yield name + ' [Adult]'
                else:
                    yield name

# A Skeleton Key opens ordinary houses, the treasure game and the
# hideout in either world. Keep the separate dungeon key pools intact.
OVERWORLD_LOCKS = tuple(
    key for key, data in item_data_table.items() if data.tags and data.tags & GroupTag.Overworld_Key
) + (Items.GERUDO_FORTRESS_KEY_RING, Items.TREASURE_GAME_KEY_RING)


def dark_state(world, state):
    # Replay normal-layout rules with the Dark World key and switch inventory.
    # Never edit the caller's state or its region caches.
    if getattr(state, '_dark_view_owner', None) is world:
        return state
    p=world.player
    # AP evaluates accessibility and multidata spheres concurrently. A
    # world-wide single-entry cache makes the two independent scans evict
    # one another. CollectionState.copy creates a fresh, uncached inventory.
    views = getattr(state, '_soh_dark_views', None)
    if views is None:
        views = state._soh_dark_views = {}
    revision = getattr(state, '_dark_revision', 0)
    cached = views.get(p)
    if cached and cached[0] == revision:
        return cached[1]
    view=state.copy()
    view._dark_view_owner = world
    counts=view.prog_items[p]
    from .DarkWorld import split_inventory, SOULS, QUEST, NOTES, EFFECTS
    if split_inventory(world):
        # SongNotesComplete checks progressive note counts as well as the learned song.
        for name in (*SOULS, *QUEST, *NOTES, *EFFECTS):
            count = counts.get(PREFIX + name, 0)
            if count:
                counts[name] = count
            else:
                counts.pop(name, None)
    for d,name in SMALL.items():
        key=Items[DUNGEONS[d].removeprefix('GERUDO_')+'_SMALL_KEY']
        counts[key]=counts[name]
        counts[str(key).replace('Small Key','Key Ring')]=0
    if counts.pop(Items.SKELETON_KEY, 0):
        for key in OVERWORLD_LOCKS:
            counts[key] = max(1, counts.get(key, 0))
    for d,name in BOSS.items():
        counts[Items[DUNGEONS[d]+'_BOSS_KEY']]=counts[name]
    separate_castle = getattr(world, '_dark_castle_progress', False)
    for name in getattr(world, '_dark_silver_groups', ()):
        counts[name] = counts[PREFIX + name]
    if separate_castle:
        counts[Items.GANONS_CASTLE_SMALL_KEY] = counts[CASTLE_KEY]
        counts.pop(Items.GANONS_CASTLE_KEY_RING, None)
    for name in NORMAL_FLAGS:
        if not separate_castle and SWITCH_SCENES[name] == 13:
            continue
        for suffix in ('',' [Child]',' [Adult]'):
            counts[name+suffix]=counts[PREFIX+name+suffix]
    # The normal player's cached key and flag predicates do not apply here.
    view.rule_builder_cache[p].clear()
    view._soh_extreme_invalidate(p)
    view._soh_extreme_stale[p]=True
    view._soh_extreme_age[p]=Ages.null
    view.stale[p]=True
    # A copied light-world room event can both open a door with the wrong
    # inventory and hide a route available only to a dark-world soul.
    # Rebuild local triggers once per inventory revision, after substitution.
    events = getattr(world, '_dark_room_events', ())
    # MQ replaces vanilla actions entirely. Remove their receipts even
    # though they have no event to sweep in the other layout.
    reset = getattr(world, '_dark_reset_events', events)
    for location in reset:
        counts.pop(location.item.name, None)
    view.advancements.difference_update(reset)
    view.locations_checked.difference_update(reset)
    if events:
        for location in events:
            regular = getattr(location, '_regular_event', None)
            if regular is not None:
                view.advancements.discard(regular)
                view.locations_checked.discard(regular)
        # Generation explores many copies of the same growing inventory.
        # Like AP's normal event sweep, retain earned events on additions.
        # Removal invalidates the snapshot, and tracker inventories and
        # external slot locks always rebuild independently.
        progress = getattr(state, '_soh_dark_progress', None)
        incremental = (progress is not None and not world.using_ut and
                       not state._soh_extreme_has_slotlock and not state.allow_partial_entrances)
        if incremental:
            saved = progress.get(p)
            if saved and saved[0] is events:
                for location in saved[1]:
                    counts[location.item.name] += 1
                view.advancements.update(saved[1])
                view.locations_checked.update(saved[1])
        sources = [loc for name, group in getattr(world, '_dark_shared_sources', ())
                   if not counts.get(name) for loc in group]
        view.sweep_for_advancements(locations=(*events, *sources) if sources else events)
        if incremental:
            progress[p] = events, tuple(loc for loc in events if loc in view.advancements)
    views[p] = (revision, view)
    return view


# Relate logical routes to native room IDs. A room can have several subareas,
# so a physical doorway alone cannot prove reachability of a destination.
ROOM_IDS = {}
ROOM_ANCHORS = {}
for region, (d, entries) in GRAPH.items():
    ids = {PHYSICAL_ROOMS[key] for typ,key,_ in entries if typ == 'L' and key in PHYSICAL_ROOMS
           and key in CHECKS and CHECKS[key][2] != 'WonderItem'}
    if region == ROOTS[d]:
        ids.add(0)
    ROOM_IDS[region] = ids
    for room_id in ids:
        ROOM_ANCHORS.setdefault((d, room_id), set()).add(region)

# These passages have no independently placed coordinate-matched pickups.
# The Well's drain and two interior shutters use the same flags as their actors.
WELL = 'RR_BOTW_MQ_'
ROOM_IDS[WELL+'GRAVE_ROOM'] = {6}
ROOM_IDS[WELL+'FLOORMASTER_ROOM'] = {3}
ROOM_IDS[WELL+'LOCKED_CAGE'] = {3}

# The item supplies the switch action. Retain the movement and combat rules
# on the approach. The physical actor check itself never requires its own flag.
SWITCH_ACTIONS = {
    ('RR_DEKU_TREE_MQ_EYE_TARGET_ROOM','RR_DEKU_TREE_MQ_COMPASS_ROOM'): 12,
    ('RR_DEKU_TREE_MQ_BASEMENT','RR_DEKU_TREE_MQ_BASEMENT_SOUTHEAST_ROOM'): 21,
    ('RR_FOREST_TEMPLE_MQ_LOBBY','RR_FOREST_TEMPLE_MQ_NW_COURTYARD'): 37,
    ('RR_FOREST_TEMPLE_MQ_LOBBY','RR_FOREST_TEMPLE_MQ_NE_COURTYARD'): 42,
    ('RR_SPIRIT_TEMPLE_MQ_BIG_MIRROR_ROOM','RR_SPIRIT_TEMPLE_MQ_BIG_MIRROR_CAVE'): 19,
    ('RR_SPIRIT_TEMPLE_MQ_STATUE_ROOM','LOGIC_SPIRIT_STATUE_SOUTH_DOOR'): 7,
    ('RR_FOREST_TEMPLE_MQ_TORCH_SHOT_ROOM','RR_FOREST_TEMPLE_MQ_FALLING_ROOM'): 24,
    (WELL+'PERIMETER','LOGIC_BOTW_LOWERED_WATER'): 3,
    (WELL+'MIDDLE',WELL+'INVISIBLE_PATH'): 10,
    (WELL+'MIDDLE',WELL+'GRAVE_ROOM'): 12,
    (WELL+'CORNER_CRAWLSPACE',WELL+'FLOORMASTER_ROOM'): 59,
}
# Physical subareas in the same room are separated by puzzles.
SWITCH_ANCHORS = {
    (3,24): 'RR_FOREST_TEMPLE_MQ_TORCH_SHOT_ROOM',
    (7,15): 'RR_SHADOW_TEMPLE_MQ_UPPER_HUGE_PIT',
    (6,13): 'RR_SPIRIT_TEMPLE_MQ_1F_CHEST_SWITCH',
    (8,8): WELL+'PIT_CAGE',
    (8,10): WELL+'MIDDLE',
    (8,12): WELL+'MIDDLE',
    (8,14): WELL+'B3_PLATFORM',
    (8,59): WELL+'CORNER_CRAWLSPACE',
}
# Chests whose trigger is solely an eye, crystal or hammer target. Once the
# scene receipt spawns them, opening them still requires the chest ability.
DIRECT_SWITCH_CHESTS = {
    'RC_JABU_JABUS_BELLY_MQ_COMPASS_CHEST',
    'RC_SPIRIT_TEMPLE_MQ_ENTRANCE_BACK_LEFT_CHEST',
    'RC_SPIRIT_TEMPLE_MQ_ENTRANCE_BACK_RIGHT_CHEST',
    'RC_SPIRIT_TEMPLE_MQ_CHILD_HAMMER_SWITCH_CHEST',
    'RC_GERUDO_TRAINING_GROUND_MQ_ICE_ARROWS_CHEST',
    'RC_GERUDO_TRAINING_GROUND_MQ_FLAME_CIRCLE_CHEST',
}

def chest_ability(expr):
    # Keep the authored small/large requirement when a switch receipt
    # replaces the action which made the chest appear.
    if isinstance(expr,tuple):
        if expr in (('CanOpenLargeChest',), ('HasItem','RG_OPEN_CHEST')):
            return expr
        for arg in expr[1:]:
            ability = chest_ability(arg)
            if ability: return ability
    return None

CHEST_ABILITIES = {key:chest_ability(cond) for _,entries in GRAPH.values()
                   for typ,key,cond in entries if typ == 'L' and key in DIRECT_SWITCH_CHESTS}

def mq_object_soul(world, key):
    from .GrassSoulCatalog import GRASS_BY_NATIVE_RC, region_item, section_item
    from .RegionalObjectSouls import soul_for_area, area_from_region
    _,d,kind,_ = CHECKS[key]
    o = world.options
    if kind == 'Grass' and o.shuffle_grass_soul.value:
        mode = o.shuffle_grass_soul.value
        index,area = GRASS_BY_NATIVE_RC[key]
        if mode == 1: return 'Grass Soul'
        return section_item(index,o.shuffle_section_count.value) if mode == 3 else region_item(area)
    if kind in ('Pot','Boulder'):
        name,mode = (('Pot Soul',o.shuffle_pot_soul.value) if kind=='Pot' else
                     ('Normal Boulder Soul',o.shuffle_boulder_soul.value))
        return soul_for_area(name,mode,area_from_region(ENTRIES[d]))
    if kind in ('SmallCrate','Crate') and o.shuffle_crate_soul.value: return 'Crate Soul'
    if kind == 'Sign' and o.shuffle_sign_soul.value: return 'Sign Soul'
    if kind == 'SCRUB' and o.shuffle_business_scrub_soul.value: return 'Scrub Soul'
    return None

def mq_souls(world):
    # Native grass indices include MQ-only rows. Regional boulder sets can
    # likewise contain dungeons without a corresponding normal-layout actor.
    return {name for key in CHECKS if (name := mq_object_soul(world,key))}

def switch_owned(world,state,d,age,flag):
    mode = world.options.switch_flag_item.value
    if not mode: return True
    return state.has(flag_name(d,flag) + (age_label(age) if mode==2 else ''),world.player)

# These front-switch shutters have no switch source on the blocked side.
# Always keep side 0, including the climb back from the Well basement.
# The Perimeter -> B3 logic edge also represents dropping through holes.
# Reaching B3 that way is not evidence that the shutter can be opened.
_ONE_WAY_MQ = {(4, 19), (4, 20), (4, 21), (5, 24), (8, 0)}


def physical_rooms(world, state, d, age):
    # Native door 0x0b and wooden door 0x01 each consume one key.
    # A switch shutter restricts travel from side 1 to side 0.
    available=state.count(SMALL[d],world.player) if d in SMALL else 0
    has_boss=d not in BOSS or state.has(BOSS[d],world.player)
    cost={0:0}
    while True:
        changed=False
        for a,b,flag,locked,boss in DOORS[d]:
            if boss and not has_boss: continue
            if a in cost and cost[a]+locked < cost.get(b,available+1):
                cost[b]=cost[a]+locked
                changed=True
            if b in cost and cost[b]+locked < cost.get(a,available+1):
                if flag is not None and not switch_owned(world,state,d,age,flag):
                    continue
                cost[a]=cost[b]+locked
                changed=True
        if not changed: return set(cost)


# Flags operate the shutter from side B. A reachable destination via a
# different route must not open the shutter when approached from this side.
from .MQPhysical import DOOR_SIDES, ACTORS, actor_id, door_id

DOOR_FLAGS = {}
DOOR_RULES = {}
PHYSICAL = {}
PHYSICAL_NAMES = {}
BY_DUNGEON = [[] for _ in DUNGEONS]
ACTOR_RULES = [[] for _ in DUNGEONS]
DC = 'RR_DODONGOS_CAVERN_MQ_'
# Only direct trigger actions are replaced by a receipt. Compound routes
# retain movement, combat, water-level, and key requirements.
SWITCH_ACTIONS.update({
    ('RR_JABU_JABUS_BELLY_MQ_LIFT_ROOM', 'RR_JABU_JABUS_BELLY_MQ_HOLES_ROOM'): 25,
    ('RR_FIRE_TEMPLE_MQ_2_FIRE_WALLS_LOWER', 'RR_FIRE_TEMPLE_MQ_FIRE_MAZE_SWITCH'): 25,
    ('RR_SHADOW_TEMPLE_MQ_BEYOND_BOAT', 'RR_SHADOW_TEMPLE_MQ_INVISIBLE_MAZE'): 26,
})
SWITCH_ANCHORS.update({
    (1,3): DC+'MOUTH_SIDE_BRIDGE', (1,10): DC+'LOBBY', (1,54): DC+'LOWER_RIGHT_SIDE',
    (1,32): DC+'BACK_SWITCH_GRAVE', (1,57): DC+'TWO_FIRES_ROOM', (1,58): DC+'TWO_FIRES_ROOM',
})


def _bind(address, d, category, label):
    name = f'{PREFIX}{category}: {TITLES[d]} MQ {label}'
    PHYSICAL[address] = (d, category)
    PHYSICAL_NAMES[address] = name
    REGISTRY[name] = address
    if category in ('Door', 'Gossip Stone Read', 'Break Sign'):
        REGISTRY[name+' [Adult]'] = address + AGE_OFFSET


def _region_label(node):
    return node.split('_MQ_')[-1].replace('_', ' ').title() if '_MQ_' in node else 'Boss Entryway'


BLOCKED_MQ_DOORS = frozenset(door_id(sc, index, 1) for sc, index in _ONE_WAY_MQ)


# Supplement the exported graph where a shutter waits for the room's
# enemy list to empty.  Keys are (scene, transition index, departure side).
# These are directional: entering a room and leaving it are separate checks.
# Do not infer a clear from seeing both endpoints, or from a switch receipt.
_CLEAR_EXITS = {
    (0, 1, 0): ('GOHMA_LARVA',),
    (0, 2, 0): ('GOHMA_LARVA',),
    (0, 6, 1): ('GOHMA_LARVA',),
    (0, 7, 1): ('GOHMA_LARVA',),
    (1, 16, 0): ('GOHMA_LARVA',),
    (1, 18, 1): ('DODONGO',),
    # Room 11: two cows release the Like Likes. Obj_Roomtimer sets
    # local flag 1 on clear. It isn't a shuffled switch or a chest action.
    (2, 7, 1): ('LIKE_LIKE',),
    (4, 29, 1): ('FLYING_FLOOR_TILE',),
    (4, 32, 1): ('KEESE',),
    (6, 10, 1): ('FIRE_KEESE',),
    (6, 11, 1): ('FIRE_KEESE',),
    (6, 19, 1): ('BEAMOS',),
    (6, 26, 1): ('STALFOS',),
    (7, 5, 1): ('BIG_SKULLTULA',),
    (7, 10, 0): ('STALFOS',),
    # GTG is scene 11, dungeon index 10. Room 2 uses the silver puzzle
    # for flag 28 as well, so its timer isn't a mandatory kill gate.
    (11, 3, 1): ('BIG_SKULLTULA',),
    (11, 7, 1): ('BIG_SKULLTULA',),
    (11, 8, 1): ('TORCH_SLUG',),
    (11, 9, 1): ('TORCH_SLUG',),
    (11, 11, 1): ('LIZALFOS', 'DODONGO', 'ARMOS'),
}
_CLEAR_ROUTES = {}


def _can_clear(exit_id, test):
    if exit_id == (2, 7, 1) and not test(('CanUse', 'RG_FAIRY_SLINGSHOT')):
        return False
    for enemy in _CLEAR_EXITS[exit_id]:
        if enemy == 'FLYING_FLOOR_TILE':
            # Tiles break on their own once active.
            if not test(('FlyingTileSoul',)):
                return False
        elif not test(('CanKillEnemy', 'RE_' + enemy)):
            return False
    return True


def _bind_physical():
    switches = {(d, f) for d, _, f, _, _ in SWITCHES.values()}
    for sc, index, a, b, actor, x, z, kind, flag, u, v in DOOR_SIDES:
        d = 10 if sc == 11 else sc
        if kind in (2, 7) and (d, flag) in switches and u != v:
            DOOR_FLAGS[v, u] = flag
        for side, (src, dst, start, end) in enumerate(((u, v, a, b), (v, u, b, a))):
            if side == 0 and kind == 5:
                continue
            key = door_id(sc, index, side)
            if (sc, index, side) in _CLEAR_EXITS:
                _CLEAR_ROUTES[src, dst] = (sc, index, side)
            gate = flag if side and kind in (2, 7) and (d, flag) in switches else None
            conds = tuple(cond for typ, target, cond in GRAPH.get(src, (None, ()))[1]
                          if typ == 'E' and target == dst)
            DOOR_RULES[key] = (src, dst, start, end, gate, kind, conds)
            BY_DUNGEON[d].append(key)
            label = f'{_region_label(src)} -> {_region_label(dst)} (Room {start} to {end}, Door {index}'
            _bind(key, d, 'Door', label + (f', Side {side})' if start == end else ')'))
    for sc, room, i, actor, x, y, z, params, kind, region, action, group in ACTORS:
        d = 10 if sc == 11 else sc
        key = actor_id(sc, kind, group)
        if key not in PHYSICAL:
            _bind(key, d, kind, f'{_region_label(region)} (Room {room}, Actor {i})')
        ACTOR_RULES[d].append((key, room, region, action))
    assert len(set(REGISTRY.values())) == len(REGISTRY)


_bind_physical()


def physical_options(o):
    return {
        'Door': o.scene_transition_checks.value,
        'Gossip Stone Read': o.gossip_stone_read_checks.value,
        'Bombable Wall': int(o.bombable_wall_checks.value in (1, 3)),
        'Bombable Floor': int(o.bombable_wall_checks.value in (1, 3)),
        'Web Destruction': int(bool(o.web_destruction_checks.value)),
        'Light Torch': int(bool(o.light_torches_checks.value)),
        'Break Sign': o.breakable_sign_checks.value,
    }


# Water Temple reuses temporary bits across rooms. The actor ID here is
# the AP check, not the shared flag. Never infer an approach from an
# adjacent room or require the reward of the very switch being pressed.
WATER = 'RR_WATER_TEMPLE_MQ_'
WATER_SWITCHES = {
    330005000: ('B1_GATE_SWITCH', 'B1 west gate plate'),
    330005001: ('2F_CENTRAL_A', '2F south hallway plate'),
    330005002: ('LIZALFOS_LOOP_A', '3F east hallway plate via 2F south'),
    330005003: ('2F_CENTRAL_A', '2F west shutter plate'),
    330005004: ('PILLAR_B1', 'Pillar basement east crystal'),
    330005005: ('PILLAR_B1', 'Pillar basement west crystal'),
    330005006: ('WATERFALL', 'Waterfall entrance crystal'),
    330005007: ('BOSS_KEY_ROOM_SWITCH', 'Boss Key room crystal'),
    330005008: ('HIDDEN_SWITCH_2F', '2F hidden room crystal'),
    330005009: ('BOSS_DOOR', 'Crystal above boss door'),
    330005010: ('3_JETS_ROOM_SWITCH_SIDE', 'Three jets crystal by key door'),
}
WATER_PILLAR_TORCHES = {
    352050107: 'NW', 352050108: 'NE', 352050109: 'SW', 352050110: 'SE',
}


def water_label(key):
    # Display labels only. Preserve canonical names and IDs for older servers.
    if key in WATER_SWITCHES:
        _, room, flag, _, _ = SWITCHES[key]
        return f'{PREFIX}Switch: Water Temple MQ {WATER_SWITCHES[key][1]} (Room {room}, Flag {flag})'
    if key in WATER_PILLAR_TORCHES:
        return f'{PREFIX}Light Torch: Water Temple MQ Central pillar ceiling {WATER_PILLAR_TORCHES[key]} (Room 1)'
    if key == 'RC_WATER_TEMPLE_MQ_WONDER_LIZALFOS_HALLWAY':
        return f'{PREFIX}Water Temple MQ Lizalfos Hallway Wonder - Hookshot at SE bend (Room 20)'
    return None


def interaction_action(test, action, events):
    if action.startswith('LOGIC_'):
        return action in events
    if action == 'sign':
        return test(('CanAttack',)) and test(('SignSoul',))
    if action == 'read':
        return test(('CanRead',))
    if action == 'mud':
        return test(('CanBreakMudWalls',)) or test(('HasItem','RG_GORONS_BRACELET'))
    if action == 'blast':
        return test(('HasExplosives',))
    if action == 'arrow':
        return test(('CanUse','RG_FIRE_ARROWS'))
    if action == 'fire':
        return test(('HasFireSource',))
    if action == 'low_fire' and not test(('WaterLevel','WL_LOW')):
        return False
    if action in ('low_fire', 'torch_fire'):
        return test(('HasFireSourceWithTorch',)) or test(('CanUse','RG_FAIRY_BOW'))
    raise OptionError(f'Unknown MQ action {action}')


class Layout:
    """One solver per slot and dungeon. Events remain local to the MQ layout."""
    def __init__(self, world, dungeon):
        self.world = world
        self.d = dungeon
        self.p = world.player
        self.bundle = ENTRIES[dungeon], world
        self.predicates = {}
        self.souls = {key:soul for key,(_,d,_,_) in CHECKS.items()
                      if d == dungeon and (soul := mq_object_soul(world,key))}


    def rule(self, op, args):
        b = self.bundle
        if op in ('CanUse','HasItem'):
            name = args[0][3:]
            if name in SILVER:
                mode = self.world.options.shuffle_silver.value
                if mode not in (1, 2):
                    return H.True_()
                # Legacy generators used a shared five-piece pool. New
                # servers supply the actual MQ totals, including 10/6/3.
                groups = getattr(self.world, '_dark_silver_groups', None) or EXTRA_SILVER
                return H.Has(SILVER[name], 1 if mode == 2 else groups.get(SILVER[name], 5))
            if name == 'POWER_BRACELET': return H.can_grab(b)
            if name == 'CLIMB': return H.can_climb(b)
            if name == 'CRAWL': return H.can_crawl(b)
            if name == 'ROLL': return H.extreme_requirement(b, 'shuffle_roll', 'Roll')
            if name == 'OPEN_CHEST': return H.extreme_requirement(b, 'shuffle_open_chest', 'Open Chest')
            if name == 'BUNNY_HOOD': return H.can_use_bunny_hood(b)
            if name == 'SKULL_MASK': return H.Has('Skull Mask')
            if name == 'BOTTLE_WITH_BLUE_FIRE': return H.blue_fire(b)
            if name == 'NPC_SOUL': return H.extreme_requirement(b, 'shuffle_npc_soul', 'NPC Soul')
            if name.startswith('SPEAK_'): return H.can_interact_npc(b, name[6:].title())
            name = {'FIRE_ARROWS':'FIRE_ARROW', 'ICE_ARROWS':'ICE_ARROW', 'POWER_BRACELET':'GORONS_BRACELET',
                    'BIGGORON_SWORD':'BIGGORONS_SWORD','BOMBCHU_5':'BOMBCHUS_5'}.get(name, name)
            item = Items[name]
            return (H.can_use if op == 'CanUse' else H.has_item)(item, b)
        if op == 'FlyingTileSoul':
            mode = self.world.options.shuffle_enemy_soul.value
            return H.Has('Enemy Soul' if mode == 1 else 'Flying Floor Tile Soul') if mode else H.True_()
        if op == 'HasEnemySoul':
            return H.has_extreme_enemy_soul(b, Enemies[args[0][3:]])
        if op == 'SmallKeys':
            return H.Has(SMALL[self.d],args[1])
        if op in ('CanKillEnemy','CanPassEnemy','CanGetEnemyDrop','CanAvoidEnemy'):
            enemy = args[0][3:]
            if enemy == 'POE': enemy = 'MEG'
            method = {'CanKillEnemy':H.can_kill_enemy, 'CanGetEnemyDrop':H.can_get_enemy_drop,
                      'CanPassEnemy':H.can_pass_enemy, 'CanAvoidEnemy':H.can_pass_enemy}[op]
            params = args[1:] if op=='CanKillEnemy' else args[1:3]
            return method(b, Enemies[enemy], *params)
        if op == 'SignSoul': return H.extreme_requirement(b, 'shuffle_sign_soul', 'Sign Soul')
        if op == 'SunlightArrows': return H.False_()
        if op == 'CanHitSwitch': return H.can_hit_at_range(b, *args)
        if op == 'LogicHasBoulderSoul':
            return H.extreme_requirement(b, 'shuffle_boulder_soul', 'Normal Boulder Soul')
        if op == 'HasAnimalSoul': return H.has_animal_soul(b, 'Cow')
        if op == 'CanOpenLargeChest':
            mode = self.world.options.shuffle_open_chest.value
            return H.Has('Open Chest', 2 if mode == 2 else 1) if mode else H.True_()
        if op == 'CanRead': return H.extreme_requirement(b,'shuffle_read','Read')
        if op == 'CanTalkDekuTreeScrub': return H.can_interact_npc(b,'Deku')
        if op in ('ReachScarecrow','ReachDistantScarecrow'):
            return H.scarecrows_song(b) & H.can_use(Items.LONGSHOT if 'Distant' in op else Items.HOOKSHOT,b)
        if op == 'WaterRisingTargetTo3FCentral': return H.can_use(Items.HOOKSHOT,b)
        if op == 'MQSpiritStatueToSunBlock':
            return (H.is_adult(b) | H.can_use(Items.SONG_OF_TIME,b) | H.can_use(Items.HOVER_BOOTS,b) |
                    H.can_use_bunny_hood(b)) & H.has_item(Items.GORONS_BRACELET,b)
        if op in ('MQSpirit4KeyColossus','MQSpirit4KeyWestHand'):
            return H.small_keys(Items.SPIRIT_TEMPLE_SMALL_KEY, 2, b) & H.is_adult(b)
        if op in ('FireTimer','WaterTimer','EffectiveHealth'):
            return {'FireTimer':H.fire_timer_at_least,'WaterTimer':H.water_timer_at_least,
                    'EffectiveHealth':H.effective_health_at_least}[op](b,args[0])
        helper = {'CanJumpslash':'can_jump_slash','CanGroundJumpslash':'can_jump_slash',
                  'CanJumpslashExceptHammer':'can_jump_slash_except_hammer',
                  'CanClimbHighLadder':'can_climb','CanClimbLadder':'can_climb',
                  'BunnyHood':'can_use_bunny_hood','CanVoid':'take_damage'}.get(op)
        if not helper: helper = re.sub(r'(?<!^)(?=[A-Z])','_',op).lower()
        return getattr(H,helper)(b, *args)

    def reachable(self, state, age):
        from .DarkWorld import split_inventory
        if split_inventory(self.world):
            state = dark_state(self.world, state)
        # The state object can be shared and mutated between queries during fill.
        signature = getattr(state,'_dark_revision',0)
        rooms = getattr(state, '_soh_dark_rooms', None)
        if rooms is None:
            rooms = state._soh_dark_rooms = {}
        cache = rooms.get((self.p, self.d, age))
        if cache and cache[0] == signature:
            return cache[1]
        # These predicates resolve lazily, outside AP's static rule dependency
        # graph. A cached negative for e.g. Speak Deku + NPC Soul would survive
        # subsequent pickups. Scope composite results to this age and revision.
        caches = state.rule_builder_cache
        previous = caches[self.p]
        previous_age = state._soh_extreme_age[self.p]
        caches[self.p] = {}
        state._soh_extreme_age[self.p] = age
        try:
            return self._solve(state, age, signature)
        finally:
            state._soh_extreme_age[self.p] = previous_age
            caches[self.p] = previous

    def _route_rules(self, state, test, access, rooms, events, owned, shuffled):
        """Use the same door, switch and physical route predicates in both evaluators."""
        def water_route(room, typ, name, cond):
            # The four upper torches open the pillar floor (10). The
            # basement plate in the central hall (14) only opens outer gates.
            if typ == 'Ev' and name == 'LOGIC_WATER_MQ_B1_OPENED_PILLAR':
                return test(cond) or (self.world.options.enable_all_tricks.value and
                                      test(('CanUse', 'RG_FIRE_ARROWS')))
            if typ == 'E' and name == WATER+'PILLAR_B1':
                return ('LOGIC_WATER_MQ_B1_OPENED_PILLAR' in events and
                        test(('CanUse', 'RG_IRON_BOOTS')) and test(('CanUse', 'RG_ZORA_TUNIC')) and
                        (room == WATER+'PILLAR_H' or test(('WaterLevel', 'WL_MID'))))
            if typ == 'E' and name in (WATER+'LIZALFOS_LOOP_A', WATER+'LIZALFOS_LOOP_LM'):
                # The timed south shutter (Z=481) is entered from the central
                # side of the 2F plate (Z=415). The 3F east plate (X=518)
                # is INSIDE the east shutter (X=483). Flag 58 is an exit,
                # never a second way to start the loop from the central hall.
                return (owned(57) and WATER+'2F_CENTRAL_A' in rooms and test(cond))
            if not shuffled:
                return None
            # Room 5. All six hidden targets flank the far exit. From
            # the entrance they are beyond Longshot range until the six
            # 0x3EC1 blocks rise. The upper ledge has its own Hookshot
            # route. The crystal itself is reachable before raising them.
            if room == WATER+'WATERFALL' and (
                    (typ == 'E' and name == WATER+'WATERFALL_TOP') or
                    (typ == 'L' and name.startswith('RC_WATER_TEMPLE_MQ_WONDER_HOOKSHOT_STAIRCASE_'))):
                return owned(62) and test(cond)
            # The Room 9 jet reads switch 62. Remove only the crystal
            # alternative when the flag is missing, preserving grab/hover routes.
            if (room in (WATER+'BOSS_KEY_ROOM_SWITCH', WATER+'BOSS_KEY_ROOM_CHEST',
                         WATER+'BOSS_KEY_ROOM_PIT') and not owned(62) and
                    (typ == 'E' or name == 'LOGIC_WATER_MQ_BOSS_KEY_CHEST_TORCHES')):
                def without_jet(atom):
                    if not isinstance(atom, tuple):
                        return atom
                    if atom[0] == 'CanHitSwitch':
                        return False
                    return tuple(map(without_jet, atom))
                return test(without_jet(cond))
            if typ == 'E':
                if (room in (WATER+'LIZALFOS_LOOP_A', WATER+'LIZALFOS_LOOP_LM') and
                        name in (WATER+'3F_CENTRAL_A', WATER+'3F_CENTRAL_LM')):
                    return owned(58) and test(cond)
                if name == WATER+'PILLAR_B1_FINAL':
                    return owned(57) and owned(58) and test(cond)
                if name == WATER+'HIDDEN_SWITCH_2F' and room in (WATER+'2F_CENTRAL_LM', WATER+'OUTSIDE_HIDDEN_SWITCH_2F'):
                    return owned(59) and test(cond)
                if room == WATER+'HIDDEN_SWITCH_2F' and name == WATER+'HIDDEN_SWITCH_3F':
                    return owned(36) and test(cond)
                if room == WATER+'SIDE_TOWER_1F' and name == WATER+'TOWER_TARGET_ROOM':
                    return owned(62) and test(('WaterLevel', 'WL_LOW'))
                if (room, name) in ((WATER+'3_JETS_ROOM_SWITCH_SIDE', WATER+'3_JETS_ROOM_NO_SWITCH_SIDE'),
                                    (WATER+'3_JETS_ROOM_NO_SWITCH_SIDE', WATER+'3_JETS_ROOM_SWITCH_SIDE'),
                                    (WATER+'3_JETS_ROOM_SWITCH_SIDE', WATER+'DODONGO_ROOM')):
                    return owned(56) and test(cond)
            if typ == 'L' and name == 'RC_WATER_TEMPLE_MQ_WONDER_WATER_SPROUTS_2' and room == WATER+'3_JETS_ROOM_SWITCH_SIDE':
                return owned(56) and test(cond)
            return None

        def allowed(room,typ,name,cond):
            if typ == 'E':
                # The statue's child ledge has a hookshot line to the
                # opposite side. Native solo logic assumes adult-only
                # equipment. Respect this slot's actual usability instead.
                if (room == 'RR_SPIRIT_TEMPLE_MQ_STATUE_ROOM_CHILD' and
                        name == 'RR_SPIRIT_TEMPLE_MQ_STATUE_ROOM_ADULT'):
                    cond = ('CanUse', 'RG_HOOKSHOT')
                clear = _CLEAR_ROUTES.get((room, name))
                if clear and not _can_clear(clear, test):
                    return False
            elif name == 'LOGIC_DEKU_TREE_MQ_CLEARED_SE_ROOM' and not test(('CanKillEnemy', 'RE_GOHMA_LARVA')):
                return False
            elif name == 'RC_GERUDO_TRAINING_GROUND_MQ_DINOLFOS_CHEST' and not _can_clear((11, 11, 1), test):
                return False
            if typ == 'E' and shuffled:
                gate = DOOR_FLAGS.get((room, name))
                if gate is not None and not owned(gate):
                    return False
                if room == DC+'LOBBY' and name == DC+'MOUTH_SIDE_BRIDGE':
                    # Bg_Ddan_Jd needs switch 10 to reach the upper landing.
                    if not owned(10):
                        return False
                if room == DC+'LOWER_RIGHT_SIDE' and name == DC+'LOWER_LIZALFOS':
                    # Door 19 splits physical room 1. Flag 54 replaces the
                    # eye target only; still clear the bomb-flower passage.
                    return owned(54) and test(cond[1])
                if room == DC+'BACK_SWITCH_GRAVE' and name.endswith('BOSS_ENTRYWAY'):
                    return owned(32)
                if self.d == 2 and name.endswith('BOSS_ENTRYWAY'):
                    return owned(20)
            if typ == 'E' and name in ROOM_IDS:
                ids = ROOM_IDS[name]
                if ids and access.isdisjoint(ids): return False
            if typ == 'L':
                if name in PHYSICAL_ROOMS and PHYSICAL_ROOMS[name] not in access: return False
                if name in MQ_SCRUB_PRICES:
                    # The final term of every MQ shop predicate compares
                    # this particular merchant's price to Link's capacity.
                    if cond[0] != '&&' or cond[2] != ('<=', ('GetCheckPrice',), ('GetWalletCapacity',)):
                        raise OptionError(f'Unexpected MQ merchant condition for {name}')
                    price = self.world.shop_prices.get(NAMES[name], MQ_SCRUB_PRICES[name])
                    if price and state.count(Items.PROGRESSIVE_WALLET, self.p) < wallet_tier(price):
                        return False
                    cond = cond[1]
                soul = self.souls.get(name)
                if soul and not state.has(soul,self.p):
                    # Global and regional receipts are alternatives in combined mode.
                    opt = self.world.options
                    if not ((soul.startswith('Pot Soul - ') and opt.shuffle_pot_soul.value == 3 and state.has('Pot Soul',self.p)) or
                            (soul.startswith('Normal Boulder Soul - ') and opt.shuffle_boulder_soul.value == 3 and state.has('Normal Boulder Soul',self.p)) or
                            (soul.startswith('Grass Soul ') and opt.shuffle_grass_soul.value == 4 and state.has('Grass Soul',self.p))):
                        return False
            if self.d == 5:
                water = water_route(room, typ, name, cond)
                if water is not None:
                    return water
            if shuffled:
                flag = SWITCH_ACTIONS.get((room,name))
                if flag is not None: return owned(flag)
                if name == 'LOGIC_SHADOW_MQ_PIT_STAIRS':
                    return owned(15) and test(('CanUse','RG_LENS_OF_TRUTH'))
                if name == 'LOGIC_WATER_MQ_B1_SWITCH': return owned(14)
                if name == 'RC_BOTTOM_OF_THE_WELL_MQ_OUTER_LOBBY_POT':
                    return owned(5) and test(('CanBreakPots',))
                if name in CHEST_SWITCHES:
                    if not owned(CHEST_SWITCHES[name]): return False
                    if name in DIRECT_SWITCH_CHESTS: return test(CHEST_ABILITIES[name])
                if name.endswith('_BOSS_ENTRYWAY'):
                    if self.d == 1 and not owned(32): return False
                    if self.d == 2 and not owned(20): return False
            return test(cond)

        def door_allowed(key, result):
            if key in BLOCKED_MQ_DOORS:
                return False
            src, dst, start, end, flag, kind, conditions = DOOR_RULES[key]
            if start not in access or end not in access:
                return False
            # Door 15 is the middle entrance to the pillar. At high water
            # both ends have distinct submerged approach nodes.
            if self.d == 5 and key in (door_id(5, 15, 0), door_id(5, 15, 1)) and (
                    WATER+'PILLAR_H' in rooms and WATER+'2F_CENTRAL_H' in rooms):
                return True
            if (src not in rooms and src not in result) or (dst not in rooms and dst not in result):
                return False
            if flag is not None and not owned(flag):
                return False
            if self.d == 1 and key in (door_id(1, 19, 0), door_id(1, 19, 1)):
                # Both sides are room 1. To approach the far side, either
                # open the eye shutter or come back through the Lizalfos room.
                opened = owned(54) if shuffled else test(('CanHitEyeTargets',))
                if not opened and (key == door_id(1, 19, 1) or
                                   DC+'LOWER_LIZALFOS' not in rooms or
                                   not test(('CanKillEnemy', 'RE_LIZALFOS'))):
                    return False
            # Some physical doors have no exported edge. These still
            # need their own room clear when both regions are reachable.
            if not conditions and (clear := _CLEAR_ROUTES.get((src, dst))) and not _can_clear(clear, test):
                return False
            if conditions and not any(allowed(src, 'E', dst, cond) for cond in conditions):
                return False
            if kind == 5 and not state.has(BOSS[self.d], self.p):
                return False
            if kind in (11,21) and not state.has(SMALL[self.d], self.p):
                return False
            return True

        def switch_allowed(code, d, room, flag, actor, params):
            if d != self.d or room not in access: return False
            if d == 5:
                if code == 330005002:
                    # Both water-level routes end in Room 20. Ascend the
                    # shaft to the upper return passage before pressing 58.
                    high = (WATER+'LIZALFOS_LOOP_A' in rooms and test(('WaterLevel', 'WL_HIGH'))
                            and test(('HasItem', 'RG_BRONZE_SCALE')))
                    lower = (WATER+'LIZALFOS_LOOP_LM' in rooms and test(('CanUse', 'RG_HOOKSHOT')))
                    if 20 not in access or not (high or lower):
                        return False
                elif WATER + WATER_SWITCHES[code][0] not in rooms:
                    return False
                if room == 2 and not test(('CanUse', 'RG_HOOKSHOT')):
                    return False
                if room in (5, 11) and not test(('CanHitSwitch', 'ED_HOOKSHOT', False)):
                    return False
            else:
                anchor = SWITCH_ANCHORS.get((d,flag))
                if anchor:
                    if anchor not in rooms: return False
                else:
                    anchors = ROOM_ANCHORS.get((d,room))
                    if anchors and rooms.isdisjoint(anchors): return False
            if actor==0x12A:
                typ=params&7
                if typ==1 and not test(('CanUse','RG_MEGATON_HAMMER')): return False
                if typ == 2:
                    # Melting the ice activates a frozen eye directly. In the
                    # Forest torch room a normal arrow through fire works too.
                    if params & 0x80:
                        if not (test(('HasFireSource',)) or
                                (d == 3 and room == 14 and test(('HasItem','RG_POWER_BRACELET'))
                                 and test(('CanUse','RG_FAIRY_BOW')))): return False
                    elif not test(('CanHitEyeTargets',)): return False
                if typ in (3,4) and not test(('CanHitSwitch',)): return False
            elif actor == 0xe6 and params in (3,4) and not test(('CanHitSwitch',)): return False
            return True

        return allowed, door_allowed, switch_allowed

    def _solve(self, state, age, signature):
        result = set()
        rooms = {ROOTS[self.d]}
        events = set()
        if self.d == 5: events.add('LOGIC_WATER_HIGH')
        # The lowered lift and broken statue face persist across ages in
        # this dungeon. Only an Adult route in this same Dark World can
        # establish those events for Child. The Child still has to reach
        # the platform, use the hookshot and open the boss door.
        if self.d == 6 and age == Ages.CHILD:
            state._soh_extreme_age[self.p] = Ages.ADULT
            try:
                if self.world.get_region(ENTRIES[6]).can_reach(state):
                    adult = self.reachable(state, Ages.ADULT)
                    if 'RR_SPIRIT_TEMPLE_BOSS_ENTRYWAY' in adult:
                        events.update(('LOGIC_SPIRIT_PUSHED_4F_MIRRORS', 'LOGIC_SPIRIT_PLATFORM_LOWERED'))
            finally:
                state._soh_extreme_age[self.p] = age
        memo = {}
        def test(atom):
            if not isinstance(atom,tuple):
                if isinstance(atom,str) and atom.startswith('ED_'): return EnemyDistance[atom[3:]]
                return atom
            op, *args = atom
            if op == '&&': return test(args[0]) and test(args[1])
            if op == '||': return test(args[0]) or test(args[1])
            if op == '!': return not test(args[0])
            if op == '?': return test(args[1] if test(args[0]) else args[2])
            if op == 'IsChild': return age == Ages.CHILD
            if op == 'IsAdult': return age == Ages.ADULT
            if op == 'Get': return args[0] in events
            if op in ('HasItem','CanUse') and isinstance(args[0],str) and args[0][3:] in SILVER:
                # A vanilla puzzle needs its local completion event, which can
                # become true during the solve. Never cache its initial value.
                if self.world.options.shuffle_silver.value == 0:
                    return 'LOGIC_' + args[0][3:] in events
            if op == 'AnyAgeTime': return test(args[0])
            if op == 'SpiritCertainAccess': return args[0] in rooms
            if op == 'SpiritShared':
                return (args[0] in rooms and test(args[1])) or (len(args)>4 and args[3] in rooms and test(args[4]))
            if op == 'WaterLevel':
                low = 'LOGIC_WATER_LOW' in events or ('LOGIC_WATER_COULD_LOW_FROM_HIGH' in events and test(('CanUse','RG_ZELDAS_LULLABY')))
                mid = 'LOGIC_WATER_MIDDLE' in events or (low and 'LOGIC_WATER_COULD_MIDDLE' in events)
                return any({'LOW':low,'MID':mid,'HIGH':'LOGIC_WATER_HIGH' in events}[s] for s in args[0][3:].split('_OR_'))
            if op == 'GetOption':
                option = {'RSK_BLUE_FIRE_ARROWS':'blue_fire_arrows', 'RSK_SHUFFLE_NPC_SOUL':'shuffle_npc_soul',
                          'RSK_SHUFFLE_SPEAK':'shuffle_speak', 'RO_DUNGEON_ENTRANCE_SHUFFLE_OFF':'shuffle_dungeon_entrances'}[args[0]]
                value = getattr(getattr(self.world.options,option,None),'value',0)
                return not value if option=='shuffle_dungeon_entrances' else bool(value)
            if op in ('>=','>'):
                op,args = args[0][0],[args[1] + (op == '>')]
            key = op,tuple(test(a) for a in args)
            if key not in memo:
                if key not in self.predicates:
                    self.predicates[key] = self.rule(*key).resolve(self.world)
                memo[key] = bool(self.predicates[key](state))
            return memo[key]

        if not test(ENTRY_RULES[self.d]):
            # No physical room, switch, event or recital beyond the entry barrier.
            state._soh_dark_rooms[self.p, self.d, age] = (signature, result)
            return result
        access = physical_rooms(self.world,state,self.d,age)
        shuffled = self.world.options.switch_flag_item.value
        def owned(flag):
            return switch_owned(self.world,state,self.d,age,flag)
        if shuffled and self.d == 5 and owned(14):
            events.add('LOGIC_WATER_MQ_B1_SWITCH')
        allowed, door_allowed, switch_allowed = self._route_rules(
            state, test, access, rooms, events, owned, shuffled)
        changed = True
        while changed:
            changed = False
            for room in sorted(rooms):
                for typ, name, cond in GRAPH[room][1]:
                    if typ == 'E' and name not in GRAPH and not name.endswith('BOSS_ENTRYWAY'): continue
                    group = rooms if typ=='E' and name in GRAPH else events if typ=='Ev' else result
                    if name not in group and allowed(room,typ,name,cond):
                        group.add(name)
                        if group is not result: changed = True
        # A child can collect the time-travel chest after an adult strikes the hammer.
        if not shuffled and self.d == 6 and age == Ages.CHILD and 'RR_SPIRIT_TEMPLE_MQ_CHILD_SIDE_HUB' in rooms and test(('HasItem','RG_OPEN_CHEST')):
            previous = state._soh_extreme_age[self.p]
            try:
                state._soh_extreme_age[self.p] = Ages.ADULT
                if self.world.get_region(ENTRIES[self.d]).can_reach(state) and 'LOGIC_SPIRIT_MQ_TIME_TRAVEL_CHEST' in self.reachable(state,Ages.ADULT):
                    result.add('RC_SPIRIT_TEMPLE_MQ_CHILD_HAMMER_SWITCH_CHEST')
            finally:
                state._soh_extreme_age[self.p] = previous
        for key in BY_DUNGEON[self.d]:
            if door_allowed(key, result):
                result.add(key)
        for key, room, region, action in ACTOR_RULES[self.d]:
            if room not in access or region not in rooms:
                continue
            if key in WATER_PILLAR_TORCHES:
                # The normal route moves the Time Block and uses Din's Fire.
                # Firing from below without the block is the MQ pillar trick.
                if 'LOGIC_WATER_MQ_B1_OPENED_PILLAR' in events:
                    result.add(key)
            elif interaction_action(test, action, events):
                result.add(key)
        result.update(events)
        if self.world.options.dungeon_recitals.value:
            from .Expedition import MQ
            scene = 11 if self.d == 10 else self.d
            for room in access:
                anchors = MQ.get((scene,room))
                if anchors and not rooms.isdisjoint(anchors):
                    result.add(('recital',room))
        for code, row in SWITCHES.items():
            if switch_allowed(code, *row):
                result.add(code)
        state._soh_dark_rooms[self.p, self.d, age] = (signature, result)
        return result


class QuestLocation(SohLocation):
    game = "SOH-EXTREME"

    def can_reach_as_age(self, state, age):
        if self.slot_age is not None and age != self.slot_age:
            return False
        from .DarkWorld import split_inventory
        world = state.multiworld.worlds[self.player]
        if split_inventory(world):
            if not state.has('Light Medallion', self.player):
                return False
            state = dark_state(world, state)
        return super().can_reach_as_age(state,age)


def shared_source(source,base):
    if base in SPECIAL: return SPECIAL[base]
    region = str(source.parent_region.name).lower()
    for i,title in enumerate(TITLES[:8]):
        if region == title.lower()+' boss room':
            return i,'RR_'+DUNGEONS[i]+'_BOSS_ENTRYWAY'
    return None


# Before revision 1 dungeon signs were split by the overworld setting
# and One Time Only included all five MQ scrubs. Preserve the exact slots
# of already-issued seeds when reconstructing them in either tracker.
def base_candidates(options, legacy):
    for k, (number, dungeon, kind, _) in CHECKS.items():
        if legacy and kind in ('Sign', 'SCRUB'):
            if kind == 'Sign' and options.shuffle_signs.value:
                yield k, number, dungeon, NAMES[k], options.shuffle_signs.value == 2
            if kind == 'SCRUB' and options.shuffle_scrubs.value:
                yield k, number, dungeon, NAMES[k], False
        elif enabled(options, kind):
            yield k, number, dungeon, NAMES[k], split(options, k)


def _connect_mq_boss_routes(world, layouts):
    # The entrance randomizer moves boss checks into native collection regions
    # and can route a boss door to an entirely different destination. Reach its
    # departure from the MQ entry, then let the installed edge enforce boss
    # keys, destination hazards and the actual shuffled destination.
    from . import EntranceRandomizer as er
    from .EnemyRoomLogic import NativeEnemyRegions
    shuffled = er.enabled(world)
    if not shuffled and not any(enemy.scene_id == 23 for _, enemy, _ in getattr(world, '_enemy_checks', ())):
        return
    for d, layout in enumerate(layouts[:8]):
        trigger = 'RR_' + DUNGEONS[d] + '_BOSS_ENTRYWAY'
        if shuffled:
            entry = world.get_region(er.region_name('RR_' + DUNGEONS[d] + '_ENTRYWAY'))
            boss = world.get_region(er.region_name(trigger))
        else:
            # Ordinary boss rewards already use the MQ solver directly. The
            # Spirit boss room also has a separate Iron Knuckle encounter on
            # the native enemy graph. It must use the MQ statue head route,
            # then the existing boss-key door and the actual combat rules.
            if DUNGEONS[d] != 'SPIRIT_TEMPLE':
                continue
            entry = world.get_region(ENTRIES[d])
            boss = world.get_region(NativeEnemyRegions[trigger])
        for incoming in list(boss.entrances):
            # Preserve legitimate shuffled landings at the boss door. A
            # vanilla interior route cannot prove MQ access.
            if incoming.name.startswith('EXTREME Shuffled Entrance '):
                continue
            old = incoming.access_rule
            incoming.access_rule = lambda state, rule=old: (
                getattr(state, '_dark_view_owner', None) is not world and rule(state))
        def approach(state, solver=layout, key=trigger):
            if getattr(state, '_dark_view_owner', None) is not world:
                return False
            age = state._soh_extreme_age[world.player]
            # During graph traversal the other age may not have reached the
            # entry yet. Never cache that partial room set for pickup queries.
            previous = getattr(state, '_soh_dark_rooms', None)
            state._soh_dark_rooms = {}
            try:
                if age == Ages.null:
                    return any(key in solver.reachable(state, a) for a in (Ages.CHILD, Ages.ADULT))
                return key in solver.reachable(state, age)
            finally:
                state._soh_dark_rooms = previous
        edge = entry.create_exit('Dark World MQ approach ' + trigger)
        edge.access_rule = approach
        edge.connect(boss)

def supply_events(world, resources):
    # MQ-only bottles and refills use MQ room events. No regular-layout
    # region or pickup gets substituted for a missing MQ route.
    from BaseClasses import ItemClassification
    from ._vendor_oot_soh.Items import SohItem
    sources = {(d, name) for d, entries in GRAPH.values() for kind, name, _ in entries
               if kind == 'Ev' and name in resources}
    for dungeon, name in sorted(sources):
        entry = world.get_region(ENTRIES[dungeon])
        event = SohLocation(world.player, f'MQ {dungeon} {name}', None, entry)
        event.place_locked_item(SohItem(str(resources[name]), ItemClassification.progression, None, world.player))
        def available(state, layout=world._dark_layouts[dungeon], key=name):
            return key in layout.reachable(state, state._soh_extreme_age[world.player])
        event.access_rule = available
        yield event


def boss_event(world, source, dungeon):
    # The normal completion location is behind a normal dungeon. In MQ use
    # its own entrance, key and attack rules. The shuffled room graph already
    # routes the stock boss event through _connect_mq_boss_routes.
    from . import EntranceRandomizer
    if EntranceRandomizer.enabled(world):
        return source
    layout = world._dark_layouts[dungeon]
    trigger = 'RR_' + DUNGEONS[dungeon] + '_BOSS_ENTRYWAY'
    combat = H.can_kill_enemy(layout.bundle, Enemies[BOSS_ENEMIES[dungeon]]).resolve(world)
    event = SohLocation(world.player, source.name, None, world.get_region(ENTRIES[dungeon]))
    event.item = source.item
    event._regular_event = source
    def allowed(state):
        if dungeon in BOSS and not state.has(BOSS[dungeon], world.player):
            return False
        age = state._soh_extreme_age[world.player]
        return combat(state) and trigger in layout.reachable(state, age)
    event.access_rule = allowed
    return event


def add(world, active, labels, child_slots, added, shared):
    layouts = [Layout(world,i) for i in range(len(ROOTS))]
    world._dark_layouts = layouts
    _connect_mq_boss_routes(world, layouts)
    for source,dungeon,trigger in shared:
        number=source.address+200000000
        if active is not None and number not in active: continue
        name=PREFIX+str(source.name)
        entry=world.get_region(ENTRIES[dungeon])
        loc=QuestLocation(world.player,name,number,entry)
        # The MQ approach replaces the vanilla room path, never the age
        # of the physical check. Base chest IDs can be the Child half.
        loc.slot_age = (Ages.CHILD if source.address in child_slots
                        else getattr(source, 'transition_age', None))
        if loc.slot_age == Ages.CHILD:
            child_slots.add(number)
        if hasattr(source, 'transition_age'):
            loc.transition_age = source.transition_age
        solver=layouts[dungeon]
        boss=trigger.endswith('_BOSS_ENTRYWAY')
        fight=H.can_kill_enemy(solver.bundle,Enemies[BOSS_ENEMIES[dungeon]]).resolve(world) if boss else None
        # The King Dodongo room chest uses the boss entry trigger, which
        # does not itself open the chest. The two Spirit hand triggers do.
        needs_open = (source.address % 60_000_000 == 165 and world.options.shuffle_open_chest.value)
        def requirement(state,key=trigger,layout=solver,combat=fight,slot=loc.slot_age,open_chest=needs_open):
            if open_chest and not state.has('Open Chest',world.player): return False
            if getattr(state, '_dark_view_owner', None) is not world and not state.has('Light Medallion',world.player): return False
            if combat and layout.d in BOSS and not state.has(BOSS[layout.d],world.player):return False
            a=state._soh_extreme_age[world.player]
            if slot is not None:
                if a not in (Ages.null,slot): return False
                a=slot
            from .DarkWorld import split_inventory
            if split_inventory(world):
                state = dark_state(world, state)
            if a==Ages.null:
                return any(key in layout.reachable(state,x) for x in (Ages.CHILD,Ages.ADULT)) and (not combat or combat(state))
            return key in layout.reachable(state,a) and (not combat or combat(state))
        loc.access_rule=requirement
        loc.item_rule=lambda item: item.player!=world.player or item.name!='Light Medallion'
        entry.locations.append(loc)
        labels[number]=PREFIX+labels.get(source.address,str(source.name))
        added.append(loc)
    legacy = active is not None and not world.passthrough.get('mq_interaction_revision')
    candidates = list(base_candidates(world.options, legacy))
    mode=world.options.switch_sends_check.value
    if mode:
        candidates.extend((k,k,v[0],SWITCH_NAMES[k],mode==2) for k,v in SWITCHES.items())
    options = physical_options(world.options)
    candidates.extend((key, key, d, PHYSICAL_NAMES[key], options[category] == 2)
                      for key, (d, category) in PHYSICAL.items() if options[category])
    for k,address,dungeon,base_name,both in candidates:
        # Retain already-issued server IDs for legacy manual collection.
        if active is None and k in BLOCKED_MQ_DOORS:
            continue
        pairs = ((0,Ages.CHILD),(AGE_OFFSET,Ages.ADULT)) if both else ((0,None),)
        for shift,age in pairs:
            number = address+shift
            if active is not None and number not in active: continue
            name = base_name + (' [Adult]' if shift else '')
            entry = world.get_region(ENTRIES[dungeon])
            loc = QuestLocation(world.player, name, number, entry)
            loc.slot_age = age
            if k in PHYSICAL and PHYSICAL[k][1] == 'Door' and age is not None:
                loc.transition_age = age
            layout = layouts[dungeon]
            def allow(state,key=k,solver=layout,slot=age):
                if getattr(state, '_dark_view_owner', None) is not world and not state.has('Light Medallion',world.player): return False
                a = state._soh_extreme_age[world.player]
                if slot is not None and a not in (slot,Ages.null): return False
                if a == Ages.null: return any(key in solver.reachable(state,x) for x in ([slot] if slot is not None else [Ages.CHILD,Ages.ADULT]))
                return key in solver.reachable(state,a)
            loc.access_rule = allow
            loc.item_rule = lambda item: item.player != world.player or item.name != 'Light Medallion'
            entry.locations.append(loc)
            labels[number] = name + (' [Child]' if k in PHYSICAL and age == Ages.CHILD else '')
            if dungeon == 5 and (landmark := water_label(k)):
                labels[number] = landmark + age_label(age)
            if age == Ages.CHILD: child_slots.add(number)
            added.append(loc)

def unused_switch_ages(world,state):
    missing=set()
    for idx,entry in enumerate(ENTRIES):
        for age in (Ages.CHILD,Ages.ADULT):
            if state._soh_extreme_can_reach_as_age(entry,age,world.player): continue
            missing.update(flag_name(d,f)+age_label(age) for d,room,f,a,t in SWITCHES.values() if idx==d)
    return missing
