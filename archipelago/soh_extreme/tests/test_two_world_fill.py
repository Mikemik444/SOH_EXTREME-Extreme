"""Exercise two-world stalls using actual Archipelago collection and location rules."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

try:
    from BaseClasses import (CollectionState, Item, ItemClassification, Location,
                             LocationProgressType, MultiWorld, Region)
    from worlds.AutoWorld import World
    from worlds.soh_extreme.FrontierFill import _spread_progression
except ModuleNotFoundError as exc:
    if exc.name not in ('BaseClasses', 'worlds', 'worlds.soh_extreme'):
        raise
    raise unittest.SkipTest('Run with the SOH-EXTREME Archipelago world installed') from exc


class TestTwoWorldFill(unittest.TestCase):
    def setUp(self):
        mw = self.mw = MultiWorld(1)
        mw.set_seed(17)
        mw.player_name = {1: 'Player'}
        mw.game = {1: 'Test'}
        mw.worlds[1] = World(mw, 1)
        mw.worlds[1].game = mw.game[1]
        menu = Region('Menu', 1, mw)
        mw.regions.append(menu)
        self.slots = [Location(1, str(i), i, menu) for i in range(8)]
        menu.locations.extend(self.slots)
        for loc in self.slots[:2]:
            loc.access_rule = lambda state: state.has('Light Medallion', 1)
            loc.item_rule = lambda item: item.name != 'Light Medallion'
        for loc in self.slots[2:4]:
            loc.access_rule = lambda state: state.has('Small Key', 1, 2)
        self.slots[4].progress_type = LocationProgressType.EXCLUDED
        self.slots[5].item_rule = lambda item: False

        # Keep the sample deterministic. Light starts behind a two-key gate,
        # with both keys initially trapped in the Dark World.
        self.items = [Item(name, ItemClassification.progression, i, 1)
                      for i, name in enumerate(('Dark Flag', 'Light Medallion', 'Small Key', 'Small Key'))]
        self.world = SimpleNamespace(multiworld=mw, random=SimpleNamespace(shuffle=lambda seq: None))
        mw.state = CollectionState(mw)

    def test_breaks_cycle_without_assuming_light(self):
        items, slots = self.items.copy(), self.slots.copy()
        self.assertTrue(_spread_progression(self.world, items, slots))
        self.assertFalse(items)
        self.assertEqual(slots, [loc for loc in self.slots if loc.item is None])
        self.assertEqual({item.location for item in self.items[2:]}, set(self.slots[6:]))
        self.assertIs(self.items[1].location, self.slots[2])
        self.assertIs(self.items[0].location, self.slots[3])
        self.assertTrue(all(loc.item is None for loc in self.slots[4:6]))
        self.assertFalse(self.mw.state.has('Light Medallion', 1))
        self.assertFalse(self.slots[0].can_reach(self.mw.state))
        replay = self.mw.state.copy()
        replay.sweep_for_advancements()
        self.assertEqual(len(replay.advancements), len(self.items))
        for item in self.items:
            self.assertIs(item.location.item, item)
            self.assertTrue(item.location.item_rule(item))

    def test_light_can_open_extra_checks_before_the_keys(self):
        items = self.items.copy()
        slots = self.slots[2:4] + self.slots[:2] + self.slots[4:]
        items.reverse()
        self.assertTrue(_spread_progression(self.world, items, slots))
        self.assertIs(self.items[1].location, self.slots[6])
        self.assertIsNone(self.slots[7].item)
        self.assertEqual({item.location for item in self.items[2:]}, set(self.slots[:2]))
        self.assertFalse(self.mw.state.has('Light Medallion', 1))

    def test_failed_replay_rolls_back_moves(self):
        items, slots = self.items.copy(), self.slots.copy()
        with patch('Fill.sweep_from_pool', return_value=self.mw.state) as replay:
            self.assertFalse(_spread_progression(self.world, items, slots))
            replay.assert_called_once()
        self.assertEqual(items, self.items)
        self.assertEqual(slots, self.slots)
        self.assertTrue(all(item.location is None for item in items))
        self.assertTrue(all(loc.item is None for loc in slots))
