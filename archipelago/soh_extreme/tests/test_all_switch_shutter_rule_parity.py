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

    def test_fixed_boss_shutter_and_approaches(self):
        self.assertFalse(any(e.get('source_scene') == 1 and e.get('door') == 20 for e in self.entrances))
        for source in ('DODONGOS_CAVERN_BOSS_REGION', 'RR_DODONGOS_CAVERN_BOSS_AREA'):
            target = 'RR_DODONGOS_CAVERN_BOSS_ENTRYWAY'
            self.assertEqual(self.rules.item_for_pair(source, target), self.rules._switch_items[1, 32])
            self.assertIsNone(self.rules.item_for_pair(target, source))
        for pair, key in self.rules.ROUTE_SWITCHES.items():
            self.assertIn(key, self.switches)
            self.assertEqual(self.rules.item_for_pair(*pair), self.rules._switch_items[key])

    def test_deku_basement_web_actors_match_plate_and_door(self):
        plate = next(p for p in self.placements if p['scene_id'] == 0 and p['room'] == 3
                     and p['category'] == 'switch' and p['actor_index'] == 14)
        webs = {r['id']: r for r in json.loads((WORLD / 'DestructibleCheckCatalog.json').read_text())['checks']}
        torch, door = webs[9821004], webs[9821003]
        self.assertEqual(plate['switch_flag'], 2)
        self.assertEqual((torch['params'] >> 6) & 63, plate['switch_flag'])
        self.assertEqual((door['params'] >> 6) & 63, 63)
        self.assertEqual(self.rules.effect_name((0, 2)), 'Unlocked Switch: Deku Tree Room 3 (Flag 02)')
        portal = next(e for e in self.checks if e['id'] == 11200004)
        self.assertEqual((portal['room_from'], portal['room_to']), (3, 4))
        self.assertEqual(portal['position'], [-75, -880, 580])
        self.assertEqual((door['x'], door['y'], door['z']), (-82, -880, 517))
        graph = json.loads((WORLD/'EnemyRoomGraph.json').read_text())
        edge = next(e for e in graph[portal['source']]['exits'] if e['target'] == portal['target'])
        self.assertIn('HasFireSourceWithTorch() || logic->CanUse(RG_FAIRY_BOW)', edge['condition'])

    def test_deku_basement_unlit_sticks_and_ordinary_arrows(self):
        import ast
        from itertools import product
        from types import SimpleNamespace

        # Run the AP helpers with equipment usability already resolved. This
        # isolates the local flame requirement from ammo and cross-age policy.
        helpers = WORLD / '_vendor_oot_soh/LogicHelpers.py'
        methods = {'deku_basement_torch', 'can_clear_deku_torch_web', 'can_burn_deku_scrub_web'}
        functions = [f for f in ast.parse(helpers.read_text(encoding='utf-8')).body
                     if isinstance(f, ast.FunctionDef) and f.name in methods]
        ns = dict(__package__=self.fixture_package+'._vendor_oot_soh', Rule=bool, True_=lambda: True,
                  Items=SimpleNamespace(STICKS='stick', FAIRY_BOW='bow'))
        exec(compile(ast.Module(body=functions, type_ignores=[]), str(helpers), 'exec'), ns)
        for mode, flag, stick, bow, fire in product(range(3), *([[False, True]] * 4)):
            options = SimpleNamespace(switch_flag_item=SimpleNamespace(value=mode))
            bundle = (None, SimpleNamespace(options=options))
            ns.update(SwitchHas=lambda name: flag and name == self.rules.effect_name((0, 2)),
                      has_fire_source=lambda b: fire,
                      can_use_any=lambda items, b: any({'stick':stick, 'bow':bow}[item] for item in items))
            lit = mode == 0 or flag
            self.assertEqual(ns['can_clear_deku_torch_web'](bundle), lit or fire)
            self.assertEqual(ns['can_burn_deku_scrub_web'](bundle), fire or (lit and (stick or bow)))

    def test_child_pillar_requires_movement_even_with_cross_age(self):
        import ast
        from itertools import product
        from types import SimpleNamespace

        switch = next(p for p in self.placements if p['scene_id'] == 1 and
                      p['room'] == 5 and p['actor_index'] == 10 and p['category'] == 'switch')
        self.assertEqual(switch['switch_flag'], 34)
        door = next(e for e in self.entrances if e['id'] == 8357)
        self.assertEqual(door['condition'], 'IsAdult || (HasItem(RG_POWER_BRACELET) && HasItem(RG_CLIMB))')
        tree = ast.parse((WORLD / 'InteractionLogic.py').read_text(encoding='utf-8'))
        fn = next(f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == 'switch_rule')
        namespace = {}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), 'InteractionLogic.py', 'exec'), namespace)
        for adult, grab, climb, tier in product([False, True], [False, True], [False, True], range(3)):
            namespace['H'] = types.SimpleNamespace(is_adult=lambda b: adult, can_grab=lambda b: grab,
                can_climb=lambda b: climb, can_use=lambda *args: adult or tier >= 1)
            namespace['Items'] = SimpleNamespace(HOOKSHOT='Hookshot')
            result = namespace['switch_rule'](None, SimpleNamespace(id=9760043, actor=switch), door['source'])
            self.assertEqual(result, adult or (grab and climb), (adult, grab, climb, tier))

    def test_every_switch_has_an_authored_physical_region(self):
        import ast
        tree = ast.parse((WORLD / 'InteractionLogic.py').read_text(encoding='utf-8'))
        anchors = ast.literal_eval(next(n.value for n in tree.body if isinstance(n, ast.Assign)
                                        and n.targets[0].id == '_PHYSICAL_SWITCH_ANCHORS'))
        actors = [p for p in self.placements if p['category'] == 'switch']
        graph = json.loads((WORLD / 'EnemyRoomGraph.json').read_text(encoding='utf-8'))
        self.assertEqual(set(anchors), set(range(9760000, 9760076)))
        self.assertEqual(len(actors), 76)
        for address, actor in enumerate(actors, 9760000):
            scene, room, index, flag, rr, pos = anchors[address]
            self.assertIn(rr, graph)
            self.assertEqual((scene, room, index, flag, pos), (actor['scene_id'], actor['room'],
                             actor['actor_index'], actor['switch_flag'], tuple(actor['pos'])))
        self.assertEqual(anchors[9760002][4], 'RR_FOREST_TEMPLE_MIDDLE_BLOCK_PUSH_ROOM')
        self.assertEqual(anchors[9760003][4], 'RR_FOREST_TEMPLE_BLOCK_PUSH_ROOM_TOP')
        self.assertEqual(anchors[9760027][4], 'RR_WATER_TEMPLE_2F_CENTRAL_LM')
        self.assertEqual(anchors[9760057][4], 'RR_SPIRIT_TEMPLE_SHORTCUT_SWITCH')

    def test_water_temple_jet_banks(self):
        import ast
        tree = ast.parse((WORLD / 'InteractionLogic.py').read_text(encoding='utf-8'))
        anchors = ast.literal_eval(next(n.value for n in tree.body if isinstance(n, ast.Assign)
                                        and n.targets[0].id == '_PHYSICAL_SWITCH_ANCHORS'))
        graph = json.loads((WORLD / 'EnemyRoomGraph.json').read_text(encoding='utf-8'))
        prefix = 'RR_WATER_TEMPLE_'
        for address, room, flag, source, target, near_z, far_z in (
                (9760035, 9, 61, 'BLOCK_U_BEND', 'OUTSIDE_DRAGON_ROOM', -1135, -1395),
                (9760038, 15, 62, '3_JETS_SWITCH', '3_JETS_NO_SWITCH', -3480, -2980)):
            near, far = prefix + source, prefix + target
            scene, actor_room, _, control, region, (_, _, z) = anchors[address]
            self.assertEqual((scene, actor_room, control, region), (5, room, flag, near))
            self.assertGreater((z - near_z) * (near_z - far_z), 0)
            crossing, = (e for e in graph[near]['exits'] if e['target'] == far)
            self.assertIsNone(self.rules.item_for_pair(far, near))
            if flag == 62:
                self.assertEqual(self.rules.item_for_pair(near, far), self.rules.effect_name((5, 62)))
            else:
                self.assertIn('CanHitSwitch()', crossing['condition'])
                self.assertIn('CanUse(RG_HOVER_BOOTS)', crossing['condition'])
                # Neither side of door 21 requires the jet when arriving by river.
                for a, b in ((far, prefix+'DRAGON_ROOM'), (prefix+'DRAGON_ROOM', far)):
                    self.assertIsNone(self.rules.item_for_pair(a, b))
                    self.assertEqual([e['condition'] for e in graph[a]['exits'] if e['target']==b], ['true'])

    def test_forest_corridor_orientation_and_block_room_water(self):
        for src, dst, scene, flag in (
            ('FOREST_TEMPLE_BLOCK_PUSH_ROOM_TOP', 'FOREST_TEMPLE_NW_HALLWAY_STRAIGHTENED', 3, 32),
            ('FOREST_TEMPLE_FROZEN_EYE_ROOM', 'FOREST_TEMPLE_NE_HALLWAY_TWISTED', 3, 33),
            ('WATER_TEMPLE_BLOCK_ROOM', 'WATER_TEMPLE_BLOCK_ROOM_STAIRS', 5, 24),
            ('SPIRIT_TEMPLE_SHORTCUT', 'SPIRIT_TEMPLE_FOYER', 6, 11),
        ):
            self.assertEqual(self.rules.item_for_pair(src, dst), self.rules._switch_items[scene, flag])
            self.assertIsNone(self.rules.item_for_pair(dst, src))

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
        # Check each directional exit and each separate chest control.
        # Actor 20 is a fixed shutter, absent from self.front.
        doors = Counter((r['source'], r['target'], r['source_scene'], r['params'] & 63) for r in self.front)
        for (src, dst), key in self.rules.ROUTE_SWITCHES.items():
            doors[src, dst, key[0], key[1]] += 1
        doors['RR_DODONGOS_CAVERN_BOSS_AREA', 'RR_DODONGOS_CAVERN_BOSS_ENTRYWAY', 1, 32] += 1
        for flag in (57, 58):
            doors['RR_DODONGOS_CAVERN_SECOND_SLINGSHOT_ROOM', 'RR_DODONGOS_CAVERN_BOMB_ROOM_UPPER', 1, flag] += 1
        doors['RR_WATER_TEMPLE_JET_LIFT_2F', 'RR_WATER_TEMPLE_JET_LIFT_3F', 5, 59] += 1
        # Conditional methods do not bar their independent bypasses.
        for src, dst in (('BLOCK_U_BEND', 'OUTSIDE_DRAGON_ROOM'), ('OUTSIDE_DRAGON_ROOM', 'BLOCK_U_BEND')):
            doors['RR_WATER_TEMPLE_' + src, 'RR_WATER_TEMPLE_' + dst, 5, 61] += 1
        for dst in ('SWITCH_BRIDGE_NORTH', 'RUPEE_BRIDGE_NORTH'):
            doors['RR_SPIRIT_TEMPLE_1F_ANUBIS', 'RR_SPIRIT_TEMPLE_' + dst, 6, 57] += 1
        for src, dst in (('FRONT', 'BACK'), ('BACK', 'FRONT')):
            doors['RR_DEKU_TREE_BASEMENT_WATER_ROOM_' + src, 'RR_DEKU_TREE_BASEMENT_WATER_ROOM_' + dst, 0, 62] += 1
        observed, chests = Counter(), Counter()
        for line in all_sources.splitlines():
            region = re.search(r'areaTable\[(RR_\w+)\]\s*=', line)
            if region:
                source = region[1]
            if 'EVENT_ACCESS(LOGIC_GTG_SILVER_LAVA,' in line and source == 'RR_GERUDO_TRAINING_GROUND_LAVA_ROOM':
                self.assertIn('Archipelago_ShouldAllowSwitchFlag(11, 60)', line)
                continue
            target = re.search(r'\b(?:LOCATION|ENTRANCE)\(\s*(R[CR]_\w+)', line)
            if target:
                dest = target[1]
            for call, scene, flag in re.findall(r'(Archipelago_ShouldAllowSwitchFlag|DungeonPermanentSwitch)\((\d+),\s*(\d+)', line):
                if dest.startswith('RR_'):
                    observed[source, dest, int(scene), int(flag)] += 1
                else:
                    chests[call, int(scene), int(flag)] += 1
        self.assertEqual(observed, doors)
        expected = Counter(('Archipelago_ShouldAllowSwitchFlag', 4, flag) for flag in (1, 2, 3, 4, 5, 8, 10, 56, 58))
        expected.update(('Archipelago_ShouldAllowSwitchFlag', s, f) for s, f in [(5, 27), (5, 60), (6, 55), (11, 60)])
        expected.update(('DungeonPermanentSwitch', s, f) for s, f in [
            (3, 15), (5, 8), (6, 18), (6, 18), (6, 1), (11, 26), (11, 26), (11, 16), (13, 21), (13, 21)])
        self.assertEqual(chests, expected)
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
