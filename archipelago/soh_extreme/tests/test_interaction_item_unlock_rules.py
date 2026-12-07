"""Source and registry contract for scene/switch item unlocks.

No Archipelago host or game runtime required. This does not certify live gameplay.
"""
import importlib
import importlib.util
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
WORLD = ROOT / 'archipelago/soh_extreme'
NATIVE = ROOT / 'soh/Network/Archipelago'


def load_catalog():
    package = importlib.util.module_from_spec(importlib.util.spec_from_file_location(
        'soh_extreme', WORLD / '__init__.py', submodule_search_locations=[str(WORLD)]))
    old = sys.modules.get('soh_extreme')
    sys.modules['soh_extreme'] = package
    try:
        return importlib.import_module('soh_extreme.InteractionLocations')
    finally:
        if old is None:
            sys.modules.pop('soh_extreme', None)
        else:
            sys.modules['soh_extreme'] = old


class InteractionItemUnlockContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.il = load_catalog()
        cls.client = (NATIVE / 'ArchipelagoClient.cpp').read_text()
        cls.room = (WORLD / 'InteractionLogic.py').read_text()

    def test_ids_are_stable_and_new_ids_are_unique(self):
        il = self.il
        self.assertEqual(len(il.CHECKS), 96)
        self.assertEqual(len(il._effect_keys), 36)
        self.assertEqual(len(il._manual_effect_keys), 38)
        self.assertEqual(len(il.SONG_EFFECT_ITEMS), 20)
        self.assertEqual(len(il.SWITCH_EFFECT_ITEMS), 74)
        self.assertEqual(len(il.EFFECT_ITEMS), 94)
        self.assertEqual(len(set(il.EFFECT_ITEMS.values())), 94)
        for k, idx in il._effect_index.items():
            self.assertEqual(il.SWITCH_EFFECT_ITEMS[il.SWITCH_EFFECT_NAMES_BY_KEY[k]], 9505000 + idx)
        for k, idx in il._manual_effect_index.items():
            self.assertEqual(il.SWITCH_EFFECT_ITEMS[il.MANUAL_SWITCH_EFFECT_NAMES_BY_KEY[k]], 9505100 + idx)

    def test_each_catalog_actor_has_matching_native_id_and_auto_policy(self):
        rows = re.findall(r'^\s*\{\s*(.*?)\s*\},\s*//',
                          (NATIVE / 'InteractionCatalog.inc').read_text(), re.M)
        self.assertEqual(len(rows), len(self.il.CHECKS))
        for entry, c in zip(rows, self.il.CHECKS):
            cols = [v.strip() for v in entry.split(',')]
            self.assertEqual(len(cols), 14)
            self.assertEqual(cols[7], f'{c.id}LL')
            self.assertEqual(cols[9], f'{c.effect_id}LL')
            should_auto = int(c.category == 'switch' and c.actor['eligible_for_flag_item'])
            self.assertEqual(cols[-1], str(should_auto))
            self.assertTrue(c.effect_id)

    def test_all_names_are_on_both_sides(self):
        names = (NATIVE / 'InteractionItemNames.inc').read_text()
        self.assertEqual(len(re.findall(r'^\s*\{\s*\d+LL,', names, re.M)),94)
        for name, id_ in self.il.EFFECT_ITEMS.items():
            self.assertIn(f'{{ {id_}LL, "{name}" }}',names)

    def test_unreceived_switches_are_gated_but_checks_still_reported(self):
        self.assertIn('!row->autoActivate) return', self.client)
        self.assertIn('InteractionOptionOn("SwitchFlagItem")',self.client)
        self.assertIn('gOwnedInteractionEffects.contains(row->effectId)',self.client)
        self.assertIn('ap.SendLocation(row->checkId, true)',self.client)
        self.assertIn('ap.SendLocation(row->offCheckId, true)',self.client)
        self.assertIn('name == c.opposite_name',self.room)
        self.assertIn('action &= Has(c.effect_item)',self.room)

    def test_repeatable_song_exceptions_are_not_auto_applied(self):
        self.assertIn('row->fountainSlot != 0 || row->scene == SCENE_WATER_TEMPLE',self.client)
        self.assertIn('for (Actor* actor = gPlayState->actorCtx.actorLists[category].head;',self.client)
        self.assertIn('ApplyApInteractionEffect(actor);',self.client)

    def test_default_tracker_age_is_current_only(self):
        cpp=(ROOT/'soh/Enhancements/randomizer/randomizer_check_tracker.cpp').read_text()
        self.assertIn('CVAR_TRACKER_CHECK("CurrentAgeOnlyV2"), 1',cpp)
        self.assertIn('TrackerRowMatchesAge(row, adult)',cpp)

if __name__ == '__main__':
    unittest.main()
