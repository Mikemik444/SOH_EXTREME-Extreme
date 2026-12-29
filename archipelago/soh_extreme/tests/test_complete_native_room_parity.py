"""Compare every exported native dungeon room gate against the C++ source.

The SOH source checkout is optional when tests run inside Archipelago, but the
fully packaged world still validates its shipped graph and location rules.
"""
from __future__ import annotations

import ast
import json
from functools import lru_cache
from pathlib import Path
import re
import unittest

WORLD = Path(__file__).resolve().parents[1]
ROOT = WORLD.parents[1]
GRAPH = json.loads((WORLD / 'EnemyRoomGraph.json').read_text(encoding='utf-8'))
ROUTES = json.loads((WORLD / 'DungeonLocationRoutes.json').read_text(encoding='utf-8'))


def normalize(text):
    text = re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)
    text = re.sub(r'\s*&&\s*Archipelago_ShouldAllowSwitchFlag\(\d+,\s*\d+\)', '', text)
    text = re.sub(r',\s*false\s*$', '', text)
    # Recover the vanilla action from each permanent switch wrapper.
    # The companion shutter tests verify the complete AP control inventory.
    text = text.replace('Archipelago_ShouldAllowSwitchFlag(6, 55) && ', '')
    while 'DungeonPermanentSwitch(' in text:
        start = text.index('DungeonPermanentSwitch(')
        begin = text.index(',', text.index(',', start) + 1) + 1
        depth, end = 1, begin
        while depth:
            depth += (text[end] == '(') - (text[end] == ')')
            end += 1
        text = text[:start] + text[begin:end-1].strip() + text[end:]
    text = text.replace('(logic->CanHitEyeTargets())', 'logic->CanHitEyeTargets()')
    # Parentheses isolate optional jet / flame methods in AP. Compare
    # the underlying vanilla action after removing the validated effect.
    for method in ('logic->HasItem(RG_BRONZE_SCALE)', 'logic->CanHitSwitch()', 'logic->CanHitSwitch(ED_BOOMERANG)'):
        text = text.replace('(' + method + ') ||', method + ' ||')
    text = text.replace('((logic->CanHitSwitch() || logic->HasItem(RG_POWER_BRACELET))) ||',
                        'logic->CanHitSwitch() || logic->HasItem(RG_POWER_BRACELET) ||')
    text = ''.join(text.split())
    while text.startswith('(') and text.endswith(')'):
        depth = 0
        wraps = True
        for index, char in enumerate(text):
            depth += (char == '(') - (char == ')')
            if depth == 0 and index != len(text) - 1:
                wraps = False
                break
        if not wraps:
            break
        text = text[1:-1]
    return text


def source_rule(region_text, operation, target, expected=None):
    region_text = re.sub(r'//[^\n]*', '', region_text)
    hits = list(re.finditer(r'\b' + operation + r'\s*\(\s*' + re.escape(target) + r'\s*,', region_text))
    if not hits:
        raise AssertionError(f'Missing native {operation}({target})')
    options = []
    for hit in hits:
        begin = hit.end()
        depth = 1
        index = begin
        while index < len(region_text) and depth:
            char = region_text[index]
            depth += (char == '(') - (char == ')')
            index += 1
        if depth != 0:
            raise AssertionError(f'Unclosed native rule: {operation}({target})')
        options.append(region_text[begin:index-1])
    if expected is not None:
        exact = [value for value in options if normalize(value) == normalize(expected)]
        if exact:
            return exact[0]
    if len(options) != 1:
        raise AssertionError(f'Ambiguous native {operation}({target}): {len(options)} source rules')
    return options[0]


class NativeRoomParity(unittest.TestCase):
    def test_blue_fire_refills_only_at_native_sources(self):
        sources = {rr: event['condition'] for rr, row in GRAPH.items()
                   for event in row['events'] if event['event'] == 'LOGIC_BLUE_FIRE_ACCESS'}
        self.assertEqual(sources, {
            'RR_GANONS_CASTLE_WATER_TRIAL_BLUE_FIRE_ROOM':
                'logic->CanClearStalagmite() || ctx->GetTrickOption(RT_ICE_STALAGMITE_CLIP)',
            'RR_ICE_CAVERN_MAP_ROOM': 'true',
            'RR_ICE_CAVERN_COMPASS_ROOM': 'true',
            'RR_ICE_CAVERN_BLOCK_ROOM_NOOKS': 'true',
        })
        # Any extra stock grant makes the resource available globally,
        # even if the corresponding native room or action is blocked.
        for path in (WORLD / '_vendor_oot_soh/location_access').rglob('*.py'):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if isinstance(node, ast.Tuple) and len(node.elts) >= 2:
                    self.assertNotEqual(getattr(node.elts[1], 'attr', None), 'CAN_ACCESS_BLUE_FIRE', path)

    def test_every_exported_room_and_event_matches_native_source(self):
        files = {}
        compared = 0
        for rr, data in GRAPH.items():
            records = data['exits'] + data['events']
            if not records:
                continue
            cpp = ROOT / records[0]['file'].replace('\\', '/')
            if not cpp.exists():
                self.skipTest('Native SOH source is not included in the installed .apworld')
            if cpp not in files:
                files[cpp] = cpp.read_text(encoding='utf-8')
            text = files[cpp]
            match = re.search(r'areaTable\s*\[\s*' + re.escape(rr) + r'\s*\]\s*=\s*Region\s*\(', text)
            self.assertIsNotNone(match, f'Missing native source region {rr}')
            next_region = re.search(r'areaTable\s*\[\s*RR_\w+\s*\]\s*=\s*Region\s*\(', text[match.end():])
            end = match.end() + next_region.start() if next_region else len(text)
            source_region = text[match.end():end]
            for category, operation, key in [('exits','ENTRANCE','target'), ('events','EVENT_ACCESS','event')]:
                for row in data[category]:
                    with self.subTest(region=rr, operation=operation, target=row[key]):
                        actual = source_rule(source_region, operation, row[key])
                        expected = row['condition']
                        if (rr, row[key]) == ('RR_WATER_TEMPLE_NEAR_CAGE_STEPS', 'RR_WATER_TEMPLE_NEAR_CAGE'):
                            # The AP graph adds flag 26 via SwitchDoors. Verify that the
                            # native guard applies to the entire group of movement options.
                            expected = f'Archipelago_ShouldAllowSwitchFlag(5, 26) && ({expected})'
                        self.assertEqual(normalize(expected), normalize(actual))
                    compared += 1
        self.assertEqual(compared, 1179)

    def test_every_native_location_route_matches_source(self):
        source = ROOT / 'soh/Network/Archipelago/ArchipelagoLocationMap.inc'
        if not source.exists():
            self.skipTest('Native SOH location ID map not packaged in the .apworld')
        mapped = {int(number): rc for rc, number in re.findall(
            r'\{\s*static_cast<int>\((RC_[A-Z0-9_]+)\)\s*,\s*(\d+)LL\s*\}',
            source.read_text(encoding='utf-8'))}
        regions = {}
        for filename in (ROOT/'soh/Enhancements/randomizer/location_access/dungeons').glob('*.cpp'):
            text = filename.read_text(encoding='utf-8')
            headers = list(re.finditer(r'areaTable\s*\[\s*(RR_\w+)\s*\]\s*=\s*Region\s*\(', text))
            for index, heading in enumerate(headers):
                end = headers[index+1].start() if index + 1 < len(headers) else len(text)
                regions[heading.group(1)] = text[heading.end():end]
        total = 0
        for location, paths in ROUTES.items():
            self.assertIn(int(location), mapped)
            token = mapped[int(location)]
            for path in paths:
                with self.subTest(location=location, rc=token, region=path['region']):
                    self.assertIn(path['region'], regions)
                    native = source_rule(regions[path['region']], 'LOCATION', token, path['condition'])
                    self.assertEqual(normalize(path['condition']), normalize(native))
                total += 1
        self.assertEqual(total, 830)

    def test_all_room_and_check_conditions_parse(self):
        # Extract the real parser without importing Archipelago itself. The
        # host runtime supplies Options and rule_builder, unavailable here.
        source = ast.parse((WORLD / 'EnemyRoomLogic.py').read_text(encoding='utf-8'))
        parse_fn = next(n for n in source.body if isinstance(n,ast.FunctionDef) and n.name == 'parse')
        namespace = {'re':re, 'lru_cache':lru_cache, 'OptionError':ValueError}
        exec(compile(ast.Module(body=[parse_fn],type_ignores=[]),'<native-room-parse-test>','exec'),namespace)
        parse = namespace['parse']
        count = 0
        for rr, row in GRAPH.items():
            for edge in row['exits'] + row['events']:
                with self.subTest(region=rr, kind='room'):
                    parse(edge['condition'])
                count += 1
        for location, paths in ROUTES.items():
            for path in paths:
                with self.subTest(location=location, region=path['region']):
                    self.assertIn(path['region'],GRAPH)
                    parse(path['condition'])
                count += 1
        self.assertGreaterEqual(count, 2000)

    def test_water_effects_disable_assumed_level_changes(self):
        from types import SimpleNamespace
        tree = ast.parse((WORLD / 'EnemyRoomLogic.py').read_text('utf-8'))
        compiler = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'NativeRoomCompiler')
        method = next(n for n in compiler.body if isinstance(n, ast.FunctionDef) and n.name == 'call')
        namespace = {'SIMPLE_HELPERS': {}, 'FORMULAS': {}}
        for node in tree.body:
            if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in {
                    'SHUFFLED_WATER_FORMULAS', 'WATER_FORMULAS'}:
                namespace[node.targets[0].id] = ast.literal_eval(node.value)
        exec(compile(ast.Module(body=[method], type_ignores=[]), '<room-call>', 'exec'), namespace)
        for songs in (0, 1):
            for doors in (0, 1):
                opts = SimpleNamespace(shuffle_dungeon_doors=SimpleNamespace(value=doors),
                                       song_check_locations=SimpleNamespace(value=songs))
                obj = SimpleNamespace(world=SimpleNamespace(options=opts), bundle=lambda rr: None,
                                      expr=lambda expression, rr: expression)
                for level in ('WL_LOW', 'WL_MID', 'WL_HIGH', 'WL_LOW_OR_MID', 'WL_HIGH_OR_MID'):
                    with self.subTest(songs=songs, doors=doors, level=level):
                        formula = namespace['call'](obj, 'WaterLevel', [level], '')
                        self.assertEqual('COULD_' in formula, not (songs or doors))

    def test_every_private_room_has_structural_route(self):
        entry_regions = {
            'RR_DEKU_TREE_ENTRYWAY','RR_DODONGOS_CAVERN_ENTRYWAY','RR_JABU_JABUS_BELLY_ENTRYWAY',
            'RR_FOREST_TEMPLE_ENTRYWAY','RR_FIRE_TEMPLE_ENTRYWAY','RR_WATER_TEMPLE_ENTRYWAY',
            'RR_SPIRIT_TEMPLE_ENTRYWAY','RR_SHADOW_TEMPLE_ENTRYWAY','RR_BOTW_ENTRYWAY',
            'RR_ICE_CAVERN_ENTRYWAY','RR_GERUDO_TRAINING_GROUND_ENTRYWAY','RR_GANONS_CASTLE_ENTRYWAY',
        }
        self.assertTrue(entry_regions <= GRAPH.keys())
        reached = set(entry_regions)
        queue = list(entry_regions)
        while queue:
            node = queue.pop()
            for edge in GRAPH[node]['exits']:
                destination = edge['target']
                if destination in GRAPH and destination not in reached:
                    reached.add(destination)
                    queue.append(destination)
        self.assertEqual(reached,set(GRAPH),f'No structural path: {set(GRAPH)-reached}')

    def test_native_boulder_gate_and_adult_crawl_behavior(self):
        from types import SimpleNamespace
        source = ast.parse((WORLD/'EnemyRoomLogic.py').read_text(encoding='utf-8'))
        cls = next(n for n in source.body if isinstance(n,ast.ClassDef) and n.name=='NativeRoomCompiler')
        fn = next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='call')
        # Test the actual method body, with only its package import removed;
        # the import's real definitions are provided from the source constants.
        fn = ast.fix_missing_locations(ast.parse(ast.unparse(fn)).body[0])
        for conditional in ast.walk(fn):
            if isinstance(conditional,ast.If) and 'LogicHasBoulderSoul' in ast.unparse(conditional.test):
                conditional.body=[n for n in conditional.body if not isinstance(n,ast.ImportFrom)]
        regional = ast.parse((WORLD/'RegionalObjectSouls.py').read_text(encoding='utf-8'))
        names = next(ast.literal_eval(node.value) for node in regional.body
                     if isinstance(node,ast.Assign) and any(
                         isinstance(target,ast.Name) and target.id=='AREA_NAMES' for target in node.targets))
        class StubHelper:
            def can_crawl(self,b): return ('cross-age-crawl',b)
            def extreme_requirement(self,b,*args):return ('requires',b,*args)
        namespace = {
            'OptionError':ValueError, 'SIMPLE_HELPERS':{}, 'FORMULAS':{},
            'CAPABILITIES':{'RG_CRAWL':('shuffle_crawl','Crawl')},
            'H':StubHelper(), 'AREA_NAMES':names,
            'soul_for_area':lambda kind,mode,area:kind if mode==1 else f'{kind} - {area}',
            'Has':lambda item:('item',item), 'True_':lambda:True,
        }
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),
                     '<native-boulder-source-method>','exec'),namespace)
        compiled = namespace['call']
        state = SimpleNamespace(options=SimpleNamespace(shuffle_boulder_soul=SimpleNamespace(value=0)))
        subject = SimpleNamespace(bundle=lambda rr:('physical-region',rr),world=state)
        gate = ['RCAREA_GANONS_CASTLE','RAND_INF_GOLDEN_BOULDER_SOUL','RAND_INF_GOLDEN_BOULDER_SOUL_REGION_0']
        self.assertTrue(compiled(subject,'LogicHasBoulderSoul',gate,'RR_GANONS_CASTLE_MAIN'))
        state.options.shuffle_boulder_soul.value=1
        self.assertEqual(compiled(subject,'LogicHasBoulderSoul',gate,'RR_GANONS_CASTLE_MAIN'),
                         ('item','Golden Boulder Soul'))
        state.options.shuffle_boulder_soul.value=2
        self.assertEqual(compiled(subject,'LogicHasBoulderSoul',gate,'RR_GANONS_CASTLE_MAIN'),
                         ('item',"Golden Boulder Soul - Ganon's Castle"))
        spirit = ['RCAREA_SPIRIT_TEMPLE','RAND_INF_BOULDER_SOUL','RAND_INF_NORMAL_BOULDER_SOUL_REGION_0']
        self.assertEqual(compiled(subject,'LogicHasBoulderSoul',spirit,'RR_SPIRIT_TEMPLE_SUN_ON_FLOOR_2F'),
                         ('item','Normal Boulder Soul - Spirit Temple'))
        self.assertEqual(compiled(subject,'CanUse',['RG_CRAWL'],'RR_BOTW_MIDDLE'),
                         ('cross-age-crawl',('physical-region','RR_BOTW_MIDDLE')))

    def test_native_effective_health_survival_gate(self):
        from types import SimpleNamespace
        source=ast.parse((WORLD/'EnemyRoomLogic.py').read_text(encoding='utf-8'))
        cls=next(n for n in source.body if isinstance(n,ast.ClassDef) and n.name=='NativeRoomCompiler')
        fn=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='node')
        class Rule:
            def __init__(self, text):self.text=text
            def __and__(self,other):return Rule(f'({self.text} AND {other.text})')
            def __or__(self,other):return Rule(f'({self.text} OR {other.text})')
        helper=SimpleNamespace(
            effective_health_at_least=lambda b,count:Rule(f'HEARTS_{count}'),
            has_item=lambda item,b:Rule(f'HAS_{item}'))
        namespace={'H':helper,'Items':SimpleNamespace(DOUBLE_DEFENSE='DOUBLE_DEFENSE'),
                   'OptionError':ValueError}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),
                     '<native-health-source-method>','exec'),namespace)
        method=namespace['node']
        subject=SimpleNamespace(bundle=lambda rr:'health-bundle')
        subject.node=lambda data,rr:method(subject,data,rr)
        result=method(subject,('compare','>',('call','EffectiveHealth',()),('constant',32)),
                      'RR_FIRE_TEMPLE_NARROW_PATH_ROOM')
        self.assertEqual(result.text,'(HEARTS_3 OR (HAS_DOUBLE_DEFENSE AND HEARTS_2))')

    def test_source_drift_regressions_have_native_expression_support(self):
        src = (WORLD/'EnemyRoomLogic.py').read_text(encoding='utf-8')
        self.assertIn("name=='LogicHasBoulderSoul'",src)
        self.assertIn("name=='CanUse' and token=='RG_CRAWL'",src)
        self.assertIn('return H.can_crawl(b)',src)
        self.assertIn("left==('call','EffectiveHealth',())",src)
        self.assertIn("'RAND_INF_GOLDEN_BOULDER_SOUL': 'Golden Boulder Soul'",src)
        self.assertIn("'RAND_INF_BOULDER_SOUL': 'Normal Boulder Soul'",src)
        water = GRAPH['RR_WATER_TEMPLE_ENTRYWAY']['exits']
        self.assertEqual(next(e['condition'] for e in water if e['target']=='RR_LH_FROM_WATER_TEMPLE'),
                         'logic->HasItem(RG_BRONZE_SCALE)')
        for rr in ('RR_GANONS_CASTLE_FIRE_TRIAL_FROM_OPEN','RR_GANONS_CASTLE_FIRE_TRIAL_FROM_BARRED'):
            self.assertIn('LogicHasBoulderSoul',GRAPH[rr]['events'][0]['condition'])

if __name__=='__main__':
    unittest.main()
