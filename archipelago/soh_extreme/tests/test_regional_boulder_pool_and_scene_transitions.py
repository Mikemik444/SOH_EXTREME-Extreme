"""Physical Boulder Soul pool and age-sensitive transition regression checks.

Source-based because full Archipelago runtime and native C++ are not installed.
"""
import ast
import json
from pathlib import Path
from enum import IntFlag
import sys
import types
import unittest
from types import SimpleNamespace
from unittest.mock import patch

WORLD = Path(__file__).resolve().parents[1]


def function_from_source(path, name, namespace):
    tree = ast.parse(path.read_text('utf-8'))
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
    assert len(nodes) == 1, name
    func = nodes[0]
    func.returns = None
    for arg in (*func.args.posonlyargs, *func.args.args, *func.args.kwonlyargs):
        arg.annotation = None
    exec(compile(ast.fix_missing_locations(ast.Module(body=[func], type_ignores=[])), str(path), 'exec'), namespace)
    return namespace[name]


class BoulderCensusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mod = ast.parse((WORLD / 'RegionalObjectSouls.py').read_text('utf-8'))
        # Reconstruct the physical Pot-tag census from the shipped native
        # location table without importing the Archipelago runtime.
        vendor_locations = ast.parse((WORLD / '_vendor_oot_soh/Locations.py').read_text('utf-8'))
        enum_node = next(n for n in vendor_locations.body if isinstance(n, ast.ClassDef) and n.name == 'LocTag')
        enum_names = [n.targets[0].id for n in enum_node.body if isinstance(n, ast.Assign)
                      and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)]
        LocTag = IntFlag('LocTag', {name: 1 << i for i, name in enumerate(enum_names)})
        pot_table = {}
        for n in ast.walk(vendor_locations):
            if not isinstance(n, ast.Call) or not isinstance(n.func, ast.Name) or n.func.id != 'SohLocData':
                continue
            if len(n.args) < 2 or 'LocTag.Pot' not in ast.unparse(n.args[1]):
                continue
            tags = eval(compile(ast.Expression(n.args[1]), '<pot-native-census>', 'eval'), {'LocTag': LocTag})
            pot_table[len(pot_table)] = SimpleNamespace(tags=tags)
        ns = {'__package__': 'soh_census_test', 'location_data_table': pot_table, 'LocTag': LocTag}
        for node in mod.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    ns[node.targets[0].id] = ast.literal_eval(node.value)
                except (ValueError, TypeError):
                    if node.targets[0].id == 'BOULDER_SOUL_KINDS':
                        ns['BOULDER_SOUL_KINDS'] = frozenset(ast.literal_eval(node.value.args[0]))
        for name in ('area_for_location', 'area_from_region', 'boulder_soul_areas', 'pot_soul_areas', 'active_souls'):
            function_from_source(WORLD / 'RegionalObjectSouls.py', name, ns)

        enums = ast.parse((WORLD / '_vendor_oot_soh' / 'Enums.py').read_text('utf-8'))
        reg_class = next(n for n in enums.body if isinstance(n, ast.ClassDef) and n.name == 'Regions')
        reg_names = {node.targets[0].id: node.value.value for node in reg_class.body
                     if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)}
        records = []
        for node in ast.walk(ast.parse((WORLD / 'ForkLocations.py').read_text('utf-8'))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'ForkLocationData':
                reg = reg_names[node.args[4].attr]
                records.append(SimpleNamespace(rc=node.args[2].value, family=node.args[3].value, region=reg))

        boulder = ast.parse((WORLD / 'BoulderEntrances.py').read_text('utf-8'))
        source_map = ast.literal_eval(next(node.value for node in boulder.body
                                           if isinstance(node, ast.Assign) and any(
                                               isinstance(t, ast.Name) and t.id == 'ENDPOINT_SOUL_KINDS' for t in node.targets)))
        root = types.ModuleType('soh_census_test')
        root.__path__ = [str(WORLD)]
        locs = types.ModuleType('soh_census_test.ForkLocations')
        locs.FORK_LOCATIONS = records
        edges = types.ModuleType('soh_census_test.BoulderEntrances')
        edges.ENDPOINT_SOUL_KINDS = source_map
        cls.modules = {'soh_census_test': root,
                       'soh_census_test.ForkLocations': locs,
                       'soh_census_test.BoulderEntrances': edges}
        cls.ns = ns

    def test_regional_pool_contains_only_physical_actor_categories(self):
        with patch.dict(sys.modules, self.modules), patch('importlib.resources.files', return_value=WORLD):
            pool = {kind: set(self.ns['active_souls'](kind, 2)) for kind in self.ns['BOULDER_SOUL_KINDS']}
        self.assertEqual(pool['Golden Boulder Soul'], {
            'Golden Boulder Soul - Hyrule Castle', "Golden Boulder Soul - Ganon's Castle"})
        self.assertFalse(any(item.endswith('Gerudo Training Ground') for items in pool.values() for item in items))
        self.assertIn('Silver Boulder Soul - Goron City', pool['Silver Boulder Soul'])
        self.assertIn('Red Boulder Soul - Death Mountain Crater', pool['Red Boulder Soul'])
        self.assertIn('Normal Boulder Soul - Death Mountain Trail', pool['Normal Boulder Soul'])
        self.assertFalse(any(item.startswith('Golden Boulder Soul - Goron City') for item in pool['Golden Boulder Soul']))
        self.assertEqual(len(pool['Golden Boulder Soul']), 2)
        self.assertLess(sum(map(len, pool.values())), 32*4)

    def test_global_and_off_behavior_unchanged(self):
        self.assertEqual(self.ns['active_souls']('Red Boulder Soul', 1), ('Red Boulder Soul',))
        self.assertEqual(self.ns['active_souls']('Golden Boulder Soul', 0), ())
        pot_items = self.ns['active_souls']('Pot Soul', 2)
        self.assertEqual(len(pot_items), 23)
        self.assertNotIn("Pot Soul - Zora's River", pot_items)
        self.assertIn("Pot Soul - Zora's Domain", pot_items)
        self.assertIn("Pot Soul - Zora's Fountain", pot_items)


class SceneTransitionAgeTests(unittest.TestCase):
    def test_scene_check_uses_typed_physical_boulder_soul(self):
        path = WORLD / 'SceneTransitions.py'
        code = path.read_text('utf-8')
        self.assertNotIn('Has("Boulder Soul")', code)
        self.assertIn('SCENE_CHECK_SOUL_KINDS.get(base_id - 11_000_000)', code)
        self.assertIn('area_from_region(region_name(entry[\'source\']))', code)

    def test_closed_forest_bolero_to_graveyard_route_and_ageless_controls(self):
        root = (WORLD / '_vendor_oot_soh/location_access/root.py').read_text('utf-8')
        crater = (WORLD / '_vendor_oot_soh/location_access/overworld/death_mountain_crater.py').read_text('utf-8')
        grave = (WORLD / '_vendor_oot_soh/location_access/overworld/graveyard.py').read_text('utf-8')
        helper = (WORLD / '_vendor_oot_soh/LogicHelpers.py').read_text('utf-8')
        # The root song route deliberately bypasses the normal Closed Forest exit,
        # Bolero permits a short Child visit or a usable Goron Tunic.
        self.assertIn('can_play_song(Items.BOLERO_OF_FIRE, bundle)\n         & (can_use(Items.GORON_TUNIC, bundle) | (is_child(bundle) & hearts_at_least(bundle, 3)))', root)
        self.assertIn('Has("Progressive Cross-Age Equipment", 1)', helper)
        self.assertIn('can_use(Items.HOOKSHOT, bundle)', crater)
        self.assertIn('can_climb(bundle)) | can_use(Items.HOOKSHOT, bundle)', crater)
        # Age-dependent grave pull gates remain physical constraints: Ageless
        # equipment does not make Child Link an adult or make it nighttime.
        self.assertEqual(grave.count('can_grab(bundle) & (is_adult(bundle) | GraveTime(at_night(bundle), allow_day_pull=True))'), 2)
        self.assertIn('can_grab(bundle) & is_adult(bundle)', grave)


if __name__ == '__main__':
    unittest.main()
