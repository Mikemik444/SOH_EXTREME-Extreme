"""Age-specific reward state for chests and repeatable interactions.

Original AP location IDs remain Child slots for compatibility. Adult chests use
+60M, and adult interactions use their separate +70M namespace. This module handles the final age-aware graph;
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
    world._age_chest_records = _create_pairs(world, eligible(world), ADULT_CHECK_OFFSET)


def create_interactions(world):
    from . import AgeInteractions
    world._age_interaction_records = _create_pairs(
        world, AgeInteractions.eligible(world), AgeInteractions.ADULT_OFFSET)


def pairs(world):
    yield from getattr(world, "_age_chest_records", ())
    yield from getattr(world, "_age_interaction_records", ())


def _create_pairs(world, candidates, offset):
    records = []
    active_by_id = {location.address: location for location in
                    world.multiworld.get_locations(world.player)
                    if isinstance(location.address, int)}
    for name, base_id in candidates:
        base = active_by_id.get(base_id)
        if base is None:
            # Stock options may omit a chest entirely (e.g., a special layout).
            # Never manufacture an adult-only location with no physical chest.
            continue
        adult = AgeDependentTransitionLocation(world.player, f"{name} [Adult]",
                                             base_id + offset,
                                             base.parent_region, Ages.ADULT)
        base.parent_region.locations.append(adult)
        records.append((base, adult))
    return records


def install_rules(world):
    """Copy the fully composed original rule; never weaken any native gate."""
    from types import MethodType
    world._age_child_slots = frozenset(base.address for base, _ in pairs(world))
    for original, adult in pairs(world):
        # Must run *after* all scene/door/soul/check overrides are installed.
        # Entrance routing can move a chest after both ages were created.
        # Both variants must use the same physical collection site. Copying
        # only the local rule would bypass the route or hide a valid Adult slot.
        if adult.parent_region is not original.parent_region:
            adult.parent_region.locations.remove(adult)
            adult.parent_region = original.parent_region
            adult.parent_region.locations.append(adult)
        if hasattr(original, '_er_display_region'):
            adult._er_display_region = original._er_display_region
        labels = getattr(world, '_er_labels', {})
        if original.address in labels:
            labels[adult.address] = labels[original.address] + " [Adult]"
        adult.access_rule = original.access_rule
        if not getattr(original, '_extreme_age_child_guard', False):
            unguarded = original.can_reach_as_age
            def as_child(self, state, age, previous=unguarded):
                return age == Ages.CHILD and previous(state, age)
            original.can_reach_as_age = MethodType(as_child, original)
            original._extreme_age_child_guard = True


def finalize_ut_manifest(world):
    """Match the actual server active-location set after native rule overlays."""
    if not world.using_ut or 'extreme_active_locations' not in world.passthrough: return
    active = set(world.passthrough['extreme_active_locations'])
    for original, adult in pairs(world):
        for loc in (original, adult):
            if loc.address not in active and loc in loc.parent_region.locations:
                loc.parent_region.locations.remove(loc)



def route_vanilla_chests(world):
    """Keep fixed rewards on the same actor, using a proven age for each one.

    The stock world places vanilla dungeon items before the age split exists.
    Move only those exact item objects. Never relocate plando or assume a key
    that is still locked behind its own door. Each move may open the next room.
    """
    if world.using_ut or not getattr(world, '_age_chest_records', ()):
        return
    fixed = {id(item) for item in world.preplaced_items}
    candidates = [(base, adult) for base, adult in world._age_chest_records
                  if base.locked and id(base.item) in fixed and adult.item is None]
    if not candidates:
        return
    state = world.multiworld.get_all_state(allow_partial_entrances=True)
    while candidates:
        moved = []
        for base, adult in candidates:
            if not base.can_reach(state) and adult.can_reach(state):
                adult.place_locked_item(base.item)
                base.item = None
                base.locked = False
                moved.append((base, adult))
        if not moved:
            break
        candidates = [pair for pair in candidates if pair not in moved]
        if candidates:
            state.sweep_for_advancements()


def retire_unreachable(world):
    """Never leave a permanently age-inaccessible chest in Full accessibility.

    This only prunes structurally inaccessible age-slots with all items; the
    ordinary restrictive fill still checks *all* surviving slots. Preserve
    progression when trimming itempool in the same way as scene transitions.
    """
    records = list(pairs(world))
    split_drops = getattr(world, "_split_drops", ())
    if world.using_ut or not (records or split_drops): return 0
    state = world.multiworld.get_all_state(False, allow_partial_entrances=True)
    locations = [loc for pair in records for loc in pair]
    locations.extend(split_drops)
    starter = CollectionState(world.multiworld)
    starter.sweep_for_advancements()
    inaccessible = [loc for loc in locations
                    if not loc.can_reach(state) and not loc.can_reach(starter)]
    if not inaccessible: return 0

    def source_region_reachable(location, probe):
        # The location itself may have an incorrect switch/age rule while the
        # physical room is reachable. Such checks must be audited, not silently
        # removed. Use the correct age on the *same* state as the location test.
        age = Ages.ADULT if location.address >= ADULT_CHECK_OFFSET else Ages.CHILD
        ages = getattr(probe, '_soh_extreme_age', None)
        if ages is None or world.player not in ages:
            return False
        previous = ages[world.player]
        try:
            ages[world.player] = age
            return location.parent_region.can_reach(probe)
        finally:
            ages[world.player] = previous

    # A reachable parent region does NOT imply that every chest in it can be
    # reached or opened. Individual chest rules may impose age/puzzle gates.
    # Test the whole location rule, not just its parent region. If a variant
    # cannot be reached in either the all-items or starting state, retire that
    # variant for this seed, but log it for subsequent physical-rule audits.
    restricted_chests = [loc for loc in inaccessible
                         if source_region_reachable(loc, state) or
                            source_region_reachable(loc, starter)]
    if restricted_chests:
        import logging
        logging.getLogger('SOH_EXTREME').warning(
            'Age-dependent checks: %d age slot(s) have a reachable parent '
            'region but an unreachable action rule even with all '
            'items; excluding only these age slots (not the other age). '
            'Sample: %s',
            len(restricted_chests),
            ', '.join(f'{loc.address}: {loc.name}' for loc in restricted_chests[:35]))

    # These are checks AP currently considers unreachable for their age.
    # This may reflect a real physical gate or a rule requiring another audit.
    if any(loc.item is not None for loc in inaccessible):
        names = ', '.join(loc.name for loc in inaccessible if loc.item is not None)
        raise OptionError('Age-dependent plando uses an impossible age: '+names)
    replaceable = [item for item in world.multiworld.itempool if item.player == world.player
                   and not (item.classification & (ItemClassification.progression | ItemClassification.useful))]
    if len(replaceable) < len(inaccessible):
        raise OptionError(f'Age-dependent checks need {len(inaccessible)} removable filler '
                          f'items, but only {len(replaceable)} exist.')
    replaceable.sort(key=lambda item: (item.name != 'Recovery Heart', item.name,
                                       item.code or 0))
    for item in replaceable[:len(inaccessible)]:
        world.multiworld.itempool.remove(item)
        if item in world.item_pool: world.item_pool.remove(item)
    for loc in inaccessible:
        loc.parent_region.locations.remove(loc)
    removed = set(inaccessible)
    for attr in ("_age_chest_records", "_age_interaction_records"):
        setattr(world, attr, [pair for pair in getattr(world, attr, ())
                              if not all(loc in removed for loc in pair)])
    import logging
    logging.getLogger('SOH_EXTREME').warning('Age-dependent checks: retired %d age-specific checks unreachable under current full-inventory logic: %s', len(inaccessible), ', '.join(f'{loc.address}:{loc.name}' for loc in inaccessible[:35]))
    return len(inaccessible)
