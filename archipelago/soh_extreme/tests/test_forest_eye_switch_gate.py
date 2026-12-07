"""Regression guard for the Forest Temple lobby eye-switch physical door.

The gate must agree across ordinary AP regions, native microregions (enemy
checks), and shuffled dungeon-door source rules used by Universal Tracker.
"""
import ast
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ForestEyeSwitchGateTest(unittest.TestCase):
    def test_switch_catalog_has_separate_manual_effect(self):
        rows = json.loads((ROOT / 'SongSwitchPlacementCatalog.json').read_text())['placements']
        actor = [row for row in rows if row['category'] == 'switch' and
                 (row['scene_id'], row['switch_flag']) == (3, 37)]
        self.assertEqual(len(actor), 1)
        self.assertEqual(actor[0]['room'], 2)
        self.assertFalse(actor[0]['eligible_for_flag_item'])

    def test_door_has_two_sides_in_catalog(self):
        rows = json.loads((ROOT / 'EntranceCatalog.json').read_text())
        doors = [row for row in rows if row['source_scene'] == 3 and row['door'] == 16]
        self.assertEqual({row['side'] for row in doors}, {0, 1})
        self.assertEqual({row['source'] for row in doors},
                         {'RR_FOREST_TEMPLE_LOBBY', 'RR_FOREST_TEMPLE_NE_COURTYARD_LOWER'})

    def test_all_rule_layers_reference_same_effect(self):
        vendor = (ROOT / '_vendor_oot_soh/location_access/dungeons/forest_temple.py').read_text()
        graph = (ROOT / 'EnemyRoomLogic.py').read_text()
        doors = (ROOT / 'EntranceRandomizer.py').read_text()
        for name, source in [('vendor', vendor), ('graph', graph), ('doors', doors)]:
            with self.subTest(name=name):
                ast.parse(source)
        # All cataloged physical switch shutters (Forest included) share a
        # single source-side rule instead of three hand-coded special cases.
        shared = (ROOT / 'SwitchDoors.py').read_text()
        self.assertIn('item_for_pair(parent_region, region[0])',
                      (ROOT / '_vendor_oot_soh/LogicHelpers.py').read_text())
        self.assertIn("item_for_pair(source, edge['target'])", graph)
        self.assertIn('item_for_endpoint(row)', doors)
        self.assertIn("_entry['params'] & 0x3F", shared)
        self.assertIn('_SWITCH_DOOR_TYPE = 2', shared)
        self.assertIn("MANUAL_SWITCH_EFFECT_NAMES_BY_KEY", shared)


if __name__ == '__main__':
    unittest.main()

class SwitchRegistryCoverageAudit(unittest.TestCase):
    """Verify that every cataloged switch has a distinct, usable effect item.

    This is an inventory/consistency audit, not a proof that all physical
    scene connections have been modeled correctly.
    """
    def test_switch_effect_items_cover_every_cataloged_physical_flag(self):
        import importlib.util
        import sys

        package = importlib.util.module_from_spec(importlib.util.spec_from_file_location(
            'soh_extreme', ROOT / '__init__.py', submodule_search_locations=[str(ROOT)]))
        previous = sys.modules.get('soh_extreme')
        sys.modules['soh_extreme'] = package
        try:
            from soh_extreme import InteractionLocations as catalog
            all_keys = {(c.actor['scene_id'], c.actor['switch_flag'])
                        for c in catalog.CHECKS if c.category == 'switch'}
            registered = (set(catalog.SWITCH_EFFECT_NAMES_BY_KEY) |
                          set(catalog.MANUAL_SWITCH_EFFECT_NAMES_BY_KEY))
            self.assertEqual(all_keys, registered)
            self.assertFalse(set(catalog.SWITCH_EFFECT_NAMES_BY_KEY) &
                             set(catalog.MANUAL_SWITCH_EFFECT_NAMES_BY_KEY))
            for key in all_keys:
                name = (catalog.SWITCH_EFFECT_NAMES_BY_KEY.get(key) or
                        catalog.MANUAL_SWITCH_EFFECT_NAMES_BY_KEY.get(key))
                self.assertIn(name, catalog.SWITCH_EFFECT_ITEMS)
            self.assertEqual(len(catalog.SWITCH_EFFECT_ITEMS), len(all_keys))

            native = (ROOT.parents[1] / 'soh/Network/Archipelago/InteractionItemNames.inc').read_text()
            for name, effect_id in catalog.SWITCH_EFFECT_ITEMS.items():
                self.assertIn(f'{{ {effect_id}LL, "{name}" }}', native)
        finally:
            for key in list(sys.modules):
                if key == 'soh_extreme.InteractionLocations':
                    del sys.modules[key]
            if previous is None:
                sys.modules.pop('soh_extreme', None)
            else:
                sys.modules['soh_extreme'] = previous

    def test_forest_door_requires_its_real_manual_switch_effect(self):
        import json
        rows = json.loads((ROOT / 'SongSwitchPlacementCatalog.json').read_text())['placements']
        matches = [r for r in rows if r['category'] == 'switch' and
                   (r['scene_id'], r['switch_flag']) == (3, 37)]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]['room'], 2)
        self.assertEqual(matches[0]['eligible_for_flag_item'], False)
        name = 'Unlocked Switch: Forest Temple Room 2 (Flag 37)'
        vendor = (ROOT / '_vendor_oot_soh/location_access/dungeons/forest_temple.py').read_text()
        self.assertEqual(vendor.count('Has("' + name + '")'), 1)
        graph = (ROOT / 'EnemyRoomLogic.py').read_text()
        doors = (ROOT / 'EntranceRandomizer.py').read_text()
        shared = (ROOT / 'SwitchDoors.py').read_text()
        self.assertIn("edge['target']", graph)
        self.assertIn('item_for_pair', graph)
        self.assertIn('item_for_endpoint', doors)
        self.assertIn('MANUAL_SWITCH_EFFECT_NAMES_BY_KEY', shared)
