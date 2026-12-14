"""Run the direct in-game evaluator against a small AP inventory and room fixture."""
from __future__ import annotations
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace as NS, ModuleType
from typing import NamedTuple
import unittest
from unittest.mock import patch

WORLD = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location('finder_fixture.'+name, WORLD/(name+'.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Receipt(NamedTuple):
    item: int
    player: int = 2
    flags: int = 1
    location: int = 500


class State:
    def __init__(self, mw):
        self.inventory = set()
        self.mw = mw

    def collect(self, item, prevent_sweep):
        assert prevent_sweep
        self.inventory.add(item.name)

    def sweep_for_advancements(self, locations):
        assert locations == ('local event',)
        if self.mw._extreme_live_shields:
            self.inventory.add("shield")


class NativeFinderTests(unittest.TestCase):
    def setUp(self):
        package = ModuleType('finder_fixture')
        package.__path__ = [str(WORLD)]
        modules = {
            'finder_fixture': package,
            'finder_fixture.NpcSpeech': NS(display_region=lambda loc: 'Temple'),
            'finder_fixture._vendor_oot_soh.Enums': NS(Ages=NS(CHILD=1, ADULT=2)),
            'BaseClasses': NS(CollectionState=State, ItemClassification=int),
            'CommonClient': NS(CommonContext=type("Context", (), {"tags": {"AP"}})),
        }
        scope = patch.dict(sys.modules, modules)
        scope.start()
        self.addCleanup(scope.stop)
        self.module = load('NativeFinder')
        self.finder = self.module.NativeFinder()
        w = NS(item_id_to_name={1:'effect', 2:'song'}, _extreme_live_shields=0, _extreme_live_time=0,
               _extreme_live_clock=0, _extreme_live_time_flags=0, _extreme_live_ammo=0,
               create_item=lambda name: NS(name=name, classification=0))
        w.multiworld = w
        self.finder.world = w
        self.finder.events = ('local event',)
        self.finder.locations = {
            10: NS(name='Behind door', can_reach_as_age=lambda s,a: 'effect' in s.inventory),
            11: NS(name='Song spot', can_reach_as_age=lambda s,a: a == 1 and 'song' in s.inventory),
            12: NS(name='Shield route', can_reach_as_age=lambda s,a: a == 2 and 'shield' in s.inventory),
        }

    def evaluate(self, item, checked=()):
        result = self.finder.evaluate([Receipt(item)], 1, {10, 11, 12, 13}, set(checked))
        return {r['id']:(r['state'],r['name']) for r in result.rows}

    def test_action_and_effect_have_independent_rules(self):
        rows = self.evaluate(1)
        self.assertEqual(rows[10], (1, 'Behind door [Any age]'))
        self.assertEqual(rows[11][0], 4)
        self.assertEqual(rows[13][0], 3)
        # An equal-length receipt replay can change the inventory.
        rows = self.evaluate(2)
        self.assertEqual(rows[10][0], 4)
        self.assertEqual(rows[11], (1, 'Song spot [Child]'))
        self.assertNotIn(11, self.evaluate(2, (11,)))

    def test_live_equipment_loss_retracts_event(self):
        self.finder.world._extreme_live_shields = 1
        self.assertEqual(self.evaluate(1)[12], (1, 'Shield route [Adult]'))
        self.finder.world._extreme_live_shields = 0
        self.assertEqual(self.evaluate(1)[12][0], 4)
        with self.assertRaises(ValueError):
            self.evaluate(99)
        self.finder.disconnect()
        self.assertIsNone(self.finder.result)

    def test_only_granted_items_enter_inventory(self):
        cls = self.module.native_context_class()
        ctx = object.__new__(cls)
        ctx.tracker_core = self.finder
        ctx.items_received = [Receipt(1), Receipt(2)]
        ctx.applied_count = 1
        ctx.slot = 1
        ctx.server_locations = {10, 11}
        ctx.checked_locations = set()
        self.assertEqual(ctx.updateTracker().state.inventory, {'effect'})
        ctx.applied_count = 3
        self.assertIsNone(ctx.updateTracker())

    def test_private_replay_only_publishes_for_the_current_connection(self):
        import asyncio
        from unittest.mock import Mock

        async def check():
            ctx = object.__new__(self.module.native_context_class())
            ctx.tracker_core = self.finder
            ctx._mirror_subscription = ("nonce", 17)
            ctx.updateTracker = Mock()
            ready = self.module.NativeFinder()
            with patch.object(self.module, "_build_finder", return_value=ready):
                ctx.watcher_task = None
                await ctx._prepare_finder()
                self.assertIs(ctx.tracker_core, self.finder)
                ctx.updateTracker.assert_not_called()
                ctx.watcher_task = asyncio.create_task(ctx._prepare_finder())
                await ctx.watcher_task
                self.assertIs(ctx.tracker_core, ready)
                self.assertIsNone(ctx.watcher_task)
                ctx.updateTracker.assert_called_once_with()

        asyncio.run(check())

    def test_builtin_entry_rejects_ut_bootstrap(self):
        worker = load('TrackerWorker')
        for config in ({}, {'native': False}):
            with patch.object(worker, 'read_config', return_value=config):
                with self.assertRaises(SystemExit) as ex:
                    worker.launch_native('--game-owned', '--nogui')
                self.assertEqual(ex.exception.code, 20)

    def test_builtin_launch_is_native_only(self):
        worker = load('TrackerWorker')
        with patch.object(worker, 'run_worker') as run:
            worker.launch_native('--game-owned', '--nogui')
            run.assert_called_once_with('--game-owned', '--nogui', native_only=True)

    def test_bootstrap_compatibility(self):
        worker = load('TrackerWorker')
        old = dict(server="127.0.0.1:38281", slot_name='Test', password='', slot=1, nonce='a'*32)
        for config in (old, dict(old, native=True)):
            self.assertEqual(worker.parse_config(json.dumps(config).encode()), config)
        with self.assertRaises(ValueError):
            worker.parse_config(json.dumps(dict(old,native='1')).encode())


if __name__ == '__main__':
    unittest.main()
