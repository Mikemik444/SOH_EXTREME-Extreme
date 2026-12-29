"""Run the production EnMs choice, purchase hooks and AP world lookup offline."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]


def function(source, signature):
    start = source.index(signature)
    return source[start:source.index('\n}', start) + 2]


def program():
    actor = (ROOT / 'src/overlays/actors/ovl_En_Ms/z_en_ms.c').read_text(encoding='utf8')
    hooks = (ROOT / 'soh/Enhancements/randomizer/hook_handlers.cpp').read_text(encoding='utf8')
    net = ROOT / 'soh/Network/Archipelago'
    client = (net / 'ArchipelagoClient.cpp').read_text(encoding='utf8')
    dark = (net / 'DarkWorld.inc').read_text(encoding='utf8')
    body = actor[actor.index('static s16 sPrices'):actor.index('static InitChainEntry')]
    for sig in ('static s32 EnMs_PurchaseIndex(void) {', 'void EnMs_SetOfferText(EnMs* this, PlayState* play) {',
                'void EnMs_Talk(EnMs* this, PlayState* play) {'):
        body += function(actor, sig) + '\n'
    def branch(tag):
        start = hooks.index('case ' + tag + ': {')
        return hooks[start:hooks.index('\n        }', start)+10]
    return r'''
#include <cassert>
#include <cstdint>
#include <set>
using namespace std;
using s32=int; using s16=short; using u16=uint16_t; using u8=uint8_t;
constexpr int64_t kDarkOffset=200000000;
struct { bool dark; } darkWorld;
struct { int sceneNum; } *gPlayState=nullptr;
int Medallion_Run(){return 0;}
namespace Medal { int Offset(int){return 0;} }
bool Archipelago_DarkMQ(int){return false;}
bool currentSaveIsArchipelago=true,activeLocationsLoaded=true;
set<int64_t> activeLocations{745,200000745},reportedLocations,pendingLocationReports;
struct ArchipelagoClient {
    int64_t WorldLocation(int64_t)const;
    bool IsLocationActive(int64_t)const;
    bool IsExactLocationSubmitted(int64_t)const;
    bool IsLocationSubmitted(int64_t)const;
} ap;
''' + function(dark, 'int64_t ArchipelagoClient::WorldLocation(') + '\n' + '\n'.join(
        function(client, 'bool ArchipelagoClient::'+name+'(')
        for name in ('IsLocationActive','IsExactLocationSubmitted','IsLocationSubmitted')) + r'''
bool Archipelago_IsCurrentSaveFile(){return currentSaveIsArchipelago;}
bool Archipelago_IsLocationActive(int64_t id){return ap.IsLocationActive(id);}
bool Archipelago_IsLocationSubmitted(int64_t id){return ap.IsLocationSubmitted(id);}
int Archipelago_GetActiveLocationCount(){return activeLocations.size();}
enum { RC_ZR_MAGIC_BEAN_SALESMAN, RAND_INF_MERCHANTS_MAGIC_BEAN_SALESMAN,
       VB_BE_ELIGIBLE_FOR_MAGIC_BEANS_PURCHASE, VB_GIVE_ITEM_FROM_MAGIC_BEAN_SALESMAN,
       RO_SHUFFLE_MERCHANTS_ALL, RO_SHUFFLE_MERCHANTS_BEANS_ONLY, GI_BEAN, ITEM_BEAN,
       TEXT_STATE_CHOICE, TEXT_STATE_DONE };
bool Archipelago_ShouldHandleCheck(int rc){return rc==RC_ZR_MAGIC_BEAN_SALESMAN && ap.IsLocationActive(ap.WorldLocation(745));}
int sales=0;
void Archipelago_ReportCheck(int rc){
    assert(Archipelago_ShouldHandleCheck(rc));
    ++sales;
    pendingLocationReports.insert(ap.WorldLocation(745));
}
struct {int rupees;}gSaveContext;
struct Shop{
  Shop* gRandoContext=this;
  Shop* GetItemLocation(int rc){assert(rc==RC_ZR_MAGIC_BEAN_SALESMAN);return this;}
  int GetPrice(){return 65;}
}shop;
namespace OTRGlobals{Shop* Instance=&shop;}
struct Opt{bool Is(int){return true;}operator bool(){return false;}};
#define RAND_GET_OPTION(key) Opt()
struct Actor{int textId;};
struct PlayState{struct{int choiceIndex;}msgCtx;};
struct EnMs;
using EnMsActionFunc=void(*)(EnMs*, PlayState*);
struct EnMs{Actor actor;EnMsActionFunc actionFunc;};
void EnMs_Wait(EnMs*,PlayState*){}
void EnMs_Sell(EnMs*,PlayState*){assert(false);}
void Flags_SetRandomizerInf(int){}
void PlantAllBeans(){}
void Item_Give(void*,int){assert(false);}
void Actor_OfferGetItem(Actor*,PlayState*,int,float,float){assert(false);}
int BEANS_BOUGHT=0, message=0;
int Text_GetFaceReaction(PlayState*,int){return 0;}
int Message_GetState(void*){return TEXT_STATE_CHOICE;}
bool Message_ShouldAdvance(PlayState*){return true;}
void Message_ContinueTextbox(PlayState*,int text){message=text;}
void Rupees_ChangeBy(int amount){gSaveContext.rupees+=amount;}
bool GameInteractor_Should(int event,bool value,EnMs* seller){
    bool* should=&value;
    switch(event){
''' + branch('VB_BE_ELIGIBLE_FOR_MAGIC_BEANS_PURCHASE') + '\n' + branch(
        'VB_GIVE_ITEM_FROM_MAGIC_BEAN_SALESMAN').replace('va_arg(args, EnMs*)','seller') + r'''
    }
    return value;
}
''' + re.sub(r'\bthis\b', 'self', body) + r'''
int main(){
    EnMs ms{};PlayState play{};
    for(bool firstDark:{false,true}){
        reportedLocations.clear();pendingLocationReports.clear();
        sales=0;BEANS_BOUGHT=0;
        for(bool second:{false,true}){
            darkWorld.dark=second!=firstDark;
            auto id=darkWorld.dark?200000745:745;
            if(second)BEANS_BOUGHT=10; // previous release's shared sold-out counter
            EnMs_SetOfferText(&ms,&play);
            assert(ms.actor.textId==0x405e);
            gSaveContext.rupees=64;
            EnMs_Talk(&ms,&play);
            assert(message==0x4069 && gSaveContext.rupees==64);
            gSaveContext.rupees=80;
            EnMs_Talk(&ms,&play);
            assert(gSaveContext.rupees==15 && pendingLocationReports==set<int64_t>{id});
            EnMs_SetOfferText(&ms,&play);
            assert(ms.actor.textId==0x406b);
            gSaveContext.rupees=80;
            EnMs_Talk(&ms,&play);
            assert(gSaveContext.rupees==80 && message==0x406b);
            reportedLocations.insert(id);pendingLocationReports.clear();
            EnMs_SetOfferText(&ms,&play);
            assert(ms.actor.textId==0x406b);
        }
        assert(sales==2 && reportedLocations.size()==2);
    }
    currentSaveIsArchipelago=false;
    for(int n=0;n<=10;n++){BEANS_BOUGHT=n;EnMs_SetOfferText(&ms,&play);
        assert(ms.actor.textId==(n==10?0x406b:0x405e + n));}
}
'''


class BeanWorlds(unittest.TestCase):
    @unittest.skipUnless(shutil.which('g++'), 'requires g++')
    def test_sales_are_independent_and_retry_safe(self):
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / 'bean'
            subprocess.run(['g++', '-std=c++20', '-x', 'c++', '-', '-o', str(binary)],
                           input=program(), text=True, check=True)
            subprocess.run([str(binary)], check=True)


if __name__ == '__main__':
    unittest.main()
