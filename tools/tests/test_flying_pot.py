"""Check the real trap classification before and after it becomes an enemy."""
from pathlib import Path
import subprocess
import re
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def test_flying_pot():
    r = ROOT / "soh/Enhancements/randomizer"
    src = (r / "MegaSouls.cpp").read_text()
    finder = (r / "randomizer_check_tracker.cpp").read_text().split("static bool IsEnemyDefeatReachable(", 1)[1].split("\n}", 1)[0]
    assert "MegaSoul_HasEnemyDefeatSoul(entry.actorId)" in finder and "RG_POT_SOUL" not in finder
    rows = (r / "EnemyDefeatPlacements.inc").read_text()
    assert re.findall(r"\{ 8, 6, -1, (\d+), 285, \d+, (\d+)LL", rows) == [
        ("2", "9800607"), ("3", "9800608"), ("4", "9800609")]
    def body(name):
        start = re.search(r'^(?:static |extern "C" )\w+ '+name+r'\([^\n]*\) \{', src, re.M).start()
        return src[start:src.index("\n}", start)+2] + "\n"
    functions = "".join(body(n) for n in (
        "IsMegaPotActor", "EnemySoulInfForActorId", "IsStructuralArmosStatue",
        "EnemySoulInfForActor", "MegaSoul_HasEnemyDefeatSoul", "HasRequiredEnemySoul",
        "IsMegaEnemySoulActor", "IsMegaEnemySoulLocked"))
    gate = next(line for line in body("IsMegaSoulLockedActor").splitlines() if "MegaSoul_CanUsePotActor" in line)
    ids = sorted(set(re.findall(r"\b(?:ACTOR_|RAND_INF_)\w+", functions)) | {"ACTOR_OBJ_TSUBO"})
    code = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
using s16=int16_t;
using RandomizerInf=int;
enum { ACTORCAT_ENEMY=1000 };
struct Actor { int16_t id; int params,category; };
int bits,mode;
#define RAND_GET_OPTION(x) false
#define IsScriptedFinalEscapeStalfos(a) false
#define IsOrdinarySkulltulaActor(a) false
#define IsDeathMountainFallingRock(a) false
#define IsMegaScrubActor(a) false
#define IsGoldSkulltulaActor(a) false
#define IsSkulltulaSoulLocked(a) false
int GetEnemySoulMode(){return mode;}
bool MegaSoul_CanUsePotActor(const Actor*){return bits&1;}
""" + "enum {" + ",".join(ids) + "};\n" + r"""
bool MegaHas(int inf) {
    return (inf==RAND_INF_ENEMY_SOUL_FLYING_POT && (bits&2)) ||
           (inf==RAND_INF_ENEMY_SOUL && (bits&4));
}
""" + functions + "\nbool locked(const Actor* actor){\n" + gate + r"""
    return IsMegaEnemySoulLocked(actor);
}
int main(){
    int count=0;
    for(mode=0; mode<=2; ++mode) for(bits=0; bits<8; ++bits) for(int cat=0;cat<2;++cat){
        Actor trap{ACTOR_EN_TUBO_TRAP,180,cat?ACTORCAT_ENEMY:0}, pot{ACTOR_OBJ_TSUBO,0,0};
        bool allowed=mode==0 || (mode==1 ? bits&4 : bits&2);
        assert(IsMegaEnemySoulActor(&trap));
        assert(locked(&trap)==!allowed);
        assert(MegaSoul_HasEnemyDefeatSoul(trap.id)==allowed);
        assert(locked(&pot)==!(bits&1));
        ++count;
    }
    printf("PASS %d flying pot and ordinary pot soul scenarios, all three Well placements\n",count);
}
"""
    with tempfile.TemporaryDirectory() as folder:
        exe = Path(folder) / "pots"
        subprocess.run(["g++", "-std=c++20", "-x", "c++", "-", "-o", str(exe)], input=code, text=True, check=True)
        subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    test_flying_pot()
