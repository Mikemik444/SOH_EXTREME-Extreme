"""Large solo placement and strict Early Light Medal checks with Archipelago state."""
import unittest
from random import Random
from types import SimpleNamespace as NS
from unittest.mock import patch

from BaseClasses import CollectionState, Item, ItemClassification, Location, MultiWorld, Region
from Fill import sweep_from_pool
from Options import OptionError
from worlds.AutoWorld import World
from worlds.soh_extreme import FrontierFill, SohExtremeWorld
from worlds.soh_extreme.Options import EarlyLightMedal


def build(players=1):
    mw = MultiWorld(players)
    mw.set_seed(227)
    mw.player_name = {p: f'P{p}' for p in mw.player_ids}
    mw.game = {p: f'Game {p}' for p in mw.player_ids}
    for p in mw.player_ids:
        w = mw.worlds[p] = World(mw, p)
        w.game = mw.game[p]
        mw.regions.append(Region('Menu', p, mw))
    mw.state = CollectionState(mw)
    return mw


class TestEarlyLightMedal(unittest.TestCase):
    def test_spheres(self):
        self.assertEqual(EarlyLightMedal.default, 0)
        for depth in range(4):
            with self.subTest(depth=depth):
                mw = build(2)
                menu = mw.get_region('Menu', 2)
                for i in range(depth + 1):
                    loc = Location(2, f'Check {i}', i, menu)
                    menu.locations.append(loc)
                    if i:
                        loc.access_rule = lambda state, i=i: state.has('Key', 1, i)
                    name = 'Light Medallion' if i == depth else 'Key'
                    mw.push_item(loc, Item(name, ItemClassification.progression, i, 1), False)
                if depth <= 1:
                    SohExtremeWorld._verify_early_light_medals(mw, [1])
                else:
                    with self.assertRaisesRegex(OptionError, 'sphere 0 or 1'):
                        SohExtremeWorld._verify_early_light_medals(mw, [1])
                with self.assertRaises(OptionError):
                    SohExtremeWorld._verify_early_light_medals(mw, [2])

    def test_unreachable_is_not_a_sphere(self):
        mw = build()
        menu = mw.get_region('Menu', 1)
        loc = Location(1, 'Dark', 1, menu)
        menu.locations.append(loc)
        loc.access_rule = lambda state: state.has('Light Medallion', 1)
        mw.push_item(loc, Item('Light Medallion', ItemClassification.progression, 1, 1), False)
        SohExtremeWorld._verify_early_light_medals(mw, [])
        with self.assertRaises(OptionError):
            SohExtremeWorld._verify_early_light_medals(mw, [1])


class TestLargePlacement(unittest.TestCase):
    def setUp(self):
        mw = self.mw = build()
        self.w = NS(multiworld=mw, random=Random(502), rule_item_dependencies={'Key': {1}},
                    options=NS(accessibility=NS(current_key='full'), add_dark_world=NS(value=1)))
        menu = mw.get_region('Menu', 1)
        self.locs = [Location(1, str(i), i, menu) for i in range(1500)]
        menu.locations.extend(self.locs)
        for loc in self.locs[36:]:
            loc.access_rule = lambda state: state.has('Key', 1)
        for loc in self.locs[750:]:
            loc.access_rule = lambda state: state.has('Light Medallion', 1)
            loc.item_rule = lambda item: item.name != 'Light Medallion'
        self.w.random.shuffle(self.locs)
        self.items = [Item('Key' if i else 'Light Medallion', ItemClassification.progression, i, 1)
                      for i in range(160)]

    def test_all_placements_replay(self):
        with patch.object(FrontierFill, '_spread_progression', side_effect=AssertionError):
            self.assertTrue(FrontierFill._batch_progression(self.w, self.items, self.locs))
        self.assertFalse(self.items)
        self.assertEqual(len(self.locs), 1340)
        state = sweep_from_pool(CollectionState(self.mw))
        self.assertEqual(len(state.advancements), 160)
        for loc in state.advancements:
            self.assertTrue(loc.item_rule(loc.item))
            self.assertIs(loc.item.location, loc)

    def test_failed_replay_rolls_back_before_retry(self):
        def fail_replay(state, pool=None):
            result = sweep_from_pool(state, pool or ())
            if pool is None:
                result.advancements.clear()
            return result

        before = self.w.random.getstate()
        items, locs = self.items.copy(), self.locs.copy()
        with patch('Fill.sweep_from_pool', side_effect=fail_replay), \
                patch.object(FrontierFill, '_spread_progression', return_value=True) as retry:
            FrontierFill._batch_progression(self.w, self.items, self.locs)
            retry.assert_called_once()
        self.assertEqual(self.w.random.getstate(), before)
        self.assertEqual(list(map(id, self.items)), list(map(id, items)))
        self.assertEqual(self.locs, locs)
        self.assertTrue(all(i.location is None for i in items))
        self.assertTrue(all(loc.item is None for loc in locs))
