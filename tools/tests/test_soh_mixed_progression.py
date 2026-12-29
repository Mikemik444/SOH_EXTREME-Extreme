"""Regression checks for SOH-EXTREME's shared progression stage."""
import random
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

from BaseClasses import LocationProgressType as Kind
from worlds.soh_extreme.FrontierFill import mixed_progression


class Slot:
    locked = False
    progress_type = Kind.DEFAULT
    item = None

    def __init__(self, player):
        self.player = player

    def can_reach(self, state):
        return True

    def can_fill(self, state, item, check_access):
        # All rewards must cross players and be withheld from this sweep.
        assert id(item) not in state.assumed
        return item.player != self.player


class TestMixedProgression(unittest.TestCase):
    def setUp(self):
        self.slots = [Slot(i % 2 + 1) for i in range(400)]
        self.locations = self.slots.copy()
        self.items = [NS(player=i % 2 + 1, location=None) for i in range(300)]
        self.original = list(map(id, self.items))
        opts = NS(accessibility=NS(current_key="full"))
        self.rng = random.Random(53)
        self.before = self.rng.getstate()
        self.mw = NS(players=2, groups={}, state=object(), player_ids=(1, 2),
                     worlds={1: NS(game="SOH-EXTREME", options=opts, random=self.rng),
                             2: NS(game="Other", options=opts)}, push_item=self.push)
        self.mw.worlds[1].multiworld = self.mw
        self.count = 0

    def push(self, loc, item, collect):
        self.assertFalse(collect)
        self.assertIsNone(item.location)
        self.assertIsNone(loc.item)
        loc.item, item.location = item, loc
        self.count += 1

    def sweep(self, state, assumed=()):
        return NS(assumed=set(map(id, assumed)),
                  advancements={l for l in self.slots if l.item is not None})

    def test_shared_pool_obeys_restrictions(self):
        self.slots[0].progress_type = Kind.EXCLUDED
        with patch("Fill.sweep_from_pool", self.sweep):
            mixed_progression(self.mw, self.items, self.locations)
        self.assertFalse(self.items)
        self.assertEqual(self.count, 300)
        self.assertIsNone(self.slots[0].item)
        self.assertCountEqual(self.original, [id(l.item) for l in self.slots if l.item])
        self.assertTrue(all(l.item.location is l and l.item.player != l.player
                            for l in self.slots if l.item))
        self.assertEqual(self.locations, [l for l in self.slots if not l.item])

    def test_failed_replay_restores_core_inputs(self):
        def fail(state, assumed=()):
            self.rng.random()
            result = self.sweep(state, assumed)
            result.advancements.clear()
            return result

        with patch("Fill.sweep_from_pool", fail):
            mixed_progression(self.mw, self.items, self.locations)
        self.assertEqual(self.count, 300)
        self.assertEqual(self.before, self.rng.getstate())
        self.assertEqual(self.original, list(map(id, self.items)))
        self.assertEqual(self.locations, self.slots)
        self.assertTrue(all(l.item is None for l in self.slots))
        self.assertTrue(all(i.location is None for i in self.items))

    def test_incompatible_settings_leave_core_in_control(self):
        with patch("Fill.sweep_from_pool") as sweep:
            self.mw.groups = {3: {}}
            mixed_progression(self.mw, self.items, self.locations)
            self.mw.groups = {}
            self.slots[1].progress_type = Kind.PRIORITY
            mixed_progression(self.mw, self.items, self.locations)
            self.slots[1].progress_type = Kind.DEFAULT
            self.mw.worlds[1].options.accessibility.current_key = "minimal"
            mixed_progression(self.mw, self.items, self.locations)
            sweep.assert_not_called()
        self.assertEqual(self.count, 0)
