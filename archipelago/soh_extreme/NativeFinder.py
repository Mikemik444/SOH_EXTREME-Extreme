"""Game-owned check finder. Uses APWorld rules directly, without importing UT."""
from __future__ import annotations

import asyncio
import gc
import threading
import logging
from types import SimpleNamespace

from .TrackerMirror import clock_window
from .TrackerBootstrap import GAME, _resolved_arguments

log = logging.getLogger("Client")


class NativeFinder:
    """One seed graph per connection. Recompute inventory and events on change."""
    manual_items = ()
    ignored_locations = ()

    def __init__(self):
        self.disconnect()

    def disconnect(self):
        self.world = None
        self.locations = {}
        self.events = ()
        self.last_key = self.result = None

    def get_current_world(self):
        return self.world

    def connect(self, slot_data, slot_name, seed_name, active):
        from BaseClasses import CollectionState, MultiWorld
        from worlds import AutoWorld
        from worlds.generic.Rules import exclusion_rules

        self.disconnect()
        cls = AutoWorld.AutoWorldRegister.world_types[GAME]
        args, seed, snapshot = _resolved_arguments(cls, slot_data, slot_name, seed_name)
        if set(snapshot["extreme_active_locations"]) != set(active):
            raise ValueError("The game and APWorld have different active location manifests")

        # Use the world's normal slot replay, including old catalog revisions,
        # ER source mapping, shop prices, resolved options and age pruning.
        mw = MultiWorld(1)
        mw.generation_is_fake = True
        snapshot["_soh_tracker_replay_only"] = True
        mw.re_gen_passthrough = {GAME: snapshot}
        mw.enforce_deferred_connections = False
        mw.set_seed(seed, False, str(args.outputname))
        mw.game = args.game.copy()
        mw.player_name = args.name.copy()
        mw.set_options(args)
        mw.state = CollectionState(mw)
        thresholds = gc.get_threshold()
        try:
            if thresholds[0]:
                gc.set_threshold(max(50000, thresholds[0]), *thresholds[1:])
            for step in ("generate_early", "create_regions", "create_items",
                         "set_rules", "connect_entrances", "generate_basic"):
                if hasattr(AutoWorld.World, step):
                    AutoWorld.call_all(mw, step)
                if step == "set_rules":
                    exclusion_rules(mw, 1, mw.worlds[1].options.exclude_locations.value)
        finally:
            gc.set_threshold(*thresholds)
        # Numeric starting items are in ReceivedItems. Keep only local events.
        mw.precollected_items[1] = [i for i in mw.precollected_items[1] if i.code is None]
        self.events = tuple(l for l in mw.get_locations(1) if l.address is None)
        self.locations = {l.address: l for l in mw.get_locations(1) if l.address in active}
        self.world = mw.worlds[1]
        if len(self.locations) != len(active):
            log.warning("No local rule for %d seed checks", len(active) - len(self.locations))

    def receipt_state(self, items, slot):
        """Build the inventory and events used by both gameplay and final seed validation."""
        from BaseClasses import CollectionState
        state = CollectionState(self.world.multiworld)
        self.apply_receipts(state, items, slot)
        return state

    def apply_receipts(self, state, items, slot):
        from BaseClasses import ItemClassification
        w = self.world
        for receipt in items:
            if receipt.item <= 0:
                continue
            name = w.item_id_to_name.get(receipt.item)
            if name is None:
                raise ValueError(f"Unknown SOH-EXTREME receipt ID {receipt.item}")
            item = w.create_item(name)
            if receipt.player == slot:
                item.location = self.locations.get(receipt.location)
            item.classification |= ItemClassification(receipt.flags)
            state.collect(item, True)
        # No checked location may grant its contents here. Only local events
        # are swept. Multiworld items come exclusively from the receipt prefix.
        state.sweep_for_advancements(locations=self.events)

    def evaluate(self, items, slot, active, checked):
        from .NpcSpeech import display_region
        from ._vendor_oot_soh.Enums import Ages

        w = self.world
        if w is None:
            raise ValueError("No APWorld loaded")
        # Replayed ReceivedItems can replace a same-length prefix. Include the
        # actual records, not just the count. Cache only within this connection.
        key = (tuple(items), slot, frozenset(active), frozenset(checked),
               w._extreme_live_shields, w._extreme_live_time, clock_window(w._extreme_live_clock),
               w._extreme_live_time_flags, w._extreme_live_ammo)
        if self.last_key == key:
            return self.result
        state = self.receipt_state(items, slot)
        rows = []
        labels = getattr(w, "_er_labels", {})
        child_slots = getattr(w, "_age_child_slots", ())
        for address in sorted(active - checked):
            location = self.locations.get(address)
            label = str(labels.get(address, location.name if location else f"AP location {address}"))
            region = "Unverified location"
            status = 3
            if location is not None:
                try:
                    region = display_region(location)
                    child = location.can_reach_as_age(state, Ages.CHILD)
                    adult = location.can_reach_as_age(state, Ages.ADULT)
                    status = 1 if child or adult else 4
                    if not label.endswith((" [Child]", " [Adult]", " [Any age]")):
                        if address in child_slots:
                            label += " [Child]"
                        elif child or adult:
                            label += " [Any age]" if child and adult else " [Child]" if child else " [Adult]"
                except Exception:
                    log.exception("Could not evaluate AP check %d", address)
                    status = 3
            rows.append(dict(id=address, name=label, region=region, state=status))
        self.result = SimpleNamespace(state=state, rows=rows)
        self.last_key = key
        return self.result


# AP builds change process-wide caches and GC settings. A cancelled replay
# can finish in the background, so never build two graphs simultaneously.
_replay_lock = threading.Lock()


def _build_finder(*args):
    with _replay_lock:
        finder = NativeFinder()
        finder.connect(*args)
        return finder


def native_context_class():
    """Use the existing game's managed transport without a tracker engine."""
    from CommonClient import CommonContext

    class GameFinder(CommonContext):
        game = GAME
        tags = CommonContext.tags | {"Tracker"}
        items_handling = 0b111
        want_slot_data = True
        direct_apworld = True

        def __init__(self, server, password, **kwargs):
            super().__init__(server, password)
            self.tracker_core = NativeFinder()
            self.applied_count = 0

        @property
        def tracker_items_received(self):
            return self.items_received[:self.applied_count]

        def on_package(self, cmd, args):
            super().on_package(cmd, args)
            if cmd == "Connected":
                self.applied_count = 0
                # Keep the connection responsive to pings and receipts even on
                # slow machines. The worker builds its own private graph.
                self.watcher_task = asyncio.create_task(self._prepare_finder(
                    args.get("slot_data"), self.auth, self.seed_name, set(self.server_locations)))

        async def _prepare_finder(self, *args):
            try:
                ready = await asyncio.to_thread(_build_finder, *args)
            except Exception:
                log.exception("Built-in finder could not rebuild the seed")
                ready = NativeFinder()
            # TrackerClient cancels this task on disconnect or slot change.
            if self.watcher_task is not asyncio.current_task():
                return
            self.tracker_core = ready
            self.watcher_task = None
            if getattr(self, "_mirror_subscription", None):
                self.updateTracker()

        def updateTracker(self):
            if self.tracker_core.world is None or self.applied_count > len(self.items_received):
                return None
            return self.tracker_core.evaluate(self.tracker_items_received, self.slot,
                                              self.server_locations, self.checked_locations)

    return GameFinder
