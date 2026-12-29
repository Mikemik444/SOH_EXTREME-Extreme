"""Native contract tests for world-map travel, shop variants and stun receipts."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]
NETWORK = ROOT / 'soh/Network/Archipelago'
CXX = shutil.which('g++') or shutil.which('clang++')


@unittest.skipUnless(CXX, "C++ compiler required for the native behavior tests")
class RegionChecks(unittest.TestCase):
    def exercise(self, code):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'test.cpp'
            binary = source.with_suffix('.exe')
            source.write_text('#include <array>\n#include <cstdint>\n#include <cassert>\n' + code,
                              encoding='utf-8')
            subprocess.run([CXX, '-std=c++20', str(source), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)

    def test_warp_requires_valid_same_age_visit_and_completed_unpause(self):
        code = (NETWORK / 'MapFastWarp.inc').read_text().split('void ArchipelagoClient::LoadMapVisits')[0]
        self.exercise(r'''
#include <map>
int Medallion_Run(){return 0;}
enum { SCENE_MARKET_ENTRANCE_DAY = 27, SCENE_MARKET_DAY = 32, SCENE_MARKET_NIGHT, SCENE_MARKET_RUINS,
       SCENE_HYRULE_FIELD = 81, SCENE_KAKARIKO_VILLAGE, SCENE_KOKIRI_FOREST = 85,
       SCENE_LAKE_HYLIA = 87, SCENE_ZORAS_DOMAIN, SCENE_GERUDO_VALLEY = 90, SCENE_LOST_WOODS,
       SCENE_GERUDOS_FORTRESS = 93, SCENE_HAUNTED_WASTELAND, SCENE_DEATH_MOUNTAIN_TRAIL = 96,
       SCENE_DEATH_MOUNTAIN_CRATER, SCENE_LON_LON_RANCH = 99, SCENE_OUTSIDE_GANONS_CASTLE };
namespace SohExtreme {
    struct Endpoint { int sourceScene; };
    const Endpoint* EntranceEndpointById(int entry) {
        static const Endpoint west{SCENE_GERUDOS_FORTRESS}, east{SCENE_HYRULE_FIELD};
        return entry == 16 ? &west : entry == 20 ? &east : nullptr;
    }
}
bool dark = false;
bool Archipelago_InDarkWorld() { return dark; }
struct Position { int x, z; };
struct { struct { struct { Position pos; } world; } actor; } player;
#define GET_PLAYER(play) (&::player)
struct Entry { Position pos; } spawn;
bool child = true, enabled = true, active = true;
#define LINK_IS_CHILD child
#define CVAR_RANDOMIZER_SETTING(x) x
int CVarGetInteger(const char*, int) { return enabled; }
struct ArchipelagoClient {
    static ArchipelagoClient GetInstance() { return {}; }
    bool IsGameplaySessionActive() { return active; }
    bool IsCurrentSaveArchipelago() { return true; }
};
enum { ENTR_MAX = 32, SCENE_LAYER_ADULT_NIGHT = 3, TRANS_TRIGGER_OFF = 0, TRANS_MODE_OFF = 0,
       GAMEOVER_INACTIVE = 0, TRANS_TYPE_FADE_BLACK = 2, TRANS_TRIGGER_START = 1 };
struct Entrance { int scene; } gEntranceTable[ENTR_MAX];
struct Save { int entranceIndex, sceneLayer, nextTransitionType, nextCutsceneIndex, respawnFlag, worldMapArea; } gSaveContext;
struct Play {
    struct { int state; } pauseCtx, gameOverCtx;
    int transitionMode, transitionTrigger, transitionType, nextEntranceIndex, sceneNum;
    Entry* linkActorEntry;
} play, *gPlayState = &play;
int cancelled = 0;
void Archipelago_CancelEntranceTransition() { ++cancelled; }
''' + code + r'''
int main() {
    for (int i = 8; i < 16; ++i) gEntranceTable[i].scene = SCENE_KOKIRI_FOREST;
    gSaveContext.entranceIndex = 8;
    assert(Archipelago_RequestMapWarp(10) == -1);
    mapVisits.Visit(SCENE_LOST_WOODS);
    assert(mapVisits.Destination(10) == -1);
    mapVisits.Visit(SCENE_KOKIRI_FOREST);
    uint8_t points[12]{};
    points[9] = 2;
    Archipelago_MapVisitedPoints(points);
    assert(points[9] == 1 && points[10] == 2);
    child = false;
    assert(Archipelago_RequestMapWarp(10) == -1);
    gSaveContext.entranceIndex = 12;
    gSaveContext.sceneLayer = 3;
    mapVisits.Visit(SCENE_KOKIRI_FOREST);
    assert(mapVisits.Destination(10) == 12);
    child = true;
    assert(mapVisits.Destination(10) == 8);
    assert(Archipelago_RequestMapWarp(-1) < 0 && Archipelago_RequestMapWarp(12) < 0);
    play.pauseCtx.state = 6;
    assert(Archipelago_RequestMapWarp(10) == 1);
    mapVisits.Finish();
    assert(play.transitionTrigger == 0 && cancelled == 0);
    play.pauseCtx.state = 0;
    mapVisits.Finish();
    assert(play.nextEntranceIndex == 8 && play.transitionTrigger == 1 && cancelled == 1);
    play.transitionTrigger = 0;
    gEntranceTable[9].scene = SCENE_LOST_WOODS;
    assert(Archipelago_RequestMapWarp(10) < 0);
    // Visit both sides of Gerudo Valley. Reversing the approach must
    // choose the matching border, regardless of which was visited last.
    play.linkActorEntry = &spawn;
    gSaveContext.sceneLayer = 0;
    for (int i = 16; i < 28; ++i) gEntranceTable[i].scene = SCENE_GERUDO_VALLEY;
    auto visit = [](int entry, int x) {
        play.sceneNum = SCENE_GERUDO_VALLEY;
        gSaveContext.entranceIndex = entry;
        spawn.pos = {x, 0};
        mapVisits.Visit(play.sceneNum);
        mapVisits.Finish();
    };
    visit(16, -100);
    visit(20, 100);
    play.sceneNum = SCENE_GERUDOS_FORTRESS;
    assert(mapVisits.Destination(2) == 16);
    play.sceneNum = SCENE_HYRULE_FIELD;
    assert(mapVisits.Destination(2) == 20);
    play.sceneNum = SCENE_HAUNTED_WASTELAND;
    assert(mapVisits.Destination(2) == 16);
    play.sceneNum = SCENE_GERUDO_VALLEY;
    player.actor.world.pos = {-98, 1};
    assert(mapVisits.Destination(2) == 16);
    player.actor.world.pos = {99, 0};
    assert(mapVisits.Destination(2) == 20);
    child = false;
    assert(mapVisits.Destination(2) < 0);
    child = true;
    auto normal = mapVisits.arrivals;
    // WorldProgress restores a separate latest-arrival array on a swap.
    mapVisits.arrivals = {};
    dark = true;
    assert(mapVisits.Destination(2) < 0);
    visit(24, 0);
    play.sceneNum = SCENE_GERUDOS_FORTRESS;
    assert(mapVisits.Destination(2) == 24);
    assert(Archipelago_RequestMapWarp(2) == 1);
    mapVisits.Finish();
    assert(play.nextEntranceIndex == 24 && dark);
    play.transitionTrigger = 0;
    mapVisits.arrivals = normal;
    dark = false;
    assert(mapVisits.Destination(2) == 16);
    child = false;
    active = false;
    assert(Archipelago_RequestMapWarp(10) == 0);
    active = true;
    enabled = false;
    assert(Archipelago_RequestMapWarp(10) == 0);
}
''')

    def test_shop_age_time_and_reserved_shelves(self):
        code = (NETWORK / 'ArchipelagoClient.cpp').read_text()
        code = code[code.index('struct AgeInteractionIndex {'):code.index('    void Configure(bool grass')]
        self.exercise(r'''
#include <map>
constexpr int64_t kInteractionAdultOffset = 70000000;
using RandomizerCheck = int;
enum { RC_UNKNOWN_CHECK = 0, RC_MAX = 128, RAND_INF_MAX = 128,
       RCTYPE_SHOP = 1, SPOILER_CHK_RANDOMIZER_INF = 2 };
struct { bool nightFlag; } gSaveContext;
namespace Rando::StaticData {
    struct Location {
        int rc;
        int GetRCType() const { return RCTYPE_SHOP; }
        struct Check { int type, flag; };
        Check GetCollectionCheck() const { return { SPOILER_CHK_RANDOMIZER_INF, rc }; }
    };
    const Location* GetLocation(int rc) { static Location loc; loc.rc = rc; return &loc; }
}
''' + code + r'''};
int main() {
    std::map<int,int> mapping;
    for (int rc = 1; rc <= 64; ++rc) mapping[rc] = 623 + rc;
    for (int count = 0; count <= 7; ++count) for (bool age : {false,true}) for (bool time : {false,true}) {
        AgeInteractionIndex slots;
        slots.ConfigureShops(count,age,time,mapping);
        for (auto [rc,base] : mapping) for (bool child : {false,true}) for (bool night : {false,true}) {
            gSaveContext.nightFlag = night;
            bool nightStore = base <= 631 || base >= 672;
            bool split = (age || (time && nightStore)) && ((rc-1)%8 >= 8-count);
            int64_t target = base + ((age && !child) ? 70000000 : 0)
                                  + ((time && nightStore && night) ? 12000000 : 0);
            assert(slots.Location(rc,child) == (split ? target : 0));
            assert(slots.flags[rc] == (split ? rc : 0));
            assert(AgeInteractionIndex::ShelfBase(target) == base);
        }
    }
}
''')

    def test_stun_does_not_consume_defeat_or_repeat(self):
        code = (ROOT / 'soh/Enhancements/randomizer/MegaSouls.cpp').read_text()
        code = code[code.index('static int64_t PendingStun('):code.index('extern "C" bool MegaSoul_IsEnemyDefeatLocationPending')]
        self.exercise(r'''
#include <set>
#define IS_RANDO true
#define CVAR_RANDOMIZER_SETTING(x) x
bool LINK_IS_CHILD = true;
int mode = 2;
struct Actor {};
struct EnemyDefeatIdentity { int placementIndex = 1; int64_t locationId = 9800001; } enemy;
struct ObjectExtension {
    static ObjectExtension GetInstance() { return {}; }
    template<class T> const T* Get(const Actor*) { return &enemy; }
};
std::set<int64_t> sent;
int reports = 0;
bool soul = true;
bool HasRequiredEnemySoul(const Actor*) { return soul; }
bool IsSkulltulaSoulLocked(const Actor*) { return false; }
bool Archipelago_IsCurrentSaveActive() { return true; }
int CVarGetInteger(const char*, int) { return mode; }
bool Archipelago_IsLocationActive(int64_t id) { return id == 9900001 || id == 79900001; }
bool Archipelago_IsLocationSubmitted(int64_t id) { return sent.count(id); }
bool Archipelago_CurrentWorldPending(int64_t id) {
    return Archipelago_IsLocationActive(id) && !Archipelago_IsLocationSubmitted(id);
}
void Archipelago_ReportLocation(int64_t id) { ++reports; sent.insert(id); }
''' + code + r'''
int main() {
    Actor actor;
    mode = 0;
    MegaSoul_ReportStun(&actor);
    assert(reports == 0);
    mode = 2;
    MegaSoul_ReportStun(&actor);
    MegaSoul_ReportStun(&actor);
    assert(reports == 1 && sent.count(9900001));
    LINK_IS_CHILD = false;
    mode = 1;
    MegaSoul_ReportStun(&actor);
    mode = 2;
    soul = false;
    MegaSoul_ReportStun(&actor);
    assert(reports == 1);
    soul = true;
    MegaSoul_ReportStun(&actor);
    assert(reports == 2 && sent.count(79900001) && !sent.count(9800001));
}
''')
