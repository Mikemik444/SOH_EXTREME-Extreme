"""Build a verified SOH walkthrough without testing every item separately.

The playthrough belongs to one multiworld. Never change AP's Spoiler class
or another seed. Placement, accessibility and balancing have already run
when the generator calls the walkthrough method.
"""
import logging
from itertools import chain
from types import MethodType

from BaseClasses import CollectionState, Spoiler

log = logging.getLogger("SOH_EXTREME")



def _full_accessibility(mw, state=None):
    """Prove a legal collection order for a single Full slot.

    Recheck advancement and internal events each round. Defer other
    pickups until victory, when one pass can prove all are reachable.
    If that order fails, let AP try its usual order and diagnostics.
    """
    from time import monotonic
    standard = type(mw).fulfills_accessibility
    if state is not None:
        return standard(mw, state)
    start = monotonic()
    st = CollectionState(mw)
    pending, deferred = [], []
    for loc in mw.get_locations():
        if loc.advancement or loc.address is None:
            pending.append(loc)
        else:
            deferred.append(loc)
    while pending:
        sphere = [loc for loc in reversed(pending) if loc.can_reach(st)]
        if not sphere:
            return standard(mw)
        reached = set(sphere)
        pending = [loc for loc in pending if loc not in reached]
        for loc in sphere:
            if loc.item:
                st.collect(loc.item, True, loc)
    if mw.has_beaten_game(st) and all(loc.can_reach(st) for loc in deferred):
        log.info("SOH-EXTREME verified Full accessibility in %.2fs (%d deferred checks)",
                 monotonic() - start, len(deferred))
        return True
    return standard(mw)


def install(mw):
    # A shared playthrough needs one policy. Any SOH slot can request stock.
    slots = [mw.worlds[p] for p in mw.player_ids if mw.game[p] == "SOH-EXTREME"]
    # Limit the output optimization to this seed and AP's standard method.
    if (len(slots) == 1 and len(mw.player_ids) == 1 and not mw.groups
            and slots[0].options.accessibility.current_key == "full"
            and not slots[0].options.true_no_logic.value
            and not slots[0].using_ut and not getattr(mw, "generation_is_fake", False)
            and "fulfills_accessibility" not in vars(mw)
            and type(mw).fulfills_accessibility.__module__ == "BaseClasses"):
        mw.fulfills_accessibility = MethodType(_full_accessibility, mw)
    if not slots or not all(w.options.fast_playthrough.value for w in slots):
        return
    spoiler = mw.spoiler
    if type(spoiler) is Spoiler and "create_playthrough" not in vars(spoiler):
        spoiler.create_playthrough = MethodType(_build, spoiler)


def _prune(mw, before, sphere, later, width):
    """Discard a group only when all players can still win without it.

    Keep small groups intact if any of their items are needed. Group similar
    items together so unrelated optional rewards can be removed in one test.
    The final replay still checks every retained location individually.
    """
    if mw.has_beaten_game(before):
        return set()
    if mw.can_beat_game(before, later):
        return set()
    keep = sphere.copy()
    if len(sphere) <= width:
        return keep
    ordered = sorted(sphere, key=lambda l: (l.item.player, l.address is None, l.item.name, l.player, l.name))
    for offset in range(0, len(ordered), width):
        chunk = ordered[offset:offset + width]
        keep.difference_update(chunk)
        if not mw.can_beat_game(before, keep | later):
            keep.update(chunk)
    return keep


def _build(spoiler, create_paths=True):
    mw = spoiler.multiworld
    state = CollectionState(mw)
    remaining = {l for l in mw.get_filled_locations() if l.advancement}
    original = len(remaining)
    history = []
    while remaining:
        before = state.copy()
        sphere = {l for l in remaining if state.can_reach(l)}
        if not sphere:
            break
        history.append((before, sphere))
        for loc in sphere:
            state.collect(loc.item, True, loc)
        remaining -= sphere
    if not mw.has_beaten_game(state):
        raise RuntimeError("Unbeatable game during playthrough calculation")

    required = set()
    # Keep the number of group tests roughly constant as the seed grows.
    width = max(3, (original + 31) // 32)
    while history:
        before, sphere = history.pop()
        required.update(_prune(mw, before, sphere, required, width))

    # Start over without assumed inventory. A path that depended on a
    # discarded alternative may now require a different order or age.
    initial = CollectionState(mw)
    starting = chain.from_iterable(mw.precollected_items.values())
    walk = {"0": sorted(mw.get_name_string_for_object(i) for i in starting if i.advancement)}
    spheres = []
    while required and not mw.has_beaten_game(initial):
        sphere = set(filter(initial.can_reach, required))
        if not sphere:
            break
        for loc in sphere:
            initial.collect(loc.item, True, loc)
        spheres.append(sphere)
        walk[str(len(spheres))] = {str(l): str(l.item) for l in sorted(sphere)}
        required -= sphere
    if not mw.has_beaten_game(initial):
        log.warning("SOH-EXTREME could not verify the grouped route, retrying standard playthrough")
        return Spoiler.create_playthrough(spoiler, create_paths)
    spoiler.unreachables = remaining
    spoiler.playthrough = walk
    if create_paths:
        spoiler.create_paths(initial, spheres)
    log.info("SOH-EXTREME verified a %d-sphere walkthrough with %d of %d advancement locations. "
             "The route may include optional items.", len(spheres), sum(map(len, spheres)), original)
