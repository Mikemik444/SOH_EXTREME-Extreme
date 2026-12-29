"""AP walkthrough regression checks for SOH-EXTREME."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from BaseClasses import CollectionState, Item, ItemClassification, Location, MultiWorld, Region, Spoiler
from worlds.AutoWorld import World
from worlds.soh_extreme import FastPlaythrough


def fixture(players=1):
    mw = MultiWorld(players)
    mw.set_seed(819)
    mw.player_name = {p: f'Player {p}' for p in mw.player_ids}
    mw.game = {p: f'Game {p}' for p in mw.player_ids}
    for p in mw.player_ids:
        world = mw.worlds[p] = World(mw, p)
        if p == 1:
            mw.game[p] = "SOH-EXTREME"
        world.game = mw.game[p]
        world.options = SimpleNamespace(starting_hearts=SimpleNamespace(value=3), fast_playthrough=SimpleNamespace(value=1))
        world.topology_present = True
        menu = Region('Menu', p, mw)
        mw.regions.append(menu)
        onward = p % players + 1
        for i in range(510):
            location = Location(p, f'Check {i}', i, menu)
            menu.locations.append(location)
            reward = {0: 'Key', 1: 'Key', 2: 'Light Medallion', 3: 'Victory'}.get(i, 'Optional')
            if i == 2:
                location.access_rule = lambda state, p=p: state.has('Key', p, 2)
            if i == 3:
                location.access_rule = lambda state, p=p: state.has('Light Medallion', p) and state.has('Start', p)
            if i == 4:
                location.access_rule = lambda state: False
            mw.push_item(location, Item(reward, ItemClassification.progression, i, onward), False)
        mw.completion_condition[p] = lambda state, p=p: state.has('Victory', p)
    mw.state = CollectionState(mw)
    for p in mw.player_ids:
        for i, name in enumerate(('Start', 'Optional Start')):
            mw.push_precollected(Item(name, ItemClassification.progression, 900 + i, p))
    return mw


class TestPlaythrough(unittest.TestCase):
    def test_replays_to_victory(self):
        for players in (1, 2):
            with self.subTest(players=players):
                mw = fixture(players)
                original = {p: list(map(id, items)) for p, items in mw.precollected_items.items()}
                stock = Spoiler(mw)
                FastPlaythrough.install(mw)
                self.assertNotIn("create_playthrough", vars(stock))
                with patch.object(mw, 'can_beat_game', wraps=mw.can_beat_game) as checks:
                    mw.spoiler.create_playthrough(create_paths=True)
                    fast_count = checks.call_count
                    self.assertEqual(original, {p: list(map(id, items)) for p, items in mw.precollected_items.items()})
                    stock.create_playthrough(create_paths=True)
                    self.assertLess(fast_count, checks.call_count - fast_count)
                self.assertEqual(stock.unreachables, mw.spoiler.unreachables)
                self.assertTrue(mw.spoiler.paths)
                self.assertEqual(mw.spoiler.playthrough.keys(), stock.playthrough.keys())
                state = CollectionState(mw)
                by_name = {str(loc): loc for loc in mw.get_locations()}
                for nr, group in mw.spoiler.playthrough.items():
                    if nr == "0":
                        continue
                    self.assertTrue(all(by_name[l].can_reach(state) for l in group))
                    for name in group:
                        loc = by_name[name]
                        self.assertEqual(group[name], str(loc.item))
                        state.collect(loc.item, True, loc)
                self.assertTrue(mw.has_beaten_game(state))
                self.assertTrue(mw.spoiler.playthrough)
                self.assertEqual(players, len(mw.spoiler.unreachables))

    def test_provider_and_paths(self):
        mw = fixture()
        FastPlaythrough.install(mw)
        mw.spoiler.create_playthrough(create_paths=False)
        self.assertFalse(mw.spoiler.paths)
        self.assertTrue(mw.spoiler.playthrough)
        custom = lambda create_paths: None
        mw.spoiler.create_playthrough = custom
        FastPlaythrough.install(mw)
        self.assertIs(mw.spoiler.create_playthrough, custom)

    def test_unbeatable_rejected(self):
        mw = fixture()
        mw.completion_condition[1] = lambda state: False
        FastPlaythrough.install(mw)
        with self.assertRaises(RuntimeError):
            mw.spoiler.create_playthrough(False)

    def test_opt_out_and_non_soh(self):
        mw = fixture(2)
        mw.game[2] = "SOH-EXTREME"
        mw.worlds[2].options.fast_playthrough.value = 0
        FastPlaythrough.install(mw)
        self.assertNotIn("create_playthrough", vars(mw.spoiler))
        mw.game = {1: 'Other', 2: 'Another'}
        FastPlaythrough.install(mw)
        self.assertNotIn("create_playthrough", vars(mw.spoiler))

    def test_invalid_simplification_retries_stock(self):
        mw = fixture()
        FastPlaythrough.install(mw)
        with patch.object(FastPlaythrough, "_prune", return_value=set()):
            mw.spoiler.create_playthrough(False)
        self.assertIn("Victory", str(mw.spoiler.playthrough))
