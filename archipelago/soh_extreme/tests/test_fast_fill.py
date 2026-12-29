"""Batch placement must honour access, item rules, and the AP fallback."""
import random
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

try:
    from BaseClasses import LocationProgressType as Type
    from worlds.soh_extreme.FrontierFill import _batch_progression
except ModuleNotFoundError as exc:
    if exc.name not in ('BaseClasses', 'worlds', 'worlds.soh_extreme'):
        raise
    raise unittest.SkipTest('Run with the SOH-EXTREME Archipelago world installed') from exc


class Slot:
    def __init__(self, index, kind=Type.DEFAULT):
        self.index = index
        self.item = None
        self.progress_type = kind

    def can_reach(self, state):
        return self.index != 0

    def can_fill(self, state, item, check_access):
        # The batch must have withheld this specific item, not just another
        # instance of an item with the same name.
        assert id(item) not in state.assumed
        return self.index != 1 and self.can_reach(state)


class TestFastFill(unittest.TestCase):
    def setUp(self):
        self.items = [NS(name='Small Key', location=None) for _ in range(160)]
        self.locs = [Slot(i) for i in range(200)]
        self.locs[2].progress_type = Type.EXCLUDED
        self.initial = [id(i) for i in self.items]
        self.placements = 0

        def push(loc, item, collect):
            self.assertFalse(collect)
            self.assertIsNone(loc.item)
            self.assertIsNone(item.location)
            item.location, loc.item = loc, item
            self.placements += 1

        self.mw = NS(players=1, groups={}, state=object(), push_item=push)
        self.world = NS(multiworld=self.mw, random=random.Random(11),
                        options=NS(accessibility=NS(current_key='full')))

    def sweep(self, state, assumed=()):
        return NS(assumed=set(map(id, assumed)),
                  advancements={loc for loc in self.locs if loc.item is not None})

    def test_respects_access_rules_and_distinct_instances(self):
        original = self.locs.copy()
        with patch('Fill.sweep_from_pool', self.sweep):
            self.assertTrue(_batch_progression(self.world, self.items, self.locs))
        self.assertEqual(self.items, [])
        self.assertTrue(all(loc.item is None for loc in original[:3]))
        self.assertCountEqual(self.initial, [id(loc.item) for loc in original if loc.item])
        self.assertEqual(self.locs, [loc for loc in original if not loc.item])

    def test_failed_replay_restores_both_lists_and_pointers(self):
        def fail_replay(state, assumed=()):
            result = self.sweep(state, assumed)
            result.advancements.clear()
            return result
        original = self.locs.copy()
        with patch('Fill.sweep_from_pool', fail_replay):
            self.assertFalse(_batch_progression(self.world, self.items, self.locs))
        self.assertGreater(self.placements, 0)
        self.assertEqual(self.initial, [id(i) for i in self.items])
        self.assertEqual(original, self.locs)
        self.assertTrue(all(i.location is None for i in self.items))
        self.assertTrue(all(l.item is None for l in self.locs))

    def test_multiworld_and_priority_use_core(self):
        self.mw.players = 2
        self.assertFalse(_batch_progression(self.world, self.items, self.locs))
        self.mw.players = 1
        self.locs[3].progress_type = Type.PRIORITY
        self.assertFalse(_batch_progression(self.world, self.items, self.locs))
        self.assertEqual(self.placements, 0)
