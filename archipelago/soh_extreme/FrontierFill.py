"""SOH-EXTREME progression-frontier safety fill.

This module does not guess from location names.  It asks the AP Location/Region
rules that were installed by SohExtremeWorld.set_rules().  The same rule set is
also what spoiler spheres and Universal Tracker consume.

The safety fill builds a guaranteed local progression backbone for SOH-EXTREME:
while some of this player's fill locations are still blocked, it reserves an
advancement item (or, when necessary, the smallest synergistic bundle it can
find) in locations that are reachable *before* those items are collected.

If every remaining advancement item together still cannot open another check,
or if a required bundle is larger than the reachable frontier, generation fails
instead of emitting a soft-locked seed.
"""
from __future__ import annotations

import logging
from typing import Iterable, List, Sequence, Tuple

from BaseClasses import CollectionState, Item, Location

logger = logging.getLogger("SOH_EXTREME")


def _own_fill_locations(world, fill_locations: Sequence[Location]) -> List[Location]:
    return [
        loc for loc in fill_locations
        if loc.player == world.player and loc.item is None
    ]


def _reachable(state: CollectionState, locations: Sequence[Location]) -> List[Location]:
    return [loc for loc in locations if loc.item is None and loc.can_reach(state)]


def _collect_bundle(state: CollectionState, bundle: Iterable[Item]) -> CollectionState:
    test = state.copy()
    for item in bundle:
        test.collect(item, True)
    # Collect already-placed event/prefill advancement items opened by the bundle.
    test.sweep_for_advancements()
    return test


def _makes_progress(world, state: CollectionState, remaining_locations: Sequence[Location],
                    bundle: Sequence[Item]) -> bool:
    if not bundle:
        return False

    before = {id(loc) for loc in _reachable(state, remaining_locations)}
    before_beaten = world.multiworld.has_beaten_game(state, world.player)
    test = _collect_bundle(state, bundle)

    if not before_beaten and world.multiworld.has_beaten_game(test, world.player):
        return True

    for loc in remaining_locations:
        if id(loc) not in before and loc.item is None and loc.can_reach(test):
            return True
    return False


def _minimal_unlock_bundle(world, state: CollectionState,
                           remaining_locations: Sequence[Location],
                           candidates: Sequence[Item]) -> List[Item]:
    """Find a 1-minimal set of remaining advancement items that opens progress.

    Fast path: most gates have one immediate unlocker, so test single items first.
    For compound gates (multiple keys, Soul + ability, note thresholds, etc.),
    start with every remaining advancement item and greedily remove items that are
    not needed.  Because duplicate item instances are kept separately this also
    discovers exact counts such as 5 Small Keys.
    """
    ordered = list(candidates)
    world.random.shuffle(ordered)

    for item in ordered:
        if _makes_progress(world, state, remaining_locations, [item]):
            return [item]

    if not _makes_progress(world, state, remaining_locations, ordered):
        return []

    bundle = ordered
    index = 0
    while index < len(bundle):
        trial = bundle[:index] + bundle[index + 1:]
        if trial and _makes_progress(world, state, remaining_locations, trial):
            bundle = trial
            # A new item moved into this index; test it too.
            continue
        index += 1

    return bundle


def _assign_bundle(world, state: CollectionState, bundle: Sequence[Item],
                   frontier: Sequence[Location]) -> List[Tuple[Location, Item]]:
    """Assign every bundle item to a distinct currently-reachable legal location."""
    open_locations = list(frontier)
    result: List[Tuple[Location, Item]] = []

    # Most constrained items first.  This is a small bipartite matching problem;
    # recomputing candidate counts after every assignment avoids common greedy
    # failures without the cost/complexity of a full generic matcher.
    remaining_items = list(bundle)
    while remaining_items:
        choices = []
        for item in remaining_items:
            legal = [loc for loc in open_locations if loc.can_fill(state, item, True)]
            choices.append((len(legal), item, legal))
        choices.sort(key=lambda row: row[0])
        count, item, legal = choices[0]
        if count == 0:
            return []
        world.random.shuffle(legal)
        loc = legal[0]
        result.append((loc, item))
        open_locations.remove(loc)
        remaining_items.remove(item)

    return result


def frontier_fill(world, progitempool: List[Item], fill_locations: List[Location]) -> None:
    """Fast pre-fill sanity check; core AP restrictive fill owns placement.

    AP's normal restrictive fill already performs progression-aware placement using
    the world's installed access rules.  0.8.09 duplicated that work by repeatedly
    simulating every remaining advancement item (and compound bundles) against
    thousands of checks.  That was safe but extremely expensive.

    0.8.12 keeps the fail-closed safety model without brute-force pre-placement:
      * verify that the starting state has at least one real fill location (after
        collecting reachable event/prefill advancements);
      * let AP's optimized restrictive fill place progression;
      * validate the completed world with validate_filled_world() afterwards.

    If AP ever creates a progression self-lock according to the SOH-EXTREME rule
    graph, post-fill validation rejects the seed instead of outputting it.
    """
    from Fill import FillError

    # Cross-player placement is handled by AP core.  The local sanity check is
    # meaningful only for the single-player fork configuration.
    if len(world.multiworld.player_ids) != 1:
        return

    state = CollectionState(world.multiworld)
    state.sweep_for_advancements()

    own_locations = _own_fill_locations(world, fill_locations)

    # Archipelago's advertised `Locations` figure contains mutually exclusive
    # scene/door variants (shared versus Child/Adult) and dormant settings.
    # Count the instantiated addresses AFTER pre-fill's structural retirement.
    live = list(world.multiworld.get_locations(world.player))
    active_checks = sum(loc.address is not None for loc in live)
    open_checks = sum(loc.address is not None and loc.item is None for loc in live)
    reserved_checks = active_checks - open_checks
    logger.info(
        "SOH-EXTREME actual seed checks: %d instantiated physical check(s) "
        "(%d for normal fill, %d already filled/reserved); "
        "%d registered location names include inactive option/age alternatives",
        active_checks, open_checks, reserved_checks,
        max(0, len(world.location_name_to_id) - active_checks),
    )
    if not own_locations:
        return

    # Stop after the first reachable location; do not materialize/scans sets or
    # test candidate items here.  This keeps the hook effectively O(start checks).
    for loc in own_locations:
        if loc.can_reach(state):
            logger.info(
                "SOH-EXTREME fast frontier guard: initial reachable check confirmed; "
                "using Archipelago restrictive fill + post-fill validation"
            )
            return

    # With no reachable fill location after event sweeping, no placement strategy
    # can bootstrap the seed.  Fail immediately with useful examples.
    sample = ", ".join(loc.name for loc in own_locations[:20])
    raise FillError(
        "SOH-EXTREME has no reachable fill location from the starting state. "
        "This is a logic/bootstrap mismatch, not a fill-order problem. "
        f"Location examples: {sample}", multiworld=world.multiworld
    )

def _filled_playthrough(world):
    """Replay the actual filled slots and all event checks, exactly once each.

    A filled location only grants its item after its access rule is true.  This
    is intentionally not a full-inventory simulation and does not bypass
    shuffled abilities, age/entrance restrictions, or mandatory world events.
    """
    state = CollectionState(world.multiworld)
    remaining = [loc for loc in world.multiworld.get_locations(world.player)
                 if loc.item is not None]
    reached = []
    _sweep_filled_playthrough(state, remaining, reached)
    return state, remaining, reached


def _sweep_filled_playthrough(state: CollectionState,
                              remaining: List[Location],
                              reached: List[Location]) -> None:
    """Incrementally visit newly accessible locations without double collection."""
    state.sweep_for_advancements()
    while remaining:
        # sweep_for_advancements may have already acquired locked event items.
        acquired = getattr(state, "advancements", set())
        already = [loc for loc in remaining if loc in acquired]
        if already:
            reached.extend(already)
            remaining[:] = [loc for loc in remaining if loc not in acquired]

        sphere = [loc for loc in remaining if loc.can_reach(state)]
        if not sphere:
            return
        reached.extend(sphere)
        sphere_ids = {id(loc) for loc in sphere}
        remaining[:] = [loc for loc in remaining if id(loc) not in sphere_ids]
        for loc in sphere:
            if loc not in getattr(state, "advancements", set()):
                state.collect(loc.item, True, loc)
        state.sweep_for_advancements()


def _move_blocked_progression_into_frontier(world, state, remaining, reached,
                                             swapped_reached):
    """Promote one genuinely blocked progression item via a legal, reversible swap.

    Do not touch locked, event, prefilled, plando or remote-player slots,
    and do not replace an already-accessible progression/useful reward.
    Both destinations must accept their new items.
    Prefer an item that immediately opens a rule-checked location, but support
    compound gates by allowing individual advancement items to accumulate.
    """
    candidates = [loc for loc in remaining
                  if loc.address is not None and not loc.locked and
                  loc.item is not None and loc.item.player == world.player and
                  loc.item.advancement]
    if not candidates:
        return None

    slots = [loc for loc in reached
             if loc not in swapped_reached and loc.address is not None and
             not loc.locked and loc.item is not None and
             loc.item.player == world.player and
             not loc.item.advancement and not loc.item.useful]
    if not slots:
        return None

    world.random.shuffle(candidates)
    world.random.shuffle(slots)
    legal = []
    for source in candidates:
        for destination in slots:
            if (destination.can_fill(state, source.item, False) and
                    source.can_fill(state, destination.item, False)):
                legal.append((source, destination))
                break
    if not legal:
        return None

    # Check *actual* unvisited AP location rules.  A sample is sufficient for
    # prioritization, never for declaring the completed seed valid.
    probe = list(remaining[:16])
    if len(remaining) > 16:
        step = max(1, len(remaining) // 16)
        probe.extend(remaining[::step][:16])
    chosen = legal[0]
    for source, destination in legal[:12]:
        trial = state.copy()
        trial.collect(source.item, True)
        trial.sweep_for_advancements()
        if (world.multiworld.has_beaten_game(trial, world.player) or
                any(loc.can_reach(trial) for loc in probe)):
            chosen = (source, destination)
            break

    source, destination = chosen
    progression = source.item
    filler = destination.item
    # Keep Item.location synchronized: AP output, hints, scout data and spoiler
    # logs use these back-pointers, not just Location.item.
    source.item, destination.item = filler, progression
    filler.location = source
    progression.location = destination
    swapped_reached.add(destination)
    state.collect(progression, True, destination)
    logger.info("SOH-EXTREME repaired progression frontier: %s (%s) -> %s; "
                "moved %s to %s", progression.name, source.name,
                destination.name, filler.name, source.name)
    return source, destination, progression, filler


def _restore_frontier_swaps(swaps) -> None:
    """A rejected seed must not leave half-repaired item placements behind."""
    for source, destination, progression, filler in reversed(swaps):
        source.item, destination.item = progression, filler
        progression.location = source
        filler.location = destination


def validate_filled_world(world) -> None:
    """Validate the actual progression and repair local restrictive-fill cycles.

    The previous guard only verified that one starting check was reachable,
    then rejected whatever AP restrictive fill produced. With thousands of
    compound Soul/switch/ability gates, that is not sufficient: a dependency
    cycle can be introduced without changing the underlying world rules.

    This preserves all item counts and access rules. It promotes an inaccessible
    progression item to an already-accessible filler slot only when BOTH slot
    item rules allow the swap. Every promotion is followed by another real
    playthrough traversal. The final seed is replayed afresh and must satisfy
    the completion rule and Full accessibility, or generation still fails.
    """
    from Fill import FillError

    if len(world.multiworld.player_ids) != 1:
        # Cross-player fills remain Archipelago core's responsibility.
        return

    state, remaining, reached = _filled_playthrough(world)
    full = str(getattr(world.options.accessibility, "current_key", "full")).lower() == "full"

    if world.multiworld.has_beaten_game(state, world.player) and (not full or not remaining):
        return

    # No placement permutation can cure an intrinsically impossible goal.
    # Even the full inventory must satisfy the real world completion rule.
    all_state = world.multiworld.get_all_state(False, allow_partial_entrances=True)
    all_state.sweep_for_advancements()
    if not world.multiworld.has_beaten_game(all_state, world.player):
        sample = ", ".join(loc.name for loc in remaining[:25])
        raise FillError(
            "SOH-EXTREME cannot reach completion even with all items; "
            "this is a rule/entrance/age logic error, not an item fill issue. "
            f"Blocked examples: {sample}", multiworld=world.multiworld)

    if full:
        structural = [loc for loc in remaining if not loc.can_reach(all_state)]
        if structural:
            sample = ", ".join(loc.name for loc in structural[:30])
            raise FillError(
                "SOH-EXTREME still contains locations inaccessible with "
                f"every item ({len(structural)} structural rule errors). "
                "Cannot repair these by moving items. "
                f"Examples: {sample}", multiworld=world.multiworld)

    swaps = []
    used_frontier = set()
    # At most one promotion per real address; more would indicate a bug or an
    # unsatisfiable restriction. New reachable filler slots can join the pool.
    limit = len([loc for loc in remaining if loc.address is not None and
                 loc.item is not None and loc.item.advancement])
    try:
        for _ in range(limit):
            if (world.multiworld.has_beaten_game(state, world.player) and
                    (not full or not remaining)):
                break
            move = _move_blocked_progression_into_frontier(
                world, state, remaining, reached, used_frontier)
            if move is None:
                break
            swaps.append(move)
            _sweep_filled_playthrough(state, remaining, reached)

        # Always replay from scratch: a temporary repair state is never proof.
        result, blocked, _ = _filled_playthrough(world)
        success = world.multiworld.has_beaten_game(result, world.player)
        if success and (not full or not blocked):
            if swaps:
                logger.warning("SOH-EXTREME repaired %d progression placement "
                               "cycle(s); final seed passed a fresh playthrough "
                               "and %s accessibility validation",
                               len(swaps), "Full" if full else "goal")
            return

        # Structural full-inventory check is diagnostic only; it does not make
        # an unreachable placement acceptable or silently prune the check.
        structural = [loc for loc in blocked if not loc.can_reach(all_state)]
        detail = ", ".join(loc.name for loc in blocked[:25])
        raise FillError(
            "SOH-EXTREME post-fill progression still stalled after "
            f"{len(swaps)} legal frontier swap(s): "
            f"goal reached={success}, remaining={len(blocked)}, "
            f"structurally inaccessible={len(structural)}. "
            f"Blocked examples: {detail}", multiworld=world.multiworld)
    except BaseException:
        _restore_frontier_swaps(swaps)
        raise


def retire_unreachable_physical_actor_checks(world) -> int:
    """Retire actors whose *physical room* has no access in the final map.

    This is narrower than dropping arbitrary Full-accessibility failures. The
    gameplay check itself might need a Soul, a weapon, a language or a switch
    effect; those must NEVER be omitted simply because its action rule is false.
    Only an absent physical approach for both ages can retire an unfilled
    optional finite actor. The remaining locations keep all original gates.

    Archipelago's item pool is adjusted before fill, and the existing active
    location manifest informs UT/native which actual actor checks survived.
    """
    if world.using_ut:
        return 0

    from BaseClasses import CollectionState, ItemClassification
    from Options import OptionError
    from .EnemyDropLocations import ENEMY_DROP_LOCATIONS
    from .EnemyRoomLogic import resolve_enemy_region
    from ._vendor_oot_soh.Enums import Regions, Ages

    enemy_grottos = {entry.name for entry in ENEMY_DROP_LOCATIONS
                     if entry.scene_id == 62 and entry.grotto_id >= 0}
    interactions = getattr(world, "_extreme_interactions", {})
    anchors = getattr(world, "_extreme_interaction_anchors", {})
    conversations = getattr(world, "_npc_conversations", {})

    # Only optional finite actors, not stock locations, room events, goal
    # checks, mandatory doors, or any location with an assigned item.
    candidates = []
    for loc in world.get_locations():
        if loc.address is None:
            continue
        # This room demonstrably exists for both ages. Its two Wolfos must
        # not be silently pruned because an AP-derived grotto route is stale.
        # Any genuinely inconsistent route should fail Full validation instead
        # of creating a seed with enemies but no associated checks.
        if loc.address in (9800505, 9800506):
            continue
        if loc.name in enemy_grottos:
            sources = [(loc.parent_region, "either")]
        elif loc.name in interactions and interactions[loc.name].category == "switch":
            token = anchors[loc.name][0]
            member = Regions[token] if token in Regions.__members__ else resolve_enemy_region(token)
            sources = [(world.get_region(str(member)), "either")]
        elif loc.name in conversations:
            entry = conversations[loc.name]
            # A moving NPC can have several valid routes. A single live room
            # keeps its one location enabled. Native scrubs are anchored to
            # their real source region, not the Menu presentation region.
            if entry.get("native_rc"):
                sources = [(loc.parent_region, "either")]
            else:
                sources = [(world.get_region(str(Regions[route["region"]])),
                            route["age"]) for route in entry["routes"]]
        else:
            continue
        if sources:
            candidates.append((loc, sources))

    if not candidates:
        return 0

    full = world.multiworld.get_all_state(False, allow_partial_entrances=True)
    full.sweep_for_advancements()
    start = CollectionState(world.multiworld)
    start.sweep_for_advancements()

    def has_physical_route(state, sources):
        previous = state._soh_extreme_age[world.player]
        try:
            for age in (Ages.CHILD, Ages.ADULT):
                state._soh_extreme_age[world.player] = age
                if any((allowed_age == "either" or
                        allowed_age == ("child" if age == Ages.CHILD else "adult"))
                       and region.can_reach(state)
                       for region, allowed_age in sources):
                    return True
            return False
        finally:
            state._soh_extreme_age[world.player] = previous

    # A location whose actor action is impossible, but whose room is reachable,
    # is a genuine rules mismatch: fail in the usual validator; do not mask it.
    missing = [loc for loc, sources in candidates
               if not has_physical_route(full, sources)
               and not has_physical_route(start, sources)]
    if not missing:
        return 0

    reserved = [loc.name for loc in missing if loc.item is not None]
    if reserved:
        raise OptionError(
            "SOH-EXTREME plando placed items in inaccessible physical actor "
            "locations: " + ", ".join(reserved[:15])
        )

    replaceable = [item for item in world.multiworld.itempool
                   if item.player == world.player and not
                   (item.classification & (ItemClassification.progression |
                                            ItemClassification.useful))]
    if len(replaceable) < len(missing):
        raise OptionError(
            f"SOH-EXTREME: {len(missing)} physically inaccessible actor checks, "
            f"but only {len(replaceable)} removable filler items. "
            "Cannot safely preserve progression and Full accessibility."
        )
    replaceable.sort(key=lambda item: (item.name != "Recovery Heart",
                                       item.name not in ("Blue Rupee", "Red Rupee",
                                                         "Purple Rupee", "Huge Rupee"),
                                       item.name, item.code or 0))
    for item in replaceable[:len(missing)]:
        world.multiworld.itempool.remove(item)
        if item in world.item_pool:
            world.item_pool.remove(item)

    for loc in missing:
        loc.parent_region.locations.remove(loc)
        interactions.pop(loc.name, None)
        anchors.pop(loc.name, None)
        conversations.pop(loc.name, None)

    logger.warning(
        "SOH-EXTREME retired %d optional physical actor check(s) whose actual "
        "rooms are inaccessible in both ages even with all items; removed %d "
        "filler item(s), no progression items: %s",
        len(missing), len(missing), ", ".join(f"{loc.address}:{loc.name}" for loc in missing[:64])
    )
    return len(missing)
