"""Execute the native diving and glow gates without starting a game or AP client."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]


def function(text, signature):
    start = text.index(signature)
    return text[start:text.index('\n}', start) + 2]


@unittest.skipUnless(shutil.which('gcc'), 'requires a C compiler')
class DivingPickupTests(unittest.TestCase):
    def test_collection_and_visibility(self):
        rupee = (ROOT / 'src/overlays/actors/ovl_En_Ex_Ruppy/z_en_ex_ruppy.c').read_text()
        draw = (ROOT / 'src/code/z_actor.c').read_text()
        native = '\n'.join(function(rupee, 'void EnExRuppy_' + name + '(EnExRuppy* this, PlayState* play) {')
                           for name in ('EnterWater', 'Sink', 'WaitInGame'))
        native = function(rupee, 'int64_t EnExRuppy_GetDivingLocation(') + '\n' + native
        visibility = function(draw, 'static bool Actor_IsVisiblePickup(')
        gate = function(draw, 'static void Actor_DrawUnderwaterPickupGlow(').split('    const f32 pulse')[0]
        source = r"""
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
typedef float f32;
typedef int s32;
typedef struct {float x,y,z;} Vec3f;
typedef struct {int colCtx;} PlayState;
typedef int WaterBox;
typedef struct Actor {
    int id, draw, params, bgCheckFlags;
    void* update;
    float gravity, yDistToWater, xyzDistToPlayerSq;
    struct {Vec3f pos;} world;
    Vec3f velocity;
    struct Actor* parent;
} Actor;
typedef struct { Actor actor; int unk_2A2, phase, grabbedRupeesCounter; } EnDivingGame;
typedef struct EnExRuppy {
    Actor actor;
    void (*actionFunc)(struct EnExRuppy*,PlayState*);
    int invisible, unk_15A, timer, rupeeValue;
} EnExRuppy;
typedef struct {Actor actor; int actionFunc, unk_156, unk_158;} EnItem00;
typedef EnItem00 EnGSwitch, EnSi;
enum {ACTOR_EN_ITEM00, ACTOR_EN_EX_RUPPY, ACTOR_EN_G_SWITCH, ACTOR_EN_SI, ACTOR_ITEM_OCARINA,
      ACTOR_ITEM_B_HEART, ACTOR_ITEM_ETCETERA, ACTOR_ITEM_SHIELD};
enum {func_8001E5C8=1, EnGSwitch_SilverRupeeIdle, func_80AFB950};
enum {ENDIVINGGAME_PHASE_ENDED=0, BGCHECKFLAG_GROUND=1, BGCHECKFLAG_WATER=32};
static int stage, sent, last, bubbles, splash, replay, glow, wet, assigned;
static float rng;
#define Rand_ZeroOne() rng
static int SohExtreme_DivingStage(void){return stage;}
#define Flags_GetEventChkInf(...) (stage>1)
#define EffectSsBubble_Spawn(...) (++bubbles)
#define EffectSsGSplash_Spawn(...) (++splash)
#define Sfx_PlaySfxAtPos(...)
#define Sfx_PlaySfxCentered(...)
#define Archipelago_IsLocationActive(id) true
#define Archipelago_IsLocationReported(id) replay
#define Archipelago_ReportLocation(id) (last=(id),++sent)
#define Rupees_ChangeBy(...)
#define SQ(x) ((x)*(x))
#define Actor_Kill(a) ((a)->update=0)
#define WaterBox_GetSurface1(p,c,x,z,y,b) (*(y)=0,wet)
int64_t EnExRuppy_GetDivingLocation(const Actor* actor);
static bool Archipelago_HasPendingUnderwaterPickup(const Actor* a) {
    return a->id == ACTOR_EN_EX_RUPPY ? EnExRuppy_GetDivingLocation(a) && !replay : assigned;
}
void EnExRuppy_Kill(EnExRuppy* r,PlayState* p){}
void EnExRuppy_WaitAsCollectible(EnExRuppy* r,PlayState* p){}
void EnExRuppy_Sink(EnExRuppy*,PlayState*);
void EnExRuppy_WaitInGame(EnExRuppy*,PlayState*);
""" + native + '\n' + visibility + '\n' + gate + r"""
    glow++;
}
int main(void) {
    PlayState play={0};
    for(stage=1;stage<=3;++stage) for(int mode=0;mode<4;++mode) {
        EnDivingGame host={.actor.update=(void*)1,.unk_2A2=2,.phase=1};
        replay=mode==3;
        for(int i=0;i<stage*5;++i) {
            const int start=sent;
            EnExRuppy r={.actor={.id=ACTOR_EN_EX_RUPPY,.parent=&host.actor,.update=(void*)1,.draw=1},
                         .unk_15A=stage*5-i};
            for(int k=0;k<=2;++k) {
                rng=k*0.5f;
                EnExRuppy_EnterWater(&r,&play);
                if(stage==3){
                    int j=14-i;
                    float dx=r.actor.world.pos.x-(-380+120*(j%3));
                    float dz=r.actor.world.pos.z-(-450-80*(j/3));
                    assert(dx>=-26 && dx<=26 && dz>=-9 && dz<=9);
                }
            }
            assert(!Actor_IsVisiblePickup(&r.actor));
            wet=mode!=0;
            r.actor.bgCheckFlags=mode==0?1:mode==1?33:32;
            r.actor.yDistToWater=mode==0?-8:mode==1?5:50;
            r.actor.world.pos.y=-r.actor.yDistToWater;
            bubbles=splash=glow=0;
            r.actionFunc(&r,&play);
            assert(r.actionFunc==EnExRuppy_WaitInGame && splash==(mode>=2));
            assert(EnExRuppy_GetDivingLocation(&r.actor)==9822000+16*(stage-1)+i);
            int ordinal=r.unk_15A;
            r.unk_15A=0;
            assert(!EnExRuppy_GetDivingLocation(&r.actor));
            r.unk_15A=stage*5+1;
            assert(!EnExRuppy_GetDivingLocation(&r.actor));
            r.unk_15A=ordinal;
            host.phase=ENDIVINGGAME_PHASE_ENDED;
            assert(!EnExRuppy_GetDivingLocation(&r.actor));
            host.phase=1;
            r.actor.xyzDistToPlayerSq=2500;
            r.actionFunc(&r,&play);
            assert(bubbles==wet && sent==start && host.grabbedRupeesCounter==i);
            Actor_DrawUnderwaterPickupGlow(&play,&r.actor);
            assert(glow==(wet && !replay));
            r.actor.xyzDistToPlayerSq=4;
            r.actionFunc(&r,&play);
            assert(!r.actor.update && host.grabbedRupeesCounter==i+1 && sent==start+!replay);
            if(!replay)assert(last==9822000+16*(stage-1)+i);
            Actor_DrawUnderwaterPickupGlow(&play,&r.actor);
            assert(glow==(wet && !replay));
        }
    }
    EnItem00 item={.actor={.id=ACTOR_EN_ITEM00,.update=(void*)1,.draw=1,.world.pos.y=-5}};
    glow=0; wet=1;
    Actor_DrawUnderwaterPickupGlow(&play,&item.actor);
    assert(glow==0);
    assigned=1;
    Actor_DrawUnderwaterPickupGlow(&play,&item.actor);
    assert(glow==1);
    wet=0; Actor_DrawUnderwaterPickupGlow(&play,&item.actor);
    wet=1; item.actor.world.pos.y=0; Actor_DrawUnderwaterPickupGlow(&play,&item.actor);
    item.actor.world.pos.y=-5; item.actionFunc=func_8001E5C8;
    Actor_DrawUnderwaterPickupGlow(&play,&item.actor);
    assert(glow==1);
    item.actor.id=ACTOR_EN_G_SWITCH;
    assert(!Actor_IsVisiblePickup(&item.actor));
    item.actionFunc=EnGSwitch_SilverRupeeIdle;
    assert(Actor_IsVisiblePickup(&item.actor));
    item.actor.id=ACTOR_EN_SI; item.actionFunc=func_80AFB950;
    assert(!Actor_IsVisiblePickup(&item.actor));
    item.actor.id=999; assert(!Actor_IsVisiblePickup(&item.actor));
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / 'diving-test'
            subprocess.run(['gcc', '-std=c11', '-x', 'c', '-', '-o', str(binary)], input=source,
                           text=True, check=True)
            subprocess.run([str(binary)], check=True)

    @unittest.skipUnless(shutil.which('g++'), 'requires a C++ compiler')
    def test_underwater_pending_location(self):
        client = (ROOT / 'soh/Network/Archipelago/ArchipelagoClient.cpp').read_text()
        pending = function(client, 'extern "C" bool Archipelago_HasPendingUnderwaterPickup(')
        source = r"""
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <deque>
#include <unordered_set>
using RandomizerCheck = int;
enum { RC_UNKNOWN_CHECK, RC_HF_OCARINA_OF_TIME_ITEM, RC_SILVER, RC_ACTOR, RC_DROP, RC_MAX };
enum { ACTOR_EN_ITEM00, ACTOR_EN_EX_RUPPY, ACTOR_EN_G_SWITCH, ACTOR_EN_SI,
       ACTOR_ITEM_OCARINA, ACTOR_ITEM_B_HEART, ACTOR_ITEM_ETCETERA, ACTOR_ITEM_SHIELD };
enum { ITEM00_SOH_DUMMY=22, ITEM00_HEART_PIECE=6, ITEM00_SMALL_KEY=17 };
struct Actor { int id, params; struct { int pos; } world; };
struct EnItem00 { Actor actor; int randoCheck, ogParams; };
struct Play { int sceneNum; } play, *gPlayState=&play;
struct Randomizer {
    int GetCheckFromActor(int, int, int params) { return params==0x106 ? RC_ACTOR : RC_UNKNOWN_CHECK; }
    struct Silver { int randomizerCheck; };
    Silver IdentifySilver(int, int pos) { return {pos==99 ? RC_SILVER : RC_UNKNOWN_CHECK}; }
} rando;
struct OTRGlobals { static OTRGlobals* Instance; Randomizer* gRandomizer; } globals{&rando};
OTRGlobals* OTRGlobals::Instance=&globals;
static int64_t dropId, diveId;
static int64_t MegaSoul_EnemyPickupLocation(const Actor*) { return dropId; }
static int64_t EnExRuppy_GetDivingLocation(const Actor*) { return diveId; }
static std::deque<int64_t> gDeferredLocationReports;
struct ArchipelagoClient {
    bool game=true;
    int ageOffset=0, worldOffset=0;
    std::unordered_set<int64_t> active, outbox, reported;
    static ArchipelagoClient& GetInstance() { static ArchipelagoClient c; return c; }
    bool IsGameplaySessionActive() const { return game; }
    int GetActiveLocationCount() const { return active.size(); }
    int64_t GetApLocationForCheck(int rc) const { return ageOffset+rc; }
    int64_t WorldLocation(int64_t id) const { return worldOffset < 0 ? -1 : worldOffset+id; }
    bool IsLocationActive(int64_t id) const { return active.count(id); }
    bool IsExactLocationSubmitted(int64_t id) const { return outbox.count(id) || reported.count(id); }
};
""" + pending + r"""
int main() {
    auto& ap=ArchipelagoClient::GetInstance();
    auto glow=Archipelago_HasPendingUnderwaterPickup;
    EnItem00 item{{ACTOR_EN_ITEM00, ITEM00_SOH_DUMMY, {}}, RC_DROP, 0};
    Actor* a=&item.actor;
    assert(!glow(a));
    ap.active={RC_DROP,100+RC_DROP,200+RC_DROP,300+RC_DROP};
    ap.game=false;
    assert(!glow(a));
    ap.game=true;
    assert(glow(a));
    gDeferredLocationReports.push_back(RC_DROP);
    assert(!glow(a));
    gDeferredLocationReports.clear();
    ap.outbox.insert(RC_DROP);
    assert(!glow(a));
    ap.outbox.clear();
    ap.reported.insert(RC_DROP);
    assert(!glow(a));
    ap.ageOffset=100;
    assert(glow(a));
    ap.worldOffset=200;
    assert(glow(a));
    ap.outbox.insert(300+RC_DROP);
    assert(!glow(a));
    ap.ageOffset=0;
    assert(glow(a));
    ap.worldOffset=-1;
    assert(!glow(a));
    ap.worldOffset=0;
    item.randoCheck=RC_UNKNOWN_CHECK;
    assert(!glow(a));
    dropId=55;
    assert(!glow(a));
    ap.active.insert(dropId);
    assert(glow(a));
    ap.reported.insert(dropId);
    assert(!glow(a));
    dropId=0;
    ap.active.insert(RC_ACTOR);
    item.ogParams=0x106;
    assert(glow(a));
    a->params=0;
    assert(!glow(a));
    a->id=ACTOR_EN_EX_RUPPY;
    assert(!glow(a));
    diveId=9822032;
    ap.active.insert(diveId);
    assert(glow(a));
    ap.outbox.insert(diveId);
    assert(!glow(a));
    a->id=ACTOR_EN_G_SWITCH;
    ap.active.insert(RC_SILVER);
    assert(!glow(a));
    a->world.pos=99;
    assert(glow(a));
    ap.reported.insert(RC_SILVER);
    assert(!glow(a));
    a->params=0x106;
    for(int type : {ACTOR_EN_SI,ACTOR_ITEM_B_HEART,ACTOR_ITEM_ETCETERA}) {
        a->id=type;
        assert(glow(a));
        ap.outbox.insert(RC_ACTOR);
        assert(!glow(a));
        ap.outbox.clear();
    }
    a->id=ACTOR_ITEM_OCARINA;
    assert(!glow(a));
    ap.active.insert(RC_HF_OCARINA_OF_TIME_ITEM);
    assert(glow(a));
    ap.reported.insert(RC_HF_OCARINA_OF_TIME_ITEM);
    assert(!glow(a));
    a->id=ACTOR_ITEM_SHIELD;
    assert(!glow(a));
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / 'glow-test'
            subprocess.run(['g++', '-std=c++20', '-x', 'c++', '-', '-o', str(binary)], input=source,
                           text=True, check=True)
            subprocess.run([str(binary)], check=True)
