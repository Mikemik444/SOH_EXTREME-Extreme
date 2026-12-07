"""Age-specific reward state for physical En_Box chests, not duplicated models.

Original AP location IDs remain Child slots for compatibility. Adult slots use
an isolated +60M namespace. This module handles the final age-aware graph;
 the game client separately reports the correct physical age on chest opening.
"""
from __future__ import annotations

from BaseClasses import ItemClassification, CollectionState
from Options import OptionError
from ._vendor_oot_soh.Enums import Ages
from ._vendor_oot_soh.Locations import SohLocation, LocTag, location_data_table
from .PhysicalChestTypes import CHEST_TYPES_BY_AP_ID
from .SceneTransitions import AgeDependentTransitionLocation

ADULT_CHECK_OFFSET = 60_000_000
# Treasure Chest Shop uses its own multi-chest state machine. Its reward is not
# an ordinary persistent En_Box chest and must never use the age splitting hook.
CHEST_IDS = frozenset(id for id in CHEST_TYPES_BY_AP_ID if 0 < id < 1000 and id != 47)
NAME_TO_ID = {
    f"{name} [Adult]": data.loc_id + ADULT_CHECK_OFFSET
    for name, data in location_data_table.items()
    if data.loc_id in CHEST_IDS
}


def is_dungeon_chest(location_name):
    data = location_data_table.get(location_name)
    return bool(data is not None and data.dungeon_tag is not None)


def eligible(world):
    mode = int(world.options.age_dependent_chests.value)
    if mode == 0:
        return ()
    ids = CHEST_IDS if mode == 2 else frozenset(
        address for address in CHEST_IDS
        if any(info.loc_id == address and
               (is_dungeon_chest(name) == (mode == 3))
               for name, info in location_data_table.items()))
    # Universal Tracker must build both age rules, then filter by the exact
    # server manifest after all other set_rules overrides have been applied.
    # Filtering only Adult here would leave Child chest rules accidentally
    # accessible to both ages when Adult is structurally impossible.
    return tuple((name, info.loc_id) for name, info in location_data_table.items()
                 if info.loc_id in ids)


def create_locations(world):
    records = []
    active_by_id = {location.address: location for location in
                    world.multiworld.get_locations(world.player)
                    if isinstance(location.address, int)}
    for name, base_id in eligible(world):
        base = active_by_id.get(base_id)
        if base is None:
            # Stock options may omit a chest entirely (e.g., a special layout).
            # Never manufacture an adult-only location with no physical chest.
            continue
        adult = AgeDependentTransitionLocation(world.player, f"{name} [Adult]",
                                             base_id + ADULT_CHECK_OFFSET,
                                             base.parent_region, Ages.ADULT)
        base.parent_region.locations.append(adult)
        records.append((base, adult))
    world._age_chest_records = records


def install_rules(world):
    """Copy the fully composed original rule; never weaken any native gate."""
    from types import MethodType
    for original, adult in getattr(world, '_age_chest_records', ()):
        # Must run *after* all scene/door/soul/check overrides are installed.
        adult.access_rule = original.access_rule
        if not getattr(original, '_extreme_chest_child_guard', False):
            unguarded = original.can_reach_as_age
            def as_child(self, state, age, previous=unguarded):
                return age == Ages.CHILD and previous(state, age)
            original.can_reach_as_age = MethodType(as_child, original)
            original._extreme_chest_child_guard = True


def finalize_ut_manifest(world):
    """Match the actual server active-location set after native rule overlays."""
    if not world.using_ut or 'extreme_active_locations' not in world.passthrough: return
    active = set(world.passthrough['extreme_active_locations'])
    for original, adult in getattr(world, '_age_chest_records', ()):
        for loc in (original, adult):
            if loc.address not in active and loc in loc.parent_region.locations:
                loc.parent_region.locations.remove(loc)



def retire_unreachable(world):
    """Never leave a permanently age-inaccessible chest in Full accessibility.

    This only prunes structurally inaccessible age-slots with all items; the
    ordinary restrictive fill still checks *all* surviving slots. Preserve
    progression when trimming itempool in the same way as scene transitions.
    """
    if world.using_ut or not getattr(world, '_age_chest_records', ()): return 0
    state = world.multiworld.get_all_state(False, allow_partial_entrances=True)
    locations = [loc for pair in world._age_chest_records for loc in pair]
    inaccessible = [loc for loc in locations if not loc.can_reach(state)]
    if not inaccessible: return 0
    starter = CollectionState(world.multiworld)
    starter.sweep_for_advancements()
    inaccessible = [loc for loc in inaccessible if not loc.can_reach(starter)]
    if not inaccessible: return 0
    if any(loc.item is not None for loc in inaccessible):
        names = ', '.join(loc.name for loc in inaccessible if loc.item is not None)
        raise OptionError('Age-dependent chest plando uses an impossible age: '+names)
    replaceable = [item for item in world.multiworld.itempool if item.player == world.player
                   and not (item.classification & (ItemClassification.progression | ItemClassification.useful))]
    if len(replaceable) < len(inaccessible):
        raise OptionError(f'Age-dependent chests need {len(inaccessible)} removable filler '
                          f'items, but only {len(replaceable)} exist.')
    replaceable.sort(key=lambda item: (item.name != 'Recovery Heart', item.name,
                                       item.code or 0))
    for item in replaceable[:len(inaccessible)]:
        world.multiworld.itempool.remove(item)
        if item in world.item_pool: world.item_pool.remove(item)
    for loc in inaccessible:
        loc.parent_region.locations.remove(loc)
    removed = set(inaccessible)
    world._age_chest_records = [pair for pair in world._age_chest_records if not all(
        loc in removed for loc in pair)]
    import logging
    logging.getLogger('SOH_EXTREME').info('Age-dependent chests: omitted %d physically unreachable age slots', len(inaccessible))
    return len(inaccessible)
