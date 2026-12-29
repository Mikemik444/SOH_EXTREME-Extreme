"""Exercise the client scrub spawn, ID routing and one-time stock guards with stubbed game state."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
AP = ROOT / 'soh/Network/Archipelago'
ACTORS = ROOT / 'src/overlays/actors'
RANDO = ROOT / 'soh/Enhancements/randomizer'


def function(source, start):
    i = source.index(start)
    end = '\n    }' if start.startswith('    ') else '\n}'
    return source[i:source.index(end, i) + len(end)]


class ScrubConversations(unittest.TestCase):
    @unittest.skipUnless(shutil.which('g++'), 'requires C++20')
    def test_sold_scrubs(self):
        client = (AP / 'ArchipelagoClient.cpp').read_text('utf8')
        nuts = (ACTORS / 'ovl_En_Shopnuts/z_en_shopnuts.c').read_text('utf8')
        dns = (ACTORS / 'ovl_En_Dns/z_en_dns.c').read_text('utf8')
        hooks = (RANDO / 'hook_handlers.cpp').read_text('utf8')
        shuffled = function(hooks, 'u32 EnDns_RandomizerPurchaseableCheck(EnDns* enDns) {')
        self.assertIn('Flags_GetRandomizerInf(checkIdentity->identity.randomizerInf)', shuffled)
        self.assertLess(shuffled.index('return DNS_CANBUY_RESULT_CANT_GET_NOW'), shuffled.index('gSaveContext.rupees'))
        catalog = (AP / 'NpcSpeechScrubs.inc').read_text('utf8')
        checks = re.findall(r'\{\s*(RC_\w+),\s*(\d+)LL', catalog)
        self.assertEqual(len(checks), 36)
        locations = (RANDO / 'location_list.cpp').read_text('utf8')
        scenes = {}
        rows = []
        for rc, loc in checks:
            scene, params = re.search(r'locationTable\[' + rc + r'\].*?ACTOR_EN_DNS,\s*(SCENE_\w+),\s*(.*?),\s*"', locations).groups()
            scenes.setdefault(scene, len(scenes) + 1)
            rows.append('{' + f'{rc}, {scene}, {params}, {loc}' + '}')
        despawn = re.search(r'if \((GameInteractor_Should\(VB_BUSINESS_SCRUB_DESPAWN,.*?)\) \{', nuts, re.S)[1]
        code = r'''
#include <cassert>
#include <cstdint>
#include <set>
using s16 = int16_t;
using s32 = int;
using u32 = unsigned;
enum { ACTOR_EN_SHOPNUTS, ACTOR_EN_DNS, RESPAWN_MODE_RETURN = 0, VB_BUSINESS_SCRUB_DESPAWN,
       DNS_TYPE_HEART_PIECE = 2, DNS_TYPE_DEKU_STICK_UPGRADE = 9, DNS_TYPE_DEKU_NUT_UPGRADE,
       ITEMGETINF_DEKU_SCRUB_HEART_PIECE, INFTABLE_BOUGHT_STICK_UPGRADE, INFTABLE_BOUGHT_NUT_UPGRADE,
       DNS_CANBUY_RESULT_NEED_RUPEES, DNS_CANBUY_RESULT_CANT_GET_NOW, DNS_CANBUY_RESULT_SUCCESS };
#define TWO_ACTOR_PARAMS(a,b) (((a)<<16) | (b))
#define CVAR_RANDOMIZER_SETTING(x) x
bool LINK_IS_CHILD, dark, enabled=true, session=true, stockSold;
int CVarGetInteger(const char*,int){return enabled;}
struct Actor {int id, params;};
struct EnDns {Actor actor; struct Stock {int itemPrice=10;} stock, *dnsItemEntry=&stock;};
struct Save {struct {int data;} respawn[1]; int rupees=100;} gSaveContext;
struct Play {int sceneNum;} play, *gPlayState=&play;
bool Flags_GetItemGetInf(int){return stockSold;}
bool Flags_GetInfTable(int){return stockSold;}
bool GameInteractor_Should(int, bool vanilla, void*){return vanilla || stockSold;}
constexpr int kInteractionAdultOffset=70000000;
struct Ages { bool speech;
''' + function(client, '    int64_t Conversation(int64_t id, bool child) const {') + '''
} gAgeInteractions;
enum RandomizerCheck {''' + ','.join(rc for rc, _ in checks) + '''};
enum {''' + ','.join(scenes) + '''};
struct Row {RandomizerCheck rc; int scene, params; int64_t id;
RandomizerCheck GetRandomizerCheck()const{return rc;}} rows[]={''' + ','.join(rows) + r'''};
struct Resolver {
    Row* GetCheckObjectFromActor(int actor,int scene,int params) {
        assert(actor==ACTOR_EN_DNS);
        for(auto& row:rows) if(scene==row.scene && params==row.params)return &row;
        return nullptr;
    }
} resolver;
struct OTRGlobals {Resolver* gRandomizer=&resolver; static OTRGlobals* Instance;};
OTRGlobals globals;
OTRGlobals* OTRGlobals::Instance=&globals;
struct ArchipelagoClient {
    std::set<int64_t> active,submitted;
    static ArchipelagoClient& GetInstance(){static ArchipelagoClient c;return c;}
    bool IsGameplaySessionActive(){return session;}
    int64_t WorldLocation(int64_t id){return id+(dark?200000000:0);}
    bool IsLocationActive(int64_t id){return active.contains(id);}
    bool IsLocationSubmitted(int64_t id){return submitted.contains(WorldLocation(id));}
};
int64_t Archipelago_ConversationForActor(const Actor*){return -1;}
''' + '\n'.join((
            function(client, 'static int64_t Archipelago_ScrubConversationForParams'),
            function(client, 'static int64_t Archipelago_ResolveScrubConversation'),
            function(client, 'extern "C" bool Archipelago_HasPendingNpcConversation'),
            function(dns, 's32 EnDns_HasPurchasedOneTimeItem'),
            function(dns, 'u32 EnDns_CanBuyPrice(EnDns* this) {').replace('this', 'self'),
        )) + '''
bool despawn(EnDns* self) {
    return ''' + despawn.replace('this', 'self') + r''';
}
int main(){
    auto& client=ArchipelagoClient::GetInstance();
    EnDns scrub{};
    for(auto& r:rows) for(bool isDark:{false,true}) for(bool child:{false,true}) {
        dark=isDark; LINK_IS_CHILD=child; play.sceneNum=r.scene;
        gAgeInteractions.speech=true;
        gSaveContext.respawn[0].data=(r.params & 255) | 0x800;
        int params=r.scene==SCENE_GROTTOS?r.params>>16:r.params;
        scrub.actor={ACTOR_EN_SHOPNUTS,params==3?6:params};
        auto id=client.WorldLocation(r.id);
        auto adult=id+kInteractionAdultOffset;
        client.active={id,adult};
        client.submitted={child?adult:id,(child?id:adult)+(dark?-200000000:200000000)};
        stockSold=true;
        assert(!despawn(&scrub));
        assert(Archipelago_ResolveScrubConversation(&scrub.actor,r.scene)==-1);
        Actor seller{ACTOR_EN_DNS,params};
        assert(Archipelago_ResolveScrubConversation(&seller,r.scene)==r.id);
        enabled=false; assert(despawn(&scrub)); enabled=true;
        session=false; assert(despawn(&scrub)); session=true;
        client.submitted.insert(child?id:adult); assert(despawn(&scrub));
        client.submitted.clear(); client.active.clear(); assert(despawn(&scrub));
        gAgeInteractions.speech=false; client.active.insert(id);
        assert(!despawn(&scrub)); client.submitted.insert(id); assert(despawn(&scrub));
        stockSold=false; assert(!despawn(&scrub));
    }
    for(int type:{DNS_TYPE_HEART_PIECE,DNS_TYPE_DEKU_STICK_UPGRADE,DNS_TYPE_DEKU_NUT_UPGRADE}){
        scrub.actor.params=type;
        stockSold=true;assert(EnDns_CanBuyPrice(&scrub)==DNS_CANBUY_RESULT_CANT_GET_NOW);
        stockSold=false;assert(EnDns_CanBuyPrice(&scrub)==DNS_CANBUY_RESULT_SUCCESS);
    }
}
'''
        with tempfile.TemporaryDirectory() as path:
            exe = Path(path) / 'scrub'
            subprocess.run(['g++', '-std=c++20', '-I', str(AP), '-x', 'c++', '-', '-o', exe],
                           input=code, text=True, check=True)
            subprocess.run([exe], check=True)


if __name__ == '__main__':
    unittest.main()
