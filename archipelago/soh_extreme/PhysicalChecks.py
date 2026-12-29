"""Additional checks bound to the original enemy, shelf and butterfly placements."""
from .EnemyDropLocations import ENEMY_DROP_LOCATIONS, ENEMY_UNUSED_OBJECT_IDS
from .EnemyRoomLogic import resolve_enemy_region
from .ForkLocations import FORK_LOCATIONS
from ._vendor_oot_soh.Locations import shops_location_table
from ._vendor_oot_soh import ShopItems, LogicHelpers as H
from ._vendor_oot_soh.Enums import Regions, Items
from Options import OptionError

# IDs mirror MegaSoul_ReportStun and the group slot stored by Obj_Mure.
STUN_OFFSET = 100_000
NIGHT_OFFSET = 12_000_000
ADULT_OFFSET = 70_000_000
BUTTERFLY_STRIDE = 1000

# Keys are actor IDs. N = nut, B = boomerang, H = hookshot, S = Sun's Song,
# I = ice arrow, P = projectile to the eye. Only include actions that enter a stun state.
STUN_METHODS = {
    0x002: 'NBH', 0x011: 'NBH', 0x012: 'NBH', 0x013: 'N',
    0x01B: 'NBH', 0x01D: 'B', 0x025: 'NBH', 0x02B: 'N',
    0x02F: 'N', 0x034: 'N', 0x035: 'N', 0x037: 'N',
    0x038: 'NH', 0x03A: 'NB', 0x04B: 'BI', 0x054: 'NBH',
    0x055: 'NB', 0x060: 'N', 0x063: 'NB', 0x069: 'NBH',
    0x08A: 'P', 0x08E: 'NBH', 0x090: 'HS', 0x0C6: 'NB',
    0x0DD: 'BH', 0x18C: 'NB', 0x197: 'NBH', 0x1AF: 'NBH', 0x1B0: 'NBH',
}


def stun_methods(enemy):
    if enemy.address in ENEMY_UNUSED_OBJECT_IDS or enemy.scene_id == 0x22:
        return ''
    if enemy.actor_id == 0x069 and (enemy.params & 255) == 254:  # red Bubble
        return ''
    if enemy.actor_id == 0x04B and enemy.params == 0:  # club Moblin
        return 'HI'
    if enemy.actor_id == 0x01C and enemy.params == 1:  # only the large Leever survives
        return 'BH'
    return STUN_METHODS.get(enemy.actor_id, '')


def stun_rule(bundle, methods):
    from rule_builder.rules import Or
    options = []
    for method in methods:
        if method == 'N': options.append(H.can_use(Items.NUTS, bundle))
        if method == 'B': options.append(H.can_use(Items.BOOMERANG, bundle))
        if method == 'H': options.append(H.can_use(Items.HOOKSHOT, bundle))
        if method == 'I': options.append(H.can_use(Items.ICE_ARROW, bundle))
        if method == 'P': options.append(H.can_use(Items.FAIRY_BOW, bundle) | H.can_use(Items.FAIRY_SLINGSHOT, bundle))
        if method == 'S': options.append(H.can_play_song(Items.SUNS_SONG, bundle))
    return Or(*options)


STUNS = {e.address + STUN_OFFSET: (e.name.replace('Enemy Defeat:', 'Enemy Stun:', 1), e)
         for e in ENEMY_DROP_LOCATIONS if stun_methods(e)}
# Obj_Mure's high nibble specifies the child count. The original check is slot 0.
# All nine grotto entrances share kakusiana room 0's three-child layout.
GROUP_SIZES = {9700272: 2, 9700273: 2, 9700275: 5, 9700489: 2, 9700546: 5,
               9700661: 2, 9700677: 2}
EXTRA_BUTTERFLIES = {
    loc.address + i * BUTTERFLY_STRIDE: (f'{loc.name} {i + 1}', loc.address)
    for loc in FORK_LOCATIONS if loc.family == 'butterfly_fairy'
    for i in range(1, GROUP_SIZES.get(loc.address, 3))
}
SHOPS = {item.loc_id: str(name) for name, item in shops_location_table.items()}
NIGHT_SHOPS = {key: name for key, name in SHOPS.items() if 624 <= key <= 631 or 672 <= key <= 687}
NIGHTS = {key + NIGHT_OFFSET: name + ' [Night]' for key, name in NIGHT_SHOPS.items()}
NAME_TO_ID = {name: key for key, (name, _) in (STUNS | EXTRA_BUTTERFLIES).items()}
NAME_TO_ID.update({name: key for key, name in NIGHTS.items()})
AGE_OBJECTS = {key: (name, 'stun') for key, (name, _) in STUNS.items()}
AGE_OBJECTS.update({key: (name, 'shop') for key, name in (SHOPS | NIGHTS).items()})


def create_locations(world, regions):
    from . import SohExtremeLocation
    from .AgeInteractions import include_source
    o = world.options
    world._stuns = []
    world._extra_butterflies = []
    world._night_shelves = []
    def location(name, address, parent):
        entry = SohExtremeLocation(world.player, name, address, parent)
        parent.locations.append(entry)
        return entry
    if o.stun_enemy_check.value:
        for address, (name, enemy) in STUNS.items():
            if not include_source(world, address):
                continue
            parent = regions.get(str(resolve_enemy_region(enemy.region_token)))
            if parent is None:
                raise OptionError(f'Missing stun encounter room for {name}')
            world._stuns.append((location(name, address, parent), enemy))
    originals = {loc.address: loc for loc in world.get_locations() if loc.address is not None}
    if o.shuffle_butterfly_fairies.value:
        for address, (name, original) in EXTRA_BUTTERFLIES.items():
            if original not in originals or not include_source(world, address):
                continue
            base = originals[original]
            world._extra_butterflies.append((base, location(name, address, base.parent_region)))
    world._split_shelves = set()
    if o.shuffle_shops.value and (o.nighttime_items_in_shop.value or o.age_dependent_shops.value):
        reserved = set(map(str, ShopItems.get_vanilla_shop_locations(world)))
        for key, name in SHOPS.items():
            if name in reserved or key not in originals:
                continue
            world._split_shelves.add(key)
            if o.nighttime_items_in_shop.value and key in NIGHT_SHOPS:
                base = originals[key]
                night = location(NIGHTS[key + NIGHT_OFFSET], key + NIGHT_OFFSET, base.parent_region)
                world._night_shelves.append((base, night))


def install_rules(world, add):
    from .EnemyDropRules import enemy_drop_rule
    for loc, enemy in world._stuns:
        add(loc, enemy_drop_rule(world, enemy, stun_methods(enemy)), register_indirects=True)
        if enemy.scene_id == 0x41:
            add(loc, H.can_use(Items.ZELDAS_LULLABY, (Regions.THE_GRAVEYARD, world)))
    for base, other in world._extra_butterflies + world._night_shelves:
        if other.parent_region is not base.parent_region:
            other.parent_region.locations.remove(other)
            other.parent_region = base.parent_region
            other.parent_region.locations.append(other)
        other.access_rule = base.access_rule
    for base, night in world._night_shelves:
        if not hasattr(world, '_er_labels'):
            world._er_labels = {}
        world._er_labels[base.address] = base.name + " [Day]"
        world._er_labels[night.address] = night.name
        bundle = (Regions(base.parent_region.name), world)
        add(base, H.at_day(bundle))
        add(night, H.at_night(bundle))


def export_prices(world, prices):
    # All variants inherit the actual wallet rule and price of the physical shelf.
    for key in world._split_shelves:
        if str(key) not in prices: continue
        ids = [key]
        if world.options.nighttime_items_in_shop.value and key in NIGHT_SHOPS:
            ids.append(key + NIGHT_OFFSET)
        if world.options.age_dependent_shops.value:
            ids += [i + ADULT_OFFSET for i in ids]
        for address in ids:
            prices[str(address)] = prices[str(key)]
