"""Exercise the native world exchange and the AP address mapping without a running game."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CLIENT = ROOT / "soh/Network/Archipelago"
CC = shutil.which('g++') or shutil.which('clang++')


class TestDualWorld(unittest.TestCase):
    @unittest.skipUnless(CC and Path("/usr/include/nlohmann/json.hpp").exists(), "requires C++ and nlohmann")
    def test_round_trip_save_reconnect_keys_and_forced_return(self):
        src = r'''
#include <nlohmann/json.hpp>
#include <algorithm>
#include <set>
#include <cassert>
#include <cstdint>
#define RANDO_ENUM_BEGIN(...) enum RandomizerInf {
#define RANDO_ENUM_ITEM(item, ...) item,
#define RANDO_ENUM_END(...) };
#include "randomizerEnums/RandomizerInf.h"
struct PlayState;
struct GetItemEntry;
enum { QUEST_MEDALLION_FOREST=0, QUEST_SONG_MINUET=6, QUEST_SONG_BOLERO,
 QUEST_SONG_SERENADE, QUEST_SONG_REQUIEM, QUEST_SONG_NOCTURNE, QUEST_SONG_PRELUDE,
 QUEST_SONG_LULLABY, QUEST_SONG_EPONA, QUEST_SONG_SARIA, QUEST_SONG_SUN,
 QUEST_SONG_TIME, QUEST_SONG_STORMS, QUEST_KOKIRI_EMERALD };
static RandomizerInf ScopedSoulFlag(int64_t){return RAND_INF_MAX;}
extern "C" void AudioOcarina_SetDarkMelodies(int){}
void Flags_SetRandomizerInf(RandomizerInf){assert(false);}
enum {SCENE_TEMPLE_OF_TIME=67, SCENE_GANONS_TOWER=10, SCENE_INSIDE_GANONS_CASTLE=13,
 SCENE_GANONS_TOWER_COLLAPSE_INTERIOR=14, SCENE_INSIDE_GANONS_CASTLE_COLLAPSE=15,
 SCENE_GANONDORF_BOSS=25, SCENE_GANONS_TOWER_COLLAPSE_EXTERIOR=26, SCENE_GANON_BOSS=79};
enum {SCENE_ICE_CAVERN=9, SCENE_GERUDO_TRAINING_GROUND=11};
extern "C" bool Archipelago_InDarkWorld();
extern "C" bool Archipelago_QuestReady(){return true;}
enum {TRANS_TRIGGER_OFF=0, TRANS_MODE_OFF=0, GAMEOVER_INACTIVE=0, TRANS_TYPE_FADE_BLACK=1,
 TRANS_TRIGGER_START=1, ENTR_MAX=12, SCENE_LAYER_ADULT_NIGHT=3, SPOILER_CHK_RANDOMIZER_INF=1};
bool opt=true,owned=false, separateCastle=false;
int silverMode=0;
enum RandomizerGet {RG_SHADOW_SILVER_BLADES=1, RG_SPIRIT_MQ_SILVER_BIG_WALL=20};
int8_t silverValues[20]{};
struct Randomizer {
 static int8_t* SilverFieldFromSaveContext(void*,RandomizerGet rg){return &silverValues[rg-1];}
};
void Rupees_ChangeBy(int){}
#define CVAR_RANDOMIZER_SETTING(x) x
#include <string_view>
int mask = 63;
#define CVarGetInteger(x,y) (std::string_view(x) == "DarkSilverProgress" ? silverMode : std::string_view(x) == "RequiredTrialMask" ? mask : std::string_view(x) == "DarkCastleProgress" ? int(separateCastle) : int(opt))
enum { EVENTCHKINF_COMPLETED_FOREST_TRIAL=0xBB, EVENTCHKINF_COMPLETED_FIRE_TRIAL=0xBE,
 EVENTCHKINF_COMPLETED_WATER_TRIAL=0xBC, EVENTCHKINF_COMPLETED_SHADOW_TRIAL=0xBD,
 EVENTCHKINF_COMPLETED_SPIRIT_TRIAL=0xAD, EVENTCHKINF_COMPLETED_LIGHT_TRIAL=0xBF };
#define CHECK_QUEST_ITEM(x) owned
#define SPDLOG_ERROR(x)
struct FaroresWindData { int pos; };
struct Buttons { uint8_t buttonItems[8],cButtonSlots[7]; };
struct Save {
 int cutsceneIndex,cutsceneTrigger;
 Buttons equips, childEquips, adultEquips;
 int rupees,rupeeAccumulator; int sceneFlags[128],gsFlags[4],eventChkInf[14],itemGetInf[4],infTable[4],highScores[4];
 struct {uint16_t randomizerInf[(RAND_INF_MAX+15)/16]; struct {uint8_t dungeonKeys[19];} stats; FaroresWindData backupFW;} ship;
 struct {uint8_t items[24]; int8_t dungeonKeys[19];uint8_t dungeonItems[20];int equipment; uint32_t questItems;} inventory;
 FaroresWindData fw;
 int entranceIndex,sceneLayer,respawnFlag,nextCutsceneIndex,nextTransitionType;
} gSaveContext{};
struct {std::array<int,5> arrivals; int pending;} mapVisits;
struct Play {int transitionTrigger,transitionMode,sceneNum,nextEntranceIndex,transitionType;
 struct {int state;} gameOverCtx,pauseCtx;
} game{}, *gPlayState=&game;
struct {int scene;} gEntranceTable[12];
struct ArchipelagoClient {
 bool currentSaveIsArchipelago=true;
 std::set<int64_t> activeLocations{5,200000005,16};
 bool IsCurrentSaveArchipelago() const {return currentSaveIsArchipelago;}
 bool IsGameplaySessionActive() const {return true;}
 std::set<int64_t> sent;
 bool IsLocationActive(int64_t id) const {return activeLocations.contains(id);}
 bool IsExactLocationSubmitted(int64_t id) const {return sent.contains(id);}
 void SendExactLocation(int64_t id,bool){assert(sent.insert(id).second);}
 void LoadDarkWorld(const std::string&);
 int64_t WorldLocation(int64_t) const;
 static ArchipelagoClient& GetInstance(){static ArchipelagoClient c; return c;}
};
namespace Rando::StaticData {
 struct Loc {struct Check {int type,flag;}; Check GetCollectionCheck() const {return {1,2};} };
 auto GetLocationTable(){return std::array<Loc,1>{};}
}
int swaps=0;
extern "C" void MegaSoul_SwapWorldReceipts(){++swaps;}
void Archipelago_CancelEntranceTransition(){}
#include "MedallionRules.h"
#include "MedallionPowers.h"
namespace Medal {static void Enter(int);static void Load(const std::string&);}
bool child=false;
#define LINK_IS_ADULT (!child)
#define LINK_IS_CHILD child
enum { ENTR_LINKS_HOUSE_CHILD_SPAWN=1, ENTR_TEMPLE_OF_TIME_WARP_PAD=2, ENTR_HYRULE_FIELD_10=3,
       ENTR_TEMPLE_OF_TIME_EXTERIOR_DAY_OUTSIDE_TEMPLE=4 };
enum { SLOT_BOTTLE_1=18,SLOT_BOTTLE_4=21, ITEM_BOTTLE=20, ITEM_LETTER_RUTO=27, ITEM_POE=32,
       ITEM_NONE=255, EVENTCHKINF_KING_ZORA_MOVED=0x33 };
#define GET_EVENTCHKINF(flag) (gSaveContext.eventChkInf[flag>>4] & (1<<(flag&15)))
bool receivedLetter=false;
bool Flags_GetRandomizerInf(RandomizerInf f){assert(f==RAND_INF_OBTAINED_RUTOS_LETTER);return receivedLetter;}
int icon=0;
void Interface_LoadItemIcon1(PlayState*,int i){icon=i;}
void Archipelago_CancelPendingEntranceSpawn(){}
void Archipelago_EntranceCancelDungeonReturn(){}
int shuffled=-1;
bool Archipelago_EntranceShuffleActive(){return shuffled>=0;}
bool Archipelago_EntranceSavewarp(){gSaveContext.entranceIndex=shuffled;return true;}
#include "DarkWorld.inc"
enum { QUEST_MEDALLION_FIRE=1, QUEST_MEDALLION_WATER, QUEST_MEDALLION_SPIRIT,
       QUEST_MEDALLION_SHADOW, QUEST_MEDALLION_LIGHT };
enum { ENTR_FOREST_TEMPLE_ENTRANCE, ENTR_FIRE_TEMPLE_ENTRANCE, ENTR_WATER_TEMPLE_ENTRANCE,
       ENTR_SHADOW_TEMPLE_ENTRANCE, ENTR_SPIRIT_TEMPLE_ENTRANCE, ENTR_FOREST_TEMPLE_BOSS_ENTRANCE,
       ENTR_FIRE_TEMPLE_BOSS_ENTRANCE, ENTR_WATER_TEMPLE_BOSS_ENTRANCE, ENTR_SHADOW_TEMPLE_BOSS_ENTRANCE,
       ENTR_SPIRIT_TEMPLE_BOSS_ENTRANCE, ENTR_SACRED_FOREST_MEADOW_WARP_PAD, ENTR_ZORAS_DOMAIN_ENTRANCE,
       ENTR_LAKE_HYLIA_NORTH_EXIT };
enum { SCENE_HYRULE_FIELD=81, SCENE_LAKE_HYLIA=87, SCENE_ZORAS_DOMAIN, SCENE_OUTSIDE_GANONS_CASTLE=100 };
enum { ITEM_STICK, ITEM_NUT, ITEM_BOMB, ITEM_BOW, ITEM_SLINGSHOT, ITEM_BOMBCHU };
#define R_UPDATE_RATE 3
#define CUR_CAPACITY(x) 20
#define INV_CONTENT(x) ((x)==ITEM_NUT ? -1 : (x))
int ammo[]={5,0,2,6,12,1};
#define AMMO(x) ammo[x]
std::string journal;
extern "C" void MegaSoul_SwapRunReceipts(std::string* other) {journal.swap(*other);}
#include "MedallionPowers.inc"
int main(){
 auto& c=ArchipelagoClient::GetInstance();
 auto& s=gSaveContext;
 gEntranceTable[ENTR_TEMPLE_OF_TIME_WARP_PAD+2].scene=SCENE_TEMPLE_OF_TIME;
 s.inventory.dungeonKeys[3]=-1;
 darkWorld.Initialize();
 assert(Archipelago_HasDarkWorld() && !Archipelago_InDarkWorld());
 assert(Archipelago_RequestDarkWorld()==-1);
 owned=true;
 s.sceneFlags[0]=111; s.ship.randomizerInf[0]=12; s.inventory.equipment=3;
 s.ship.stats.dungeonKeys[3]=3; s.inventory.dungeonKeys[3]=1;
 mapVisits.arrivals[0]=57;
 assert(Archipelago_RequestDarkWorld()==1);
 game.pauseCtx.state=6; darkWorld.Finish(); assert(game.transitionTrigger==0);
 game.pauseCtx.state=0; darkWorld.Finish(); assert(game.transitionTrigger==1);
 Archipelago_EnterWorldScene(0);
 assert(Archipelago_InDarkWorld() && s.sceneFlags[0]==0 && s.ship.randomizerInf[0]==8);
 assert(s.inventory.dungeonKeys[3]==-1 && s.inventory.equipment==3 && mapVisits.arrivals[0]==0);
 assert(c.WorldLocation(5)==200000005 && c.WorldLocation(200000005)==200000005);
 assert(c.WorldLocation(-1)==-1 && c.WorldLocation(16)==-1);
 game.sceneNum=SCENE_LAKE_HYLIA;
 assert(c.WorldLocation(16)==-1 && c.WorldLocation(13100001)==13100001);
 c.activeLocations.insert(708);
 assert(c.WorldLocation(708)==-1);
 c.activeLocations.insert(200000708);
 assert(c.WorldLocation(708)==200000708);
 s.sceneFlags[0]=222;
 GiveWorldKey(true,3,false); GiveWorldKey(true,3,false); GiveWorldKey(true,3,true);
 assert(s.inventory.dungeonKeys[3]==2 && (s.inventory.dungeonItems[3]&1));
 assert(Archipelago_RouteNormalKey(3,0));
 assert(s.inventory.dungeonKeys[3]==2 && s.ship.stats.dungeonKeys[3]==2);
 auto json=darkWorld.Save(); c.LoadDarkWorld(""); assert(!Archipelago_InDarkWorld());
 c.LoadDarkWorld(json); assert(Archipelago_InDarkWorld());
 Archipelago_EnterWorldScene(3); assert(s.sceneFlags[0]==222 && swaps==1);
 Archipelago_EnterWorldScene(SCENE_TEMPLE_OF_TIME);
 assert(!Archipelago_InDarkWorld() && s.sceneFlags[0]==111 && s.ship.randomizerInf[0]==12);
 assert(s.inventory.dungeonKeys[3]==2 && s.ship.stats.dungeonKeys[3]==4 && !(s.inventory.dungeonItems[3]&1));
 assert(mapVisits.arrivals[0]==57 && c.WorldLocation(5)==5);
 game.transitionTrigger=0;
 assert(Archipelago_RequestDarkWorld()==1);
 darkWorld.Finish(); Archipelago_EnterWorldScene(0); assert(s.sceneFlags[0]==222 && s.inventory.dungeonKeys[3]==2 && (s.inventory.dungeonItems[3]&1));
 Archipelago_EnterWorldScene(SCENE_INSIDE_GANONS_CASTLE);
 assert(Archipelago_InDarkWorld() && s.sceneFlags[0]==222 && swaps==3);
 auto trials=[](int* flags,int bits){
   constexpr int events[]={0xBB,0xBE,0xBC,0xBD,0xAD,0xBF};
   flags[10]=flags[11]=0;
   for(int i=0;i<6;i++)if(bits & (1<<i))flags[events[i]>>4] |= 1<<(events[i]&15);
 };
 for(mask=0;mask<64;mask++)for(int dark=0;dark<64;dark++)for(int light=0;light<64;light++){
   trials(s.eventChkInf,dark);
   trials(darkWorld.other.events,light);
   assert(Archipelago_CastleBarrierState()==((light&dark&mask)==mask));
 }
 mask=63;
 trials(s.eventChkInf,63);trials(darkWorld.other.events,31);
 assert(Archipelago_CastleBarrierState()==0);
 s.ship.stats.dungeonKeys[13]=2; s.inventory.dungeonKeys[13]=1;
 auto partial = darkWorld.Save(); c.LoadDarkWorld(partial);
 assert(Archipelago_CastleBarrierState()==0);
 trials(darkWorld.other.events,63);
 assert(Archipelago_CastleBarrierState()==1);
 Archipelago_EnterWorldScene(SCENE_GANONS_TOWER);
 assert(!Archipelago_InDarkWorld() && s.sceneFlags[0]==111 && swaps==4);
 assert(s.inventory.dungeonKeys[13]==2 && Archipelago_CastleBarrierState()==1);
 game.transitionTrigger=0; assert(Archipelago_RequestDarkWorld()==1);
 darkWorld.Finish(); Archipelago_EnterWorldScene(SCENE_INSIDE_GANONS_CASTLE);
 assert(s.inventory.dungeonKeys[13]==1 && Archipelago_InDarkWorld());
 c.LoadDarkWorld("[1,true]"); assert(!Archipelago_HasDarkWorld());
 opt=false; c.LoadDarkWorld(json); assert(!Archipelago_HasDarkWorld() && Archipelago_RequestDarkWorld()==0);
 assert(Medallion_Request(QUEST_MEDALLION_WATER)==0);
 opt=true; owned=true; game={}; separateCastle=true;
 s.inventory.dungeonKeys[13]=1; s.ship.stats.dungeonKeys[13]=2;
 darkWorld.Initialize();
 silverMode=1;
 for (int i=0;i<20;++i) {
   assert(DarkInventoryItem(kDarkInventory+9500160+i));
   GrantWorldReceipt(9500160+i,true);
   assert(silverValues[i]==0 && darkWorld.other.silvers[i]==1);
 }
 silverMode=2; GrantWorldReceipt(9500162,true); silverMode=1;
 assert(IsDarkKey(kDarkKeys+13) && !IsDarkKey(kDarkKeys+113));
 assert(GiveWorldKey(true,13,false));
 darkWorld.transferring=true; Archipelago_EnterWorldScene(SCENE_LAKE_HYLIA);
 assert(s.inventory.dungeonKeys[13]==1 && s.ship.stats.dungeonKeys[13]==1);
 s.inventory.dungeonKeys[13]=0;
 assert(!Archipelago_RouteNormalKey(13,2));
 assert(silverValues[2]==10 && silverValues[3]==1);
 GrantWorldReceipt(9500163,false);
 auto savedCastle=darkWorld.Save(); darkWorld.other.silvers[3]=0; c.LoadDarkWorld(savedCastle);
 assert(darkWorld.other.silvers[3]==1);
 darkWorld.transferring=true; Archipelago_EnterWorldScene(SCENE_LAKE_HYLIA);
 assert(s.inventory.dungeonKeys[13]==1 && s.ship.stats.dungeonKeys[13]==2);
 assert(GiveWorldKey(true,13,false));
 assert(darkWorld.other.keys[13]==1 && darkWorld.other.totals[13]==2);
 assert(silverValues[2]==0 && silverValues[3]==1 && darkWorld.other.silvers[2]==10);
 silverMode=0;
 assert(!WorldReceipt(9500160));
 separateCastle=false; game={}; darkWorld.Initialize();
 s.rupees=50;
 assert(Medallion_Request(QUEST_MEDALLION_FOREST)==-1); // unowned nuts
 ammo[0]=0; s.rupees=49;
 assert(Medallion_Request(QUEST_MEDALLION_FOREST)==-1);
 s.rupees=50;
 auto use=[](int q){assert(Medallion_Request(q)==1); Medal::Finish();};
 use(QUEST_MEDALLION_FOREST);
 assert(s.rupees==0 && ammo[0]==20 && ammo[1]==0 && ammo[5]==50);
 use(QUEST_MEDALLION_SHADOW);
 for(int i=0;i<200;++i){assert(Medallion_Hidden());Medal::Tick();}
 assert(!Medallion_Hidden() && Medallion_Request(QUEST_MEDALLION_SHADOW)==-1);
 for(int i=200;i<1800;++i)Medal::Tick();
 use(QUEST_MEDALLION_SHADOW);
 use(QUEST_MEDALLION_WATER);assert(Medallion_Thawed());
 use(QUEST_MEDALLION_WATER);assert(!Medallion_Thawed());
 s.sceneFlags[3]=17; s.inventory.dungeonKeys[3]=1; s.ship.stats.dungeonKeys[3]=2;
 journal="home";
 for(int run:{Medal::Spirit,Medal::Rush}) {
   const int quest=run==1?QUEST_MEDALLION_SPIRIT:QUEST_MEDALLION_FIRE;
   game.transitionTrigger=0; use(quest);
   for(int i=0;i<5;i++){
     const int d=Medal::DungeonIndex[i];
     assert(game.nextEntranceIndex==(run==1 ? i : i+5));
     if(run==1)Archipelago_EnterWorldScene(d);
     Archipelago_EnterWorldScene(d+17); game.transitionTrigger=0;
     assert(Medallion_Run()==run && Archipelago_RequestDarkWorld()==-1);
     if(i==0){
       assert(s.sceneFlags[d]==0 && s.inventory.dungeonKeys[d]==2 && journal.empty());
       s.sceneFlags[d]=26; s.inventory.dungeonKeys[d]=0; journal="run";
       auto save=Medal::Save(); c.LoadDarkWorld(save); assert(Medallion_Run()==run);
     }
     auto id=Medal::Offset(run)+Medal::BossIds[i];
     c.activeLocations.insert(id);
     assert(Medallion_UseBlueWarp(d+17) && c.sent.contains(id));
   }
   assert(game.nextEntranceIndex==ENTR_TEMPLE_OF_TIME_WARP_PAD);
   Archipelago_EnterWorldScene(81);
   assert(!Medallion_Run() && s.sceneFlags[3]==17 && s.inventory.dungeonKeys[3]==1 && journal=="home");
   game.transitionTrigger=0;use(quest);Archipelago_EnterWorldScene(run==1?3:20);
   assert(s.sceneFlags[3]==26 && s.inventory.dungeonKeys[3]==0 && journal=="run");
   game.transitionTrigger=0;shuffled=7;use(quest);
   assert(game.nextEntranceIndex==7);shuffled=-1;Archipelago_EnterWorldScene(81);
   assert(!Medallion_Run() && s.sceneFlags[3]==17);
 }
 // Both orders, old saves, no extra bottles and no cross-world King Zora flag.
 for(bool firstDark:{false,true}) for(bool full:{false,true}) {
   s={};game={};child=true;receivedLetter=false;
   auto& b=s.inventory.items;
   std::fill_n(b+18,4,ITEM_NONE);
   b[18]=ITEM_BOTTLE;
   s.equips.cButtonSlots[6]=18;s.adultEquips.cButtonSlots[0]=18;s.childEquips.cButtonSlots[1]=18;
   darkWorld.Initialize();
   auto toggle=[&](){
     game.transitionTrigger=0;s.entranceIndex=9;
     assert(Archipelago_RequestDarkWorld()==1);
     darkWorld.Finish();
     assert(game.nextEntranceIndex==ENTR_LINKS_HOUSE_CHILD_SPAWN && s.entranceIndex==9);
     Archipelago_EnterWorldScene(52);
   };
   toggle();assert(b[18]==ITEM_BOTTLE);
   if(!firstDark) toggle();
   receivedLetter=true;b[18]=ITEM_LETTER_RUTO;
   auto handIn=[&](){
     assert(!GET_EVENTCHKINF(EVENTCHKINF_KING_ZORA_MOVED) && b[18]==ITEM_LETTER_RUTO);
     b[18]=ITEM_BOTTLE;
     s.eventChkInf[3]|=8;
     darkWorld.letter.Sync(reinterpret_cast<PlayState*>(&game));
   };
   handIn();
   assert(b[18]==ITEM_BOTTLE);
   if(full)b[18]=25; // Fish
   toggle();
   assert(!GET_EVENTCHKINF(EVENTCHKINF_KING_ZORA_MOVED));
   assert(b[18]==ITEM_LETTER_RUTO && b[19]==ITEM_NONE && s.equips.buttonItems[7]==b[18]);
   assert(s.adultEquips.buttonItems[1]==b[18] && s.childEquips.buttonItems[2]==b[18]);
   const auto save=Medal::Save();
   c.LoadDarkWorld(save);Archipelago_EnterWorldScene(52);
   assert(b[18]==ITEM_LETTER_RUTO && Archipelago_InDarkWorld()!=firstDark);
   toggle();assert(b[18]==(full?25:ITEM_BOTTLE) && GET_EVENTCHKINF(EVENTCHKINF_KING_ZORA_MOVED));
   toggle();assert(b[18]==ITEM_LETTER_RUTO);
   if (!full) { // pre-fix save in the other world, letter missing
      b[18]=ITEM_BOTTLE;c.LoadDarkWorld(save);Archipelago_EnterWorldScene(52);
      assert(b[18]==ITEM_LETTER_RUTO);
   }
   handIn();
   assert(s.childEquips.buttonItems[2]==b[18] && s.adultEquips.buttonItems[1]==b[18]);
   if(full)assert(icon==7 && s.equips.buttonItems[7]==25);
   toggle();toggle();
   assert(b[18]==(full?25:ITEM_BOTTLE) && b[19]==ITEM_NONE);
   assert((s.eventChkInf[3]&2)==0);
 }
 s={};game={};receivedLetter=false;child=false;
 darkWorld.Initialize();
 for(int target:{-1,7}) {
   shuffled=target; game.sceneNum=SCENE_TEMPLE_OF_TIME;
   for(bool dark:{true,false}){
     game.transitionTrigger=0;
     assert(Archipelago_RequestDarkWorld()==1);darkWorld.Finish();
     assert(game.nextEntranceIndex==(target==7?7:dark?ENTR_TEMPLE_OF_TIME_EXTERIOR_DAY_OUTSIDE_TEMPLE:ENTR_TEMPLE_OF_TIME_WARP_PAD));
     Archipelago_EnterWorldScene(dark?37:SCENE_TEMPLE_OF_TIME);
     assert(Archipelago_InDarkWorld()==dark);
   }
 }
 // The latest save has a Dark hand-in and an unclaimed Light hand-in.
 // This also exercises an automatic return with a full slot between two empties.
 s={};game={};darkWorld.Initialize();receivedLetter=true;
 darkWorld.dark=true;s.eventChkInf[3]=8;
 s.inventory.items[18]=20;s.inventory.items[19]=30;s.inventory.items[20]=20;s.inventory.items[21]=255;
 Archipelago_EnterWorldScene(SCENE_TEMPLE_OF_TIME);
 assert(!Archipelago_InDarkWorld() && s.inventory.items[18]==27 && s.inventory.items[19]==30 &&
        s.inventory.items[20]==20 && s.inventory.items[21]==255);
 // With several bottles, preserve occupied slots and only borrow one empty slot.
 receivedLetter=true;
 auto& b=s.inventory.items;
 b[18]=25;b[19]=ITEM_BOTTLE;b[20]=ITEM_BOTTLE;b[21]=ITEM_NONE;
 Archipelago_EnterWorldScene(52);Archipelago_EnterWorldScene(52);
 assert(b[18]==25 && b[19]==ITEM_LETTER_RUTO && b[20]==ITEM_BOTTLE && b[21]==ITEM_NONE);
 assert(c.sent.size()==10);
}
'''
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder) / "world"
            subprocess.run([CC, "-x", "c++", "-", "-std=c++20", "-I", str(CLIENT), "-I", str(ROOT / "soh/Enhancements/randomizer"), "-o", str(app)],
                           input=src, text=True, check=True)
            subprocess.run([str(app)], check=True)
