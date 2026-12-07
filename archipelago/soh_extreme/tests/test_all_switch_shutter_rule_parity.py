"""Data-driven audit of every physical switch-barred shutter in this build.

The source catalog is the authoritative entrance/actor association. These
regressions guard AP stock-room access, native microregions, shuffled doors,
age-specific transition checks, and native Check Finder against mismatches.
They cannot prove that unmodeled switch-operated geometry behaves correctly.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from importlib import util
from importlib.machinery import ModuleSpec
from pathlib import Path
import json
import re
import sys
import types
import unittest

WORLD = Path(__file__).resolve().parents[1]
ROOT = WORLD.parents[1]
NATIVE = ROOT / 'soh/Enhancements/randomizer/location_access/dungeons'


class AllSwitchShutterRuleParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Import only catalog helpers, without Archipelago's runtime modules.
        name = '_soh_switch_shutter_audit_fixture'
        cls.fixture_package = name
        package = types.ModuleType(name)
        package.__path__ = [str(WORLD)]
        package.__spec__ = util.spec_from_file_location(
            name, WORLD / '__init__.py', submodule_search_locations=[str(WORLD)])
        sys.modules[name] = package
        spec = util.spec_from_file_location(name + '.SwitchDoors', WORLD / 'SwitchDoors.py')
        module = util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        cls.rules = module
        cls.entrances = json.loads((WORLD / 'EntranceCatalog.json').read_text(encoding='utf-8'))
        cls.checks = json.loads((WORLD / 'DungeonDoorCatalog.json').read_text(encoding='utf-8'))
        cls.placements = json.loads((WORLD / 'SongSwitchPlacementCatalog.json').read_text(encoding='utf-8'))['placements']
        cls.switches = {(x['scene_id'], x['switch_flag']) for x in cls.placements if x['category'] == 'switch'}
        cls.all_shutters = [x for x in cls.entrances
                            if x.get('door', -1) >= 0 and x.get('actor') == 0x2E and
                            ((x.get('params', 0) >> 6) & 0x0F) == 2 and
                            (x['source_scene'], x['params'] & 0x3F) in cls.switches]
        cls.front = [x for x in cls.all_shutters if x['side'] == 1]
        cls.back = [x for x in cls.all_shutters if x['side'] == 0]

    @classmethod
    def tearDownClass(cls):
        for key in list(sys.modules):
            if key == cls.fixture_package or key.startswith(cls.fixture_package + '.'):
                sys.modules.pop(key, None)

    def test_all_74_switch_flags_have_registered_effects(self):
        self.assertEqual(len(self.switches), 74)
        self.assertEqual(set(self.rules._switch_items), self.switches)
        self.assertEqual(len(set(self.rules._switch_items.values())), 74)

    def test_all_23_barred_sides_and_back_sides_have_correct_permissions(self):
        self.assertEqual(len(self.front), 23)
        self.assertEqual(len(self.back), 23)
        self.assertEqual(len({(r['source_scene'], r['params'] & 63) for r in self.front}), 20)
        self.assertEqual(len(self.rules.GATE_BY_PAIR), 23)
        self.assertEqual(len(self.rules.GATE_BY_ID), 23)
        for row in self.front:
            with self.subTest(door=row['id'], side='barred'):
                key = (row['source_scene'], row['params'] & 63)
                expected_item = self.rules._switch_items[key]
                self.assertEqual(self.rules.item_for_endpoint(row), expected_item)
                self.assertEqual(self.rules.item_for_pair(row['source'], row['target']), expected_item)
                self.assertEqual(self.rules.item_for_pair(row['source'][3:], row['target'][3:]), expected_item)
                checks = [d for d in self.checks if (d['source_scene'],d['door'],d['side']) ==
                          (row['source_scene'],row['door'],1)]
                self.assertEqual(len(checks), 1)
                self.assertEqual(self.rules.item_for_endpoint(checks[0]), expected_item)
                # Age-dependent transition IDs differ, but the actor is the same.
                age_check = dict(checks[0], id=checks[0]['id'] + 100000, base_id=checks[0]['id'])
                self.assertEqual(self.rules.item_for_endpoint(age_check), expected_item)
        for row in self.back:
            with self.subTest(door=row['id'], side='unbarred'):
                self.assertIsNone(self.rules.item_for_endpoint(row))
                self.assertIsNone(self.rules.item_for_pair(row['source'], row['target']))
                checks = [d for d in self.checks if (d['source_scene'], d['door'], d['side']) ==
                          (row['source_scene'], row['door'], 0)]
                self.assertEqual(len(checks), 1)
                self.assertIsNone(self.rules.item_for_endpoint(checks[0]))

    def test_native_cpp_gates_every_barred_source_and_never_free_return(self):
        all_sources = '\n'.join(x.read_text(encoding='utf-8') for x in NATIVE.glob('*.cpp'))
        self.assertEqual(all_sources.count('Archipelago_ShouldAllowSwitchFlag('), 23)
        files = sorted(NATIVE.glob('*.cpp'))
        for row in self.front + self.back:
            scene, flag = row['source_scene'], row['params'] & 0x3F
            found = []
            for path in files:
                cpp = path.read_text(encoding='utf-8')
                regions = list(re.finditer(r'areaTable\[(RR_[A-Z0-9_]+)\]\s*=', cpp))
                for i, m in enumerate(regions):
                    if m.group(1) != row['source']:
                        continue
                    end = regions[i + 1].start() if i + 1 < len(regions) else len(cpp)
                    part = cpp[m.end():end]
                    target = re.search(r'\bENTRANCE\s*\(\s*' + re.escape(row['target']) + r'\s*,', part)
                    if target:
                        line = part[target.start():].split('\n', 1)[0]
                        found.append((path, line))
            with self.subTest(scene=scene, door=row['door'], side=row['side']):
                self.assertEqual(len(found), 1, f'{row["source"]} -> {row["target"]}: {found}')
                _, line = found[0]
                expected = f'Archipelago_ShouldAllowSwitchFlag({scene}, {flag})'
                self.assertEqual(expected in line, row['side'] == 1)
                if row['side'] == 1:
                    self.assertIn('"soh/Network/Archipelago/ArchipelagoC.h"', found[0][0].read_text(encoding='utf-8'))

    def test_each_archipelago_rule_path_uses_same_mapping(self):
        checks = [
            ('_vendor_oot_soh/LogicHelpers.py', 'item_for_pair(parent_region, region[0])'),
            ('EnemyRoomLogic.py', "item_for_pair(source, edge['target'])"),
            ('EntranceRandomizer.py', 'item_for_endpoint(row)'),
            ('SceneTransitions.py', 'item_for_endpoint(entry)'),
        ]
        for filename, needle in checks:
            with self.subTest(filename=filename):
                contents = (WORLD / filename).read_text(encoding='utf-8')
                self.assertIn(needle, contents)
                self.assertIn('switch_flag_item.value', contents)
        forest = (WORLD / '_vendor_oot_soh/location_access/dungeons/forest_temple.py').read_text(encoding='utf-8')
        self.assertEqual(forest.count('Has("Unlocked Switch: Forest Temple Room 2 (Flag 37)")'), 1,
                         'Forest lobby door must not block its physically free return side')

    def test_dodongos_lizalfos_requires_exact_flag_54_and_grab(self):
        matches = [x for x in self.front if x['source_scene'] == 1 and x['params'] & 63 == 54]
        self.assertEqual(len(matches), 1)
        row = matches[0]
        self.assertEqual((row['source'], row['target']),
                         ('RR_DODONGOS_CAVERN_SE_CORRIDOR', 'RR_DODONGOS_CAVERN_NEAR_LOWER_LIZALFOS'))
        self.assertEqual(self.rules.item_for_endpoint(row), "Unlocked Switch: Dodongo's Cavern Room 1 (Flag 54)")
        native = (NATIVE / 'dodongos_cavern.cpp').read_text(encoding='utf-8')
        self.assertRegex(native, r'ENTRANCE\(RR_DODONGOS_CAVERN_NEAR_LOWER_LIZALFOS, .*RG_POWER_BRACELET.*Archipelago_ShouldAllowSwitchFlag\(1, 54\)')
        stock = (WORLD / '_vendor_oot_soh/location_access/dungeons/dodongos_cavern.py').read_text(encoding='utf-8')
        self.assertIn('(Regions.DODONGOS_CAVERN_NEAR_LOWER_LIZALFOS, lambda bundle: can_grab(bundle))', stock)


if __name__ == '__main__':
    unittest.main()
