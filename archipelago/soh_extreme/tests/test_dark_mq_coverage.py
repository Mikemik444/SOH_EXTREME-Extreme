"""Regression tests for MQ using the installed Archipelago rule engine."""
import unittest
from types import SimpleNamespace as NS

try:
    from worlds.soh_extreme import DarkQuest, DarkWorld, EntranceRandomizer, SohExtremeWorld
    from worlds.soh_extreme.RegionalObjectSouls import pot_soul_areas
except ModuleNotFoundError as exc:
    if exc.name not in ('worlds', 'worlds.soh_extreme'):
        raise
    raise unittest.SkipTest('Run in an Archipelago environment with SOH-EXTREME') from exc


class TestMQChecks(unittest.TestCase):
    def test_training_ground_soul_only_with_mq(self):
        key = "Pot Soul - Gerudo Training Ground"
        world = NS(options=NS(add_dark_world=NS(value=1), dark_world_master_quest=NS(value=0)),
                   _regional_soul_revision=lambda: 1)
        souls = lambda mode: SohExtremeWorld._object_souls(world, "Pot Soul", mode)
        regular = souls(2)
        self.assertNotIn(key, regular)
        world.options.dark_world_master_quest.value = 1
        self.assertIn(key, souls(2))
        self.assertEqual(souls(3).count(key), 1)
        self.assertIn("Pot Soul", souls(3))
        self.assertEqual(souls(1), ("Pot Soul",))
        self.assertEqual(souls(0), ())
        self.assertNotIn("Gerudo Training Ground", pot_soul_areas())
        world.options.add_dark_world.value = 0
        self.assertEqual(souls(2), regular)

    def test_layout_bound_actor_checks(self):
        excluded = DarkWorld._layout_bound_checks()
        self.assertIn(9821003, excluded)  # regular Deku Tree Room 3, web 4
        self.assertIn(10000032, excluded)  # Fire Temple prisoner
        self.assertNotIn(10000019, excluded)  # Deku Tree Sprout in Kokiri Forest
        self.assertIn(11000485 + DarkWorld.SceneTransitions.ADULT_CHECK_OFFSET, excluded)
        self.assertIn(11000485 + DarkWorld.SceneTransitions.CHILD_CHECK_OFFSET, excluded)
        self.assertIn(DarkWorld.physical_id(80000032), excluded)

    def test_mq_predicates_do_not_inherit_a_stale_conversation(self):
        saved = {55: False}
        state = NS(rule_builder_cache={1: saved}, _soh_extreme_age={1: DarkQuest.Ages.null},
                   _dark_revision=0, can_talk=False)
        off = NS(value=0)
        options = NS(add_dark_world=off, shuffle_grass_soul=off, shuffle_pot_soul=off, shuffle_boulder_soul=off,
                     shuffle_crate_soul=off, shuffle_sign_soul=off, shuffle_business_scrub_soul=off)
        layout = DarkQuest.Layout(NS(player=1, options=options), 0)

        def solve(current, age, revision):
            self.assertEqual(current._soh_extreme_age[1], age)
            return current.rule_builder_cache[1].setdefault(55, current.can_talk)

        layout._solve = solve
        self.assertFalse(layout.reachable(state, DarkQuest.Ages.CHILD))
        state._dark_revision += 1
        state.can_talk = True
        self.assertTrue(layout.reachable(state, DarkQuest.Ages.CHILD))
        self.assertIs(state.rule_builder_cache[1], saved)
        self.assertEqual(saved, {55: False})
        self.assertEqual(state._soh_extreme_age[1], DarkQuest.Ages.null)


class TestMQSharedAndChestRules(unittest.TestCase):
    def test_age_split_survives_replacing_the_route(self):
        from unittest.mock import patch
        q = DarkQuest
        room = NS(locations=[])
        options = NS(shuffle_open_chest=NS(value=2), switch_sends_check=NS(value=0),
                     **{name: NS(value=0) for name in EntranceRandomizer.CATEGORIES.values()})
        world = NS(player=1, options=options, get_region=lambda _: room)
        sources = [
            (NS(address=326, name="Gauntlets"), 6, "trigger"),
            (NS(address=60000326, name="Gauntlets [Adult]", transition_age=q.Ages.ADULT), 6, "trigger"),
            (NS(address=31001552, name="Warp [Child]", transition_age=q.Ages.CHILD), 6, "trigger"),
            (NS(address=20, name="Sheik"), 9, "trigger"),
        ]
        slots = {326}
        added = []
        layout = NS(reachable=lambda state, age: {"trigger"})
        with patch.object(q, "Layout", return_value=layout), patch.object(q, "CHECKS", {}), \
                patch.object(q, "PHYSICAL", {}), patch.object(q, "physical_options", return_value={}), \
                patch.object(DarkWorld, "split_inventory", return_value=False):
            q.add(world, None, {}, slots, added, sources)
            self.assertIn(200000326, slots)
            self.assertEqual([loc.slot_age for loc in added], [q.Ages.CHILD, q.Ages.ADULT, q.Ages.CHILD, None])
            for age in (q.Ages.CHILD, q.Ages.ADULT):
                state = NS(_soh_extreme_age={1:age}, has=lambda name, p: True)
                self.assertEqual([loc.access_rule(state) for loc in added],
                                 [age==q.Ages.CHILD, age==q.Ages.ADULT, age==q.Ages.CHILD, True])

    def test_mq_chests_keep_required_actions(self):
        q = DarkQuest
        rules = {name: cond for _, entries in q.GRAPH.values() for typ, name, cond in entries if typ=='L'}
        cases = {
            'DEKU_TREE_MQ_SLINGSHOT': ('RE_DEKU_BABA','RE_GOHMA_LARVA'),
            'DODONGOS_CAVERN_MQ_COMPASS': ('HasEnemySoul','RE_DODONGO'),
            'DODONGOS_CAVERN_MQ_LARVAE_ROOM': ('RE_GOHMA_LARVA',),
            'JABU_JABUS_BELLY_MQ_FALLING_LIKE_LIKE_ROOM': ('RE_LIKE_LIKE',),
            'JABU_JABUS_BELLY_MQ_NEAR_BOSS': ('RG_OPEN_CHEST','RG_FAIRY_SLINGSHOT'),
            'JABU_JABUS_BELLY_MQ_BOOMERANG': ('RE_STINGER','RE_LIKE_LIKE','RE_LIZALFOS'),
            'SPIRIT_TEMPLE_MQ_CHILD_CLIMB_NORTH': ('RE_BEAMOS','RE_LIKE_LIKE','CanDetonateBabyDodongo'),
            'GERUDO_TRAINING_GROUND_MQ_SECOND_IRON_KNUCKLE': ('RE_TORCH_SLUG','RE_IRON_KNUCKLE'),
            'GERUDO_TRAINING_GROUND_MQ_HEAVY_BLOCK': ('RE_SPIKE','RE_FREEZARD'),
        }
        for key, terms in cases.items():
            cond = rules['RC_'+key+'_CHEST']
            self.assertIsNotNone(q.chest_ability(cond), key)
            for term in terms:
                self.assertIn(term, repr(cond), key)

