"""Source-level integration tests for physical break checks and one-way grabs.

These tests intentionally inspect the real native call sites and compile the
physical actor lookup. A passing test does NOT substitute for running the game.
"""
import ast
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
WORLD = ROOT / 'archipelago/soh_extreme'
CLIENT = ROOT / 'soh/Network/Archipelago'
CATALOG = json.loads((WORLD / 'DestructibleCheckCatalog.json').read_text())['checks']
SOURCES = json.loads((WORLD / 'WallmasterPickupSources.json').read_text())


def _option_scopes():
    """Exercise the actual implemented enabled() function in isolation."""
    syntax = ast.parse((WORLD / 'DestructibleChecks.py').read_text())
    fn = next(n for n in syntax.body if isinstance(n, ast.FunctionDef) and n.name == 'enabled')
    module = ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[]))
    namespace = {}
    exec(compile(module, '<DestructibleChecks.enabled>', 'exec'), namespace)
    return namespace['enabled']


class DestructibleTests(unittest.TestCase):
    def test_stable_unique_physical_actor_ids_and_sources(self):
        self.assertEqual(len(CATALOG), 43)
        self.assertEqual(sum(r['kind'] == 'wall' for r in CATALOG), 35)
        self.assertEqual(sum(r['kind'] == 'boulder' for r in CATALOG), 1)
        self.assertEqual(sum(r['kind'] == 'web' for r in CATALOG), 7)
        self.assertEqual(len({r['id'] for r in CATALOG}), len(CATALOG))
        physical = [(r['scene'],r['room'],r['actor'],r['x'],r['y'],r['z']) for r in CATALOG]
        self.assertEqual(len(set(physical)), len(physical))
        self.assertEqual({r['region'] for r in CATALOG if r['scene'] >= 90}, {'DMC_UPPER_LOCAL','DESERT_COLOSSUS','GORON_CITY','DEATH_MOUNTAIN_TRAIL','DEATH_MOUNTAIN_SUMMIT'})
        graph=json.loads((WORLD/'EnemyRoomGraph.json').read_text())
        for row in CATALOG:
            if row['region'].startswith('RR_'):
                self.assertIn(row['region'], graph)
        self.assertTrue(all(r['method'] in ('blast','blast_or_smash','wall_blast_or_smash','fire_web','floor_web','dmt_bombstone') for r in CATALOG))

    def test_deku_bombable_wall_is_a_real_physical_check_with_source_gate(self):
        row = next(r for r in CATALOG if r['id'] == 9820021)
        self.assertEqual((row['scene'], row['room'], row['actor'],
                          row['x'], row['y'], row['z'], row['params']),
                         (0, 7, 89, -2345, -760, -381, 8210))
        self.assertEqual(row['region'], 'RR_DEKU_TREE_BASEMENT_BACK_LOBBY')
        self.assertEqual(row['method'], 'blast_or_smash')
        graph = json.loads((WORLD/'EnemyRoomGraph.json').read_text())
        exits = graph['RR_DEKU_TREE_BASEMENT_BACK_LOBBY']['exits']
        native = next(e for e in exits if e['target'] == 'RR_DEKU_TREE_BASEMENT_BACK_ROOM')
        self.assertIn('BlastOrSmash()', native['condition'])
        self.assertIn('HasFireSourceWithTorch()', native['condition'])
        endpoints = json.loads((WORLD/'EntranceCatalog.json').read_text())
        source = next(e for e in endpoints if e['id'] == 8199)
        self.assertEqual(source['source'],row['region'])
        self.assertEqual(source['target'],native['target'])
        rule_src = (WORLD/'DestructibleChecks.py').read_text()
        self.assertIn("H.blast_or_smash(bundle)", rule_src)
        self.assertIn("H.has_fire_source_with_torch(bundle)", rule_src)


    def test_goron_city_walls_and_dodongo_boulder_are_unique_checks(self):
        gc=[r for r in CATALOG if r['scene']==98]
        self.assertEqual(len(gc),5)
        self.assertEqual({r['id'] for r in gc},{9820022,9820023,9820024,9820025,9820028})
        self.assertEqual({r['params']&63 for r in gc},{1,2,4,5,6})
        shop=next(r for r in gc if r['id']==9820028)
        self.assertEqual((shop['room'],shop['actor'],shop['x'],shop['y'],shop['z']),
                         (3,89,-248,-3,-3))
        b=next(r for r in CATALOG if r['id']==9820029)
        self.assertEqual((b['scene'],b['room'],b['actor'],b['x'],b['y'],b['z']),
                         (96,0,463,-1610,677,-735))
        source=(ROOT/'src/overlays/actors/ovl_Bg_Spot16_Bombstone/z_bg_spot16_bombstone.c').read_text()
        self.assertIn('MegaSoul_CanUseBoulderAtActor(&this->actor)',source)
        self.assertIn('Archipelago_ReportLocation(9820029LL);',source)
        self.assertLess(source.index('Flags_SetEventChkInf(EVENTCHKINF_BOMBED_DODONGOS_CAVERN_ENTRANCE)'),
                        source.index('Archipelago_ReportLocation(9820029LL);'))
        rules=(WORLD/'DestructibleChecks.py').read_text()
        branch = rules.split("elif row['method']=='dmt_bombstone':", 1)[1].split("elif ", 1)[0]
        self.assertIn('H.can_break_dc_entrance_boulder(bundle)', branch)
        helpers = (WORLD / '_vendor_oot_soh/LogicHelpers.py').read_text()
        rule = helpers.split('def can_break_dc_entrance_boulder(', 1)[1].split('\ndef ', 1)[0]
        self.assertIn('is_child(bundle)', rule)
        self.assertIn('extreme_requirement(bundle, "shuffle_boulder_soul", "Normal Boulder Soul")', rule)

    def test_real_hit_can_report_after_a_permanent_switch_receipt(self):
        source = (ROOT/'src/overlays/actors/ovl_Obj_Switch/z_obj_switch.c').read_text()
        branch = source[source.index('if (((this->dyna.actor.params >> 4) & 7) == 0 &&'):]
        guard, body = branch.split('{', 1)
        self.assertIn('ObjSwitch_EyeIsHit(this)', guard)
        self.assertIn('this->jntSph.col.base.acFlags & AC_HIT', guard)
        self.assertIn('this->disableAcTimer <= 0', guard)
        self.assertIn('Flags_GetSwitch(play,', guard)
        self.assertEqual(body.split('}', 1)[0].strip(),
                         'Archipelago_OnSwitchInteraction(&this->dyna.actor, true);')

    def test_options_select_only_requested_scope(self):
        enabled = _option_scopes()
        examples = {
            'dungeon':next(r for r in CATALOG if r['kind']=='wall' and r['scene'] < 20),
            'overworld':next(r for r in CATALOG if r['kind']=='wall' and r['scene']==97),
            'web':next(r for r in CATALOG if r['kind']=='web'),
        }
        for mode in range(4):
            for web_on in (False, True):
                opt = SimpleNamespace(bombable_wall_checks=SimpleNamespace(value=mode),
                                      web_destruction_checks=SimpleNamespace(value=web_on))
                world = SimpleNamespace(options=opt, using_ut=False)
                self.assertEqual(enabled(world,examples['dungeon']),mode in (1,3))
                self.assertEqual(enabled(world,examples['overworld']),mode in (2,3))
                self.assertEqual(enabled(world,examples['web']),web_on)
        opt = SimpleNamespace(bombable_wall_checks=SimpleNamespace(value=3),
                              web_destruction_checks=SimpleNamespace(value=True))
        w = SimpleNamespace(options=opt, using_ut=True,
                            passthrough={'extreme_active_locations': [examples['web']['id']]})
        self.assertFalse(enabled(w,examples['dungeon']))
        self.assertTrue(enabled(w,examples['web']))

    def test_destroy_handlers_report_at_physical_destruction(self):
        handlers={
            'Bg_Breakwall':'ovl_Bg_Breakwall/z_bg_breakwall.c',
            'Bg_Ydan_Sp':'ovl_Bg_Ydan_Sp/z_bg_ydan_sp.c',
            'Bg_Hidan_Kowarerukabe':'ovl_Bg_Hidan_Kowarerukabe/z_bg_hidan_kowarerukabe.c',
            'Bg_Mizu_Bwall':'ovl_Bg_Mizu_Bwall/z_bg_mizu_bwall.c',
            'Bg_Jya_Bombiwa':'ovl_Bg_Jya_Bombiwa/z_bg_jya_bombiwa.c',
            'Bg_Spot17_Bakudankabe':'ovl_Bg_Spot17_Bakudankabe/z_bg_spot17_bakudankabe.c',
            'Bg_Spot11_Bakudankabe':'ovl_Bg_Spot11_Bakudankabe/z_bg_spot11_bakudankabe.c',
        }
        for actor,leaf in handlers.items():
            src=(ROOT/'src/overlays/actors'/leaf).read_text()
            calls=[m.start() for m in re.finditer('Archipelago_OnDestructibleDestroyed\\(',src)]
            with self.subTest(actor=actor):
                self.assertTrue(calls)
                for pos in calls:
                    if actor == 'Bg_Ydan_Sp' and pos > src.index('void BgYdanSp_WallWebIdle(BgYdanSp* this, PlayState* play) {'):
                        # Wall fire changes the home position. Both committed
                        # ignition paths must report the original coordinates.
                        block = src[pos:src.index('}', pos)]
                        self.assertLess(block.index('home.pos'), block.index('BgYdanSp_BurnWeb(this, play);'))
                        self.assertRegex(src[pos:pos+210], r'^[^;]+;\s*(?:Math_Vec3f_Copy\(&)?this->dyna.actor.home.pos')
                    else:
                        self.assertIn('Flags_SetSwitch(play,', src[max(pos-175,0):pos])
                self.assertIn('ArchipelagoC.h',src)
        web=(ROOT/'src/overlays/actors/ovl_Bg_Ydan_Sp/z_bg_ydan_sp.c').read_text()
        burn=web.split('void BgYdanSp_FloorWebIdle(BgYdanSp* this, PlayState* play) {',1)[1]
        self.assertLess(burn.index('BgYdanSp_BurnWeb(this, play);'),
                        burn.index('this->dyna.actor.home.pos.x = player->meleeWeaponInfo[0].tip.x;'))
        rules=(WORLD/'DestructibleChecks.py').read_text()
        self.assertIn("Has(event_item(flag))",rules)
        self.assertIn("H.has_fire_source_with_torch(bundle)",rules)

    def test_native_actor_lookup_compiles_for_every_catalog_entry(self):
        expressions=[]
        for i,r in enumerate(CATALOG):
            args=','.join(str(r[k]) for k in ('scene','room','actor','x','y','z'))
            expressions.append('if (SohExtreme::FindDestructibleCheck('+args+')!='+str(r['id'])+'LL) return '+str(i+1)+';')
        # Roomless falling webs resolve by unique physical actor, not an
        # arbitrary current room; unknown/ambiguous actors are never credited.
        w=next(r for r in CATALOG if r['kind']=='web' and r['method']=='floor_web')
        args=','.join(str(v) for v in (w['scene'],-1,w['actor'],w['x'],w['y'],w['z']))
        expressions.append('if (SohExtreme::FindDestructibleCheck('+args+')!='+str(w['id'])+'LL) return 77;')
        aliases=[(98,2,89,-609,398,1351,9820022),
                 (98,2,89,-508,398,1366,9820023),
                 (98,3,89,-404,400,1319,9820024),
                 (98,3,89,-363,400,1207,9820025),
                 # Different physical placements, same scene switch flag;
                 # collecting either age/setup variant must award one check.
                 (98,3,89,-325,398,860,9820024),
                 (98,3,89,-315,398,780,9820025)]
        for scene,room,actor,x,y,z,check in aliases:
            for actual_room in (room,-1):
                expr=f'SohExtreme::FindDestructibleCheck({scene},{actual_room},{actor},{x},{y},{z})'
                expressions.append(f'if ({expr}!={check}LL) return 83;')
        expressions.append('if (SohExtreme::FindDestructibleCheck(999,0,1,0,0,0)!=-1) return 78;')
        code='#include "DestructibleChecks.h"\nint main(){\n'+'\n'.join(expressions)+'\nreturn 0;\n}\n'
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'destructibles.cpp'; executable=Path(folder)/'destructibles'
            source.write_text(code)
            subprocess.run(['g++','-std=c++17','-Wall','-Werror','-I',str(CLIENT),str(source),'-o',str(executable)],check=True,capture_output=True)
            result=subprocess.run([str(executable)],capture_output=True)
            self.assertEqual(result.returncode,0, result.stderr.decode(errors='replace'))


class WallmasterTests(unittest.TestCase):
    def test_sources_are_finite_and_map_has_no_implicit_reverse(self):
        self.assertEqual(len(SOURCES), 11)
        self.assertEqual(len({(r['scene'],r['room']) for r in SOURCES}),len(SOURCES))
        native=(CLIENT/'WallmasterPickupSources.inc').read_text()
        triples={tuple(map(int,row)) for row in re.findall(r'\{(\d+),\s*(\d+),\s*(\d+)\}',native)}
        self.assertEqual({(r['scene'],r['room']) for r in SOURCES}, {(s,r) for s,r,p in triples})
        for row in SOURCES:
            self.assertEqual({p&255 for p in row['params']}, {p for s,r,p in triples if (s,r)==(row['scene'],row['room'])})
        er=(WORLD/'WallmasterPickups.py').read_text()
        self.assertIn('edge.connect(dst)',er)
        self.assertNotIn('dst.create_exit(',er)
        self.assertIn("Safety.arrival_age_mask(row['id']) == Safety.BOTH",er)
        self.assertIn('if world.using_ut and not isinstance(saved, dict):',er)
        self.assertIn('shuffle_enemy_soul',er)

    def test_wallmaster_loader_and_voidout_are_separate(self):
        play=(ROOT/'src/code/z_play.c').read_text()
        void=play.split('static void Play_TriggerVoidOutInternal(',1)[1].split('void Play_TriggerVoidOut(',1)[0]
        load=play.split('void Play_LoadToLastEntrance(',1)[1].split('void Play_TriggerRespawn(',1)[0]
        self.assertNotIn('Archipelago_EntranceWallmasterPickupInProgress()',void)
        self.assertIn('if (Archipelago_EntranceWallmasterPickupInProgress())',load)
        self.assertLess(load.index('Archipelago_EntranceWallmasterPickupInProgress()'),load.index('Archipelago_EntranceDungeonReturnInProgress()'))
        self.assertIn('gSaveContext.respawnFlag = 0;',load)
        native=(CLIENT/'EntranceRuntime.inc').read_text()
        self.assertIn('ArmArrival(-1,mapped->second)',native)
        self.assertIn('wallmasterPickupInProgress = true;',native)
        self.assertIn('wallmasterPickupInProgress = false;',native)
        self.assertIn('if (!PhysicalWallmasterPickup(scene,room,params)) return false;',native)
        self.assertIn('WallmasterPickupRouteCount',native)
        self.assertIn('WallmasterPickupFingerprint',native)

    def test_actor_grab_not_kill_triggers_one_way(self):
        actor=(ROOT/'src/overlays/actors/ovl_En_Wallmas/z_en_wallmas.c').read_text()
        grab=actor.split('if (this->timer == 0x1E)',1)[1].split('void EnWallmas_WaitForProximity(',1)[0]
        self.assertIn('Archipelago_EntranceWallmasterPickup(this->actor.params)',grab)
        self.assertIn('Play_LoadToLastEntrance(play)',grab)
        self.assertIn('Play_TriggerRespawn(play)',grab)
        self.assertNotIn('Archipelago_ReportLocation(',grab)


if __name__=='__main__': unittest.main()
