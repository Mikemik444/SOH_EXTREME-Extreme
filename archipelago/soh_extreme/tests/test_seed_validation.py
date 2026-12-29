"""Regression cases for finished seeds, independent of an installed AP server."""
from __future__ import annotations

from collections import namedtuple
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

Receipt = namedtuple('Receipt', 'item location player flags')
GAME = 'SOH-EXTREME'
# Separate numeric identifiers for ordinary gear and world-specific souls.
GEAR, LIGHT_BOULDER, DARK_BOULDER, GOAL = range(1, 5)


class Check:
    def __init__(self, need):
        self.need = set(need)

    def can_reach(self, state):
        return self.need <= state


class Finder:
    def connect(self, data, name, seed, active):
        self.locations = {key: Check(rule) for key, rule in data['rules'].items() if key in active}
        self.world = NS(options=NS(accessibility=NS(current_key=data['mode'])),
                        multiworld=NS(has_beaten_game=lambda state, player: GOAL in state))

    def receipt_state(self, receipts, slot):
        return {r.item for r in receipts}

    def apply_receipts(self, state, receipts, slot):
        state.update(r.item for r in receipts)


def load_validator():
    path = Path(__file__).resolve().parents[1] / 'SeedValidation.py'
    spec = spec_from_file_location('guard_fixture.SeedValidation', path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SeedGuardTest(unittest.TestCase):
    def setUp(self):
        deps = patch.dict(sys.modules, {
            'BaseClasses': NS(CollectionState=object, ItemClassification=NS(progression=1)),
            'Fill': NS(FillError=ValueError),
            'NetUtils': NS(NetworkItem=Receipt),
            'guard_fixture.NativeFinder': NS(NativeFinder=Finder),
            'guard_fixture.TrackerBootstrap': NS(GAME=GAME),
        })
        deps.start()
        self.addCleanup(deps.stop)
        self.guard = load_validator()
        self.data = dict(extreme_active_locations=[981, 982, 983, 984], mode='full',
                         rules={981: [GEAR], 982: [LIGHT_BOULDER], 983: [DARK_BOULDER], 984: [GOAL]})
        self.table = {981: (LIGHT_BOULDER, 1, 1), 982: (DARK_BOULDER, 1, 1),
                      983: (GOAL, 1, 1), 984: (50, 1, 0)}
        self.md = dict(slot_info={1: NS(game=GAME, name='Link')}, slot_data={1: self.data},
                       locations={1: self.table}, precollected_items={1: [GEAR]},
                       connect_names={'Link': (0, 1)}, seed_name='test')

    def test_replay_and_resume(self):
        self.assertEqual(self.guard.validate_archive(self.md), 3)
        save = dict(connect_names=self.md['connect_names'], location_checks={(0, 1): {981}},
                    received_items={(0, 1, True): [Receipt(LIGHT_BOULDER, 981, 1, 1)]})
        self.assertEqual(self.guard.validate_archive(self.md, save), 2)
        save['received_items'][0, 1, True] = []
        with self.assertRaisesRegex(ValueError, 'Missing receipts'):
            self.guard.validate_archive(self.md, save)
        save['received_items'][0, 1, True] = [Receipt(DARK_BOULDER, 981, 1, 1)]
        with self.assertRaisesRegex(ValueError, 'does not match'):
            self.guard.validate_archive(self.md, save)

    def test_new_route_requirement_strands_old_placement(self):
        # Tightening a rule can put a region's required soul behind itself.
        self.data['rules'][981].append(LIGHT_BOULDER)
        self.md['precollected_items'][1].append(DARK_BOULDER)
        self.data['rules'][983].append(LIGHT_BOULDER)
        with self.assertRaisesRegex(ValueError, 'Goal reached=False'):
            self.guard.validate_archive(self.md)

    def test_foreign_light_soul_does_not_open_dark_route(self):
        self.table[982] = (LIGHT_BOULDER, 1, 1)
        self.data['mode'] = 'minimal'
        with self.assertRaisesRegex(ValueError, 'Goal reached=False'):
            self.guard.validate_archive(self.md)

    def test_goal_alone_is_insufficient_for_full(self):
        self.data['rules'][984] = [100]
        with self.assertRaisesRegex(ValueError, 'Goal reached=True, blocked checks=1'):
            self.guard.validate_archive(self.md)
        self.data['mode'] = 'minimal'
        self.assertEqual(self.guard.validate_archive(self.md), 3)

    def test_no_goal_even_if_every_location_is_reachable(self):
        self.table[983] = (50, 1, 0)
        self.data['rules'][984] = []
        with self.assertRaisesRegex(ValueError, 'Goal reached=False, blocked checks=0'):
            self.guard.validate_archive(self.md)

    def test_incomplete_graph_and_duplicate_ids_are_errors(self):
        del self.data['rules'][984]
        with self.assertRaisesRegex(ValueError, 'tracker lacks'):
            self.guard.validate_archive(self.md)
        self.data['extreme_active_locations'].append(981)
        with self.assertRaisesRegex(ValueError, 'active check list'):
            self.guard.validate_archive(self.md)

    def test_stale_events_cannot_survive_final_reconnect(self):
        apply = Finder.apply_receipts

        def broken_increment(finder, state, receipts, slot):
            state.add(DARK_BOULDER)
            apply(finder, state, receipts, slot)
        self.table[982] = (LIGHT_BOULDER, 1, 1)
        with patch.object(Finder, 'apply_receipts', broken_increment), \
                self.assertRaisesRegex(ValueError, 'blocked checks=1'):
            self.guard.validate_archive(self.md)

    def test_validation_is_mandatory_before_slot_data_is_published(self):
        world = NS(game=GAME, using_ut=False, options=NS(true_no_logic=NS(value=0)),
                   fill_slot_data=lambda: self.data)
        locations = [NS(address=k, item=NS(code=i, player=p, flags=f))
                     for k, (i, p, f) in self.table.items()]
        mw = NS(player_ids=[1], worlds={1: world}, groups={}, player_name={1: "Link"},
                seed_name="test", get_locations=lambda _: locations,
                precollected_items={1: [NS(code=GEAR)]})
        self.data['rules'][981].append(LIGHT_BOULDER)
        with self.assertRaisesRegex(ValueError, 'Goal reached=False'):
            self.guard.validate_final_seed(mw, GAME)
        self.assertFalse(hasattr(world, '_verified_slot_data'))
        self.data['rules'][981].remove(LIGHT_BOULDER)
        self.guard.validate_final_seed(mw, GAME)
        self.assertIs(world._verified_slot_data, self.data)

    def test_no_logic_and_fake_generations_are_exempt(self):
        world = NS(game=GAME, using_ut=False, options=NS(true_no_logic=NS(value=1)))
        self.guard.validate_final_seed(NS(player_ids=[1], worlds={1: world}), GAME)
        self.guard.validate_final_seed(NS(generation_is_fake=True), GAME)

    def test_cannot_use_solo_shortcut_for_foreign_placements(self):
        self.table[981] = (LIGHT_BOULDER, 2, 1)
        with self.assertRaisesRegex(ValueError, 'remote item'):
            self.guard.validate_archive(self.md)


if __name__ == '__main__':
    unittest.main()
