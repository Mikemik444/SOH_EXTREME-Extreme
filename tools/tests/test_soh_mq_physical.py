"""Regression tests for Dark World MQ room and interaction bindings."""
from types import SimpleNamespace as NS
import unittest

from worlds.soh_extreme import DarkQuest as Q
from worlds.soh_extreme._vendor_oot_soh.Enums import Ages


class MasterQuestPhysical(unittest.TestCase):
    def test_directed_crossings(self):
        self.assertEqual(len(Q.DOOR_SIDES), 194)
        self.assertEqual(len(Q.DOOR_RULES), 383)
        self.assertEqual(len(Q.BY_DUNGEON), 11)
        self.assertTrue(all(Q.BY_DUNGEON))
        for sc, index, a, b, _, x, z, kind, flag, u, v in Q.DOOR_SIDES:
            outward, inward = (Q.door_id(sc, index, side) for side in (0, 1))
            if kind == 5:
                self.assertNotIn(outward, Q.DOOR_RULES)
            else:
                self.assertEqual(Q.DOOR_RULES[outward][:5], (u, v, a, b, None))
            self.assertEqual(Q.DOOR_RULES[inward][:4], (v, u, b, a))
            d = Q.PHYSICAL[inward][0]
            if kind in (2, 7) and Q.flag_name(d, flag) in Q.MQ_FLAGS:
                self.assertEqual(Q.DOOR_RULES[inward][4], flag)
                if u != v:
                    self.assertEqual(Q.DOOR_FLAGS[v, u], flag)

    def test_dodongo_shutters(self):
        self.assertEqual(Q.DOOR_FLAGS[Q.DC+'LOBBY', Q.DC+'STAIRS_LOWER'], 3)
        self.assertEqual(Q.DOOR_RULES[Q.door_id(1, 19, 1)][2:5], (1, 1, 54))
        self.assertEqual(Q.SWITCH_ANCHORS[1, 10], Q.DC+'LOBBY')
        world = NS(player=1, options=NS(switch_flag_item=NS(value=2)))
        for flag in (3, 10, 32, 54):
            state = NS(has=lambda item, player: item == Q.flag_name(1, flag)+' [Adult]')
            self.assertFalse(Q.switch_owned(world, state, 1, Ages.CHILD, flag))
            self.assertTrue(Q.switch_owned(world, state, 1, Ages.ADULT, flag))

    def test_actor_actions_and_addresses(self):
        self.assertEqual(len(Q.ACTORS), 86)
        self.assertEqual(len(Q.PHYSICAL), 466)
        for sc, room, i, actor, x, y, z, params, kind, region, action, group in Q.ACTORS:
            key = Q.actor_id(sc, kind, group)
            self.assertEqual(Q.PHYSICAL[key], (Q.GRAPH[region][0], kind))
            self.assertFalse(Q.interaction_action(lambda condition: False, action, set()))
            self.assertTrue(Q.interaction_action(lambda condition: True, action, {action}))
        for key, (d, category) in Q.PHYSICAL.items():
            label = Q.PHYSICAL_NAMES[key]
            self.assertEqual(Q.REGISTRY[label], key)
            if category in ('Door', 'Gossip Stone Read', 'Break Sign'):
                self.assertEqual(Q.REGISTRY[label+' [Adult]'], key + Q.AGE_OFFSET)

    def test_independent_modes(self):
        o = NS(scene_transition_checks=NS(value=2), gossip_stone_read_checks=NS(value=1),
               bombable_wall_checks=NS(value=2), web_destruction_checks=NS(value=0),
               light_torches_checks=NS(value=1), breakable_sign_checks=NS(value=2))
        self.assertEqual(Q.physical_options(o), {
            'Door': 2, 'Gossip Stone Read': 1, 'Bombable Wall': 0,
            'Bombable Floor': 0, 'Web Destruction': 0, 'Light Torch': 1, 'Break Sign': 2})
        for mode in (1, 3):
            o.bombable_wall_checks.value = mode
            self.assertEqual(Q.physical_options(o)['Bombable Wall'], 1)
