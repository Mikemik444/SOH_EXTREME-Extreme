"""SOH_EXTREME: directional Zora River access and grotto Gossip Read reporting.

Source-only tests. These intentionally do not claim to execute the actual game.
The state matrix evaluates the real Python connection lambdas extracted by AST.
"""
from __future__ import annotations

import ast
import itertools
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

WORLD = Path(__file__).resolve().parents[1]
ROOT = WORLD.parents[1]
ZR = WORLD / '_vendor_oot_soh/location_access/overworld/zoras_river.py'
ZD = WORLD / '_vendor_oot_soh/location_access/overworld/zoras_domain.py'
CATALOG = WORLD / 'GossipReadCatalog.json'
GOSSIP_H = ROOT / 'src/overlays/actors/ovl_En_Gs/z_en_gs.h'
GOSSIP_C = ROOT / 'src/overlays/actors/ovl_En_Gs/z_en_gs.c'
CLIENT = ROOT / 'soh/Network/Archipelago'


def extract_edge(path: Path, start: str, destination: str):
    """Compile the exact lambda for one specific authored directed edge."""
    source = path.read_text(encoding='utf-8')
    tree = ast.parse(source, filename=str(path))
    matches = []
    for call in (node for node in ast.walk(tree) if isinstance(node, ast.Call)):
        if not isinstance(call.func, ast.Name) or call.func.id != 'connect_regions' or len(call.args) < 3:
            continue
        node = call.args[0]
        if not isinstance(node, ast.Attribute) or node.attr != start:
            continue
        if not isinstance(call.args[2], ast.List):
            continue
        for entry in call.args[2].elts:
            if not isinstance(entry, ast.Tuple) or len(entry.elts) < 2:
                continue
            dest = entry.elts[0]
            if isinstance(dest, ast.Attribute) and dest.attr == destination:
                assert isinstance(entry.elts[1], ast.Lambda), (start, destination)
                matches.append(entry.elts[1])
    if len(matches) != 1:
        raise AssertionError(f'Expected one {start}->{destination} rule, got {len(matches)}')
    expr = ast.fix_missing_locations(ast.Expression(body=matches[0]))
    return compile(expr, str(path), 'eval')


class DownstreamAccessTests(unittest.TestCase):
    def test_actual_one_way_connections_do_not_share_upstream_obstacle(self):
        downstream = extract_edge(ZR, 'ZORA_RIVER', 'ZR_FRONT')
        upstream = extract_edge(ZR, 'ZR_FRONT', 'ZORA_RIVER')
        to_field = extract_edge(ZR, 'ZR_FRONT', 'HYRULE_FIELD')
        from_shortcut = extract_edge(ZR, 'ZR_FROM_SHORTCUT', 'ZORA_RIVER')
        from_waterfall = extract_edge(ZR, 'ZR_BEHIND_WATERFALL', 'ZORA_RIVER')
        from_domain = extract_edge(ZD, 'ZORAS_DOMAIN', 'ZR_BEHIND_WATERFALL')

        combinations = 0
        for (adult, shuffled_swim, swim_owned, silver, iron, cross_age, climb,
             boulder, hover) in itertools.product((False, True), repeat=9):
            # Force distinct age and gear cases rather than conflating the
            # cross-age unlock with actual Adult Link access.
            has_swim = not shuffled_swim or swim_owned
            boots_usable = iron and has_swim and (adult or cross_age)
            context = {
                'is_adult': lambda _b, adult=adult: adult,
                'can_swim': lambda _b, swim=has_swim: swim,
                'has_item': lambda item, _b, silver=silver: silver if item == 'SILVER_SCALE' else False,
                'can_use': lambda item, _b, boots=boots_usable, hover=hover: (boots if item == 'IRON_BOOTS' else hover if item == 'HOVER_BOOTS' else False),
                'can_pass_zr_front_boulders': lambda _b: adult or silver or boulder or hover,
                'blast_or_smash': lambda _b, boulder=boulder: boulder,
                'Items': SimpleNamespace(SILVER_SCALE='SILVER_SCALE', IRON_BOOTS='IRON_BOOTS', HOVER_BOOTS='HOVER_BOOTS'),
                'True_': lambda: True,
            }
            descend = eval(downstream, context)(None)
            ascend = eval(upstream, context)(None)
            shortcut = eval(from_shortcut, context)(None)
            field = eval(to_field, context)(None)
            domain = eval(from_domain, context)(None)
            waterfall = eval(from_waterfall, context)(None)
            self.assertEqual(descend, has_swim)
            self.assertEqual(ascend, adult or silver or boulder or hover)
            self.assertEqual(shortcut, silver or boots_usable)
            self.assertTrue(field)
            self.assertTrue(domain)
            self.assertTrue(waterfall)
            # A child with Boots+Swim+Cross-Age can travel from Lost Woods
            # to Hyrule Field even without the upstream Boulder gate.
            if not adult and not silver and iron and cross_age and has_swim and not boulder and not hover:
                self.assertTrue(shortcut and descend and field)
                self.assertFalse(ascend)
            combinations += 1
        self.assertEqual(combinations, 512)

    def test_native_zora_graph_matches_downstream_and_preserves_upstream(self):
        native = ROOT / 'soh/Enhancements/randomizer/location_access/overworld/zoras_river.cpp'
        text = native.read_text(encoding='utf-8')
        front = text.split('areaTable[RR_ZR_FRONT] =', 1)[1].split('areaTable[RR_ZORAS_RIVER] =', 1)[0]
        upper = text.split('areaTable[RR_ZORAS_RIVER] =', 1)[1].split('areaTable[RR_ZR_ATOP_LADDER] =', 1)[0]
        # The boulder gate applies only while climbing upstream.
        self.assertIn('ENTRANCE(RR_ZORAS_RIVER,  logic->IsAdult || logic->HasItem(RG_SILVER_SCALE)', front)
        self.assertIn('LogicHasBoulderSoul(', front)
        self.assertIn('ENTRANCE(RR_ZR_FRONT,            logic->HasItem(RG_BRONZE_SCALE))', upper)
        self.assertNotIn('ENTRANCE(RR_ZR_FRONT,            logic->IsAdult ||', upper)
        # Swim can be innate when Shuffle Swim is disabled, or an actual
        # received ability when enabled. Never count the inventory's age as Swim.
        native_logic = ROOT / 'soh/Enhancements/randomizer/logic.cpp'
        if native_logic.is_file():
            self.assertIn('RG_BRONZE_SCALE', native_logic.read_text(encoding='utf-8'))

    def test_entrance_and_song_rules_are_not_bypassed(self):
        source = ZR.read_text(encoding='utf-8')
        self.assertIn('Options', (WORLD/'Options.py').read_text())
        self.assertIn('can_use(Items.ZELDAS_LULLABY, bundle)', source)
        self.assertIn('song_check_locations', source)
        self.assertIn('can_reach_zr_raised_ledge(bundle)', source)
        self.assertIn('(Regions.ZR_FROM_SHORTCUT, lambda bundle: has_item(', source)


class GrottoReportingTests(unittest.TestCase):
    def test_grotto_reads_use_the_same_destination_as_finder(self):
        stones = [r for r in json.loads(CATALOG.read_text())['checks'] if r['scene'] == 'SCENE_GROTTOS']
        self.assertEqual(len(stones), 11)
        offsets = dict(re.findall(r'\{ (RC_\w+_GROTTO_GOSSIP_STONE), SCENE_GROTTOS, (GROTTO_\w+_OFFSET) \}',
                                  (CLIENT/'FinderSceneOverrides.inc').read_text()))
        rows = re.findall(r'\{ SCENE_GROTTOS, (GROTTO_\w+_OFFSET), (\d+)LL \}',
                          (CLIENT/'GossipReadChecks.h').read_text())
        self.assertEqual(len(rows), 11)
        self.assertEqual(dict(rows), {offsets[r['rc']]: str(r['id']) for r in stones})
        self.assertNotIn('#define Actor_ProcessTalkRequest', GOSSIP_H.read_text())
        self.assertIn('Archipelago_ReportGossipStoneRead(actor->params);', (CLIENT/'ArchipelagoClient.cpp').read_text())

    def test_c_talk_hook_compiles_and_de_duplicates(self):
        cc, cxx = shutil.which('gcc') or shutil.which('clang'), shutil.which('g++') or shutil.which('clang++')
        if not cc or not cxx:
            self.skipTest('C and C++ compilers required')
        # Exercise the actual accepted-talk branch and the shared C++ reporter.
        actor = GOSSIP_C.read_text()
        start = actor.index('if (Actor_ProcessTalkRequest(&this->actor, play))')
        branch = actor[start:actor.index('this->unk_19C = 2;', start)]
        code = '''#include "GossipReadChecks.h"
#define SCENE_GROTTOS 99
typedef struct { int16_t params; } Actor;
typedef struct { Actor actor; } EnGs;
typedef struct { int sceneNum; } PlayState;
static int accept;
static int Actor_ProcessTalkRequest(Actor* actor, PlayState* play) {(void)actor;(void)play;return accept;}
void read_stone(int scene, int16_t params, int accepted) {
    EnGs stone={{params}}, *this=&stone;
    PlayState state={scene}, *play=&state;
    accept=accepted;
''' + branch + '}\n}\n'
        native = (CLIENT/'ArchipelagoClient.cpp').read_text()
        start = native.index('extern "C" void Archipelago_ReportGossipStoneRead(')
        reporter = native[start:native.index('\n}', start)+2]
        resolver = native.index('static int64_t CurrentInteractionCheck(')
        reporter = native[resolver:native.index('\n}', resolver)+2] + '\n' + reporter
        header = (CLIENT/'GossipReadChecks.h').read_text()
        names = sorted(set(re.findall(r'\bSCENE_\w+', header)) - {'SCENE_GROTTOS'})
        defines = ''.join(f'#define {name} {i}\n' for i, name in enumerate(names))
        enums = (ROOT/'soh/Enhancements/randomizer/randomizerEnums/RandomizerMiscEnums.h').read_text()
        for value, name in re.findall(r'/\* (0x\w+) \*/ RANDO_ENUM_ITEM\((GROTTO_\w+_OFFSET)\)', enums):
            defines += f'#define {name} {value}\n'
        probe = defines + '''#define SCENE_GROTTOS 99
#include "GossipReadChecks.h"
#include <cassert>
bool Archipelago_DarkMQ(int){return false;}
namespace SohExtreme {
int64_t FindMQStone(int,int){assert(false);return 0;}
int64_t MQSlot(int64_t,bool,bool){assert(false);return 0;}
}
extern "C" void read_stone(int, int16_t, int);
static struct Play { int sceneNum; } state{SCENE_GROTTOS}, *gPlayState=&state;
static int destination=0x13;
bool LINK_IS_CHILD=true, splitReads=false;
constexpr int64_t kInteractionAdultOffset=70000000;
bool InteractionOptionOn(const char*) {return splitReads;}
static int Grotto_CurrentGrotto() { return destination; }
struct ArchipelagoClient {
    bool playing=true, active=true;
    int64_t submitted=-1;
    int reports=0;
    static ArchipelagoClient& GetInstance() { static ArchipelagoClient client; return client; }
    bool IsGameplaySessionActive() { return playing; }
    bool IsLocationActive(int64_t) { return active; }
    bool IsLocationSubmitted(int64_t id) { return submitted==id; }
    void SendLocation(int64_t id, bool) { submitted=id; ++reports; }
};
''' + reporter + '''
int main() {
    auto& client=ArchipelagoClient::GetInstance();
    read_stone(99, 0x3800, 0);
    state.sceneNum=42;
    read_stone(42, 0x3800, 1);
    state.sceneNum=SCENE_GROTTOS;
    assert(client.reports==0);
    read_stone(99, 0x3800, 1);
    assert(client.submitted==9780028 && client.reports==1);
    Archipelago_ReportGossipStoneRead(0x3800);
    read_stone(99, 0x3800, 1);
    assert(client.reports==1);
    destination=0x14;
    read_stone(99, 0x3800, 1);
    assert(client.submitted==9780027 && client.reports==2);
    destination=-1;
    read_stone(99, -22947, 1);
    destination=0x13;
    client.active=false;
    read_stone(99, 0x3800, 1);
    client.active=true; client.playing=false;
    read_stone(99, 0x3800, 1);
    assert(client.reports==2);
    client.playing=true;
    state.sceneNum=SCENE_ZORAS_FOUNTAIN;
    read_stone(SCENE_ZORAS_FOUNTAIN, 15362, 0);
    read_stone(SCENE_ZORAS_FOUNTAIN, 0, 1);
    assert(client.reports==2);
    read_stone(SCENE_ZORAS_FOUNTAIN, 15362, 1);
    read_stone(SCENE_ZORAS_FOUNTAIN, 14594, 1);
    assert(client.submitted==9780038 && client.reports==3);
    read_stone(SCENE_ZORAS_FOUNTAIN, 14849, 1);
    read_stone(SCENE_ZORAS_FOUNTAIN, 14337, 1);
    assert(client.submitted==9780039 && client.reports==4);
    client.active=false;
    read_stone(SCENE_ZORAS_FOUNTAIN, 15362, 1);
    assert(client.reports==4);
    state.sceneNum=SCENE_GROTTOS;
    client.active=true; destination=0x13; splitReads=true; LINK_IS_CHILD=false;
    read_stone(99, 0x3800, 1);
    assert(client.submitted==79780028 && client.reports==5);
    Archipelago_ReportGossipStoneRead(0x3800);
    assert(client.reports==5);
}
'''
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'read.c').write_text(code)
            (root/'probe.cpp').write_text(probe)
            flags = ['-Wall', '-Wextra', '-Werror', '-I', str(CLIENT)]
            subprocess.run([cc, '-std=c11', *flags, '-c', 'read.c', '-o', 'read.o'], cwd=root, check=True)
            subprocess.run([cxx, '-std=c++17', *flags, 'probe.cpp', 'read.o', '-o', 'probe'], cwd=root, check=True)
            subprocess.run([str(root/'probe')], check=True)


class AgeRouteTests(unittest.TestCase):
    @staticmethod
    def functions(path, *names):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        tree.body = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name in names]
        context = {'Rule': bool}
        exec(compile(tree, str(path), 'exec'), context)
        return context

    def test_child_only_boulders(self):
        ctx = self.functions(WORLD / '_vendor_oot_soh/LogicHelpers.py',
                             'can_break_dc_entrance_boulder', 'can_pass_zr_front_boulders')
        dc = extract_edge(ZR.with_name('death_mountain_trail.py'), 'DEATH_MOUNTAIN_TRAIL',
                          'DODONGOS_CAVERN_ENTRYWAY')
        zr = extract_edge(ZR, 'ZR_FRONT', 'ZORA_RIVER')
        ctx['Items'] = SimpleNamespace(GORONS_BRACELET='bracelet', SILVER_SCALE='scale', HOVER_BOOTS='boots')
        for adult, soul, bombs, bracelet, hammer, scale, hover in itertools.product((False, True), repeat=7):
            ctx.update(is_child=lambda b: not adult, is_adult=lambda b: adult,
                       extreme_requirement=lambda b, opt, kind: soul and opt == 'shuffle_boulder_soul'
                       and kind == 'Normal Boulder Soul',
                       has_item=lambda item, b: {'scale': scale, 'bracelet': bracelet}[item],
                       can_use=lambda item, b: item == 'boots' and hover,
                       has_explosives=lambda b: bombs, blast_or_smash=lambda b: bombs or hammer)
            self.assertEqual(ctx['can_break_dc_entrance_boulder'](None), not adult and soul and (bombs or bracelet))
            self.assertEqual(eval(dc, ctx)(None), adult or soul and (bombs or bracelet))
            self.assertEqual(eval(zr, ctx)(None), adult or scale or hover or soul and (bombs or hammer))

    def test_trail_boulders_before_summit(self):
        trail = ZR.with_name('death_mountain_trail.py')
        ctx = self.functions(trail, '_can_break_trail_boulder')
        ctx.update(Items=SimpleNamespace(GORONS_BRACELET='bracelet', HOVER_BOOTS='boots',
                                         HYLIAN_SHIELD='shield', NAYRUS_LOVE='nayru'),
                   LocalEvents=SimpleNamespace(DMT_BEAN_PLANTED='bean'),
                   Tricks=SimpleNamespace(DMT_CLIMB_HOVERS='hover'))
        summit = eval(extract_edge(trail, 'DEATH_MOUNTAIN_TRAIL', 'DEATH_MOUNTAIN_SUMMIT'), ctx)
        fairy = eval(extract_edge(trail, 'DEATH_MOUNTAIN_SUMMIT', 'DMT_GREAT_FAIRY_FOUNTAIN'), ctx)
        for args in itertools.product((False, True), repeat=10):
            adult, soul, blast, climb, shield, nayru, bean, bracelet, boots, trick = args
            ctx.update(is_adult=lambda b: adult, can_climb=lambda b: climb,
                       extreme_requirement=lambda b, opt, kind: soul and opt == 'shuffle_boulder_soul'
                       and kind == 'Normal Boulder Soul',
                       blast_or_smash=lambda b: blast,
                       has_item=lambda item, b: {'bean': bean, 'bracelet': bracelet, 'shield': shield}[item],
                       can_use=lambda item, b: {'boots': boots, 'nayru': nayru}[item],
                       can_do_trick=lambda name, b: trick and name == 'hover')
            bypass = adult and ((bean and bracelet) or (boots and trick))
            self.assertEqual(summit(None), climb and (adult or shield or nayru)
                             and ((soul and blast) or bypass), args)
            self.assertEqual(fairy(None), blast, args)

    def test_trail_boulder_and_small_rock_are_independent(self):
        trail = ZR.with_name('death_mountain_trail.py').read_text(encoding='utf-8')
        self.assertEqual(trail.count('(Regions.DMT_COW_GROTTO, _can_break_trail_boulder)'), 2)
        native = ROOT / 'soh/Enhancements/randomizer/location_access/overworld/death_mountain_trail.cpp'
        if native.exists():
            lines = native.read_text(encoding='utf-8').splitlines()
            for key in ('RR_DEATH_MOUNTAIN_ROCKFALL', 'RR_DMT_COW_GROTTO'):
                edge = next(line for line in lines if 'ENTRANCE(' + key + ',' in line)
                self.assertIn('LogicHasBoulderSoul(RCAREA_DEATH_MOUNTAIN_TRAIL, RAND_INF_BOULDER_SOUL,', edge)
                self.assertIn('BlastOrSmash()', edge)
                self.assertNotIn('CanBreakRocks()', edge)
            small = next(line for line in lines if 'LOCATION(RC_DMT_SUMMIT_ROCK,' in line)
            self.assertIn('LogicHasRockSoul(RCAREA_DEATH_MOUNTAIN_TRAIL)', small)

    def test_goron_shop_wall_and_shutter(self):
        gc = ZR.with_name('goron_city.py')
        ctx = self.functions(gc, 'can_break_shop_wall')
        ctx.update(Items=SimpleNamespace(GORONS_BRACELET='lift', FAIRY_BOW='bow'),
                   LocalEvents=SimpleNamespace(GC_CHILD_FIRE_LIT='fire', GC_STOP_ROLLING_GORON_AS_ADULT='talk'))
        entry = eval(extract_edge(gc, 'GORON_CITY', 'GC_SHOP'), ctx)
        for adult, blast, lift, fire, bow, talk in itertools.product((False, True), repeat=6):
            ctx.update(is_adult=lambda b: adult, is_child=lambda b: not adult, blast_or_smash=lambda b: blast,
                       can_use=lambda item, b: item == 'bow' and bow,
                       has_item=lambda item, b: {'lift': lift, 'fire': fire, 'talk': talk}[item])
            wall = not adult and (blast or lift or fire or bow)
            self.assertEqual(ctx['can_break_shop_wall'](None), wall)
            self.assertEqual(entry(None), talk if adult else wall)
        source = (WORLD / 'DestructibleChecks.py').read_text(encoding='utf-8')
        shop = source.split("elif row['id'] == 9820028:", 1)[1].split("elif ", 1)[0]
        self.assertIn('rule=can_break_shop_wall(bundle)', shop)

    def test_kokiri_bean_platform_each_pickup(self):
        path = ZR.with_name('kokiri_forest.py')
        ctx = self.functions(path, 'bean_platform_rupee')
        ctx.update(Items=SimpleNamespace(BOOMERANG='boom', HOVER_BOOTS='hover'),
                   LocalEvents=SimpleNamespace(KF_BEAN_PLANTED='planted'), False_=lambda: False)
        prefix = 'KF_BEAN_PLATFORM_'
        checks = {}
        for t in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
            if (isinstance(t, ast.Tuple) and len(t.elts) == 2 and isinstance(t.elts[0], ast.Attribute)
                    and t.elts[0].attr.startswith(prefix)):
                checks[t.elts[0].attr[len(prefix):]] = eval(compile(ast.Expression(t.elts[1]), str(path), 'eval'), ctx)
        self.assertEqual(set(checks), {'RUPEE' + str(i) for i in range(1, 7)} | {'RED_RUPEE'})
        for adult, planted, ledge, hover, boom in itertools.product((False, True), repeat=5):
            ctx.update(is_adult=lambda b: adult, has_item=lambda item, b: item == 'planted' and planted,
                       can_use=lambda item, b: {'boom': boom, 'hover': hover}[item],
                       can_reach_kf_upper_ledge=lambda b: ledge)
            for name, check in checks.items():
                lower = boom and name in {'RUPEE1', 'RUPEE2', 'RUPEE6'}
                self.assertEqual(check(None), adult and (planted or lower or ledge and (boom or hover)), name)


if __name__ == '__main__':
    unittest.main()
