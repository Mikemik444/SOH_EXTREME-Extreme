"""Gossip Read checks: stable actor matching, native/AP coverage, gated routes.

These tests also guard against accidentally turning hints or fairy summons into
conversation checks, or adding the ambiguous statues excluded from the catalog.
"""
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

WORLD=Path(__file__).resolve().parents[1]
ROOT=WORLD.parents[1]
CLIENT=ROOT/'soh/Network/Archipelago'
SOURCE=ROOT/'soh/Enhancements/randomizer/location_list.cpp'
STONES=json.loads((WORLD/'GossipReadCatalog.json').read_text())['checks']

class GossipReadTests(unittest.TestCase):
    def test_unique_stable_actor_namespace(self):
        self.assertEqual(len(STONES),40)
        self.assertEqual({r['id'] for r in STONES},set(range(9780000,9780040)))
        self.assertEqual(len({(r['scene'],r['params']) for r in STONES}),40)
        self.assertTrue(all(r['scene']!='SCENE_ID_MAX' and r['params']!=0 for r in STONES))
        self.assertIn('RC_TOT_LEFTMOST_GOSSIP_STONE',{r['rc'] for r in STONES})
        self.assertIn('RC_ZF_JABU_GOSSIP_STONE',{r['rc'] for r in STONES})

    def test_all_40_match_native_hint_stone_actor_ids(self):
        text=SOURCE.read_text()
        for r in STONES:
            pattern=(r'locationTable\['+re.escape(r['rc'])+
                     r'\].*Location::HintStone\([^;]+?'+re.escape(r['scene'])+
                     r',\s*'+str(r['params'])+r'\s*,')
            if r['rc'].startswith(('RC_TOT_', 'RC_ZF_')):
                # Native HintStone data has scene=SCENE_ID_MAX/params=0;
                # the real actors are correctly mapped in randomizer.cpp.
                special=(ROOT/'soh/Enhancements/randomizer/randomizer.cpp').read_text()
                self.assertIn('case '+str(r['params'])+':',special)
                self.assertIn('specialRc = '+r['rc']+';',special)
            else:
                self.assertRegex(text,pattern)
            self.assertIn('Locations.'+r['fairy'],(WORLD/'_vendor_oot_soh/Locations.py').read_text())
        # Audited physical parent providers must occur in a region rule file.
        rules='\n'.join(p.read_text() for p in (WORLD/'_vendor_oot_soh/location_access').rglob('*.py'))
        for r in STONES:
            self.assertIn('Locations.'+r['fairy'],rules)

    def test_native_first_dialogue_only_and_not_fairy_or_npc(self):
        native=(CLIENT/'ArchipelagoClient.cpp').read_text()
        source=(WORLD/'GossipRead.py').read_text()
        self.assertIn('actor->id == ACTOR_EN_GS',native)
        self.assertIn('client.IsLocationActive(id) && !client.IsLocationSubmitted(id)',native)
        self.assertIn('client.SendLocation(id, true)',native)
        self.assertLess(native.index('actor->id == ACTOR_EN_GS'),native.index('ReportNpcSpeechLocation(Archipelago_ConversationForActor(actor))'))
        self.assertIn('GossipRead.create_locations(self, actual_regions)',(WORLD/'__init__.py').read_text())
        self.assertIn('GossipRead.install_rules(self)',(WORLD/'__init__.py').read_text())
        self.assertNotIn('can_play_song',source)
        self.assertNotIn('can_interact_npc',source)

    def test_physical_obstacles_and_tracker_scene_resolved(self):
        source=(WORLD/'GossipRead.py').read_text()
        for name in ('GC_MAZE_GOSSIP_STONE_FAIRY','DMC_GOSSIP_STONE_FAIRY',
                     'ZR_NEAR_GROTTOS_GOSSIP_STONE_FAIRY','DODONGOS_CAVERN_GOSSIP_STONE_FAIRY'):
            self.assertIn(name,source)
        self.assertIn('H.extreme_requirement(b, "shuffle_boulder_soul", "Normal Boulder Soul")', source)
        for gate in ('blast_or_smash','fire_timer_at_least','can_reach_zr_raised_ledge','can_break_mud_walls'):
            self.assertIn('H.'+gate,source)
        native=(ROOT/'soh/Enhancements/randomizer/randomizer_check_tracker.cpp').read_text()
        self.assertIn('GossipReadFinder.inc',native)
        self.assertIn('return FinderNativeScene(readStones[id - 9780000])',native)
        self.assertIn('id >= 9780034',native)
        self.assertIn('SCENE_TEMPLE_OF_TIME_EXTERIOR_RUINS',native)
        self.assertIn('RCAREA_MARKET, -1',native)
        mapped=re.findall(r'RC_[A-Z0-9_]+',(CLIENT/'GossipReadFinder.inc').read_text())
        self.assertEqual(mapped,[r['rc'] for r in STONES])

    def test_cpp_lookup_compiles_and_resolves_every_stone(self):
        scenes=list(dict.fromkeys([r['scene'] for r in STONES] + ['SCENE_TEMPLE_OF_TIME_EXTERIOR_NIGHT','SCENE_TEMPLE_OF_TIME_EXTERIOR_RUINS']))
        defs='\n'.join(f'#define {name} {i+1}' for i,name in enumerate(scenes))
        # Compare the same actor params across every destination, including
        # the shared open grotto. Do not feed synthetic HintStone keys as actors.
        offsets = dict(re.findall(r'\{ (RC_\w+_GROTTO_GOSSIP_STONE), SCENE_GROTTOS, (GROTTO_\w+_OFFSET) \}',
                                  (CLIENT/'FinderSceneOverrides.inc').read_text()))
        self.assertEqual(len(offsets), 11)
        for i, name in enumerate(offsets.values()):
            defs += f'\n#define {name} {i+1}'
        checks = ''
        for i, r in enumerate(STONES):
            args = f"{r['scene']}, {r['params']}"
            if r['scene'] == 'SCENE_GROTTOS':
                checks += f'\n    if (SohExtreme::FindGossipReadCheck({args}) != -1) return 102;'
                args = f"SCENE_GROTTOS, 0x3800, {offsets[r['rc']]}"
            checks += f"\n    if (SohExtreme::FindGossipReadCheck({args}) != {r['id']}LL) return {i+1};"
        for variant in ('SCENE_TEMPLE_OF_TIME_EXTERIOR_NIGHT','SCENE_TEMPLE_OF_TIME_EXTERIOR_RUINS'):
            for r in STONES[34:38]:
                checks += '\n    if (SohExtreme::FindGossipReadCheck('+variant+', '+str(r['params'])+') != '+str(r['id'])+'LL) return 200;' 
        code='''#include <cstdint>\n'''+defs+'''\n#include "GossipReadChecks.h"\nint main() {\n'''+checks+'''\n    if(SohExtreme::FindGossipReadCheck(SCENE_DODONGOS_CAVERN,15892)!=9780003LL) return 101;
    if(SohExtreme::FindGossipReadCheck(SCENE_ZORAS_FOUNTAIN,14594)!=9780038LL) return 103;
    if(SohExtreme::FindGossipReadCheck(SCENE_ZORAS_FOUNTAIN,14337)!=9780039LL) return 104;
    if(SohExtreme::FindGossipReadCheck(SCENE_ZORAS_FOUNTAIN,0)!=-1) return 105;
    if(SohExtreme::FindGossipReadCheck(9999,100)!=-1) return 100;\n    return 0;\n}\n'''
        with tempfile.TemporaryDirectory() as t:
            source=Path(t)/'gossip.cpp'
            exe=Path(t)/'gossip'
            source.write_text(code)
            subprocess.run(['g++','-std=c++17','-Wall','-Werror','-I',str(CLIENT),str(source),'-o',str(exe)],check=True,capture_output=True)
            result=subprocess.run([str(exe)],capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr)

if __name__=='__main__':unittest.main()
