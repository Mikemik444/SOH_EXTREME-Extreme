"""Compile the native enemy indicator decisions with controlled AP receipts."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


NATIVE = Path(__file__).resolve().parents[3] / 'soh/Enhancements/randomizer'
CXX = shutil.which('g++') or shutil.which('clang++')


@unittest.skipUnless(CXX, "requires C++")
class EnemyGlowTest(unittest.TestCase):
    def test_drop_and_stun_indicators(self):
        src = (NATIVE / 'MegaSouls.cpp').read_text(encoding='utf8')

        def function(signature):
            start = src.index(signature)
            return src[start:src.index('\n}', start) + 2] + '\n'

        code = r'''
#include <cassert>
#include <set>
#include <string_view>
#include "EnemyDropBridge.h"
#include "EnemyDropPolicy.h"
#include "EnemyDropSlots.h"

bool child = true, randomized = true, soul = true, locked = false;
int dropMode = 4, stunMode = 2;
constexpr int kEnemyPlacementCount = 10, AP_ENEMY_DEFEAT_COUNT = 10;
namespace SohExtreme {
bool IsRetiredEnemyPlacement(int index) { return false; }
}
#define IS_RANDO randomized
#define LINK_IS_CHILD child
#define CVAR_RANDOMIZER_SETTING(x) x
#define RAND_GET_OPTION(x) dropMode
int CVarGetInteger(std::string_view key, int) {
    return key == "EnemyDropMode" ? dropMode : stunMode;
}
struct { bool nightFlag; } gSaveContext{};
void noop() {}
struct Actor { void (*draw)() = noop; void (*update)() = noop; };
struct EnemyDefeatIdentity { int placementIndex = 1; int64_t locationId = 9800001; } enemy;
struct ObjectExtension {
    static ObjectExtension GetInstance() { return {}; }
    template<class T> const T* Get(const Actor*) { return &enemy; }
};
bool HasRequiredEnemySoul(const Actor*) { return soul; }
bool IsSkulltulaSoulLocked(const Actor*) { return locked; }
bool Archipelago_IsCurrentSaveActive() { return true; }
int64_t world = 0;
std::set<int64_t> sent;
std::set<size_t> collected;
bool Archipelago_IsLocationActive(int64_t id) { return id > 0; }
bool Archipelago_IsLocationSubmitted(int64_t id) { return sent.contains(world + id); }
bool Archipelago_CurrentWorldPending(int64_t id) {
    return Archipelago_IsLocationActive(id) && !Archipelago_IsLocationSubmitted(id);
}
bool EnemyDefeatWasCollected(size_t index) { return collected.contains(index); }
''' + ''.join(function(signature) for signature in (
            'static int64_t CurrentDrop(', 'static size_t ReceiptIndex(',
            'static bool EnemyDefeatLocationStillPending(', 'static int64_t PendingStun(',
            'extern "C" EnemyCheckGlow MegaSoul_GetEnemyCheckGlow(')) + r'''
int main() {
    Actor actor;
    auto glow = [&]() { return MegaSoul_GetEnemyCheckGlow(&actor); };
    for (dropMode = 1; dropMode <= 4; ++dropMode) {
        for (stunMode = 0; stunMode <= 2; ++stunMode) {
            for (int variant = 0; variant < 4; ++variant) {
                child = !(variant & 2);
                gSaveContext.nightFlag = variant & 1;
                const auto id = CurrentDrop(enemy.locationId);
                const auto stun = 9900001 + (stunMode == 2 && !child ? 70000000 : 0);
                const auto remaining = stunMode ? ENEMY_CHECK_GLOW_STUN : ENEMY_CHECK_GLOW_NONE;
                sent.clear();
                assert(glow() == ENEMY_CHECK_GLOW_DROP);
                collected.insert(ReceiptIndex(1, id));
                assert(glow() == remaining); // local journal before acknowledgment
                collected.clear();
                sent.insert(id);
                assert(glow() == remaining); // queued or confirmed
                sent.insert(stun);
                assert(glow() == ENEMY_CHECK_GLOW_NONE);
                world = 200000000;
                assert(glow() == ENEMY_CHECK_GLOW_DROP);
                sent.insert(world + stun);
                assert(glow() == ENEMY_CHECK_GLOW_DROP);
                sent.insert(world + id);
                assert(glow() == ENEMY_CHECK_GLOW_NONE);
                world = 0;
            }
        }
    }
    dropMode = 4; stunMode = 2; child = true; gSaveContext.nightFlag = false;
    sent = {9800001};
    assert(glow() == ENEMY_CHECK_GLOW_STUN);
    gSaveContext.nightFlag = true;
    assert(glow() == ENEMY_CHECK_GLOW_DROP);
    dropMode = 0;
    assert(glow() == ENEMY_CHECK_GLOW_STUN);
    soul = false;
    assert(glow() == ENEMY_CHECK_GLOW_NONE);
    soul = true; locked = true;
    assert(glow() == ENEMY_CHECK_GLOW_NONE);
    locked = false; actor.draw = nullptr;
    assert(glow() == ENEMY_CHECK_GLOW_NONE);
}
'''
        with tempfile.TemporaryDirectory() as temp:
            app = Path(temp) / 'indicator'
            subprocess.run([CXX, '-std=c++20', '-x', 'c++', '-', '-I', str(NATIVE), '-o', str(app)],
                           input=code, text=True, check=True)
            subprocess.run([str(app)], check=True)
