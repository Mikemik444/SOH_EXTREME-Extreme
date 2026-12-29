"""Replay a finalized seed against the slot data used by Check Tracker."""
from __future__ import annotations

import logging
from time import monotonic

from BaseClasses import CollectionState, ItemClassification
from Fill import FillError
from NetUtils import NetworkItem

from .NativeFinder import NativeFinder


log = logging.getLogger("SOH_EXTREME")


class SlotReplay:
    def __init__(self, data, slot, name, seed, addresses, starting):
        self.slot = slot
        self.finder = NativeFinder()
        active = set(data['extreme_active_locations'])
        if active != addresses or len(active) != len(data['extreme_active_locations']):
            raise FillError(f"SOH-EXTREME player {slot}: final placements differ from the active check list")
        self.finder.connect(data, name, seed, active)
        missing = active - self.finder.locations.keys()
        if missing:
            raise FillError(f"SOH-EXTREME player {slot}: tracker lacks {len(missing)} active checks, "
                            f"including ID {min(missing)}")
        self.full = self.finder.world.options.accessibility.current_key == 'full'
        self.receipts = [NetworkItem(code, -2, 0, 0) for code in starting]
        self._state = None
        self._applied = 0

    def receive(self, item):
        self.receipts.append(item)

    @property
    def state(self):
        # This stream only grows. Batch a sphere's receipts into one event sweep.
        if self._state is None:
            self._state = self.finder.receipt_state(self.receipts, self.slot)
        elif self._applied < len(self.receipts):
            self.finder.apply_receipts(self._state, self.receipts[self._applied:], self.slot)
        self._applied = len(self.receipts)
        return self._state

    def reachable(self, address):
        return self.finder.locations[address].can_reach(self.state)

    def verify(self):
        # Discard all cached events and inventory once more, like a reconnect.
        self._state = None
        mw = self.finder.world.multiworld
        # All reconstructed games are local player 1, even for a remote slot.
        goal = mw.has_beaten_game(self.state, 1)
        if self.full or not goal:
            blocked = [key for key in self.finder.locations if not self.reachable(key)]
            if blocked or not goal:
                raise FillError(
                    f"SOH-EXTREME tracker replay stalled for player {self.slot}. "
                    f"Goal reached={goal}, blocked checks={len(blocked)}, "
                    f"sample IDs={sorted(blocked)[:5]}. Check the rules and slot data before using this seed.")


def _replay(slots, progression, collect, advance=None, state=None):
    """Only release a reward after its source can be reached. No sphere fallback."""
    rounds = 0
    while True:
        if advance:
            advance()
        sphere = [(p, key) for p, key in progression if slots[p].reachable(key)
                  and (state is None or progression[p, key].can_reach(state))]
        if not sphere:
            break
        rounds += 1
        for p, key in sphere:
            collect(progression.pop((p, key)))
    for slot in slots.values():
        slot.verify()
    return rounds


def validate_final_seed(mw, game):
    """Check the actual post-balancing send order, including foreign placements."""
    if getattr(mw, 'generation_is_fake', False):
        return
    players = [p for p in mw.player_ids if mw.worlds[p].game == game
               and not mw.worlds[p].using_ut and not mw.worlds[p].options.true_no_logic.value]
    if not players:
        return
    start = monotonic()
    snapshots = {}
    slots = {}
    solo = len(mw.player_ids) == 1 and not mw.groups
    log.info("SOH-EXTREME replaying final placements with tracker logic for %d slot(s)", len(players))
    for p in players:
        data = mw.worlds[p].fill_slot_data()
        locations = [loc for loc in mw.get_locations(p) if loc.address is not None]
        active = {loc.address for loc in locations}
        if len(active) != len(locations) or any(loc.item is None or loc.item.code is None for loc in locations):
            raise FillError(f"SOH-EXTREME player {p}: duplicate or unfilled network checks")
        starting = [i.code for i in mw.precollected_items[p] if i.code is not None]
        slots[p] = SlotReplay(data, p, mw.player_name[p], mw.seed_name, active, starting)
        snapshots[p] = data

    if solo:
        player = players[0]
        table = {loc.address: (loc.item.code, loc.item.player, loc.item.flags)
                 for loc in mw.get_locations(player) if loc.address is not None}
        rounds = _solo(slots[player], table)
    else:
        rounds = _multiworld(mw, slots)
    for p, data in snapshots.items():
        # Export only the local rules after placement and verification. A
        # tracker export must never change the fill or invalidate a valid game.
        try:
            from .PopLogic import Compiler
            compiler = Compiler(slots[p].finder)
            data["poptracker_logic"] = compiler.compile()
            if compiler.errors or compiler.unknown:
                log.warning("SOH-EXTREME player %s has unsupported PopTracker rules: %s %s",
                            p, compiler.errors.most_common(4), compiler.unknown.most_common(4))
        except Exception:
            log.exception("SOH-EXTREME could not export PopTracker logic for player %s", p)
        mw.worlds[p]._verified_slot_data = data
    log.info("SOH-EXTREME verified %d tracker slot(s), %d checks, %d progression rounds in %.2fs",
             len(slots), sum(len(slot.finder.locations) for slot in slots.values()), rounds, monotonic() - start)


def _solo(slot, placements, collected=()):
    """Verify one player's network table. AP already validates its generator graph."""
    done = set(collected)
    pending = {}
    for address, (code, owner, flags) in placements.items():
        if owner != slot.slot:
            raise FillError("SOH-EXTREME solo replay cannot assume delivery of a remote item")
        if address not in done and flags & ItemClassification.progression:
            pending[slot.slot, address] = NetworkItem(code, address, slot.slot, flags)
    rounds = _replay({slot.slot: slot}, pending, slot.receive)
    if pending and slot.finder.world.options.accessibility.current_key != 'minimal':
        raise FillError(f"SOH-EXTREME tracker cannot reach {len(pending)} progression checks")
    return rounds


def validate_archive(multidata, save=None):
    """Offline compatibility test for an existing solo server archive, with optional AP save.

    Pass decoded server data. Do not call from the tracker or read the player's
    server files automatically. A checked location by itself never awards an item.
    """
    from .TrackerBootstrap import GAME

    info = multidata['slot_info']
    if set(info) != {1} or info[1].game != GAME:
        raise ValueError("Expected a single SOH-EXTREME slot without linked groups")
    placements = multidata['locations'][1]
    data = multidata['slot_data'][1]
    if data.get('true_no_logic'):
        raise ValueError("Cannot prove progression for a no-logic seed")
    start = multidata['precollected_items'][1]
    slot = SlotReplay(data, 1, info[1].name, multidata['seed_name'], set(placements), start)
    done = set()
    if save is not None:
        if save['connect_names'] != multidata['connect_names']:
            raise ValueError("Save belongs to another slot")
        done = set(save['location_checks'].get((0, 1), ()))
        if not done <= placements.keys():
            raise ValueError("Unknown checked location in save")
        received = set()
        for item in save['received_items'].get((0, 1, True), ()):
            if item.location == -2:
                continue  # precollected from the archive
            if (item.player != 1 or item.location not in done or item.location in received
                    or tuple(placements[item.location]) != (item.item, 1, item.flags)):
                raise ValueError("Receipt does not match the saved checks and placements")
            received.add(item.location)
            slot.receive(item)
        if received != done:
            raise ValueError("Missing receipts for saved checks")
    return _solo(slot, placements, done)


def _multiworld(mw, slots):
    # AP handles the other games, group events, and addressless local actions.
    # SOH network locations are explicitly excluded from that automatic sweep.
    state = CollectionState(mw)
    automatic = []
    pending = {}
    forwarded = set()

    def deliver(loc):
        item = loc.item
        if item.player in slots and item.code is not None:
            slots[item.player].receive(NetworkItem(item.code, loc.address, loc.player, item.flags))

    def collect(loc):
        state.advancements.add(loc)
        state.collect(loc.item, True, loc)
        deliver(loc)

    for loc in mw.get_filled_locations():
        if not loc.advancement:
            continue
        if loc.player in slots and loc.address is not None:
            pending[loc.player, loc.address] = loc
        else:
            automatic.append(loc)

    def advance():
        state.sweep_for_advancements(locations=automatic)
        for loc in state.advancements - forwarded:
            # SOH's addressless events are rebuilt in its local tracker.
            # Linked items are sent by the group, even from a virtual location.
            if loc.player not in slots:
                deliver(loc)
        forwarded.update(state.advancements)

    rounds = _replay(slots, pending, collect, advance, state)
    if not mw.has_beaten_game(state):
        raise FillError("SOH-EXTREME: the final multiworld could not reach every goal during tracker replay")
    for p, key in pending:
        recipient = pending[p, key].item.player
        if mw.worlds[recipient].options.accessibility.current_key != 'minimal':
            raise FillError(f"SOH-EXTREME: progression at player {p}, ID {key} is unreachable")
    return rounds


def _check_archive():
    """Release check from an Archipelago source environment.

    python -m worlds.soh_extreme.SeedValidation seed.zip [--save server.apsave]
    """
    import argparse
    from pathlib import Path
    import zipfile
    import zlib
    from Utils import restricted_loads

    parser = argparse.ArgumentParser(description="Replay a SOH-EXTREME solo seed with the current tracker rules")
    parser.add_argument("seed", type=Path, help="Generator ZIP or server .archipelago file")
    parser.add_argument("--save", type=Path, help="Optional matching server .apsave")
    args = parser.parse_args()
    if zipfile.is_zipfile(args.seed):
        with zipfile.ZipFile(args.seed) as archive:
            names = [name for name in archive.namelist() if name.endswith('.archipelago')]
            if len(names) != 1:
                parser.error("Expected exactly one .archipelago file")
            raw = archive.read(names[0])
    else:
        raw = args.seed.read_bytes()
    if raw[:1] != b'\x03':
        parser.error("Unsupported Archipelago server format")
    data = restricted_loads(zlib.decompress(raw[1:]))
    save = restricted_loads(zlib.decompress(args.save.read_bytes())) if args.save else None
    try:
        rounds = validate_archive(data, save)
    except (ValueError, FillError) as error:
        parser.error(str(error))
    print(f"Verified seed {data['seed_name']} in {rounds} progression rounds.")


if __name__ == '__main__':
    _check_archive()
