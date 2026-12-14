"""Run the reachability hot paths without requiring the Archipelago launcher."""
from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace as NS
import unittest

WORLD = Path(__file__).resolve().parents[1]


def methods(path, cls, names, **scope):
    tree = ast.parse((WORLD / path).read_text(encoding="utf8"))
    body = next(k.body for k in tree.body if isinstance(k, ast.ClassDef) and k.name == cls)
    funcs = [k for k in body if isinstance(k, ast.FunctionDef) and k.name in names]
    assert len(funcs) == len(names)
    exec(compile(ast.Module(body=funcs, type_ignores=[]), path, 'exec'), scope)
    return type(cls, (), {k: scope[k] for k in names})


AGES = NS(CHILD='child', ADULT='adult', null=None)
Loc = methods('_vendor_oot_soh/Locations.py', 'SohLocation', ['can_reach'], Ages=AGES)
Region = methods('_vendor_oot_soh/Regions.py', 'SohRegion', ['can_reach'], Ages=AGES)
State = methods('__init__.py', 'SohExtremeLogicState',
                ['init_mixin', 'copy_mixin', '_soh_extreme_refresh_external_unlocks',
                 '_soh_extreme_invalidate'], Ages=AGES)


class GenerationPerformanceTests(unittest.TestCase):
    def state(self, slotlock=False):
        worlds = {1: NS(game='SOH-EXTREME', player_name='Test', options=NS(starting_hearts=NS(value=3)))}
        if slotlock:
            worlds[2] = NS(game='SlotLock', player=2, slots_to_lock=['Test'])
        mw = NS(worlds=worlds, get_game_players=lambda g: (1,), get_game_groups=lambda g: ())
        state = State()
        state.multiworld = mw
        state.init_mixin(mw)
        return state

    def test_age_query_stops_only_on_success(self):
        for allowed, expected in [(set(), ['child', 'adult']), ({'child'}, ['child']),
                                  ({'adult'}, ['child', 'adult']), ({'child','adult'}, ['child'])]:
            calls = []
            loc = Loc()
            def query(state, age):
                calls.append(age)
                return age in allowed
            loc.can_reach_as_age = query
            self.assertEqual(loc.can_reach(None), bool(allowed))
            self.assertEqual(calls, expected)

    def test_no_foreign_scan_without_slotlock(self):
        state = self.state()
        region = Region()
        region.player = 1
        state._soh_extreme_stale[1] = False
        state._soh_extreme_child_reachable_regions[1].add(region)
        state._soh_extreme_refresh_external_unlocks = lambda _: self.fail('unneeded scan')
        self.assertTrue(region.can_reach(state))
        state._soh_extreme_age[1] = AGES.ADULT
        self.assertFalse(region.can_reach(state))

    def test_slotlock_grant_and_loss_on_copied_state(self):
        original = self.state(True)
        state = original.copy_mixin(self.state(True))
        region = Region()
        region.player = 1
        unlocked = False
        def has(name, owner):
            self.assertEqual((name, owner), ('Unlock Test', 2))
            return unlocked
        state.has = has
        def rebuild(player):
            state._soh_extreme_stale[player] = False
            if unlocked:
                state._soh_extreme_adult_reachable_regions[player].add(region)
        state._soh_extreme_update_age_reachable_regions = rebuild
        self.assertFalse(region.can_reach(state))
        unlocked = True
        self.assertTrue(region.can_reach(state))
        unlocked = False
        self.assertFalse(region.can_reach(state))
        self.assertTrue(original._soh_extreme_stale[1])
