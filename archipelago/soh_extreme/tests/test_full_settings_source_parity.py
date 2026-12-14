"""Check every cataloged source, native graph reference and EXTREME option.

This is source coverage, not a claim about every playable setting combination.
"""
import importlib.util
from pathlib import Path
import sys
import unittest

WORLD = Path(__file__).resolve().parents[1]
SOURCE = WORLD / "SettingsParityAudit.py"
spec = importlib.util.spec_from_file_location("soh_settings_parity_static_audit", SOURCE)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)


class FullSettingsAndCatalogCoverageTests(unittest.TestCase):
    def test_each_source_and_registered_option_has_an_auditable_definition(self):
        result = module.audit_check_sources(WORLD)
        self.assertFalse(result.errors, '\n'.join(result.errors[:30]))
        self.assertEqual(result.counts['extreme_option_fields'], 77)
        self.assertEqual(result.counts['enemy_placement_declarations'], 747)
        self.assertEqual(result.counts['fork_declarations'], 727)
        self.assertEqual(result.counts['scene_transition_ids'], 325)
        self.assertEqual(result.counts['dungeon_door_ids'], 421)
        self.assertEqual(result.counts['npc_speech_ids'], 181)
        self.assertEqual(result.counts['destructible_ids'], 36)
        self.assertEqual(result.counts['gossip_read_ids'], 40)
        self.assertEqual(result.counts['native_logic_edges'], 2605)

    def test_native_conversation_checks_do_not_require_mobile_npc_route_list(self):
        # Real Deku Scrubs are in a physical source room, not the moving-NPC
        # route array. The audit must recognize this without suppressing errors
        # for ordinary NPCs that lack both a route and native actor.
        import json
        entries = json.loads((WORLD / 'NpcSpeechCatalog.json').read_text('utf8'))
        native = [row for row in entries if not row['routes'] and row.get('native_rc')]
        self.assertEqual(len(native), 36)
        self.assertTrue(all(isinstance(row['anchor'], int) and row['native_region'] for row in native))
        self.assertFalse(module.audit_check_sources(WORLD).errors)

    def test_shared_fairy_scene_templates_have_distinct_physical_identity(self):
        import json
        placements = json.loads((WORLD / 'SongSwitchPlacementCatalog.json').read_text('utf8'))['placements']
        with_no_scene_id = [row for row in placements if row['scene_id'] is None]
        self.assertEqual(len(with_no_scene_id), 2)
        self.assertEqual(len({row['resource'] for row in with_no_scene_id}), 2)
        self.assertFalse(module.audit_check_sources(WORLD).errors)


if __name__ == '__main__':
    unittest.main()
