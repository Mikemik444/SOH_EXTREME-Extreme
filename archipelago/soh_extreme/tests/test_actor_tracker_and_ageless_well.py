"""Regression for the exact actor check IDs and ageless Well routes.

These tests are source/data validations; a full SoH runtime is not present.
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORLD = ROOT / 'archipelago/soh_extreme'
TRACKER = ROOT / 'soh/Enhancements/randomizer/randomizer_check_tracker.cpp'
NATIVE_WELL = ROOT / 'soh/Enhancements/randomizer/location_access/dungeons/bottom_of_the_well.cpp'
INC = ROOT / 'soh/Network/Archipelago/InteractionCatalog.inc'


class ActorTrackerAndAgelessWell(unittest.TestCase):
    def test_every_switch_and_song_check_is_mapped_from_real_actor_catalog(self):
        code = TRACKER.read_text(encoding='utf-8')
        self.assertIn('static const std::map<int64_t, const FinderInteraction*> interactions', code)
        self.assertIn('#include "soh/Network/Archipelago/InteractionCatalog.inc"', code)
        self.assertIn('result.emplace(entry.onId, &entry)', code)
        self.assertIn('result.emplace(entry.offId, &entry)', code)
        self.assertIn('return FinderScene(row.scene, area)', code)
        rows = re.findall(r'^\s*\{[^}]+\},\s*// (?:Switch|Song Spot):', INC.read_text(), re.M)
        self.assertEqual(len(rows), 96)
        for ident in ('9760040LL', '9760041LL', '9770010LL', '9770018LL'):
            self.assertTrue(any(ident in row for row in rows), ident)
        # Great Fairies reuse two physical scenes; the slot decides the region.
        for slot in ('fountainSlot == 1', 'fountainSlot == 2', 'fountainSlot == 3'):
            self.assertIn(slot, code)

    def test_ageless_boots_hookshot_well_paths_do_not_force_adult(self):
        native = NATIVE_WELL.read_text(encoding='utf-8')
        graph = json.loads((WORLD/'EnemyRoomGraph.json').read_text(encoding='utf-8'))
        fixed = 'logic->CanUse(RG_IRON_BOOTS) && logic->CanUse(RG_HOOKSHOT)'
        wrong = 'logic->IsAdult && ' + fixed
        self.assertNotIn(wrong, native)
        self.assertEqual(native.count(fixed), 4)
        affected = [edge['condition'] for region,row in graph.items() if region.startswith('RR_BOTW_')
                    for edge in row['exits'] if 'RG_IRON_BOOTS' in edge['condition']]
        self.assertEqual(len(affected), 2)
        for rule in affected:
            self.assertIn(fixed, rule)
            self.assertNotIn(wrong, rule)


if __name__ == '__main__':
    unittest.main()
