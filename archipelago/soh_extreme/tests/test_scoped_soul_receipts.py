"""Compile the live scoped receipt and old-save repair paths with a tiny inventory."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
RANDO = ROOT / "soh/Enhancements/randomizer"
CLIENT = ROOT / "soh/Network/Archipelago/ArchipelagoClient.cpp"
CC = shutil.which("g++") or shutil.which("clang++")


class TestScopedSouls(unittest.TestCase):
    @unittest.skipUnless(CLIENT.is_file() and CC, "requires SoH sources and C++20")
    def test_live_grants_and_prefix_repair(self):
        cpp = CLIENT.read_text(encoding="utf8")
        give = (RANDO / "randomizer.cpp").read_text(encoding="utf8")
        give = give[give.index('extern "C" u16 Randomizer_Item_Give('):]
        self.assertLess(give.index("IsScopedSoulPickup"), give.index("Randomizer_GameplayStats_SetTimestamp"))
        early = give[give.index("    if (ArchipelagoClient::GetInstance().IsScopedSoulPickup"):give.index("    // Gameplay stats:")]
        constants = cpp[cpp.index("constexpr int64_t AP_ITEM_NPC_SOUL"):cpp.index("static bool IsRegionalObjectSoul")]
        helpers = cpp[cpp.index("static RandomizerInf ScopedSoulFlag"):cpp.index("    switch (apItemId) {", cpp.index("static bool ApplyExtremePersistentApItem"))]
        src = r'''
#include <cstdint>
#include <mutex>
#include <unordered_set>
#include <vector>
#include <cassert>
#include <utility>
#define RANDO_ENUM_BEGIN(name) enum name {
#define RANDO_ENUM_ITEM(item, ...) item,
#define RANDO_ENUM_END(...) };
#include "randomizerEnums/RandomizerInf.h"
#define SPDLOG_INFO(...)
constexpr int MOD_RANDOMIZER=7, RG_NONE=0;
constexpr int64_t AP_EXTREME_ITEM_BASE=9500000;
std::unordered_set<int> flags;
bool Flags_GetRandomizerInf(RandomizerInf f){return flags.contains(f);}
void Flags_SetRandomizerInf(RandomizerInf f){assert(f<RAND_INF_MAX);flags.insert(f);}
void Flags_UnsetRandomizerInf(RandomizerInf f){flags.erase(f);}
bool SeparateWorldInventory(){return false;}
struct ArchipelagoClient {
 bool currentSaveIsArchipelago=true,awaitingMajorItemReceipt=false,reconcileSoulHistory=true;
 bool slotSettingsLoaded=true,saveIdentityMismatch=false,online=true;
 bool IsAuthenticated()const{return online;}
 int awaitingMajorModIndex=7, awaitingMajorItemId=91, awaitingMajorGetItemId=92;
 int64_t awaitingMajorApItemId=0;
 size_t appliedItemCount=0;
 std::mutex queueMutex;
 std::vector<int64_t> receivedItemSnapshot;
 static ArchipelagoClient& GetInstance(){static ArchipelagoClient c;return c;}
 bool IsScopedSoulPickup(int,int,int)const;
 void ReconcileSoulHistory();
};
''' + constants + helpers + r'''
 return false;
}
struct GI {int modIndex, itemId, getItemId;};
int Return_Item_Entry(GI,int){return 1;}
int pickup(GI giEntry){
''' + early + r'''
 return 0;
}
int main(){
 auto& c=ArchipelagoClient::GetInstance();
 struct Test { int64_t global,first; RandomizerInf whole,regional; int size; };
 const Test tests[] = {
  {9500007,9503600,RAND_INF_NPC_SOUL,RAND_INF_NPC_SOUL_REGION_0,32},
  {9500009,9503000,RAND_INF_POT_SOUL,RAND_INF_POT_SOUL_REGION_0,32},
  {9500012,9503500,RAND_INF_ROCK_SOUL,RAND_INF_ROCK_SOUL_REGION_0,32},
  {9500451,9503100,RAND_INF_BOULDER_SOUL,RAND_INF_NORMAL_BOULDER_SOUL_REGION_0,32},
  {9500453,9503200,RAND_INF_SILVER_BOULDER_SOUL,RAND_INF_SILVER_BOULDER_SOUL_REGION_0,32},
  {9500454,9503300,RAND_INF_GOLDEN_BOULDER_SOUL,RAND_INF_GOLDEN_BOULDER_SOUL_REGION_0,32},
  {9500455,9503400,RAND_INF_RED_BOULDER_SOUL,RAND_INF_RED_BOULDER_SOUL_REGION_0,32},
  {9500011,9501000,RAND_INF_GRASS_SOUL,RAND_INF_GRASS_SOUL_REGION_0,15},
  {9500011,9502000,RAND_INF_GRASS_SOUL,RAND_INF_GRASS_SOUL_SECTION_0,344}
 };
 for(auto t:tests){
  for(int i=0;i<t.size;i++){
   flags.clear();
   c.awaitingMajorItemReceipt=true;
   c.awaitingMajorApItemId=t.first+i;
   assert(pickup({7,91,92}) && !pickup({7,91,93}) && !pickup({6,91,92}) && !pickup({7,81,92}));
   assert(ApplyExtremePersistentApItem(c.awaitingMajorApItemId));
   assert(flags.size()==1 && flags.contains(t.regional+i));
   c.awaitingMajorApItemId=t.global;
   assert(!pickup({7,91,92}));
   c.awaitingMajorItemReceipt=false;
   flags.insert(t.whole);
   c.appliedItemCount=2;
   c.receivedItemSnapshot={t.first+i};
   c.reconcileSoulHistory=true;
   c.ReconcileSoulHistory();
   assert(c.reconcileSoulHistory && flags.contains(t.whole));
   c.receivedItemSnapshot.push_back(t.global);
   c.ReconcileSoulHistory();
   assert(!c.reconcileSoulHistory && flags.contains(t.whole));
   c.appliedItemCount=1;
   c.reconcileSoulHistory=true;
   c.saveIdentityMismatch=true;
   c.ReconcileSoulHistory();
   assert(c.reconcileSoulHistory && flags.contains(t.whole));
   c.saveIdentityMismatch=false;
   c.ReconcileSoulHistory();
   assert(!c.reconcileSoulHistory && !flags.contains(t.whole) && flags.contains(t.regional+i));
  }
  assert(ScopedSoulFlag(t.first+t.size)==RAND_INF_MAX);
 }
}
'''
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / "test_souls"
            subprocess.run([CC, "-std=c++20", "-x", "c++", "-", "-I", str(RANDO), "-o", str(exe)],
                           check=True, input=src, text=True)
            subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    unittest.main()
