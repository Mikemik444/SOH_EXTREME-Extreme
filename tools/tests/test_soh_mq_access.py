"""Regression tests for the shared AP generator and tracker MQ solver."""
from types import SimpleNamespace as NS
import unittest

from worlds.soh_extreme import DarkQuest as Q
from worlds.soh_extreme._vendor_oot_soh.Enums import Ages


class MasterQuestAccess(unittest.TestCase):
    def test_entry_gates_precede_all_checks(self):
        self.assertEqual(len(Q.ENTRY_RULES), len(Q.ROOTS))
        for d, gate in [(8, ('CanUse', 'RG_CRAWL')), (5, ('CanUse', 'RG_IRON_BOOTS')),
                        (9, ('CanUseProjectile',))]:
            self.assertEqual(Q.ENTRY_RULES[d], gate)
            for age in (Ages.CHILD, Ages.ADULT):
                layout = object.__new__(Q.Layout)
                layout.p, layout.d = 1, d
                layout.predicates = {(gate[0], gate[1:]): lambda state: False}
                state = NS(_soh_dark_rooms={})
                self.assertEqual(layout._solve(state, age, 0), set())
                self.assertEqual(state._soh_dark_rooms[1, d, age], (0, set()))

    def test_all_switch_references_exist(self):
        self.assertEqual(len(Q.SWITCHES), 108)
        self.assertEqual(len(Q.CHEST_SWITCHES), 15)
        self.assertEqual(Q.CHEST_SWITCHES['RC_BOTTOM_OF_THE_WELL_MQ_LENS_OF_TRUTH_CHEST'], 14)
        self.assertEqual(set(Q.CHEST_ABILITIES), Q.DIRECT_SWITCH_CHESTS)
        self.assertTrue(all(Q.CHEST_ABILITIES.values()))
        for key, flag in Q.CHEST_SWITCHES.items():
            self.assertIn(Q.flag_name(Q.CHECKS[key][1], flag), Q.MQ_FLAGS)
        for (room, action), flag in Q.SWITCH_ACTIONS.items():
            d, rows = Q.GRAPH[room]
            self.assertIn(action, [k for _, k, _ in rows])
            self.assertIn(Q.flag_name(d, flag), Q.MQ_FLAGS)
        for (d, flag), room in Q.SWITCH_ANCHORS.items():
            self.assertEqual(Q.GRAPH[room][0], d)
            self.assertIn(Q.flag_name(d, flag), Q.MQ_FLAGS)

    def test_ownership_is_independent_of_sending_checks(self):
        owned = set()
        state = NS(has=lambda name, player: name in owned)
        for sends in range(3):
            for mode in range(3):
                w = NS(player=1, options=NS(switch_flag_item=NS(value=mode),
                                           switch_sends_check=NS(value=sends)))
                for d, _, flag, _, _ in Q.SWITCHES.values():
                    name = Q.flag_name(d, flag)
                    owned.clear()
                    owned.add(name.removeprefix(Q.PREFIX))
                    self.assertEqual(Q.switch_owned(w,state,d,Ages.CHILD,flag), mode == 0)
                    owned.add(name + (' [Child]' if mode == 2 else ''))
                    self.assertTrue(Q.switch_owned(w,state,d,Ages.CHILD,flag))
                    self.assertEqual(Q.switch_owned(w,state,d,Ages.ADULT,flag), mode != 2)
                    owned.add(name + ' [Adult]')
                    self.assertTrue(Q.switch_owned(w,state,d,Ages.ADULT,flag))

    def test_well_door_needs_own_age_flag(self):
        w = NS(player=1, options=NS(switch_flag_item=NS(value=2)))
        owned = {Q.flag_name(8, 12) + ' [Adult]'}
        state = NS(has=lambda name,p: name in owned, count=lambda name,p: 2)
        self.assertNotIn(6,Q.physical_rooms(w,state,8,Ages.CHILD))
        self.assertIn(6,Q.physical_rooms(w,state,8,Ages.ADULT))
        owned.add(Q.flag_name(8, 12) + ' [Child]')
        self.assertIn(6,Q.physical_rooms(w,state,8,Ages.CHILD))
        owned.clear()
        w.options.switch_flag_item.value = 0
        self.assertIn(6,Q.physical_rooms(w,state,8,Ages.CHILD))
