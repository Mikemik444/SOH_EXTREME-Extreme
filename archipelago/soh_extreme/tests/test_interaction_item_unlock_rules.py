"""Source and registry contract for scene/switch item unlocks.

No Archipelago host or game runtime required. This does not certify live gameplay.
"""
import importlib
import shutil
import subprocess
import tempfile
import importlib.util
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
WORLD = ROOT / 'archipelago/soh_extreme'
NATIVE = ROOT / 'soh/Network/Archipelago'


def load_catalog():
    package = importlib.util.module_from_spec(importlib.util.spec_from_file_location(
        'soh_extreme', WORLD / '__init__.py', submodule_search_locations=[str(WORLD)]))
    old = sys.modules.get('soh_extreme')
    sys.modules['soh_extreme'] = package
    try:
        return importlib.import_module('soh_extreme.InteractionLocations')
    finally:
        if old is None:
            sys.modules.pop('soh_extreme', None)
        else:
            sys.modules['soh_extreme'] = old


class InteractionItemUnlockContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.il = load_catalog()
        cls.client = (NATIVE / 'ArchipelagoClient.cpp').read_text()
        cls.room = (WORLD / 'InteractionLogic.py').read_text()

    def test_break_sign_catalogue_and_cut_point(self):
        import ast
        signs = (ROOT / "soh/Enhancements/randomizer/ShuffleSigns.cpp").read_text()
        cuttable = {m[1] for m in re.finditer(r'locationTable\[(RC_\w+)\].*Location::Sign\(.*ACTOR_EN_KANBAN,', signs)
                    if '_MQ_' not in m[1]}
        assignments = ast.parse((WORLD / 'ForkLocations.py').read_text()).body
        keys = next(ast.literal_eval(n.value.args[0]) for n in assignments if isinstance(n, ast.Assign)
                    and getattr(n.targets[0], 'id', '') == 'BREAKABLE_SIGN_RCS')
        self.assertEqual(keys, cuttable)
        self.assertEqual(len(keys), 35)
        # The actor can lose pieces only where normal attacks are available.
        # The registry must retain even the retired IDs for old manifests.
        params = (ROOT / 'src/code/z_parameter.c').read_text(encoding='utf-8')
        restricted = {scene for scene, flags in re.findall(
            r'\{\s*(SCENE_\w+),\s*(0x\w+),', params) if int(flags, 16) & 0x30 == 0x10}
        scenes = dict(re.findall(r'locationTable\[(RC_\w+)\].*?Location::Sign\(.*?\b(SCENE_\w+),', signs))
        retired = next(ast.literal_eval(n.value.args[0]) for n in assignments if isinstance(n, ast.Assign)
                       and getattr(n.targets[0], 'id', '') == 'RESTRICTED_BREAK_SIGN_RCS')
        self.assertEqual(retired, {rc for rc in keys if scenes[rc] in restricted})
        self.assertEqual(len(keys - retired), 32)
        actor = (ROOT / 'src/overlays/actors/ovl_En_Kanban/z_en_kanban.c').read_text(encoding='utf-8')
        self.assertEqual(actor.count("Archipelago_OnSignBroken("), 1)
        self.assertLess(actor.index("if (piece->partFlags == 0)"), actor.index("Archipelago_OnSignBroken("))
        self.assertLess(actor.index("this->partFlags &= ~sCutFlags"), actor.index("Archipelago_OnSignBroken("))
        self.assertIn('base->second + 3\'000\'000LL', self.client)
        self.assertIn('fountains && type == RCTYPE_FOUNTAIN_FAIRY', self.client)

    @unittest.skipUnless(shutil.which('g++'), 'requires C++20')
    def test_regional_npc_get_item_message(self):
        # Run the actual name builder and custom message branch against a
        # minimal textbox recorder. A mismatched model may not reuse a label.
        import ast
        areas = next(ast.literal_eval(n.value) for n in ast.parse((WORLD/'RegionalObjectSouls.py').read_text()).body
                     if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '')=='AREA_NAMES')
        client = self.client
        constants = client[client.index('constexpr int64_t AP_ITEM_GRASS_REGION_BASE'):
                           client.index('constexpr int64_t AP_ITEM_OBJECT_REGION_COUNT = 32;') + len('constexpr int64_t AP_ITEM_OBJECT_REGION_COUNT = 32;')].split(';')
        constants = ';'.join(constants[:-1]) + ';'
        label = client[client.index('    static constexpr const char* kRegionNames[]'):
                       client.index('    switch (itemId)', client.index('    static constexpr const char* kRegionNames[]'))]
        messages = (ROOT/'soh/Enhancements/randomizer/Messages/ItemMessages.cpp').read_text()
        branch = messages[messages.index('    if (rgid == RG_NPC_SOUL ||'):messages.index('    if (rgid == RG_PROGRESSIVE_CROSS_AGE_EQUIPMENT)')]
        code = """
#include <string>
#include <cstdint>
#include <cstring>
#include <cassert>
enum Model {RG_NPC_SOUL,RG_POT_SOUL,RG_ROCK_SOUL,RG_GRASS_SOUL,RG_NORMAL_BOULDER_SOUL,
            RG_SILVER_BOULDER_SOUL,RG_GOLDEN_BOULDER_SOUL,RG_RED_BOULDER_SOUL};
constexpr int TODO_TRANSLATE=0, TEXTBOX_TYPE_BLUE=0;
struct CustomMessage {
    std::string text;
    CustomMessage(std::string s="",int=0,int=0,int=0):text(s){}
    void AutoFormat(){}
};
std::string receipt;
const char* Archipelago_GetSongNotePickupDescription(){return receipt.c_str();}
""" + constants + """
std::string getName(int64_t itemId){
""" + label + """
return "unknown";}
void display(Model rgid,CustomMessage& msg){
""" + branch + """
}
int main(){
"""
        import json
        for i, area in enumerate(areas):
            code += 'receipt="%g"+getName(' + str(9503600+i) + ')+"%w";\n'
            code += '{ CustomMessage msg; display(RG_NPC_SOUL,msg); assert(msg.text==' + json.dumps('You found %gNPC Soul - '+area+'%w!') + '); }\n'
        code += """
CustomMessage msg;
display(RG_GRASS_SOUL,msg); assert(msg.text.empty());
receipt=""; display(RG_NPC_SOUL,msg); assert(msg.text.empty());
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp)/'npc-test'
            subprocess.run(['g++','-std=c++20','-x','c++','-','-o',str(exe)],input=code,text=True,check=True)
            subprocess.run([str(exe)],check=True)

    def test_ids_are_stable_and_new_ids_are_unique(self):
        il = self.il
        self.assertEqual(len(il.CHECKS), 96)
        self.assertEqual(len(il._effect_keys), 36)
        self.assertEqual(len(il._manual_effect_keys), 38)
        self.assertEqual(len(il.SONG_EFFECT_ITEMS), 20)
        self.assertEqual(len(il.SWITCH_EFFECT_ITEMS), 74)
        self.assertEqual(len(il.EFFECT_ITEMS), 94)
        self.assertEqual(len(set(il.EFFECT_ITEMS.values())), 94)
        for k, idx in il._effect_index.items():
            self.assertEqual(il.SWITCH_EFFECT_ITEMS[il.SWITCH_EFFECT_NAMES_BY_KEY[k]], 9505000 + idx)
        for k, idx in il._manual_effect_index.items():
            self.assertEqual(il.SWITCH_EFFECT_ITEMS[il.MANUAL_SWITCH_EFFECT_NAMES_BY_KEY[k]], 9505100 + idx)

    def test_each_catalog_actor_has_matching_native_id_and_auto_policy(self):
        rows = re.findall(r'^\s*\{\s*(.*?)\s*\},\s*//',
                          (NATIVE / 'InteractionCatalog.inc').read_text(), re.M)
        self.assertEqual(len(rows), len(self.il.CHECKS))
        for entry, c in zip(rows, self.il.CHECKS):
            cols = [v.strip() for v in entry.split(',')]
            self.assertEqual(len(cols), 14)
            self.assertEqual(cols[7], f'{c.id}LL')
            self.assertEqual(cols[9], f'{c.effect_id}LL')
            should_auto = int(c.category == 'switch' and c.actor['eligible_for_flag_item'])
            self.assertEqual(cols[-1], str(should_auto))
            self.assertTrue(c.effect_id)

    def test_all_names_are_on_both_sides(self):
        names = (NATIVE / 'InteractionItemNames.inc').read_text()
        self.assertEqual(len(re.findall(r'^\s*\{\s*\d+LL,', names, re.M)),94)
        for name, id_ in self.il.EFFECT_ITEMS.items():
            self.assertIn(f'{{ {id_}LL, "{name}" }}',names)

    def test_unreceived_switches_are_gated_but_checks_still_reported(self):
        self.assertIn('Archipelago_ApplySceneInteractionEffects();', (ROOT/'src/code/z_actor.c').read_text())
        self.assertIn('InteractionOptionOn("SwitchFlagItem")',self.client)
        self.assertIn('gOwnedInteractionEffects.contains(CurrentEffect(*row))',self.client)
        self.assertIn('ap.SendLocation(row->checkId, true)',self.client)
        self.assertIn('CurrentInteractionCheck(set ? row->checkId : row->offCheckId',self.client)
        self.assertIn('name == c.opposite_name',self.room)
        self.assertIn('action &= H.SwitchHas(c.effect_item)',self.room)

    def test_goron_song_identity(self):
        spot = next(c for c in self.il.CHECKS if c.id == 9770015)
        self.assertEqual((spot.actor['scene_id'], spot.actor['room'], spot.effect_id), (98, 3, 9506015))
        self.assertEqual(spot.effect_item, 'Song Effect: Goron City Room 3')

    @unittest.skipUnless(shutil.which('g++'), 'requires C++20')
    def test_interaction_lifecycle(self):
        # Compile production handlers against a small scene, flag and AP host.
        # No game assets or network connection are required.
        client = self.client
        source = r"""
#include <cassert>
#include <cstdint>
#include <cmath>
#include <unordered_set>
#include <string>
#include <utility>
constexpr int SCENE_GREAT_FAIRYS_FOUNTAIN_MAGIC=59, SCENE_GREAT_FAIRYS_FOUNTAIN_SPELLS=61,
    SCENE_WATER_TEMPLE=5, EVENTCHKINF_OPENED_ZORAS_DOMAIN=1, EVENTCHKINF_DRAINED_WELL_IN_KAKARIKO=2,
    EVENTCHKINF_OPENED_THE_DOOR_OF_TIME=4, EVENTCHKINF_DESTROYED_ROYAL_FAMILY_TOMB=6;
struct Actor {int id,params,room; struct {struct {float x,y,z;} pos;} home;};
struct Scene {int sceneNum; struct {struct {int num;} curRoom;} roomCtx;} scene, *gPlayState=&scene;
std::unordered_set<int> flags,events;
std::unordered_set<int64_t> sent;
int slot, options;
bool LINK_IS_CHILD=true, splitFlags=false, splitChecks=false;
constexpr int64_t kDarkSwitches=420000000, kMirrorFlags=400000000, kDarkKeys=410000000;
constexpr int SCENE_INSIDE_GANONS_CASTLE=13;
constexpr int64_t kDarkInventory=430000000;
bool SeparateWorldInventory(){return false;}
bool DarkInventoryItem(int64_t){return false;}
void GrantWorldReceipt(int64_t,bool){assert(false);}
bool IsDarkKey(int64_t){return false;}
bool GiveWorldKey(bool,int,bool){return false;}
bool mq=false, darkCastle=false, newCastle=false;
bool Archipelago_DarkMQ(int){return mq;}
bool Archipelago_InDarkWorld(){return mq || darkCastle;}
struct ArchipelagoClient {
    static ArchipelagoClient& GetInstance(){static ArchipelagoClient ap; return ap;}
    bool IsGameplaySessionActive(){return true;}
    bool IsCurrentSaveArchipelago(){return true;}
    bool IsLocationActive(int64_t){return true;}
    bool IsLocationSubmitted(int64_t id){return sent.contains(id);}
    void SendLocation(int64_t id,bool){sent.insert(id);}
};
extern "C" bool Archipelago_ShouldAllowSwitchFlag(int16_t,int32_t);
bool Flags_GetSwitch(Scene*,int flag){return flags.contains(flag);}
void Flags_SetSwitch(Scene* s,int f){if(Archipelago_ShouldAllowSwitchFlag(s->sceneNum,f))flags.insert(f);}
void Flags_UnsetSwitch(Scene*,int f){flags.erase(f);}
void Flags_SetEventChkInf(int e){events.insert(e);}
#define CVAR_RANDOMIZER_SETTING(x) x
int CVarGetInteger(std::string name,int){
    if(name=="DarkCastleProgress")return newCastle;
    if(name=="AgeDependentSwitchFlags")return splitFlags;
    if(name=="AgeDependentSwitchChecks")return splitChecks;
    return options & (name=="SongCheckLocations"?1:name=="SwitchFlagItem"?2:4);
}
int CurrentFairyFountainSlot(){return slot;}
"""
        source += client[client.index('struct ApInteraction {'):client.index('static int CurrentFairyFountainSlot')]
        source += client[client.index('static const ApInteraction* FindApInteraction'):client.index('// AP hot-path state')]
        source += client[client.index('extern "C" uint32_t Archipelago_FilterSavedSwitches'):
                         client.index('extern "C" void Archipelago_OnDestructibleDestroyed')]
        source += r"""
int main(){
    for (options=0; options<8; ++options) for (auto& r:kApInteractionCatalog) {
        gOwnedInteractionEffects.clear(); flags.clear(); events.clear(); sent.clear();
        scene.sceneNum=r.scene; slot=r.fountainSlot;
        mq = r.effectId>=kDarkSwitches;
        Actor a{r.actorId,r.params | (mq?r.flag<<8:0),r.room,
                {{float(r.x),r.checkId==330006009LL?483.f:float(r.y),float(r.z)}}};
        bool song=r.songType>=0, enabled=options & (song?1:2);
        auto interact=[&](){return song?Archipelago_OnSongInteraction(&a):Archipelago_OnSwitchInteraction(&a,true);};
        Archipelago_ApplySceneInteractionEffects();
        assert(flags.empty() && events.empty() && sent.empty());
        assert(interact()==!enabled);
        assert(sent.contains(r.checkId)==bool(options & (song?1:4)));
        sent.clear();
        if(slot){
            slot=slot%3+1;
            CommitApInteractionEffect(r.effectId);
            assert(flags.empty());
            slot=r.fountainSlot;
            gOwnedInteractionEffects.clear();
        }
        CommitApInteractionEffect(r.effectId);
        assert(sent.empty() && flags.contains(r.flag)==(enabled && r.flag!=63 && r.checkId!=9760037));
        flags.clear(); events.clear();
        CommitApInteractionEffect(r.effectId);
        assert(flags.empty() && events.empty());
        Archipelago_ApplySceneInteractionEffects();
        assert(sent.empty() && flags.contains(r.flag)==(enabled && r.flag!=63 && r.checkId!=9760037));
        if (song && r.songType!=7) assert(events.contains(r.songType)==enabled);
        assert(Archipelago_HasPendingSongCheck(&a)==(song && enabled));
        interact();
        assert(sent.contains(r.checkId)==bool(options & (song?1:4)));
        assert(!Archipelago_HasPendingSongCheck(&a));
        if (r.offCheckId){
            assert(!sent.contains(r.offCheckId));
            Archipelago_OnSwitchInteraction(&a,false);
            assert(sent.contains(r.offCheckId)==bool(options&4));
        }
    }
    // Both halves of every switch, in each combination of the two new modes.
    for(auto& r:kApInteractionCatalog) if(r.songType<0) {
        for(int mode=0;mode<4;mode++) {
            options=6; splitFlags=mode&1; splitChecks=mode&2;
            LINK_IS_CHILD=true; scene.sceneNum=r.scene;
            gOwnedInteractionEffects.clear(); flags.clear(); sent.clear();
            mq = r.effectId>=kDarkSwitches;
        Actor a{r.actorId,r.params | (mq?r.flag<<8:0),r.room,
                {{float(r.x),r.checkId==330006009LL?483.f:float(r.y),float(r.z)}}};
            const auto child=r.effectId+(splitFlags?10000:0);
            const auto adult=r.effectId+(splitFlags?20000:0);
            CommitApInteractionEffect(adult);
            assert(sent.empty() && flags.contains(r.flag)==(!splitFlags && r.checkId!=9760037));
            assert(Archipelago_OnSwitchInteraction(&a,true)==!splitFlags);
            assert(sent.contains(r.checkId));
            if(r.flag<32) {
                auto bit=uint32_t{1}<<r.flag;
                assert(Archipelago_FilterSavedSwitches(r.scene,bit)==((splitFlags || r.checkId==9760037)?0u:bit));
            }
            CommitApInteractionEffect(child);
            assert(flags.contains(r.flag)==(r.checkId!=9760037));
            flags.clear(); CommitApInteractionEffect(child); assert(flags.empty());
            LINK_IS_CHILD=false; Archipelago_ApplySceneInteractionEffects();
            assert(flags.contains(r.flag)==(r.checkId!=9760037) && sent.size()==1);
            assert(Archipelago_OnSwitchInteraction(&a,true));
            assert(sent.size()==(splitChecks?2:1));
            assert(sent.contains(r.checkId+(splitChecks?(mq?10000000:70000000):0)));
            if(r.offCheckId) {
                Archipelago_OnSwitchInteraction(&a,false);
                assert(sent.contains(r.offCheckId+(splitChecks?70000000:0)));
            }
        }
    }
    mq=splitFlags=splitChecks=false;
    int tested=0;
    for (const auto& r : kApInteractionCatalog) {
        if (r.scene!=13 || !r.effectId || r.songType>=0) continue;
        for(bool split : {false,true}) {
            splitFlags=split;
            newCastle=true; darkCastle=false;
            const auto light=CurrentEffect(r);
            darkCastle=true;
            assert(CurrentEffect(r)==light+kMirrorFlags);
            newCastle=false;
            assert(CurrentEffect(r)==light);
            ++tested;
        }
    }
    assert(tested>0);
    darkCastle=splitFlags=false;
    // An old shared flag must not flood the B1 block room over intact walls.
    constexpr uint32_t plate=1u<<24, left=1u<<17, right=1u<<18, level=1u<<29;
    scene.sceneNum=5; options=6; LINK_IS_CHILD=true;
    for (auto walls : {0u,left,right,left|right}) {
        auto saved=level|walls|plate;
        assert(Archipelago_FilterSavedSwitches(5,saved)==(walls==(left|right)?saved:(saved&~plate)));
        assert(Archipelago_FilterSavedSwitches(4,saved)==saved);
        mq=true; assert(Archipelago_FilterSavedSwitches(5,saved)==saved); mq=false;
        options=4; assert(Archipelago_FilterSavedSwitches(5,saved)==saved); options=6;
    }
    scene.roomCtx.curRoom.num=14;
    Actor blockPlate{298,0x1820,14,{{0,-320,-3670}}};
    flags.clear(); sent.clear(); gOwnedInteractionEffects.clear();
    assert(!Archipelago_ShouldAllowSwitchFlag(5,24));
    assert(!Archipelago_OnSwitchInteraction(&blockPlate,true));
    assert(sent.contains(9760037) && flags.empty());
    sent.clear(); CommitApInteractionEffect(9505122);
    Archipelago_ApplySceneInteractionEffects();
    Archipelago_ApplyInteractionEffectForActor(&blockPlate);
    assert(flags.empty() && sent.empty() && Archipelago_HasSwitchEffect(&blockPlate));
    assert(Archipelago_OnSwitchInteraction(&blockPlate,true));
    Flags_SetSwitch(&scene,24);
    assert(flags.contains(24) && sent.contains(9760037));
    options=1; scene.sceneNum=5; flags.clear(); gOwnedInteractionEffects={9506002,9506003,9506004};
    Archipelago_ApplySceneInteractionEffects(); assert(flags.size()==1 && flags.contains(28));
    flags={29}; Archipelago_ApplySceneInteractionEffects(); assert(flags.size()==1 && flags.contains(29));
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp)/'interaction-test'
            subprocess.run(['g++', '-std=c++20', '-I', str(NATIVE), '-x', 'c++', '-', '-o', str(exe)],
                           input=source, text=True, check=True)
            subprocess.run([str(exe)], check=True)

    def test_finder_defaults_and_age_filter_are_separate(self):
        cpp=(ROOT/'soh/Enhancements/randomizer/randomizer_check_tracker.cpp').read_text()
        self.assertIn('CVAR_TRACKER_CHECK("UniversalTrackerOptIn"), 0',cpp)
        self.assertIn('builtIn ? CVAR_TRACKER_CHECK("BuiltInAgeOnly")',cpp)
        self.assertIn('CVAR_TRACKER_CHECK("CurrentAgeOnlyV2")',cpp)
        self.assertIn('CVarGetInteger(ageKey, builtIn ? 0 : 1)',cpp)
        self.assertIn('CVAR_TRACKER_CHECK("BuiltInReachableOnly"), 0',cpp)
        self.assertIn('SmallButton("Show all unchecked")',cpp)
        self.assertIn('TrackerRowMatchesAge(row, adult)',cpp)

if __name__ == '__main__':
    unittest.main()
