"""Contract tests for the AP drop modes, placement keys and client behavior."""
from pathlib import Path
import ast
import re
import shutil
import subprocess
import tempfile
import unittest
from types import SimpleNamespace

WORLD = Path(__file__).resolve().parents[1]
ROOT = WORLD.parents[1]
RANDO = ROOT / 'soh/Enhancements/randomizer'
NETWORK = ROOT / 'soh/Network/Archipelago'
CXX = shutil.which('g++') or shutil.which('clang++')


def drop_catalog():
    mod = ast.parse((WORLD / 'DropVariants.py').read_text(encoding='utf-8'))
    selected = [n for n in mod.body if isinstance(n, ast.FunctionDef) and n.name == 'variants'
                or isinstance(n, ast.Assign) and n.targets[0].id in
                ('ADULT', 'NIGHT', 'CLEAR_ROOMS', 'ONCE_PER_AGE', 'TIME_SHARED')]
    # Keep the native contract suite runnable outside an Archipelago install.
    rows = ast.parse((WORLD / 'EnemyDropLocations.py').read_text(encoding='utf-8'))
    entries = next(n.value for n in rows.body if isinstance(n, ast.Assign)
                   and n.targets[0].id == 'ENEMY_DROP_LOCATIONS')
    locations = []
    for row in entries.elts:
        name, address, scene, room, actor, mask = (ast.literal_eval(row.args[i]) for i in (0, 1, 2, 3, 6, 11))
        locations.append(SimpleNamespace(name=name, address=address, scene_id=scene, room=room,
                                         actor_id=actor, spawn_mask=mask))
    ns = {"ENEMY_DROP_LOCATIONS": locations}
    exec(compile(ast.Module(selected, type_ignores=[]), 'DropVariants.py', 'exec'), ns)
    return ns


class TorchAndDropContracts(unittest.TestCase):
    def test_torch_placements_are_identical_in_all_clients(self):
        module = ast.parse((WORLD / 'TorchChecks.py').read_text(encoding='utf-8'))
        torches = ast.literal_eval(next(n.value for n in module.body if isinstance(n, ast.Assign)
                                       and n.targets[0].id == 'TORCHES'))
        native = (NETWORK / 'TorchChecks.inc').read_text(encoding='utf-8')
        actual = [tuple(map(int, row.split(','))) for row in re.findall(r'\{([^}]+)\}', native)]
        self.assertEqual(actual, [(i, *coords) for i, name, region, gate, *coords in torches])
        self.assertEqual(len({r[1:] for r in actual}), len(actual))
        self.assertEqual(len({r[0] for r in actual}), len(actual))
        self.assertEqual(len({t[1] for t in torches}), len(torches))
        for file in (NETWORK / 'ArchipelagoClient.cpp', RANDO / 'randomizer_check_tracker.cpp'):
            self.assertIn('TorchChecks.inc', file.read_text(encoding='utf-8'))

    def test_persistent_encounters_share_only_time(self):
        catalog = drop_catalog()
        variants = catalog['variants']
        native = (RANDO / 'EnemyDropSlots.h').read_text(encoding='utf-8')
        ranges = native.split('constexpr Range ranges[] = {', 1)[1].split('};', 1)[0]
        ids = {9800000 + i for a, b in re.findall(r'\{ (\d+), (\d+) \}', ranges)
               for i in range(int(a), int(b) + 1)}
        self.assertEqual(ids, catalog['TIME_SHARED'])
        self.assertTrue({9800137, 9800138, 9800720, 9800721, 9800722}.issubset(ids))
        self.assertNotIn(9800131, ids)  # repeatable Forest Temple Wolfos
        for source in catalog['ENEMY_DROP_LOCATIONS']:
            for mode in range(1, 5):
                old = list(variants(source, mode, legacy=True))
                new = list(variants(source, mode))
                if source.address not in ids or mode < 3:
                    self.assertEqual(old, new)
                    continue
                self.assertTrue(all(row[4] is None for row in new))
                self.assertEqual(new, list(variants(source, mode - 2)))
                self.assertEqual({row[0] for row in new},
                                 {row[0] for row in old if row[4] is False})
                self.assertEqual({row[0] + catalog['NIGHT'] for row in new},
                                 {row[0] for row in old if row[4] is True})
                if source.address in (9800137, 9800138):
                    self.assertEqual([row[2] for row in new], [15] if mode == 3 else [3, 12])

    def test_phase_masks_cover_only_real_spawns(self):
        variants = drop_catalog()['variants']
        for mask in range(1, 16):
            source = SimpleNamespace(spawn_mask=mask, actor_id=2, address=9800001, name='Drop')
            for mode in range(1, 5):
                slots = list(variants(source, mode))
                covered = 0
                ids = set()
                for address, name, subset, adult, night in slots:
                    self.assertFalse(covered & subset)
                    covered |= subset
                    self.assertNotIn(address, ids)
                    ids.add(address)
                    if mode == 4:
                        self.assertIn(subset, (1, 2, 4, 8))
                    if mode == 1:
                        self.assertEqual(address, source.address)
                self.assertEqual(covered, mask)
        source.actor_id = 0x1D
        source.spawn_mask = 3
        self.assertEqual([x[2] for x in variants(source, 4)], [1])

    @unittest.skipUnless(CXX, 'Native drop identity test requires a C++ compiler')
    def test_receipt_slot_stays_at_defeat_time_across_dusk(self):
        source = (RANDO / 'MegaSouls.cpp').read_text(encoding='utf-8')
        begin = source.index('static int64_t CurrentDrop(')
        end = source.index('static_assert(kEnemyPlacementCount', begin)
        code = r'''
#include "EnemyDropSlots.h"
#include <cassert>
#include <cstddef>
#include <string_view>
constexpr size_t AP_ENEMY_DEFEAT_COUNT = 800;
struct { bool nightFlag = false; } gSaveContext;
bool LINK_IS_CHILD = true;
int mode = 4;
#define CVAR_RANDOMIZER_SETTING(x) x
int revision = 1;
int CVarGetInteger(const char* name, int) {
    return std::string_view(name) == "EnemyDropRevision" ? revision : mode;
}
''' + source[begin:end] + r'''
int main() {
    const int64_t base = 9800003;
    auto day = CurrentDrop(base);
    gSaveContext.nightFlag = true;
    auto night = CurrentDrop(base);
    assert(ReceiptIndex(3, day) == 3 && ReceiptIndex(3, night) == 803);
    LINK_IS_CHILD = false;
    assert(ReceiptIndex(3, night) == 803 && ReceiptIndex(3, CurrentDrop(base)) == 2403);
    for (auto offset : SohExtreme::DropOffsets) assert(SohExtreme::DropSource(base + offset) == base);
    for (auto id : {9800137, 9800138}) {
        for (bool child : {true, false}) {
            LINK_IS_CHILD = child;
            for (int m = 1; m <= 4; ++m) {
                mode = m;
                const auto shared = id + ((!child && (m == 2 || m == 4)) ? 70000000 : 0);
                gSaveContext.nightFlag = false;
                assert(CurrentDrop(id) == shared);
                gSaveContext.nightFlag = true;
                assert(CurrentDrop(id) == shared);
                revision = 0;
                assert(CurrentDrop(id) == shared + (m >= 3 ? 20000000 : 0));
                revision = 1;
            }
        }
    }
    mode = 3;
    assert(CurrentDrop(base) == night);
    mode = 2;
    assert(ReceiptIndex(3, CurrentDrop(base)) == 1603);
    mode = 1;
    assert(CurrentDrop(base) == base);
    assert(SohExtreme::DropSource(9900003) == 9900003);
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'drops.cpp'
            exe = src.with_suffix('.exe')
            src.write_text(code, encoding='utf-8')
            subprocess.run([CXX, '-std=c++20', '-I', str(RANDO), str(src), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)
