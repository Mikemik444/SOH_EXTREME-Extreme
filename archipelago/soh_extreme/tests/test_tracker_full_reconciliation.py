"""Executable AP-only tests for completeness of the game-owned UT list.

These mocks test tracker state isolation and manifest-filtering semantics, not
full Archipelago entrance generation or the actual native player movement.
"""
from __future__ import annotations

from collections import namedtuple
import types
import importlib.util
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
import time
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "TrackerBootstrap.py"
_spec = importlib.util.spec_from_file_location("soh_tracker_reconciliation_tested", SOURCE)
bootstrap = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bootstrap)


class FakeState:
    def __init__(self, *, age="child", inventory=(), allow_cross_age=True):
        self.age = age
        self.inventory = dict(inventory)
        self.allow_cross_age = allow_cross_age
        self.reachable_regions = {1: {"stale-region"}}
        self.blocked_connections = {1: {"stale-block"}}
        self.stale = {1: False}
        self.invalidated = False

    def copy(self):
        # The real CollectionState also copies item ownership and age context.
        result = FakeState(age=self.age, inventory=self.inventory.items(),
                           allow_cross_age=self.allow_cross_age)
        result.reachable_regions = {p: set(v) for p, v in self.reachable_regions.items()}
        result.blocked_connections = {p: set(v) for p, v in self.blocked_connections.items()}
        result.stale = dict(self.stale)
        return result

    def _soh_extreme_invalidate(self, player):
        assert player == 1
        self.invalidated = True

    def count(self, item):
        return self.inventory.get(item, 0)


class Location:
    def __init__(self, address, name, rule, *, excluded=False, player=1):
        self.address, self.name, self.rule = address, name, rule
        self.progress_type = "EXCLUDED" if excluded else "NORMAL"
        self.player = player
        self.probe_samples = []

    def can_reach(self, state):
        self.probe_samples.append(state)
        return self.rule(state)


class World:
    player = 1

    def __init__(self, locations):
        self.locations = locations

    def get_locations(self):
        return self.locations


def restore(world, state, *, active=None, checked=(), ignored=(), normal=(), glitched=()):
    present = {loc.address for loc in world.get_locations() if type(loc.address) is int}
    if active is None:
        active = present
    returned = SimpleNamespace(state=state, in_logic_locations=list(normal),
                               glitched_locations=list(glitched))
    with patch.dict(sys.modules, {"BaseClasses": SimpleNamespace(
            LocationProgressType=SimpleNamespace(EXCLUDED="EXCLUDED"))}):
        result = bootstrap._restore_missing_freestanding_hearts(
            returned, world, set(active), set(checked), set(ignored))
    return result


class TrackerReconciliationTests(unittest.TestCase):
    def test_reconciles_all_kinds_not_just_pieces_of_heart(self):
        locations = [Location(100 + i, f"Check {i}", lambda state: True)
                     for i in range(8)]
        result = restore(World(locations), FakeState(), normal=("Check 1",))
        self.assertEqual(set(result.in_logic_locations), {loc.name for loc in locations})
        self.assertEqual(len(result.in_logic_locations), 8)

    def test_never_uses_area_access_as_check_access(self):
        world = World([Location(1, "Physical block", lambda state: False),
                       Location(2, "Reachable object", lambda state: True)])
        result = restore(world, FakeState())
        self.assertEqual(result.in_logic_locations, ["Reachable object"])

    def test_manifest_checked_excluded_ignored_and_glitched_are_respected(self):
        locations = [
            Location(1, "Active", lambda state: True),
            Location(2, "Checked", lambda state: True),
            Location(3, "Ignored by name", lambda state: True),
            Location(4, "Ignored by ID", lambda state: True),
            Location(5, "Excluded", lambda state: True, excluded=True),
            Location(6, "Glitched", lambda state: True),
            Location(7, "Not in seed", lambda state: True),
            Location(8, "Other player", lambda state: True, player=2),
        ]
        result = restore(World(locations), FakeState(), active=set(range(1,9)) - {7},
                         checked={2}, ignored={"Ignored by name",4},
                         glitched={"Glitched"})
        self.assertEqual(result.in_logic_locations, ["Active"])

    def test_age_equipment_swim_and_climb_matrix(self):
        # Exhaustively verify the reconciliation adds only rules that return
        # reachable for a 192-state user-inventory/option combination matrix.
        total = 0
        for age, boots, swim, cross, climb, enabled, silver in product(
                ("child", "adult"), (0,1), (0,1), (0,1,2), (0,1), (0,1), (0,1)):
            inventory = {"Iron Boots":boots, "Swim":swim,
                         "Progressive Cross-Age Equipment":cross,
                         "Climb":climb, "Silver Scale":silver}
            state = FakeState(age=age, inventory=inventory.items(), allow_cross_age=bool(enabled))
            usable_boots = bool(boots and swim and (
                age == "adult" or (enabled and cross >= 1)))
            expected = {
                "Underwater shortcut": bool(swim and (silver or usable_boots)),
                "Climbing ledge": bool(climb),
                "Child-only check": age == "child",
                "Adult-only check": age == "adult",
            }
            locations = [
                Location(1, "Underwater shortcut", lambda s: bool(s.count("Swim") and (
                    s.count("Silver Scale") or (s.count("Iron Boots") and
                    (s.age == "adult" or (s.allow_cross_age and
                     s.count("Progressive Cross-Age Equipment") >= 1)))))),
                Location(2, "Climbing ledge", lambda s: bool(s.count("Climb"))),
                Location(3, "Child-only check", lambda s: s.age == "child"),
                Location(4, "Adult-only check", lambda s: s.age == "adult"),
            ]
            result = restore(World(locations), state)
            self.assertEqual(set(result.in_logic_locations),
                             {name for name, value in expected.items() if value},
                             (age, boots, swim, cross, climb, enabled, silver))
            total += len(locations)
        self.assertEqual(total, 768)

    def test_reconciliation_never_mutates_ut_live_state(self):
        original = FakeState(age="child", inventory=[("Climb",1)])
        loc = Location(21, "Climbing ledge", lambda state: (
            state.invalidated and state.count("Climb") > 0 and
            state.stale[1] and not state.reachable_regions[1] and
            not state.blocked_connections[1]))
        result = restore(World([loc]), original)
        self.assertEqual(result.in_logic_locations, ["Climbing ledge"])
        self.assertFalse(original.invalidated)
        self.assertEqual(original.reachable_regions[1], {"stale-region"})
        self.assertEqual(original.blocked_connections[1], {"stale-block"})
        self.assertTrue(loc.probe_samples and loc.probe_samples[0] is not original)

    def test_failing_rule_does_not_promote_a_check(self):
        def broken(_): raise RuntimeError("unresolved rule")
        result = restore(World([Location(1, "Broken", broken),
                                Location(2, "Good", lambda _: True)]), FakeState())
        self.assertEqual(result.in_logic_locations, ["Good"])

    def test_idempotence(self):
        loc = Location(1, "Once", lambda _: True)
        result = restore(World([loc]), FakeState())
        again = restore(World([loc]), FakeState(), normal=result.in_logic_locations)
        self.assertEqual(again.in_logic_locations, ["Once"])

    def test_namedtuple_result_shape(self):
        State = namedtuple("State", "state in_logic_locations glitched_locations")
        with patch.dict(sys.modules, {"BaseClasses": SimpleNamespace(
                LocationProgressType=SimpleNamespace(EXCLUDED="EXCLUDED"))}):
            result = bootstrap._restore_missing_freestanding_hearts(
                State(FakeState(), ("Old",), []), World([
                    Location(1,"New",lambda _: True)]), {1}, set())
        self.assertEqual(result.in_logic_locations, ["Old", "New"])

    def test_game_snapshot_promotes_only_proven_checks(self):
        """The native mirror reports reachable=1 and proven blocked=4, by ID."""
        parent = SimpleNamespace(name="Lost Woods")
        allowed = Location(1, "Underwater rupee", lambda st: bool(st.count("Swim")))
        blocked = Location(2, "Behind barred door", lambda st: False)
        allowed.parent_region = blocked.parent_region = parent
        world = World([allowed, blocked])
        world.get_location = lambda name: next(x for x in world.locations if x.name == name)
        world.location_name_to_id = {x.name: x.address for x in world.locations}
        world._scene_transition_entries = ()
        tracker = restore(world, FakeState(inventory=[("Swim",1)]))
        core = SimpleNamespace(enable_glitched_logic=False, location_alias_map={})

        # Import the transport with a stand-in for a package that normally
        # requires the full Archipelago runtime; only display_region is used.
        package = types.ModuleType("soh_extreme")
        package.__path__ = [str(SOURCE.parent)]
        with patch.dict(sys.modules, {
            "soh_extreme": package,
            "soh_extreme.NpcSpeech": types.SimpleNamespace(display_region=lambda loc: loc.parent_region.name),
        }):
            path = SOURCE.with_name("TrackerMirror.py")
            spec = importlib.util.spec_from_file_location("soh_extreme.TrackerMirror", path)
            mirror = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mirror)
            rows = mirror.snapshot_rows(core, tracker, world, {1,2}, set())
        self.assertEqual({row['id']:row['state'] for row in rows}, {1:1,2:4})

    def test_mirror_respects_server_manifest_after_reconciliation(self):
        """The tracker cannot revive checks absent from the connected seed."""
        parent = SimpleNamespace(name="Lost Woods")
        locations = [Location(10,"Seed check",lambda _:True),
                     Location(11,"Newer APWorld check",lambda _:True)]
        for loc in locations: loc.parent_region = parent
        world = World(locations)
        world.get_location=lambda name: next(x for x in locations if x.name == name)
        world.location_name_to_id={x.name:x.address for x in locations}
        world._scene_transition_entries=()
        tracker = restore(world, FakeState(), active={10})
        self.assertEqual(tracker.in_logic_locations,["Seed check"])

    def test_large_manifest_bounded_and_deduplicated(self):
        locs = [Location(i+1,f"Check {i+1}",lambda s: True) for i in range(4750)]
        start = time.monotonic()
        result = restore(World(locs),FakeState())
        self.assertEqual(len(result.in_logic_locations), 4750)
        self.assertEqual(len(set(result.in_logic_locations)), 4750)
        # This measures ONLY the selection/reconciliation overhead under fake
        # rules; it is not an in-game performance promise.
        self.assertLess(time.monotonic()-start, 5.0)


if __name__ == "__main__":
    unittest.main()
