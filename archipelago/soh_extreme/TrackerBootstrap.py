"""Build the SOH tracker from its connected slot, without reading player YAMLs.

Universal Tracker's ordinary bootstrap scans its Players directory even for a
world that supports slot-data regeneration.  This adapter changes that bootstrap
for one SOH context.  Region creation, rules, inventory evaluation and reporting
remain Universal Tracker's own implementations.

Keep this module independent of Archipelago/UT imports until installation: the
APWorld is also imported by generation and by the native worker's protocol tests.
"""
from __future__ import annotations

from argparse import Namespace
from collections.abc import Mapping
from copy import deepcopy
import importlib
import logging
import traceback


GAME = "SOH-EXTREME"

# Values for optional settings that did not exist when older seed snapshots
# were generated. They are historical behavior, NOT values read from a local
# YAML or modern template. Never infer values for other missing logic settings.
LEGACY_OPTION_VALUES = {
    "enable_medallion_except_light_has_effects": 0,
    "early_light_medal": 0,  # Generation-only placement constraint.
    "fast_playthrough": 0,  # Output only. Older slots followed the generator.
    "dark_world_invert_x_axis": 0,
    "death_checks": 0,
    # The original 4.0 slot schema predates these optional check families.
    "map_fast_warp": 0,
    "add_dark_world": 0,
    "dark_world_master_quest": 0,
    "nighttime_items_in_shop": 0,
    "age_dependent_shops": 0,
    "stun_enemy_check": 0,
    "light_torches_checks": 0,
    "enter_water_sanity": 0,
    "dive_checks": 0,
    "dungeon_recitals": 0,
    "overworld_recitals": 0,
    "breakable_sign_checks": 0,
    "song_note_songs": ["all"],
    "shuffle_cross_age_equipment": 0,  # Introduced opt-in; old seeds had neither unlock.
}


def _resolved_arguments(world_type, slot_data, slot_name, seed_name):
    """Make the option namespace consumed by the real UT ``TMain``.

    All options come from the server, except explicit historical migrations for
    optional settings introduced after a seed was generated. A missing option
    must never silently inherit a local YAML or a new current default.
    """
    from Options import NumericOption

    if not isinstance(slot_data, Mapping) or not slot_data:
        raise ValueError("The connected server did not provide a SOH-EXTREME slot snapshot.")
    snapshot = deepcopy(dict(slot_data))
    resolved = snapshot.get("extreme_all_options", snapshot)
    if not isinstance(resolved, Mapping):
        raise ValueError("The connected seed's extreme_all_options must be an option dictionary.")

    option_types = world_type.options_dataclass.type_hints
    if "extreme_all_options" in snapshot:
        unknown = sorted(set(resolved) - set(option_types))
        if unknown:
            raise ValueError(
                "The connected seed uses options this SOH-EXTREME APWorld does not support: "
                + ", ".join(unknown)
                + ". Install the APWorld version used by the room."
            )

    args = Namespace(multi=1, game={1: GAME}, name={1: slot_name}, race=False,
                     outputname=seed_name or slot_name, player_ids={1})
    missing = []
    migrated = []
    raw_options = {}
    for name, option_type in option_types.items():
        if name in resolved:
            value = resolved[name]
        elif name in snapshot:
            value = snapshot[name]
        elif name in LEGACY_OPTION_VALUES:
            value = deepcopy(LEGACY_OPTION_VALUES[name])
            migrated.append(name)
        else:
            missing.append(name)
            continue
        if (issubclass(option_type, NumericOption) and isinstance(value, str)
                and value.strip().lower().startswith("random")):
            raise ValueError(
                f"The connected seed has an unresolved random value for {name!r}. "
                "Tracker needs the resolved server option and cannot roll it again."
            )
        try:
            option = option_type.from_any(deepcopy(value))
        except Exception as exc:
            raise ValueError(
                f"Could not restore the connected seed's option {name!r}: {exc}"
            ) from exc
        setattr(args, name, {1: option})
        raw_options[name] = deepcopy(value)
        # A few legacy stock helpers read the duplicated top-level options.
        snapshot.setdefault(name, deepcopy(value))
    if missing:
        raise ValueError(
            "The connected seed is missing resolved options needed by this APWorld: "
            + ", ".join(missing)
            + ". Use a matching SOH-EXTREME APWorld or regenerate the room with a complete slot snapshot."
        )
    snapshot["extreme_all_options"] = raw_options
    if migrated:
        logging.getLogger("SOH_EXTREME").info(
            "Universal Tracker applied historical option migrations (no YAML): %s",
            ", ".join(sorted(migrated)))

    for name in ("required_trials", "shop_prices", "shop_vanilla_items", "extreme_active_locations"):
        if name not in snapshot:
            raise ValueError(
                f"The connected seed is missing its saved {name!r}. "
                "Tracker cannot reconstruct that seed state safely from defaults."
            )
    for name in ("shop_prices", "shop_vanilla_items"):
        if not isinstance(snapshot[name], Mapping):
            raise ValueError(f"The connected seed's {name!r} must be a dictionary.")
    active = snapshot["extreme_active_locations"]
    if not isinstance(active, (list, tuple, set)) or any(type(location) is not int for location in active):
        raise ValueError("The connected seed's active locations must be numeric location IDs.")
    if not isinstance(snapshot["required_trials"], (list, tuple)):
        raise ValueError("The connected seed's required trials must be a saved list.")

    # This seed is only the deterministic bootstrap RNG.  Actual entrances,
    # trials, shop inventory/prices and resolved options are restored above.
    seed = snapshot.get("archipelago_seed", 0)
    if type(seed) is not int:
        raise ValueError("The connected seed's archipelago_seed must be an integer.")
    return args, seed, snapshot



def _restore_unlisted_reachable_checks(tracker_state, world, active, checked, ignored=()):
    """Reconcile any omitted check against UT's *actual* location access rule.

    Universal Tracker sometimes leaves reachable custom locations out of its
    display lists.  This is not limited to freestanding heart pieces: scene
    objects, chest-age variants and scripted checks can also be omitted.

    No check is granted or marked complete here.  Only an active, unchecked,
    non-excluded, non-ignored location whose own rule evaluates True on a
    refreshed COPY of UT's current state may be added to the in-logic list.
    Re-evaluating from the server-reconstructed world avoids inventing any
    alternative access logic or treating all checks in a reached area as free.
    """
    if (getattr(tracker_state, "state", None) is None
            or not active or not hasattr(tracker_state, "in_logic_locations")):
        return tracker_state

    from BaseClasses import LocationProgressType

    normal = set(tracker_state.in_logic_locations or ())
    glitched = set(getattr(tracker_state, "glitched_locations", ()) or ())
    ignored = set(ignored or ())
    logger = logging.getLogger("SOH_EXTREME")
    candidates = []
    seen_ids = set()
    try:
        locations = world.get_locations()
    except Exception:
        logger.exception("Cannot enumerate connected SOH-EXTREME locations for tracker reconciliation")
        return tracker_state

    for location in locations:
        check_id = getattr(location, "address", None)
        if type(check_id) is not int or check_id not in active or check_id in checked or check_id in seen_ids:
            continue
        seen_ids.add(check_id)
        if getattr(location, "player", world.player) != world.player:
            continue
        name = str(location.name)
        if (name in normal or name in glitched or name in ignored or check_id in ignored
                or getattr(location, "progress_type", None) == LocationProgressType.EXCLUDED):
            continue
        candidates.append((name, location))

    if not candidates:
        return tracker_state

    # The same invalidation is already used for UT's missing PoHs.  Every
    # additional location is tested on this one independent inventory copy.
    # Never modify the live UT state, its active age, or cached region graph.
    probe = tracker_state.state.copy()
    player = world.player
    if hasattr(probe, "_soh_extreme_invalidate"):
        probe._soh_extreme_invalidate(player)
    if hasattr(probe, "reachable_regions"):
        probe.reachable_regions[player] = set()
    if hasattr(probe, "blocked_connections"):
        probe.blocked_connections[player] = set()
    if hasattr(probe, "stale"):
        probe.stale[player] = True

    additions = []
    evaluation_errors = 0
    for name, location in candidates:
        try:
            if location.can_reach(probe):
                additions.append(name)
        except Exception:
            # A rule which cannot be evaluated is UNKNOWN, never reachable.
            evaluation_errors += 1
            if evaluation_errors <= 3:
                logger.exception("Cannot verify SOH-EXTREME tracker check %r", name)
    if evaluation_errors > 3:
        logger.warning("Tracker reconciliation had %d location rule errors (first three logged)", evaluation_errors)
    if not additions:
        return tracker_state

    additions.sort()
    logger.info("Universal Tracker reconciled %d active reachable location(s) absent from its own lists (out of %d candidates)",
                len(additions), len(candidates))
    current = tracker_state.in_logic_locations
    if isinstance(current, list):
        # Mutate only the returned display list, not the underlying inventory.
        current.extend(additions)
    elif hasattr(tracker_state, "_replace"):
        tracker_state = tracker_state._replace(in_logic_locations=list(current) + additions)
    else:
        try:
            tracker_state.in_logic_locations = list(current) + additions
        except (AttributeError, TypeError):
            logger.warning("UT returned immutable location results; cannot expose %d proven checks", len(additions))
    return tracker_state


def _restore_missing_freestanding_hearts(tracker_state, world, active, checked, ignored=()):
    """Compatibility alias: now verifies all omitted active locations."""
    return _restore_unlisted_reachable_checks(tracker_state, world, active, checked, ignored)


def install_slot_data_core(context):
    """Install a context-local UT Core adapter and preserve its callbacks.

    The original class, global UT settings, process arguments and other tracker
    contexts are untouched.  Installing an unsupported UT version fails clearly
    instead of falling back to local YAML generation.
    """
    original = context.tracker_core
    if getattr(original, "_soh_slot_data_bootstrap", False):
        return original
    if not callable(getattr(original, "TMain", None)):
        raise RuntimeError(
            "SOH-EXTREME requires a tracker engine with TrackerCore.TMain. "
            "Reinstall the self-contained SOH-EXTREME APWorld."
        )
    upstream = importlib.import_module(type(original).__module__)
    package = importlib.import_module(upstream.__package__)
    log_line = upstream.TrackerLogLine
    log_group = upstream.TrackerLogLineGroup
    deferred_mode = package.DeferredEntranceMode

    class SlotDataTrackerCore(type(original)):
        _soh_slot_data_bootstrap = True

        def _set_host_settings(self):
            # Never access player_files_path: its UserFolderPath validation can
            # open a picker or fail before UT gets to its temporary slot YAML.
            # The bundled UT world is imported at worker startup, after AP's
            # initial settings registration. Use the same safe defaults when
            # the optional UT settings group has not been registered.
            settings = getattr(package.TrackerWorld, "settings", {})

            def setting(name, default):
                try:
                    return settings[name]
                except (KeyError, AttributeError):
                    return default

            location_names = bool(setting("include_location_name", True))
            region_names = bool(setting("include_region_name", False))
            report = "Both" if location_names and region_names else "Location" if location_names else "Region"
            sorting = str(setting("sorting_method", "apworld")) if location_names else "region"
            try:
                deferred = deferred_mode(setting("enforce_deferred_entrances", "default"))
            except (ValueError, TypeError):
                deferred = deferred_mode.default
            priorities = dict(setting("sorting_priorities", {}) or {})
            if not priorities:
                priorities = dict(default=0, hinted=1, excluded=2, excluded_glitched=3,
                                  hinted_glitched=4, glitched=5, unconnected=6)
            normalized_priorities = {}
            for name, value in priorities.items():
                try:
                    normalized_priorities[name] = max(0, int(value))
                except (ValueError, TypeError):
                    # A malformed display preference must not prevent a valid
                    # connected seed from loading.
                    continue
            priorities = normalized_priorities
            priorities["error"] = -1
            highest = max(priorities.values())
            priorities.setdefault("other", highest + 1)
            priorities["ut_status"] = highest + 2
            for category in log_group:
                priorities.setdefault(category.value, priorities["other"])
            return (None, report, bool(setting("hide_excluded_locations", False)),
                    bool(setting("use_split_map_icons", True)), deferred,
                    bool(setting("display_glitched_logic", True)), priorities, sorting)

        def disconnect(self):
            super().disconnect()
            self.launch_multiworld = None
            self.locations_available = []
            self.glitched_locations = []
            self.gen_error = ""
            self._soh_waiting_for_slot = False

        def updateTracker(self):
            world = self.get_current_world()
            if world is None:
                # Preserve the waiting message or the specific slot-data error;
                # base UT otherwise replaces either with a missing-YAML message.
                return package.CurrentTrackerState.init_empty_state()
            result = super().updateTracker()
            return _restore_missing_freestanding_hearts(
                result, world,
                set(getattr(context, "server_locations", ()) or ()),
                set(getattr(context, "checked_locations", ()) or ()),
                getattr(self, "ignored_locations", ()),
            )

        def initalize_tracker_core(self, connected_cls, raw_slot_data):
            if not isinstance(raw_slot_data, Mapping) or not raw_slot_data:
                # The upstream interpreter calls dict(slot_data) before the
                # generator, so handle an absent/malformed snapshot here too.
                self.run_generator({})
                return
            return super().initalize_tracker_core(connected_cls, raw_slot_data)

        def run_generator(self, slot_data=None, override_yaml_path=None, super_override_yaml_path=None):
            # The path parameters are retained for UT's existing call contract.
            # Only the connected server's snapshot is a source of seed data.
            self.multiworld = None
            self.launch_multiworld = None
            self.player_folder_override = None
            self.locations_available = []
            self.glitched_locations = []
            self.location_alias_map = {}
            self.tracker_disabled = False
            self.gen_error = ""
            try:
                (_, self.output_format, self.hide_excluded, self.use_split, deferred,
                 self.enable_glitched_logic, self.sorting_priorities,
                 self.sorting_method) = self._set_host_settings()
                if self.enforce_deferred_connections is None:
                    self.enforce_deferred_connections = deferred

                if slot_data is None:
                    passthrough = self.re_gen_passthrough or {}
                    slot_data = passthrough.get(GAME)
                if slot_data is None:
                    self.player_id = None
                    self.set_page(log_line(
                        "Connect to your SOH-EXTREME slot to load its saved options and logic. No player YAML is needed.",
                        "", log_group.UT_STATUS))
                    if not getattr(self, "_soh_waiting_for_slot", False):
                        self.logger.info("SOH-EXTREME tracker is waiting for server slot data; player YAMLs are not used.")
                    self._soh_waiting_for_slot = True
                    return
                self._soh_waiting_for_slot = False
                if self.game != GAME or not self.slot_name:
                    raise ValueError("Connect to a named SOH-EXTREME slot before rebuilding tracker logic.")
                from worlds.AutoWorld import AutoWorldRegister
                world_type = AutoWorldRegister.world_types[GAME]
                args, seed, snapshot = _resolved_arguments(
                    world_type, slot_data, self.slot_name, getattr(context, "seed_name", None))
                snapshot["_soh_tracker_replay_only"] = bool(getattr(context, "_managed_nonce", None))
                self.re_gen_passthrough = {GAME: snapshot}
                self.player_id = 1
                if getattr(context, "_managed_nonce", None):
                    # This private worker builds a single large, long-lived
                    # graph synchronously. Avoid repeatedly scanning partially
                    # built rules. Leave standalone UT and generation alone.
                    import gc
                    thresholds = gc.get_threshold()
                    try:
                        if thresholds[0]:
                            gc.set_threshold(max(50000, thresholds[0]), *thresholds[1:])
                        multiworld = self.TMain(args, seed)
                    finally:
                        gc.set_threshold(*thresholds)
                else:
                    multiworld = self.TMain(args, seed)

                actual = {location.address for location in multiworld.get_locations(1)
                          if isinstance(location.address, int)}
                expected = set(snapshot["extreme_active_locations"])
                missing = sorted(expected - actual)
                extra = sorted(actual - expected)
                if missing:
                    # Can't label an absent source check in logic. Do not
                    # silently replace the server's manifest or invent checks.
                    raise ValueError(
                        "The connected seed contains checks not defined by this APWorld "
                        f"({len(missing)} missing, {len(extra)} new-only). "
                        "Install an APWorld that defines those checks."
                    )
                if extra:
                    # The newer APWorld may define checks that did not exist in
                    # the connected seed. Never display/send those locations.
                    # The mirror intersects UT's evaluated rows with the
                    # server's exact active location set below.
                    self.logger.warning(
                        "SOH-EXTREME compatibility: ignoring %d newer check(s) "
                        "not present in this seed's server manifest.", len(extra))
                # Same cleanup as UT's ordinary generator: AP delivers numeric
                # starting items through ReceivedItems; native events stay local.
                multiworld.precollected_items = {
                    player: [item for item in items if item.code is None]
                    for player, items in multiworld.precollected_items.items()
                }
                self.multiworld = multiworld
                self.logger.info("SOH-EXTREME tracker loaded %d checks from server slot data without player YAMLs.",
                                 len(expected))
            except Exception as exc:
                self.multiworld = None
                self.player_id = None
                self.tracker_disabled = True
                self.gen_error = traceback.format_exc()
                message = getattr(exc, "message", None) or str(exc) or type(exc).__name__
                self.logger.error("SOH-EXTREME tracker could not rebuild the connected seed: %s", self.gen_error)
                # Report the real slot/version error; do not inherit UT's generic
                # advice to install a YAML after slot-only generation fails.
                self.set_page(log_line("SOH-EXTREME tracker could not load this seed: " + message,
                                       "", log_group.UT_ERROR))

    core = object.__new__(SlotDataTrackerCore)
    core.__dict__.update(original.__dict__)
    # Upstream exposes process-wide caches.  This context always builds from its
    # current snapshot and must never reuse another connection's mutable world.
    core.cached_multiworlds = []
    core.cached_slot_data = []
    # These defaults also make errors during settings loading displayable before
    # the first successful generator call; base UT initializes them in GMain.
    core.sorting_priorities = {category.value: 0 for category in log_group}
    core.sorting_priorities["error"] = -1
    core.sorting_method = "apworld"
    core.output_format = "Location"
    core.hide_excluded = False
    core.use_split = True
    context.tracker_core = core
    return core
