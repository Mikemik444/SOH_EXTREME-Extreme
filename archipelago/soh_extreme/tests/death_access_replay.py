"""Run in an Archipelago checkout with the SOH-EXTREME world loaded.

Generate a closed forest with enemy drops disabled, then replay the same
slot through the game-owned check finder. No game connection is required.
"""
import argparse
import random
import unittest

from BaseClasses import CollectionState, MultiWorld, PlandoOptions
from Generate import roll_settings
from NetUtils import NetworkItem
from worlds import AutoWorld
from worlds.soh_extreme import Expedition, SohExtremeWorld
from worlds.soh_extreme._vendor_oot_soh.Enums import Ages
from worlds.soh_extreme.NativeFinder import NativeFinder


class DeathAccess(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        opt = dict(death_checks=5, closed_forest="true", starting_age="child",
                   shuffle_crawl=True, shuffle_climb=True, shuffle_grab=True, shuffle_swim=True,
                   shuffle_boulder_soul="regions_and_global", shuffle_enemy_soul="individual_enemies",
                   shuffle_skulltula_soul=True, bombchu_bag="progressive_bags",
                   shuffle_enemy_drops="off", shuffle_boss_souls="on_plus_ganons",
                   add_dark_world=True, dark_world_master_quest=True,
                   enable_medallion_except_light_has_effects=True)
        game = SohExtremeWorld.game
        random.seed(7410)
        settings = roll_settings({"name": "Tester", "game": game, game: opt})
        args = argparse.Namespace(**{k: {1: v} for k, v in vars(settings).items()})
        mw = MultiWorld(1)
        mw.set_seed(400039, False, "400039")
        mw.plando_options = PlandoOptions.bosses
        mw.game, mw.player_name = args.game.copy(), args.name.copy()
        mw.set_options(args)
        mw.set_item_links()
        mw.state = CollectionState(mw)
        for step in ("generate_early", "create_regions", "create_items", "set_rules",
                     "connect_entrances", "generate_basic", "pre_fill"):
            AutoWorld.call_all(mw, step)
        cls.slot = mw.worlds[1]
        data = cls.slot.fill_slot_data()
        cls.finder = NativeFinder()
        cls.finder.connect(data, "Tester", "400039", set(data["extreme_active_locations"]))
        cls.ids = set(Expedition.DEATHS.values())
        for attr in ("shields", "ammo", "clock", "time", "time_flags"):
            setattr(cls.finder.world, "_extreme_live_" + attr, 0 if attr == "time_flags" else None)

    def test_placement(self):
        mw = self.slot.multiworld
        state = CollectionState(mw)
        state.sweep_for_advancements(locations=[loc for loc in self.slot.get_locations() if loc.address is None])
        checks = [self.slot.get_location(name) for name in Expedition.DEATHS]
        self.assertEqual({loc.address for loc in checks}, self.ids)
        self.assertFalse(any(loc.can_reach(state) for loc in checks))
        state.collect(self.slot.create_item("Progressive Bomb Bag"), True)
        self.assertTrue(all(loc.can_reach(state) for loc in checks))

    def expect(self, allowed, *names, ammo=None):
        world = self.finder.world
        world._extreme_live_ammo = ammo
        items = [NetworkItem(world.item_name_to_id[name], -1, 2, 1) for name in names]
        result = self.finder.evaluate(items, 1, self.ids, set())
        self.assertEqual(len(result.rows), 5)
        self.assertEqual({row["state"] for row in result.rows}, {1 if allowed else 4}, names)
        check = self.finder.locations[min(self.ids)]
        self.assertEqual(check.can_reach_as_age(result.state, Ages.CHILD), allowed)
        self.assertFalse(check.can_reach_as_age(result.state, Ages.ADULT))
        self.assertEqual(check.access_rule(result.state), allowed)
        self.assertEqual(result.state._soh_extreme_age[1], Ages.null)

    def test_crawlspace_and_world(self):
        self.expect(False)
        self.expect(False, "Crawl")
        self.expect(False, "Normal Boulder Soul")
        self.expect(True, "Crawl", "Normal Boulder Soul")
        self.expect(False, "Crawl", "Dark World: Normal Boulder Soul")
        self.expect(False, "Light Medallion")
        self.expect(True, "Light Medallion", "Crawl", "Dark World: Normal Boulder Soul")
        self.expect(False)

    def test_ammo(self):
        self.expect(False, "Progressive Bomb Bag", ammo=0)
        self.expect(True, "Progressive Bomb Bag", ammo=4)
        self.expect(False, "Progressive Bomb Bag", ammo=8)
        self.expect(True, "Bombchu Bag", ammo=8)

    def test_damage_needs_a_spawn_but_no_kill_weapon(self):
        self.expect(False, "Wolfos Soul")
        self.expect(False, "Spirit Medallion")
        self.expect(True, "Spirit Medallion", "Wolfos Soul")
        self.expect(False, "Fire Medallion")
        self.expect(True, "Fire Medallion", "Phantom Ganon's Soul")


if __name__ == "__main__":
    unittest.main()
