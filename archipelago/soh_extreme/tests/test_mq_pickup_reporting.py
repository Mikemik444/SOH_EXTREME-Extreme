"""Regression tests for live MQ versus seed layout and the pickup-to-flag path."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
RANDO = ROOT / 'soh/Enhancements/randomizer'


def function(text, signature):
    start = text.index(signature)
    return text[start:text.index('\n}', start) + 2]


@unittest.skipUnless(shutil.which('g++'), 'requires a C++ compiler')
class PickupReporting(unittest.TestCase):
    def test_live_layout_flag_dispatch(self):
        hooks = (RANDO / 'hook_handlers.cpp').read_text()
        dark = (ROOT / 'soh/Network/Archipelago/DarkWorld.inc').read_text()
        impl = '\n'.join(function(hooks, s) for s in (
            'bool LocMatchesQuest(', 'RandomizerCheck GetRandomizerCheckFromFlag(',
            'RandomizerCheck GetRandomizerCheckFromSceneFlag('))
        src = r'''
#include <cassert>
#include <cstdint>
#include <vector>
constexpr int SCENE_ICE_CAVERN=9, SCENE_GERUDO_TRAINING_GROUND=11;
bool dark, enabled, ready, seedMQ;
bool Archipelago_InDarkWorld(){return dark;}
bool WantsDarkMQ(){return enabled;}
bool Archipelago_QuestReady(){return ready;}
''' + function(dark, 'extern "C" bool Archipelago_DarkMQ(') + r'''
bool ResourceMgr_IsSceneMasterQuest(int scene){return seedMQ || Archipelago_DarkMQ(scene);}
using RandomizerCheck = int;
enum { RC_UNKNOWN_CHECK, RCQUEST_BOTH, RCQUEST_MQ, RCQUEST_VANILLA,
 FLAG_INF_TABLE, FLAG_EVENT_CHECK_INF, FLAG_ITEM_GET_INF, FLAG_RANDOMIZER_INF, FLAG_GS_TOKEN,
 FLAG_SCENE_TREASURE, FLAG_SCENE_COLLECTIBLE, SPOILER_CHK_INF_TABLE, SPOILER_CHK_EVENT_CHK_INF,
 SPOILER_CHK_ITEM_GET_INF, SPOILER_CHK_RANDOMIZER_INF, SPOILER_CHK_GOLD_SKULLTULA,
 SPOILER_CHK_CHEST, SPOILER_CHK_COLLECTABLE };
namespace Rando {
struct Check { int scene, flag, type; };
struct Location {
 int id, quest; Check c;
 int GetQuest()const{return quest;}
 int GetScene()const{return c.scene;}
 int GetActorParams()const{return -1;}
 Check GetCollectionCheck()const{return c;}
 int GetRandomizerCheck()const{return id;}
};
namespace StaticData {
 std::vector<Location> rows;
 auto& GetLocationTable(){return rows;}
}
}
''' + impl + r'''
int main(){
 for(int sc=0;sc<=12;sc++){
  for(int mode=0;mode<16;mode++){
   dark=mode&1; enabled=mode&2; ready=mode&4; seedMQ=mode&8;
   bool mq = seedMQ || (dark && ready && enabled && (sc<=9 || sc==11));
   Rando::StaticData::rows={
    {1,RCQUEST_VANILLA,{sc,10,SPOILER_CHK_RANDOMIZER_INF}},
    {2,RCQUEST_MQ,{sc,10,SPOILER_CHK_RANDOMIZER_INF}},
    {3,RCQUEST_BOTH,{sc,11,SPOILER_CHK_RANDOMIZER_INF}},
    {4,RCQUEST_MQ,{sc,12,SPOILER_CHK_CHEST}},
    {5,RCQUEST_VANILLA,{sc,12,SPOILER_CHK_CHEST}}};
   assert(GetRandomizerCheckFromFlag(FLAG_RANDOMIZER_INF,10)==(mq?2:1));
   assert(GetRandomizerCheckFromFlag(FLAG_RANDOMIZER_INF,11)==3);
   assert(GetRandomizerCheckFromFlag(FLAG_RANDOMIZER_INF,15)==RC_UNKNOWN_CHECK);
   assert(GetRandomizerCheckFromSceneFlag(sc,FLAG_SCENE_TREASURE,12)==(mq?4:5));
   assert(GetRandomizerCheckFromSceneFlag(sc+1,FLAG_SCENE_TREASURE,12)==RC_UNKNOWN_CHECK);
  }
 }
}
'''
        with tempfile.TemporaryDirectory() as out:
            exe = Path(out) / 'flags.exe'
            subprocess.run(['g++', '-std=c++17', '-x', 'c++', '-', '-o', str(exe)], input=src, text=True, check=True)
            subprocess.run([str(exe)], check=True)

    def test_pickup_identity(self):
        for kind, identity in [('Grass', 'grass'), ('WonderItems', 'wonder'), ('Pots', 'pot'),
                               ('Crates', 'crate'), ('RedIce', 'redIce'), ('Icicles', 'icicle'), ('Rocks', 'rock')]:
            op = '.' if kind == 'Rocks' else '->'
            code = (RANDO / f'Shuffle{kind}.cpp').read_text()
            prefix = identity + 'Identity' + op
            self.assertEqual(code.count('item00->randoCheck = ' + prefix + 'randomizerCheck;'),
                             2 if kind == 'Crates' else 1, kind)
        wonder = (RANDO / 'ShuffleWonderItems.cpp').read_text()
        self.assertIn('room == 7 && actorIndex == 8 && actor->params == 0x1AE7', wonder)
        self.assertIn('IdentifyWonderItem(play->sceneNum, room, actorIndex)', wonder)
