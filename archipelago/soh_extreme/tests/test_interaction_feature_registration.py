"""Contract tests for the SOH-EXTREME song/switch implementation.

These tests run without the Archipelago host: they check the canonical actor
manifest, native generated catalog and source integration. They are NOT a
substitute for a game build, network round trip or beatable-seed test.
"""
import ast
import importlib
import importlib.util
import re
import sys
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[3]
WORLD = ROOT / 'archipelago' / 'soh_extreme'
NATIVE = ROOT / 'soh' / 'Network' / 'Archipelago'


def load_manifest():
    # Register the real filesystem package loader but intentionally avoid
    # executing the AP-world __init__, which requires AP BaseClasses.
    previous = sys.modules.get('soh_extreme')
    package = importlib.util.module_from_spec(importlib.util.spec_from_file_location(
        'soh_extreme', WORLD / '__init__.py', submodule_search_locations=[str(WORLD)]))
    sys.modules['soh_extreme'] = package
    try:
        return importlib.import_module('soh_extreme.InteractionLocations')
    finally:
        if previous is None:
            sys.modules.pop('soh_extreme', None)
        else:
            sys.modules['soh_extreme'] = previous


class SongSwitchImplementationContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.IL = load_manifest()
        cls.options = (WORLD / 'Options.py').read_text(encoding='utf-8')
        cls.world = (WORLD / '__init__.py').read_text(encoding='utf-8')
        cls.logic = (WORLD / 'InteractionLogic.py').read_text(encoding='utf-8')
        cls.native = (NATIVE / 'ArchipelagoClient.cpp').read_text(encoding='utf-8')
        cls.native_switch = (ROOT / 'src/overlays/actors/ovl_Obj_Switch/z_obj_switch.c').read_text(encoding='utf-8')
        cls.native_song = (ROOT / 'src/overlays/actors/ovl_En_Okarina_Tag/z_en_okarina_tag.c').read_text(encoding='utf-8')
        cls.flags = (ROOT / 'src/code/z_actor.c').read_text(encoding='utf-8')

    def test_yaml_options_registered_and_off_by_default(self):
        tree = ast.parse(self.options)
        classes = {v.name: v for v in tree.body if isinstance(v, ast.ClassDef)}
        options = classes['SohExtremeOptions']
        fields = {v.target.id: ast.unparse(v.annotation) for v in options.body
                  if isinstance(v, ast.AnnAssign) and isinstance(v.target, ast.Name)}
        for field, option in [('song_check_locations','SongCheckLocations'),
                              ('switch_sends_check','SwitchSendsCheck'),
                              ('switch_flag_item','SwitchFlagItem')]:
            with self.subTest(field=field):
                self.assertEqual(fields[field], option)
                self.assertIn(f'"{field}": o.{field}.value', self.world)
                self.assertIn(f'"{option}": o.{field}.value', self.world)
                self.assertIn(f'slotSettings.try_emplace("{option}", 0);', self.native)
                self.assertEqual(next(ast.literal_eval(v.value) for v in classes[option].body
                      if isinstance(v, ast.Assign) and any(isinstance(t, ast.Name) and
                          t.id == 'default' for t in v.targets)), 0)
        self.assertNotIn('require_verified_interaction_features(self.options)', self.world)

    def test_catalog_is_unique_and_cross_language_ids_match(self):
        il = self.IL
        self.assertEqual(len(il.CHECKS), 96)
        self.assertEqual(len(il.NAME_TO_ID), 102)
        self.assertEqual(len(il.EFFECT_ITEMS), 94)
        native_catalog = (NATIVE / 'InteractionCatalog.inc').read_text(encoding='utf-8')
        native_items = (NATIVE / 'InteractionItemNames.inc').read_text(encoding='utf-8')
        native_rows = [line for line in native_catalog.splitlines() if line.strip().startswith('{')]
        item_rows = [line for line in native_items.splitlines() if line.strip().startswith('{')]
        self.assertEqual(len(native_rows), len(il.CHECKS))
        self.assertEqual(len(item_rows), len(il.EFFECT_ITEMS))
        for c, row in zip(il.CHECKS, native_rows):
            a=c.actor
            expected=[a['scene_id'] if a['scene_id'] is not None else
                      ('SCENE_GREAT_FAIRYS_FOUNTAIN_MAGIC' if a['scene_name']=='daiyousei_izumi' else
                       'SCENE_GREAT_FAIRYS_FOUNTAIN_SPELLS'),a['room'],a['actor_id'],a['params'],
                      *a['pos'],c.id,c.opposite_id,c.effect_id,a['switch_flag'],
                      a['song_tag_type'] if c.category=='song' else -1,a.get('fountain_slot',0),
                      int(c.category == 'switch' and a['eligible_for_flag_item'])]
            actual=[p.strip().removesuffix('LL') for p in row.partition('}')[0].strip(' {').split(',')]
            self.assertEqual([str(x) for x in expected], actual, c.name)
        for name,id_ in il.EFFECT_ITEMS.items():
            self.assertIn(f'{{ {id_}LL, "{name}" }}', native_items)

    def test_fountains_are_individual_locations(self):
        songs=[c for c in self.IL.CHECKS if c.category=='song']
        fountains=[c for c in songs if c.actor.get('fountain_slot')]
        self.assertEqual(len(songs),20)
        self.assertEqual(len(fountains),6)
        self.assertEqual(len({c.name for c in fountains}),6)
        self.assertEqual(len({c.effect_id for c in fountains}),6)
        self.assertIn('CurrentFairyFountainSlot()', self.native)

    def test_toggle_has_two_checks_and_manual_unlock_item(self):
        toggles=[c for c in self.IL.CHECKS if c.opposite_id]
        self.assertEqual(len(toggles),6)
        self.assertTrue(all(c.effect_id >= 9505100 for c in toggles))
        self.assertTrue(all(c.opposite_name.endswith(' Off') for c in toggles))
        self.assertIn('name == c.opposite_name',self.logic)
        self.assertIn('action &= H.SwitchHas(c.effect_item)',self.logic)

    def test_actor_hooks_are_wired_into_gameplay(self):
        self.assertIn('Archipelago_OnSongInteraction(&this->actor)', self.native_song)
        self.assertIn('Archipelago_HasPendingSongCheck(&this->actor)', self.native_song)
        self.assertIn('Archipelago_OnSwitchInteraction(&this->dyna.actor, true)', self.native_switch)
        self.assertIn('Archipelago_OnSwitchInteraction(&this->dyna.actor, false)', self.native_switch)
        self.assertIn('Archipelago_ShouldAllowSwitchFlag(play->sceneNum, flag)', self.flags)
        self.assertIn('LoadInteractionEffects(interactionEffects)',
                      (ROOT / 'soh/SaveManager.cpp').read_text())
        self.assertIn('snapshot.interactionEffectItems.assign', self.native)
        self.assertIn('Archipelago_ApplyInteractionEffectForActor', self.native_song)
        self.assertIn('Archipelago_ApplyInteractionEffectForActor', self.native_switch)
        self.assertIn('InteractionLogic.create_locations(self, actual_regions)', self.world)
        self.assertIn('InteractionLogic.set_rules(self, add_resolved_rule)', self.world)

    def test_effect_items_follow_enabled_options(self):
        def opts(song=False,switch=False,flags=False):
            return SimpleNamespace(using_ut=False, passthrough={}, options=SimpleNamespace(
                song_check_locations=SimpleNamespace(value=song),
                switch_sends_check=SimpleNamespace(value=switch),
                switch_flag_item=SimpleNamespace(value=flags)))
        self.assertEqual(len(self.IL.active_checks(opts(True,True))), 96)
        self.assertEqual(len(self.IL.active_checks(opts(True))), 20)
        self.assertEqual(len(self.IL.active_checks(opts(switch=True))), 76)
        self.assertEqual(len(self.IL.active_effect_items(opts(song=True,flags=True))), 94)
        self.assertEqual(len(self.IL.active_effect_items(opts(song=True))), 20)
        self.assertEqual(len(self.IL.active_effect_items(opts(flags=True))), 74)
        self.assertEqual(len(self.IL.active_effect_items(opts())),0)
        split = self.IL.active_effect_items(opts(flags=2))
        self.assertEqual(len(set(split)),148)
        self.assertTrue(set(split).isdisjoint(self.IL.EFFECT_ITEMS))
        for name, code in self.IL.SWITCH_EFFECT_ITEMS.items():
            self.assertEqual(self.IL.AGE_SWITCH_ITEMS[name + " [Child]"], code + 10000)
            self.assertEqual(self.IL.AGE_SWITCH_ITEMS[name + " [Adult]"], code + 20000)

    def test_progression_gates_cover_original_actions(self):
        native_room=(WORLD/'EnemyRoomLogic.py').read_text()
        for token in ['LOGIC_WATER_LOW','LOGIC_WATER_MIDDLE',
                      'LOGIC_FOREST_OPEN_BOSS_HALLWAY','LOGIC_SPIRIT_CHILD_SWITCH_BRIDGE',
                      'LOGIC_SPIRIT_4F_SWITCH']:
            self.assertIn(token, native_room)
        for region, item in [
            ('temple_of_time', 'Song Effect: Temple of Time - Door of Time'),
            ('zoras_river', "Song Effect: Zora's River - Open the Waterfall"),
            ('graveyard', "Song Effect: Graveyard - Royal Family's Tomb"),
            ('kakariko', 'Song Effect: Kakariko Windmill - Drain the Well')]:
            self.assertIn(item, (WORLD / f'_vendor_oot_soh/location_access/overworld/{region}.py').read_text())
            self.assertIn(item, self.IL.EFFECT_ITEMS)


if __name__ == '__main__':
    unittest.main()
