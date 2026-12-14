"""Regression: Bolero's central warp pad does not unlock unrelated DMC areas.

Dependency-free tests inspect the production fork catalog and execute the
actual oot_soh directed region rules with a minimal rules harness. The native
C++ entrance logic is checked for the corresponding shuffled-Climb constraint.
"""
import ast
from pathlib import Path
import re
import types
import unittest

WORLD = Path(__file__).resolve().parents[1]
NATIVE = WORLD.parents[1] / 'soh' / 'Enhancements' / 'randomizer'


class Names:
    def __getattr__(self, key):
        return key


class CraterPhysicalLocationTest(unittest.TestCase):
    def test_every_dmc_fork_check_is_parented_to_its_physical_native_side(self):
        tree = ast.parse((WORLD / 'ForkLocations.py').read_text(encoding='utf8'))
        records = {}
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == 'ForkLocationData'
                    and node.args[2].value.startswith('RC_DMC_')):
                records[node.args[2].value] = node.args[4].attr

        native_tree = ast.parse((WORLD / 'NativeRegionMap.py').read_text(encoding='utf8'))
        native_map = ast.literal_eval(next(n.value for n in native_tree.body
            if isinstance(n, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == 'FORK_NATIVE_REGIONS' for t in n.targets)))
        mapped = {
            'RR_DMC_ROCK_GROTTO': 'DMC_UPPER_LOCAL',
            'RR_DMC_CRACKED_WALL': 'DMC_UPPER_LOCAL',
            'RR_DMC_POTS': 'DMC_LOWER_NEARBY',
            'RR_DMC_CENTRAL': 'DMC_CENTRAL_LOCAL',
            'RR_DMC_UPPER_GROTTO': 'DMC_UPPER_GROTTO',
        }
        self.assertEqual(len(records), 25)
        for rc, region in records.items():
            with self.subTest(rc=rc):
                self.assertIn(rc, native_map)
                self.assertEqual(len(native_map[rc]), 1)
                self.assertEqual(region, mapped[native_map[rc][0]])

        source = (WORLD / '__init__.py').read_text(encoding='utf8')
        create_regions = source.split('    def create_regions(self) -> None:', 1)[1].split(
            '    def _generate_stock_foundation(self)', 1)[0]
        for rr, ap in mapped.items():
            if rr == 'RR_DMC_UPPER_GROTTO':
                continue  # same-name native/AP region already resolves exactly
            self.assertIn(f'"{rr[3:]}": "{ap}"', create_regions)

    @staticmethod
    def _make_rules():
        source = WORLD / '_vendor_oot_soh/location_access/overworld/death_mountain_crater.py'
        tree = ast.parse(source.read_text(encoding='utf8'))
        fn = next(node for node in tree.body
                  if isinstance(node, ast.FunctionDef) and node.name == 'set_region_rules')
        fn.returns = None
        for arg in fn.args.args:
            arg.annotation = None
        edges = {}
        age = {'adult': False, 'inventory': frozenset(), 'bean': False}

        def connect_regions(origin, world, routes):
            for target, rule in routes:
                edges[(origin, target)] = rule

        def can_use(item, bundle):
            return item in age['inventory']

        def can_climb(bundle):
            return 'Climb' in age['inventory']

        namespace = {
            '__name__': 'dmc_test',
            'Regions': Names(), 'Locations': Names(), 'Items': Names(),
            'Tricks': Names(), 'Events': Names(), 'EventLocations': Names(),
            'LocalEvents': Names(),
            'connect_regions': connect_regions,
            'add_events': lambda *args: None,
            'add_locations': lambda *args: None,
            'can_use': can_use,
            'can_climb': can_climb,
            'can_use_bunny_hood': lambda b: not age['adult'] and 'Bunny Hood' in age['inventory'],
            'is_adult': lambda bundle: age['adult'],
            'is_child': lambda bundle: not age['adult'],
            'has_item': lambda item, bundle: age['bean'] and item == 'DMC_BEAN_PLANTED',
            'fire_timer_at_least': lambda bundle, sec: True,
            'hearts_at_least': lambda bundle, hearts: True,
            'True_': lambda: True,
            'False_': lambda: False,
        }
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])),
                     str(source), 'exec'), namespace)
        namespace['set_region_rules'](types.SimpleNamespace())
        return edges, age

    def test_bolero_pad_cannot_cross_to_pots_or_summit_without_movement(self):
        routes, state = self._make_rules()
        to_pots = routes['DMC_CENTRAL_LOCAL', 'DMC_LOWER_NEARBY']
        to_summit = routes['DMC_CENTRAL_LOCAL', 'DMC_UPPER_NEARBY']
        for is_adult in (False, True):
            state.update(adult=is_adult, inventory=frozenset(), bean=False)
            with self.subTest(age='adult' if is_adult else 'child'):
                self.assertFalse(to_pots(None))
                self.assertFalse(to_summit(None))
            state.update(inventory=frozenset({'HOVER_BOOTS'}))
            self.assertFalse(to_pots(None), 'Hover Boots alone cannot climb the landing')
            state.update(inventory=frozenset({'HOVER_BOOTS', 'Climb'}))
            self.assertTrue(to_pots(None))
            state.update(inventory=frozenset({'HOOKSHOT'}))
            self.assertTrue(to_pots(None))
            state.update(inventory=frozenset(), bean=True)
            self.assertEqual(to_pots(None), is_adult)
            self.assertEqual(to_summit(None), is_adult)

    def test_upper_crater_child_crossing_needs_hood_and_landing_climb(self):
        routes, state = self._make_rules()
        crossing = routes['DMC_UPPER_LOCAL', 'DMC_CENTRAL_LOCAL']
        for hood in (False, True):
            for climb in (False, True):
                state['inventory'] = {'Bunny Hood' if hood else '', 'Climb' if climb else ''}
                self.assertEqual(crossing(None), hood and climb)

    def test_bolero_warp_requires_song_and_heat_protection(self):
        # Exercise the actual AP root rules, not a duplicate approximation.
        source = WORLD / '_vendor_oot_soh/location_access/root.py'
        tree = ast.parse(source.read_text(encoding='utf8'))
        fn = next(node for node in tree.body
                  if isinstance(node, ast.FunctionDef) and node.name == 'set_region_rules')
        fn.returns = None
        for arg in fn.args.args:
            arg.annotation = None
        edges = {}
        inventory = set()
        def connect_regions(origin, world, routes):
            for target, rule in routes:
                edges[(origin, target)] = rule
        namespace = {
            '__name__': 'root_test',
            'Regions': Names(), 'Items': Names(), 'Events': Names(),
            'Locations': Names(), 'EventLocations': Names(),
            'connect_regions': connect_regions,
            'add_locations': lambda *args: None,
            'add_events': lambda *args: None,
            'can_play_song': lambda item, bundle: item in inventory,
            'can_use': lambda item, bundle: item in inventory,
            'starting_age': lambda bundle: True,
            'has_item': lambda item, bundle: False,
            'is_child': lambda bundle: 'Child' in inventory,
            'is_adult': lambda bundle: 'Child' not in inventory,
            'hearts_at_least': lambda bundle, amount: hearts >= amount,
            'True_': lambda: True,
        }
        world = types.SimpleNamespace(options=types.SimpleNamespace(
            triforce_hunt=False, starting_age='adult', shuffle_master_sword=True))
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])),
                     str(source), 'exec'), namespace)
        namespace['set_region_rules'](world)
        hearts = 3
        bolero = edges['ROOT_EXITS', 'BOLERO_OF_FIRE_WARP']
        inventory.update(('Child', 'BOLERO_OF_FIRE'))
        self.assertTrue(bolero(None))
        hearts = 2
        self.assertFalse(bolero(None))
        hearts = 3
        inventory.clear()
        inventory.add('BOLERO_OF_FIRE')
        self.assertFalse(bolero(None), 'Bolero alone must not allow the crater warp')
        inventory.clear()
        inventory.add('GORON_TUNIC')
        self.assertFalse(bolero(None), 'Goron Tunic alone is not enough to warp')
        inventory.add('BOLERO_OF_FIRE')
        self.assertTrue(bolero(None), 'Bolero and wearable Goron Tunic allow warp')
        inventory.clear()
        inventory.add('MINUET_OF_FOREST')
        self.assertTrue(edges['ROOT_EXITS', 'MINUET_OF_FOREST_WARP'](None),
                        'Other warp songs must not need Goron Tunic')

    def test_native_bolero_warp_requires_heat_protection(self):
        root = (NATIVE / 'location_access/root.cpp').read_text(encoding='utf8')
        entry = re.search(r'ENTRANCE\(RR_BOLERO_OF_FIRE_WARP,\s*([^\n]+)', root)
        self.assertIsNotNone(entry)
        self.assertIn('logic->CanUse(RG_BOLERO_OF_FIRE)', entry.group(1))
        self.assertIn('logic->CanUse(RG_GORON_TUNIC) || (logic->IsChild && logic->Health() >= 3 * 16)', entry.group(1))

    def test_native_pad_to_pots_considers_climb_and_cannot_succeed_naked(self):
        source = (NATIVE / 'logic.cpp').read_text(encoding='utf8')
        dmc = source.split('bool Logic::DMCPadToPots() {', 1)[1].split('\n}', 1)[0]
        self.assertIn('CanUse(RG_HOVER_BOOTS) && HasItem(RG_CLIMB)', dmc)
        self.assertIn('CanUse(RG_HOOKSHOT)', dmc)
        self.assertIn('BunnyHood() && HasItem(RG_CLIMB)', dmc)
        self.assertNotIn('return true;', dmc)


if __name__ == '__main__':
    unittest.main()
