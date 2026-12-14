"""Source-wide physical logic invariants for SOH-EXTREME.

These tests read real catalog and rule source, no AP runtime required. They
cannot substitute for native C++ compilation, randomized seed generation,
or in-game reachability checks; those are separately required for 100% proof.
"""
import ast
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WORLD = ROOT / 'archipelago' / 'soh_extreme'
NATIVE = ROOT / 'soh' / 'Enhancements' / 'randomizer'


def source_function(path, name, namespace):
    """Execute the actual named pure Python function, with injected imports."""
    tree = ast.parse(path.read_text(encoding='utf-8'))
    selected = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
    if len(selected) != 1:
        raise AssertionError(f'{path}: function {name} missing/duplicate')
    fn = selected[0]
    fn.returns = None
    for a in (*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs):
        a.annotation = None
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])), str(path), 'exec'), namespace)
    return namespace[name]


class SourceConsistencyAudit(unittest.TestCase):
    def test_every_stock_physical_region_maps_to_exactly_one_regional_soul_area(self):
        source = WORLD / 'RegionalObjectSouls.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        namespace = {'location_data_table': {}, 'LocTag': int}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    namespace[node.targets[0].id] = ast.literal_eval(node.value)
                except (ValueError, TypeError):
                    pass
        source_function(source, 'area_for_location', namespace)
        lookup = source_function(source, 'area_from_region', namespace)
        regions_tree = ast.parse((WORLD / '_vendor_oot_soh' / 'Enums.py').read_text(encoding='utf-8'))
        cls = next(n for n in regions_tree.body if isinstance(n, ast.ClassDef) and n.name == 'Regions')
        names = [node.value.value for node in cls.body
                 if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)]
        virtual = {'Menu', 'Root Exits', 'Child Spawn', 'Adult Spawn',
                   'Minuet of Forest Warp', 'Bolero of Fire Warp',
                   'Serenade of Water Warp', 'Requiem of Spirit Warp',
                   'Nocturne of Shadow Warp', 'Prelude of Light Warp'}
        self.assertEqual(len(names), 453, 'New region names must be reviewed for regional Soul ownership')
        self.assertTrue(virtual <= set(names))
        for room in ('Ice Cavern Block Room Nooks', 'Ice Cavern After Block Room'):
            self.assertEqual(lookup(room), 'Ice Cavern')
        self.assertEqual(len(namespace['AREA_NAMES']), 32)
        for name in names:
            if name in virtual:
                continue
            with self.subTest(region=name):
                self.assertIn(lookup(name), namespace['AREA_NAMES'])

    def test_every_boulder_blocked_source_is_typed_not_generic(self):
        filename = WORLD / 'BoulderEntrances.py'
        tree = ast.parse(filename.read_text(encoding='utf-8'))
        values = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    values[node.targets[0].id] = ast.literal_eval(node.value)
                except (ValueError, TypeError):
                    if isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == 'frozenset':
                        try:
                            values[node.targets[0].id] = frozenset(ast.literal_eval(node.value.args[0]))
                        except (ValueError, TypeError):
                            continue
        typed = values['ENDPOINT_SOUL_KINDS']
        self.assertEqual(set(typed), values['BOULDER_BLOCKED_ENDPOINTS'])
        self.assertEqual(set(typed.values()), {'Normal Boulder Soul', 'Red Boulder Soul', 'Rock Soul'})
        self.assertEqual(typed[1214], 'Red Boulder Soul')
        self.assertEqual(typed[1797], 'Red Boulder Soul')
        self.assertEqual(typed[1823], 'Rock Soul')
        catalog = {row['id']: row for row in json.loads((WORLD / 'EntranceCatalog.json').read_text(encoding='utf-8'))}
        self.assertEqual(len(catalog), 721)
        for entrance_id in typed:
            with self.subTest(entrance_id=entrance_id):
                self.assertIn(entrance_id, catalog)
                self.assertIn(catalog[entrance_id]['category'], {'grottos', 'dungeons', 'interiors'})
        source = (WORLD / 'EntranceRandomizer.py').read_text(encoding='utf-8')
        self.assertIn("ENDPOINT_SOUL_KINDS[row['id']]", source)
        self.assertIn('H.extreme_requirement(bundle, option, kind)', source)
        self.assertNotIn('Has("Boulder Soul")', source)

    def test_red_boulder_routes_also_gate_native_and_stock_room_rules(self):
        vendor = (WORLD / '_vendor_oot_soh/location_access/overworld/death_mountain_crater.py').read_text(encoding='utf-8')
        native = (NATIVE / 'location_access/overworld/death_mountain_crater.cpp').read_text(encoding='utf-8')
        self.assertEqual(vendor.count('extreme_requirement(bundle, "shuffle_boulder_soul", "Red Boulder Soul")'), 2)
        soul = 'LogicHasBoulderSoul(RCAREA_DEATH_MOUNTAIN_CRATER, RAND_INF_RED_BOULDER_SOUL, RAND_INF_RED_BOULDER_SOUL_REGION_0)'
        self.assertGreaterEqual(native.count(soul), 7)
        self.assertIn('ENTRANCE(RR_DMC_GREAT_FAIRY_FOUNTAIN, logic->CanUse(RG_MEGATON_HAMMER) && ' + soul, native)
        self.assertIn('ENTRANCE(RR_DMC_SCRUB_GROTTO, logic->CanUse(RG_MEGATON_HAMMER) && ' + soul, native)
        for name in ('RC_DMC_BRONZE_BOULDER_1', 'RC_DMC_BRONZE_BOULDER_2',
                     'RC_DMC_BRONZE_BOULDER_3', 'RC_DMC_BRONZE_BOULDER_SHORTCUT'):
            line = next((line for line in native.splitlines() if 'LOCATION(' + name + ',' in line), None)
            self.assertIsNotNone(line)
            self.assertIn(soul, line)

    def test_gerudo_guard_routes_and_wonders_have_correct_age_source_gates(self):
        vendor = (WORLD / '_vendor_oot_soh' / 'LogicHelpers.py').read_text(encoding='utf-8')
        native = (NATIVE / 'logic.cpp').read_text(encoding='utf-8')
        main = (WORLD / '__init__.py').read_text(encoding='utf-8')
        helper = vendor.split('def can_bypass_gerudo_patrol(', 1)[1].split('\ndef ', 1)[0]
        self.assertIn('is_child(bundle)', helper)
        self.assertIn('is_adult(bundle)', helper)
        self.assertIn('GERUDO_GUARD', native)
        self.assertIn('IsChild ||', native)
        self.assertIn('is_adult(bundle) & can_use(Items.FAIRY_BOW, bundle)', main)

    def test_switch_song_catalog_and_effect_registration_unique(self):
        placement = json.loads((WORLD / 'SongSwitchPlacementCatalog.json').read_text(encoding='utf-8'))['placements']
        switches = [p for p in placement if p['category'] == 'switch']
        songs = [p for p in placement if p['category'] == 'song' and p['song_tag_type'] != 5]
        self.assertGreaterEqual(len(switches), 74)
        self.assertGreaterEqual(len(songs), 14)
        unique_switch_flags = {(p['scene_id'], p['switch_flag']) for p in switches}
        self.assertEqual(len(unique_switch_flags), 74)
        import re
        native_names = (ROOT / 'soh/Network/Archipelago/InteractionItemNames.inc').read_text(encoding='utf-8')
        listed_effects = re.findall(r'\{\s*(950[56]\d+)LL,\s*"([^"]+)"\s*\}', native_names)
        self.assertEqual(len(listed_effects), 94)
        self.assertEqual(len({int(item) for item, _ in listed_effects}), 94)
        self.assertEqual(len({name for _, name in listed_effects}), 94)
        self.assertEqual(len(listed_effects) - len(unique_switch_flags), 20)
        # Physical flag 37 is eye switch; item gated even though vanilla flag
        # is nonpersistent. The corresponding native-room door gate must exist.
        native_room = (WORLD / 'EnemyRoomLogic.py').read_text(encoding='utf-8')
        shared = (WORLD / 'SwitchDoors.py').read_text(encoding='utf-8')
        self.assertIn('MANUAL_SWITCH_EFFECT_NAMES_BY_KEY', shared)
        self.assertIn('item_for_pair', native_room)
        self.assertIn('self.world.options.switch_flag_item.value', native_room)

    def test_every_fork_and_enemy_check_has_a_distinct_id_and_native_region(self):
        # Exhaust the actual static check catalogs, not a selected sample.
        vendor = ast.parse((WORLD / '_vendor_oot_soh/Enums.py').read_text(encoding='utf-8'))
        enum = next(n for n in vendor.body if isinstance(n, ast.ClassDef) and n.name == 'Regions')
        stock_names = {n.targets[0].id for n in enum.body if isinstance(n, ast.Assign)}
        graph = json.loads((WORLD / 'EnemyRoomGraph.json').read_text(encoding='utf-8'))
        fork_tree = ast.parse((WORLD / 'ForkLocations.py').read_text(encoding='utf-8'))
        fork = [n for n in ast.walk(fork_tree) if isinstance(n, ast.Call) and
                isinstance(n.func, ast.Name) and n.func.id == 'ForkLocationData']
        enemy_tree = ast.parse((WORLD / 'EnemyDropLocations.py').read_text(encoding='utf-8'))
        enemies = [n for n in ast.walk(enemy_tree) if isinstance(n, ast.Call) and
                   isinstance(n.func, ast.Name) and n.func.id == 'EnemyDropLocationData']
        self.assertEqual(len(fork), 727)  # 725 active + two retired stable IDs
        self.assertEqual(len(enemies), 747)  # 737 active in the published seed
        fork_ids = {n.args[1].value for n in fork}
        enemy_ids = {n.args[1].value for n in enemies}
        self.assertEqual(len(fork_ids), len(fork))
        self.assertEqual(len(enemy_ids), len(enemies))
        self.assertFalse(fork_ids & enemy_ids)
        native_map_tree = ast.parse((WORLD / 'NativeRegionMap.py').read_text(encoding='utf-8'))
        regions = next(n for n in native_map_tree.body if isinstance(n, ast.Assign)
                       and isinstance(n.targets[0], ast.Name) and
                       n.targets[0].id == 'FORK_NATIVE_REGIONS')
        named_regions = ast.literal_eval(regions.value)
        for data in fork:
            rc = data.args[2].value
            with self.subTest(fork=rc):
                self.assertIn(rc, named_regions)
                self.assertTrue(named_regions[rc], 'Missing physical source for fork check')
                self.assertTrue(all(region.startswith('RR_') for region in named_regions[rc]))
        for data in enemies:
            region = data.args[10].value
            with self.subTest(enemy=data.args[0].value):
                self.assertTrue(region in graph or region in stock_names)

    def test_fork_room_catalog_edges_are_well_formed_and_located(self):
        graph = json.loads((WORLD / 'EnemyRoomGraph.json').read_text(encoding='utf-8'))
        actors = json.loads((WORLD / 'EnemyRoomMap.json').read_text(encoding='utf-8'))
        self.assertEqual(len(graph), 429)
        self.assertEqual(len(actors), 535)
        self.assertGreater(sum(len(node['exits']) for node in graph.values()), 1000)
        for region, node in graph.items():
            with self.subTest(region=region):
                self.assertTrue(region.startswith('RR_'))
                self.assertIsInstance(node['exits'], list)
                for exit_data in node['exits']:
                    self.assertIn('target', exit_data)
                    self.assertIn('condition', exit_data)


if __name__ == '__main__':
    unittest.main()
