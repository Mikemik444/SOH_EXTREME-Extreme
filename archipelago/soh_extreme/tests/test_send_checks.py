"""Run production SOH reporting functions against a recording transport, without a server.
Optional CLI argument is a text stream of manifests with their resolved native settings.
"""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

def function(text, signature):
    start = text.index(signature)
    return text[start:text.index('\n}', start) + 2]

def program(net):
    c = (net/'ArchipelagoClient.cpp').read_text(encoding='utf8')
    dark = (net/'DarkWorld.inc').read_text(encoding='utf8')
    gossip = (net/'GossipReadChecks.h').read_text(encoding='utf8')
    symbols = sorted(set(re.findall(r'\b(?:SCENE|GROTTO)_[A-Z0-9_]+', gossip)) - {'SCENE_DODONGOS_CAVERN'})
    # Opaque constants keep distinct scenes and grotto offsets distinct. MQ overlaps
    # vanilla Dodongo's Cavern and requires the actual scene number.
    cpp = 'enum { SCENE_DODONGOS_CAVERN=1, SCENE_WATER_TEMPLE=5, SCENE_INSIDE_GANONS_CASTLE=13, SCENE_GREAT_FAIRYS_FOUNTAIN_MAGIC=59, SCENE_GREAT_FAIRYS_FOUNTAIN_SPELLS=61, DUMMY=999,' + ','.join(symbols) + '};\n'
    cpp += r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <deque>
#include <iostream>
#include <set>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include "DarkPhysical.h"
#include "MedallionRules.h"
static int activeRun = 0;
int Medallion_Run() { return activeRun; }
#include "GossipReadChecks.h"
using namespace std;
using namespace SohExtreme;
using Id=int64_t;
constexpr Id kDarkOffset=200000000, kDarkSwitches=420000000, kMirrorFlags=400000000;
constexpr Id kChildSwitchOffset=10000, kAdultSwitchOffset=20000, kInteractionAdultOffset=70000000;
constexpr int PLAYER_STATE1_IN_WATER=1, PLAYER_STATE2_DIVING=2, AP_LOCATION_REPORTS_PER_FRAME=4;
struct Actor { int id=0,room=0,params=0; struct {struct {float x,y,z;}pos;}home; };
struct Play {int sceneNum=81; struct {struct {int num;}curRoom;}roomCtx;} game, *gPlayState=&game;
struct Player {int stateFlags1=0,stateFlags2=0;} linkMock;
bool LINK_IS_CHILD=true,mq=false;
int grotto=0, fountain=0;
int CurrentFairyFountainSlot(){return fountain;}
int Grotto_CurrentGrotto(){return grotto;}
bool SeparateWorldInventory(){return true;}
unordered_map<string,int> opt;
int CVarGetInteger(const char* name,int){return opt[name];}
#define CVAR_RANDOMIZER_SETTING(q) q
#define GET_PLAYER(p) (&linkMock)
#define SPDLOG_WARN(...)
#define SPDLOG_INFO(...)
#define SPDLOG_DEBUG(...)
namespace CheckTracker { void RecalculateAvailableChecks(){} }
vector<Id> wire,feedback;
deque<Id> gDeferredLocationReports;
void AP_SendItem(Id id){wire.push_back(id);}
void AP_SendItem(const std::set<Id>& ids){wire.insert(wire.end(),ids.begin(),ids.end());}
struct ArchipelagoClient {
    bool activeLocationsLoaded=true, online=true, currentSaveIsArchipelago=true;
    struct {bool dark=false;} darkWorld;
    unordered_set<Id> activeLocations, reportedLocations, pendingLocationReports;
    static ArchipelagoClient& GetInstance(){static ArchipelagoClient ap;return ap;}
    bool IsAuthenticated() const {return online;}
    bool IsGameplaySessionActive() const {return currentSaveIsArchipelago;}
    bool IsCurrentSaveArchipelago() const {return currentSaveIsArchipelago;}
    Id ResolveApLocationForCheck(int32_t key);
    void ReportBrokenSign(int32_t);
    Id GetApLocationForCheck(int32_t rc){return ResolveApLocationForCheck(rc);}
    bool ReportNpcSpeechLocation(Id);
    void QueueRemotePresentation(Id id){feedback.push_back(id);}
    void ReportCheck(int32_t);
    Id WorldLocation(Id) const;
    bool IsLocationActive(Id) const;
    bool IsLocationSubmitted(Id) const;
    bool IsExactLocationSubmitted(Id) const;
    bool HasSceneTransitionChecks() const;
    void ReportTransition(Id);
    void SendExactLocation(Id,bool=false);
    void SendLocation(Id,bool=false);
    void pump();
    void retry();
};
auto& ap=ArchipelagoClient::GetInstance();
bool Archipelago_InDarkWorld(){return ap.darkWorld.dark;}
bool Archipelago_DarkMQ(int scene){return mq && Archipelago_InDarkWorld() && ((scene>=0 && scene<=9)||scene==11);}
'''
    cpp += c[c.index('struct ApInteraction {'):c.index('static const std::pair<int64_t, const char*> kApInteractionNames')]
    cpp += 'static std::unordered_set<int64_t> gOwnedInteractionEffects;\n'
    cpp += function(dark, 'int64_t ArchipelagoClient::WorldLocation(') + '\n'
    for sig in ('static const ApInteraction* FindApInteraction(', 'static bool InteractionOptionOn(',
                'static int64_t CurrentEffect(', 'static int64_t CurrentInteractionCheck(',
                'bool ArchipelagoClient::IsLocationActive(', 'bool ArchipelagoClient::IsLocationSubmitted(',
                'bool ArchipelagoClient::IsExactLocationSubmitted(', 'void ArchipelagoClient::SendLocation(',
                'void ArchipelagoClient::SendExactLocation(', 'void ArchipelagoClient::ReportCheck(',
                'static void ReportExpedition(', 'extern "C" void Archipelago_OnRecital(', 'static void CheckWaterEntry(',
                'static int64_t Archipelago_TransitionLocationForAge(', 'bool ArchipelagoClient::HasSceneTransitionChecks(',
                'void ArchipelagoClient::ReportTransition(', 'extern "C" bool Archipelago_OnSwitchInteraction(',
                'extern "C" void Archipelago_ReportGossipStoneRead('):
        cpp += function(c,sig) + '\n'
    start = c.index('for (int sent = 0;', c.index('// Newly collected local checks'))
    cpp += 'void ArchipelagoClient::pump(){\n'+c[start:c.index('const bool authenticated',start)]+'}\n'
    start = c.index('if (',c.index('// Retry LocationChecks'))
    cpp += 'void ArchipelagoClient::retry(){\n'+c[start:c.index('const auto started',start)]+'}\n'
    rando = net.parent.parent/'Enhancements/randomizer'
    mega=(rando/'MegaSouls.cpp').read_text(encoding='utf8')
    chest=(rando/'AgeChestLookup.h').read_text(encoding='utf8').split('// Generated')[1]
    chest=chest[chest.index('namespace SohExtreme'):]
    registry=(net/'ArchipelagoLocationMap.inc').read_text(encoding='utf8')+(net/'DarkQuestMap.inc').read_text(encoding='utf8')
    keys=set(re.findall(r'\bRC_[A-Z_0-9]+\b',registry+chest))-{'RC_UNKNOWN_CHECK','RC_MAX'}
    cpp+='enum RandomizerCheck {RC_UNKNOWN_CHECK,'+','.join(sorted(keys))+',RC_MAX};\n'+chest+'\n'
    cpp+=r'''
#include <array>
#include "DestructibleChecks.h"
#include "EnemyDropSlots.h"
#include "EnemyDropPolicy.h"
#include "EnemySpawnCatalog.h"
#define IS_RANDO true
struct {bool nightFlag=false;} gSaveContext;
constexpr int ACTOR_OBJ_SYOKUDAI=94,ACTOR_EN_KANBAN=321,RAND_INF_MAX=1;
bool Archipelago_IsCurrentSaveActive(){return ap.currentSaveIsArchipelago;}
const unordered_map<int,Id> rcToApLocation={
#include "ArchipelagoLocationMap.inc"
#include "DarkQuestMap.inc"
};
static constexpr struct {int scene,room,grotto,spawn,actor,type;Id check;} enemies[]={
#include "EnemyDefeatPlacements.inc"
};
static constexpr size_t kEnemyPlacementCount=std::size(enemies);
static constexpr size_t AP_ENEMY_DEFEAT_COUNT=kEnemyPlacementCount;
array<uint8_t,4*kEnemyPlacementCount> journal{};
bool EnemyDefeatWasCollected(size_t index){return journal.at(index)==1;}
static constexpr struct {Id id;int scene,x,y,z;} allTorches[]={
#include "TorchChecks.inc"
};
'''
    # The synthetic RC input models the collection callback after an actor
    # matches. Only the indexed branch runs. No name-based fallback or assets.
    cpp+=c[c.index('struct AgeInteractionIndex {'):c.index('    void ConfigureShops(')]
    cpp+=c[c.index('    int64_t Location(int32_t rc, bool child) const'):c.index('    int64_t Conversation(')]
    cpp+='    bool speech=false;\n'+c[c.index('    int64_t Conversation('):c.index('    void Configure(bool grass,')]
    cpp+='}; AgeInteractionIndex gAgeInteractions;\n'
    start=c.index('int64_t ArchipelagoClient::ResolveApLocationForCheck(')
    cpp+=c[start:c.index('// Missing static mappings',start)]+'return -1;\n}\n'
    for sig in ('extern "C" bool Archipelago_IsLocationActive(', 'extern "C" bool Archipelago_IsLocationSubmitted(',
                'extern "C" void Archipelago_ReportLocation(', 'extern "C" bool Archipelago_CurrentWorldPending(',
                'extern "C" void Archipelago_ReportTorch(', 'extern "C" void Archipelago_OnDestructibleDestroyed(',
                'void ArchipelagoClient::ReportBrokenSign('):
        cpp+=function(c,sig)+'\n'
    for sig in ('static int64_t CurrentDrop(', 'static int64_t PendingStun(',
                'static size_t ReceiptIndex(', 'static bool EnemyDefeatLocationStillPending('):
        cpp+=function(mega,sig)+'\n'
    # Pull category and rupee information from the native location definitions.
    # Indexing is simulated here because building StaticData needs live assets.
    roles={}
    for filename in [*rando.glob('Shuffle*.cpp'),rando/'location_list.cpp']:
        for line in filename.read_text(encoding='utf8').splitlines():
            mt=re.search(r'locationTable\[(RC_\w+)\]\s*=\s*Location::(\w+)',line)
            if not mt or mt[1] not in keys or 'RandomizerInf(' not in line: continue
            typ=mt[2]
            if 'RCTYPE_FREESTANDING' in line and re.search(r'RG_(?:RED|GREEN|BLUE)_RUPEE\b',line): typ='FreestandingRupee'
            if 'RCTYPE_WONDER_ITEM' in line:typ='WonderItem'
            if 'RCTYPE_FOUNTAIN_FAIRY' in line:typ='FountainFairy'
            group={'Grass':'Grass','Rock':'Rocks','Pot':'Pots','Crate':'Crates','SmallCrate':'Crates',
                   'Sign':'Signs','WonderItem':'WonderItems','FreestandingRupee':'FreestandingRupees',
                   'FountainFairy':'FountainFairies'}.get(typ)
            if group and mt[1]!='RC_GY_ROYAL_TOMB_GRAVE':roles[mt[1]]=group
    cpp+='unordered_map<int,string> roles={'+','.join('{'+k+',"AgeDependent'+g+'"}' for k,g in roles.items())+'};\n'

    cpp +='''
#include "NpcSpeechIdentity.h"
bool incomingDeath=false;
bool Flags_GetSwitch(Play*,int){return false;}
'''
    cpp+=function(c,'static bool IsWaterEmblem(')+'\n'
    for sig in ('extern "C" bool Archipelago_OnSongInteraction(', 'extern "C" void Archipelago_OnLocalGameOver(',
                'extern "C" int64_t Archipelago_ButterflyLocation('):
        cpp+=function(c,sig)+'\n'
    speech=function(c,'bool ArchipelagoClient::ReportNpcSpeechLocation(')
    # Leave out the scout-name and notification UI.
    speech=speech[:speech.index('    auto scoutIt')]+speech[speech.index('    SendLocation('):speech.index('    Notification::Emit(')]+'    return true;\n}\n'
    cpp+=speech
    for symbol,filename in [('scrub','NpcSpeechScrubs.inc'),('speech','ArchipelagoSpeechMap.inc')]:
        numbers=re.findall(r',\s*([0-9]+LL)',(net/filename).read_text(encoding='utf8'))
        cpp+='const Id '+symbol+'Ids[]={'+','.join(numbers)+'};\n'
    butter=re.findall(r'static_cast<int>\((RC_\w+)\), \d+LL }, // butterfly_fairy', registry)
    cpp+='const int butterflies[]={'+','.join(butter)+'};\n'
    root=net.parents[2]/'src/overlays/actors'
    diving=(root/'ovl_En_Ex_Ruppy/z_en_ex_ruppy.c').read_text(encoding='utf8')
    clear=(root/'ovl_En_Diving_Game/z_en_diving_game.c').read_text(encoding='utf8')
    # Replay the actual ordinal calculation shared by drawing and collection.
    helper=function(diving,'int64_t EnExRuppy_GetDivingLocation(')
    body=helper[helper.index('const s32 count = stage * 5;'):].replace('rupee->unk_15A','gift')
    start=diving.index('const int64_t location = EnExRuppy_GetDivingLocation(')
    snippet=diving[start:diving.index('} else {',start)].replace(
        'EnExRuppy_GetDivingLocation(&this->actor)','divingLocation(stage,gift)')
    cpp+='using s32=int;bool Archipelago_IsLocationReported(Id id){return ap.reportedLocations.contains(ap.WorldLocation(id));}\n'
    cpp+='int64_t divingLocation(int stage,int gift){'+body+'\n'
    cpp+='void diving(int stage,int gift){'+snippet+'}}\n'
    start=clear.index('if (Archipelago_IsLocationActive(9822000LL) && stage >= 2)')
    cpp+='void clearStage(int stage){'+clear[start:clear.index('}',start)+1]+'}\n'

    return cpp + DRIVER

DRIVER = r'''
void reset() {
    ap={}; gDeferredLocationReports.clear(); feedback.clear(); wire.clear();
    journal.fill(0); gAgeInteractions={}; opt.clear(); game={}; linkMock={}; LINK_IS_CHILD=true; mq=false;
}
// The switch's check and its effect can split independently. Exercise both
// press orders, stale opposite-age flags, and repeated press/release callbacks.
void mqSwitches(){
    int rows=0;
    for(const auto& row:kApInteractionCatalog){
        if(row.effectId<kDarkSwitches) continue;
        ++rows;
        for(int flags:{0,1,2}) for(int checks:{0,1,2}) for(bool firstChild:{true,false}){
            reset();
            mq=ap.darkWorld.dark=true;
            game.sceneNum=row.scene; game.roomCtx.curRoom.num=row.room;
            Actor a{}; a.id=row.actorId; a.room=row.room;
            a.params=row.params|(row.flag<<8);
            if(row.checkId==330006009)a.home.pos.y=250;
            assert(FindApInteraction(&a)==&row);
            opt["SwitchFlagItem"]=flags!=0;
            opt["SwitchSendsCheck"]=checks!=0;
            opt["AgeDependentSwitchFlags"]=flags==2;
            opt["AgeDependentSwitchChecks"]=checks==2;
            if(checks)ap.activeLocations.insert(row.checkId);
            if(checks==2)ap.activeLocations.insert(row.checkId+10000000);
            vector<Id> expected;
            for(bool child:{firstChild,!firstChild}){
                LINK_IS_CHILD=child;
                gOwnedInteractionEffects.clear();
                if(flags==2)gOwnedInteractionEffects.insert(row.effectId+(child?20000:10000));
                const Id id=row.checkId+(checks==2 && !child?10000000:0);
                if(checks && (checks==2 || expected.empty()))expected.push_back(id);
                assert(Archipelago_OnSwitchInteraction(&a,true)==(flags==0));
                assert(wire==expected);
                gOwnedInteractionEffects.insert(row.effectId+(flags==2?(child?10000:20000):0));
                assert(Archipelago_OnSwitchInteraction(&a,true));
                assert(Archipelago_OnSwitchInteraction(&a,false));
                assert(wire==expected);
            }
        }
    }
    assert(rows==108);
    gOwnedInteractionEffects.clear();
    reset();
}
void regressions(){
    using namespace Medal;
    static_assert(Step(24) == 3 && Step(23) == 4 && Step(6) == 4);
    static_assert(InCourse(Spirit,0,3) && !InCourse(Rush,0,3) && InCourse(Rush,0,20));
    static_assert(!InCourse(Spirit,0,4) && !InCourse(Spirit,5,20));
    static_assert(ShadowDuration == 600 && ShadowCooldown == 5400);
    Ammo slots[]{{0,0,0},{1,30,1}};
    assert(!CanRefill(slots,2,50,0));
    slots[1].count = 0;
    assert(!CanRefill(slots,2,49,0) && !CanRefill(slots,2,50,-1) && CanRefill(slots,2,50,0));
    reset();
    ap.activeLocations={5,SpiritBase+5,RushBase+5,13003072,SpiritBase+13003072,13100001};
    activeRun=Spirit;
    assert(ap.WorldLocation(5)==SpiritBase+5 && ap.WorldLocation(13100001)==13100001);
    assert(ap.WorldLocation(6)==-1 && ap.WorldLocation(SpiritBase+5)==SpiritBase+5);
    ap.SendLocation(5);
    game.sceneNum=3; game.roomCtx.curRoom.num=0;
    Archipelago_OnRecital(0);
    activeRun=Rush;
    ap.SendLocation(5);
    Archipelago_OnRecital(0);
    activeRun=0;
    ap.SendLocation(5);
    assert((wire==vector<Id>{SpiritBase+5,SpiritBase+13003072,RushBase+5,5}));
    reset();
    mqSwitches();
    reset();
    ap.activeLocations={13050081,13051081,13051082,213051082,214051082,215051082};
    linkMock={1,2}; ap.activeLocationsLoaded=false; CheckWaterEntry(); assert(wire.empty());
    ap.activeLocationsLoaded=true; CheckWaterEntry(); CheckWaterEntry();
    assert((wire==vector<Id>{13050081,13051081}));
    game.sceneNum=82; CheckWaterEntry(); ap.darkWorld.dark=true; CheckWaterEntry();
    assert((wire==vector<Id>{13050081,13051081,13051082,213051082}));
    ap.activeLocations.erase(213051082); CheckWaterEntry(); LINK_IS_CHILD=false; CheckWaterEntry();
    assert((wire==vector<Id>{13050081,13051081,13051082,213051082,214051082,215051082}));
    reset();
    int rc=RC_KF_LINKS_HOUSE_POT; assert(rcToApLocation.at(rc)==794); ap.activeLocations={794,200000794,200000124}; ap.darkWorld.dark=true; ap.online=false;
    ap.ReportCheck(rc); ap.ReportCheck(rc); ap.SendLocation(124);
    assert(gDeferredLocationReports.size()==1 && feedback==vector<Id>{200000794});
    ap.activeLocationsLoaded=false; ap.darkWorld.dark=false; ap.online=true;
    ap.pump(); ap.retry();
    assert(wire.empty() && ap.pendingLocationReports.contains(200000124) && gDeferredLocationReports.size()==1);
    ap.activeLocationsLoaded=true; ap.retry(); ap.pump();
    assert((wire==vector<Id>{200000124,200000794}));
    ap.darkWorld.dark=true; ap.ReportCheck(rc); ap.pump();
    assert(wire.size()==2 && feedback.size()==1);
    ap.reportedLocations=ap.pendingLocationReports; ap.pendingLocationReports.clear();
    ap.retry(); ap.SendLocation(794); assert(wire.size()==2);
    ap.darkWorld.dark=false; ap.SendLocation(794); assert(wire.size()==3 && wire.back()==794);
    reset();
    // The Deku Tree MQ floor switch and its item split independently.
    // Sending the physical press does not grant the switch effect.
    game.sceneNum=0; game.roomCtx.curRoom.num=0; ap.darkWorld.dark=mq=true;
    Actor plate; plate.id=298; plate.room=0; plate.params=39<<8;
    ap.activeLocations={330000000,340000000};
    opt["SwitchFlagItem"]=opt["AgeDependentSwitchFlags"]=1;
    opt["SwitchSendsCheck"]=opt["AgeDependentSwitchChecks"]=1;
    assert(!Archipelago_OnSwitchInteraction(&plate,true));
    assert(wire==vector<Id>{330000000});
    gOwnedInteractionEffects.insert(420010039);
    assert(Archipelago_OnSwitchInteraction(&plate,true));
    LINK_IS_CHILD=false;
    assert(!Archipelago_OnSwitchInteraction(&plate,true));
    gOwnedInteractionEffects.insert(420020039);
    assert(Archipelago_OnSwitchInteraction(&plate,true));
    assert((wire==vector<Id>{330000000,340000000}));
    gOwnedInteractionEffects.clear();
    reset(); ap.activeLocations={794}; mq=ap.darkWorld.dark=true; game.sceneNum=8;
    ap.SendLocation(794); ap.SendLocation(999); assert(wire.empty());

    // One authored Lizalfos in Dodongo's Cavern has exactly the same resource
    // key in both layouts. Only the vanilla layout has a defeat check in MQ seeds.
    reset();
    game.sceneNum=1;
    constexpr Id drop=9800044, stun=9900044;
    const auto index=FindExactEnemySpawn({1,3,-1,1,37,1280,3969,100,-2161});
    assert(index==44 && enemies[index].check==drop);
    ap.activeLocations={drop,stun};
    opt["StunEnemyCheck"]=1;
    mq=ap.darkWorld.dark=true;
    assert(!EnemyDefeatLocationStillPending(index,drop));
    assert(PendingStun(drop)<0);
    ap.darkWorld.dark=false;
    assert(EnemyDefeatLocationStillPending(index,drop) && PendingStun(drop)==stun);
    Archipelago_ReportLocation(drop);
    assert(!EnemyDefeatLocationStillPending(index,drop) && PendingStun(drop)==stun);
    Archipelago_ReportLocation(stun);
    assert(PendingStun(drop)<0);
    ap.darkWorld.dark=true; mq=false;
    ap.activeLocations.insert(drop+200000000);
    ap.activeLocations.insert(stun+200000000);
    assert(EnemyDefeatLocationStillPending(index,drop) && PendingStun(drop)==stun);
    journal[ReceiptIndex(index,drop)]=2;
    assert(EnemyDefeatLocationStillPending(index,drop));
    journal[ReceiptIndex(index,drop)]=1;
    assert(!EnemyDefeatLocationStillPending(index,drop));
    journal[ReceiptIndex(index,drop)]=0;
    Archipelago_ReportLocation(stun);
    assert(PendingStun(drop)<0 && EnemyDefeatLocationStillPending(index,drop));
    Archipelago_ReportLocation(drop);
    assert(!EnemyDefeatLocationStillPending(index,drop));
    assert((wire==vector<Id>{drop,stun,stun+200000000,drop+200000000}));
    reset();
}

void exercise(){
    for(int dark : {0,1}) for(int child : {0,1}) {
        ap.darkWorld.dark=dark; LINK_IS_CHILD=child;

        game.sceneNum=88;
        for(int stage=1;stage<=3;stage++){
            for(int gift=1;gift<=5*stage;gift++)diving(stage,gift);
            clearStage(stage);
        }
        for(int rc:butterflies)for(int i=1;i<5;i++){
            auto id=Archipelago_ButterflyLocation(rc,i);
            if(ap.IsLocationActive(id)) Archipelago_ReportLocation(id);
        }
        for(int i=0;i<6;i++)Archipelago_OnLocalGameOver();
        gAgeInteractions.speech=opt["AgeDependentNpcSpeech"];
        for(auto& e:kNpcSpeechIdentities){
            game.sceneNum=e.scene<0?81:e.scene;
            if(Archipelago_DarkMQ(game.sceneNum))continue;
            auto found=ResolveNpcSpeechIdentity(e.actor,game.sceneNum,e.params,e.room,!child,e.home[0],e.home[1],e.home[2]);
            if(found)ap.ReportNpcSpeechLocation(gAgeInteractions.Conversation(found->location,child));
        }
        game.sceneNum=81;
        for(Id id:scrubIds)ap.ReportNpcSpeechLocation(gAgeInteractions.Conversation(id,child));
        for(Id id:speechIds)ap.ReportNpcSpeechLocation(gAgeInteractions.Conversation(id,child));
        for(auto& row:enemies){
            game.sceneNum=row.scene;
            for(int night:{0,1}){
                gSaveContext.nightFlag=night;
                Id drop=CurrentDrop(row.check);
                bool pending=EnemyDefeatLocationStillPending(int(&row-enemies),drop);
                if(Archipelago_DarkMQ(row.scene))assert(!pending);
                if(opt["EnemyDropMode"] && pending)Archipelago_ReportLocation(drop);
                auto id=PendingStun(row.check);
                if(id>0)Archipelago_ReportLocation(id);
            }
        }
        auto breakActor=[](const auto& r){
            game.sceneNum=r.scene;
            Actor a; a.id=r.actor; a.room=r.room; a.home.pos={float(r.x),float(r.y),float(r.z)};
            Archipelago_OnDestructibleDestroyed(&a);
        };
        for(auto& r:kDestructibleChecks)if(!Archipelago_DarkMQ(r.scene))breakActor(r);
        for(auto& t:allTorches)if(!Archipelago_DarkMQ(t.scene)){
            game.sceneNum=t.scene;
            Archipelago_ReportTorch(t.scene,t.x,t.y,t.z);
        }
        if(dark && mq)for(auto& a:kMQActors){
            game.sceneNum=a.scene;
            if(a.actor==ACTOR_OBJ_SYOKUDAI)Archipelago_ReportTorch(a.scene,a.x,a.y,a.z);
            else if(a.actor==ACTOR_EN_KANBAN)ap.ReportBrokenSign(RC_SHADOW_TEMPLE_MQ_LOWER_PIT_RECTANGLE_SIGN);
            else if(a.actor!=441)breakActor(a);
        }
        for(auto& [rc,base]:rcToApLocation){
            bool quest=base>=310000000;
            if(quest && (!dark||!mq))continue;
            if(!quest && dark && !ap.activeLocations.contains(base+kDarkOffset) &&
                !ap.activeLocations.contains(base+60000000+kDarkOffset) &&
                !ap.activeLocations.contains(base+70000000+kDarkOffset) &&
                !ap.activeLocations.contains(base+3000000+kDarkOffset) &&
                !ap.activeLocations.contains(base+73000000+kDarkOffset) &&
                !AgeInteractionIndex::IsShelf(base))continue;
            game.sceneNum=quest?8:81;
            if(!quest && roles[rc]=="AgeDependentSigns")ap.ReportBrokenSign(rc);
            gAgeInteractions.nightStock=opt["NighttimeItemsInShop"];
            gAgeInteractions.ageStock=opt["AgeDependentShops"];
            const bool shelf=AgeInteractionIndex::IsShelf(base) &&
                (base-624)%8>=8-opt["SplitShopCount"] &&
                (gAgeInteractions.ageStock || (gAgeInteractions.nightStock && AgeInteractionIndex::NightShop(base)));
            gAgeInteractions.bases[rc]=(shelf || opt[roles[rc]])? base:0;
            for(int night:{0,1}){
                gSaveContext.nightFlag=night;
                ap.ReportCheck(rc);
                ap.pump();
                if(!shelf)break;
            }
        }
        for(auto& row : kApInteractionCatalog) {
            game.sceneNum=row.scene; game.roomCtx.curRoom.num=row.room; fountain=row.fountainSlot;
            if((row.effectId>=kDarkSwitches)!=Archipelago_DarkMQ(row.scene)) continue;
            Actor a; a.room=row.room; a.id=row.actorId; a.params=row.params;
            if(row.effectId>=kDarkSwitches) a.params|=row.flag<<8;
            a.home.pos={float(row.x),float(row.y),float(row.z)};
            if(row.checkId==330006009) a.home.pos.y=250;
            auto m=FindApInteraction(&a);
            if(!m || m->checkId!=row.checkId) cerr<<"lookup "<<row.checkId<<" "<<(m?m->checkId:0)<<'\n';
            if(row.songType!=-1){Archipelago_OnSongInteraction(&a);continue;}
            Archipelago_OnSwitchInteraction(&a,true);
            Archipelago_OnSwitchInteraction(&a,false);
        }
        for(auto& g:kGossipReadChecks){
            game.sceneNum=g.scene; grotto=g.key;
            if(!Archipelago_DarkMQ(g.scene)) Archipelago_ReportGossipStoneRead(g.key);
        }
        if(dark && mq) for(auto& a:kMQActors){
            game.sceneNum=a.scene; game.roomCtx.curRoom.num=a.room;
            assert(FindMQActor(a.scene,a.room,a.actor,a.x,a.y,a.z)==a.id);
            if(a.actor==441) Archipelago_ReportGossipStoneRead(a.params);
        }
        auto travel=[](const Crossing& d,bool isMQ){
            game.sceneNum=d.source;
            CrossingJournal j;
            if(d.kind==CrossingKind::Door){
                if(Archipelago_DarkMQ(d.source)!=isMQ) return;
                auto ptr=isMQ?FindMQDoor(d.source,d.door,d.fromRoom,d.toRoom,d.side):
                       FindDoorCrossing(d.source,d.door,d.fromRoom,d.toRoom,d.x,d.z,d.side);
                if(!ptr || ptr->location!=d.location) {cerr<<"door "<<d.location<<"\n";return;}
                j.BeginDoor(ptr,d.x,d.z-10,0,1);
                assert(!j.AdvanceDoor(d.source,d.fromRoom,d.x,d.z-10,true));
                ap.ReportTransition(j.AdvanceDoor(d.source,d.toRoom,d.x,d.z+10,true));
                assert(!j.AdvanceDoor(d.source,d.toRoom,d.x,d.z+10,true));
            }else{
                j.BeginScene(&d);
                game.sceneNum=d.target;
                ap.ReportTransition(j.Arrive(d.target));
            }
        };
        for(auto& d:kCrossings)travel(d,false);
        if(mq && dark)for(auto& d:kMQDoors)travel(d,true);
        for(int scene=0;scene<=110;scene++) {
            game.sceneNum=scene; linkMock={1,2}; CheckWaterEntry();
            if(scene<=11 || (scene>=81 && scene<=100))
                for(int r=0;r<(scene<=11?64:1);r++) {
                    game.roomCtx.curRoom.num=r;
                    for(int song=0;song<12;song++)Archipelago_OnRecital(song);
                }
        }
        game.sceneNum=SCENE_GROTTOS;
        for(grotto=0;grotto<=32;grotto++)for(int song=0;song<12;song++)Archipelago_OnRecital(song);
    }
}
int main(){
    ios::sync_with_stdio(false); cin.tie(nullptr);
    regressions();
    // Incoming DeathLink cannot pay. Alternate ages and worlds while
    // locations are still pending, including once beyond the configured cap.
    for (int count=0; count<=5; ++count) {
        reset();
        for (int i=1; i<=count; ++i) ap.activeLocations.insert(13100000+i);
        incomingDeath=true;
        Archipelago_OnLocalGameOver();
        assert(wire.empty() && ap.pendingLocationReports.empty());
        incomingDeath=false;
        vector<Id> expected;
        for (int i=1; i<=6; ++i) {
            LINK_IS_CHILD=(i%2==1);
            ap.darkWorld.dark=(i%3==2);
            Archipelago_OnLocalGameOver();
            if (i<=count) expected.push_back(13100000+i);
            assert(wire==expected);
        }
    }
    reset();
    string profile;
    size_t count;
    while(cin>>profile>>count>>mq){
        for(auto key:{"SceneTransitionChecks","SwitchSendsCheck","SwitchFlagItem","AgeDependentSwitchFlags","AgeDependentSwitchChecks","AgeDependentGossipRead","LightTorchesChecks","AgeDependentBreakableSigns","BreakableSignChecks","StunEnemyCheck","EnemyDropMode","AgeDependentChests","AgeDependentGrass","AgeDependentSigns","AgeDependentRocks","AgeDependentCrates","AgeDependentPots","AgeDependentWonderItems","AgeDependentFreestandingRupees","AgeDependentFountainFairies","NighttimeItemsInShop","AgeDependentShops","SplitShopCount","SongCheckLocations","NpcSpeechSanity","AgeDependentNpcSpeech"}) cin>>opt[key];
        for(size_t i=0;i<count;i++){ Id id; cin>>id; ap.activeLocations.insert(id); }
        assert(ap.activeLocations.size()==count);
        exercise();
        size_t direct=wire.size(); exercise(); assert(wire.size()==direct);
        if(direct!=count){
            for(auto id:ap.activeLocations)if(!ap.pendingLocationReports.contains(id))cerr<<profile<<" missing "<<id<<'\n';
        }
        assert(direct==count);
        for(auto id:wire)cout<<profile<<" hook "<<id<<'\n';
        assert(wire.size()==count && ap.pendingLocationReports==ap.activeLocations);
        ap.reportedLocations=ap.pendingLocationReports; ap.pendingLocationReports.clear();
        for(auto id:ap.activeLocations)ap.SendExactLocation(id);
        assert(wire.size()==count && ap.pendingLocationReports.empty());
        cout<<profile<<" total "<<count<<'\n';
        reset();
    }
}
'''

def run(net, fixture=None):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        src = path/'driver.cpp'
        src.write_text(program(net))
        binary=path/'driver'
        subprocess.run(['g++','-std=c++20','-I',str(net),'-I',str(net.parent.parent/'Enhancements/randomizer'),str(src),'-o',str(binary)],check=True)
        if fixture:
            with open(fixture, 'rb') as stream:
                subprocess.run([str(binary)],stdin=stream,check=True)
        else:
            subprocess.run([str(binary)],input=b'',check=True)

@unittest.skipUnless(shutil.which('g++'), 'requires g++')
class SendChecks(unittest.TestCase):
    def test_water_and_reconnect(self):
        net=Path(__file__).resolve().parents[3]/'soh/Network/Archipelago'
        source=(net/'ArchipelagoClient.cpp').read_text(encoding='utf8')
        for method in ('Enable','Disable'):
            self.assertNotIn('gDeferredLocationReports.clear()',function(source,'void ArchipelagoClient::'+method+'('))
        self.assertIn('gDeferredLocationReports.clear()',function(source,'void ArchipelagoClient::LoadSaveMetadata('))
        run(net)

if __name__=='__main__':
    if len(sys.argv)==3:
        run(Path(sys.argv[1]),sys.argv[2])
    else:
        unittest.main()
