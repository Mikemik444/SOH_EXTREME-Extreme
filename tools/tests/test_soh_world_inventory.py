"""World-specific AP rewards and reversible song progression."""
import unittest
from types import SimpleNamespace as NS

from worlds.soh_extreme import DarkWorld as D, DarkQuest, SohExtremeWorld
from worlds.soh_extreme.SongNotes import SONG_NOTE_LAYOUT


class WorldInventoryTests(unittest.TestCase):
    def test_identity(self):
        ids = SohExtremeWorld.item_name_to_id
        self.assertEqual(len(ids), len(set(ids.values())))
        self.assertEqual(len(D.CHARTS), 20)
        self.assertEqual(len(D.QUEST), 18)
        self.assertEqual(len(D.NOTES), 12)
        for name, code in {**D.QUEST, **D.SOULS, **D.NOTES}.items():
            self.assertEqual(ids[D.PREFIX + name], code + D.ITEM_OFFSET)
        for name, row in D.EFFECTS.items():
            self.assertEqual(ids[D.PREFIX + name], 400_000_000 + row.effect_id)
            self.assertNotIn(row.actor['scene_id'], D.NORMAL_SCENES)
        self.assertIn("Song Effect: Zora's River - Open the Waterfall", D.EFFECTS)

    def test_legacy_snapshot(self):
        w = NS(options=NS(add_dark_world=NS(value=1)), using_ut=True, passthrough={})
        self.assertFalse(D.split_inventory(w))
        w.passthrough['extreme_soh_cvars'] = {'DarkWorldInventory': 1}
        self.assertTrue(D.split_inventory(w))
        w.options.add_dark_world.value = 0
        self.assertFalse(D.split_inventory(w))

    def test_every_progressive_song(self):
        for name, length in SONG_NOTE_LAYOUT:
            normal = 'Progressive ' + name
            dark = D.PREFIX + normal
            normal_song, notes = SohExtremeWorld._song_for_note(normal)
            dark_song, other = SohExtremeWorld._song_for_note(dark)
            self.assertEqual((normal_song, dark_song), (name, D.PREFIX + name))
            self.assertEqual((len(notes), len(other)), (length, length))

    def test_state_does_not_share_effects_or_abilities_of_receipts(self):
        class State:
            def __init__(self):
                from collections import Counter
                self.prog_items = {1: Counter()}
                self._soh_extreme_stale = {}
                self._soh_extreme_age = {}
                self.rule_builder_cache = {1: {}}
                self.stale = {}

            def _soh_extreme_invalidate(self, p):
                self._soh_extreme_stale[p] = True

            def copy(self):
                result = State()
                result.prog_items[1].update(self.prog_items[1])
                return result

        world = NS(options=NS(add_dark_world=NS(value=1)), using_ut=False, player=1)
        state = State()
        names = [*D.SOULS, *D.QUEST, *D.NOTES, *D.EFFECTS]
        state.prog_items[1].update(names + ["Climb"])
        dark = DarkQuest.dark_state(world, state)
        self.assertTrue(all(dark.prog_items[1][n] == 0 for n in names))
        self.assertTrue(all(state.prog_items[1][n] == 1 for n in names))
        self.assertEqual(dark.prog_items[1]["Climb"], 1)
        state.prog_items[1].clear()
        state.prog_items[1].update(D.PREFIX + n for n in names)
        state._dark_revision = 1
        dark = DarkQuest.dark_state(world, state)
        self.assertTrue(all(dark.prog_items[1][n] == 1 for n in names))
        self.assertTrue(all(state.prog_items[1][n] == 0 for n in names))
        self.assertIs(DarkQuest.dark_state(world, dark), dark)
        other = State()
        self.assertIsNot(DarkQuest.dark_state(world, other), dark)
        self.assertIs(DarkQuest.dark_state(world, state), dark)

    def test_grave_enemies_use_interior_and_real_stuns(self):
        from worlds.soh_extreme import PhysicalChecks as checks
        from worlds.soh_extreme.EnemyDropLocations import ENEMY_DROP_LOCATIONS
        grave = next(e for e in ENEMY_DROP_LOCATIONS if e.address == 9800508)
        self.assertEqual(grave.region_token, "GRAVEYARD_HEART_PIECE_GRAVE")
        self.assertEqual(checks.stun_methods(grave), "HS")
        for enemy in ENEMY_DROP_LOCATIONS:
            if enemy.scene_id == 0x41:
                self.assertEqual(enemy.region_token, "GRAVEYARD_COMPOSERS_GRAVE")
            if enemy.actor_id == grave.actor_id:
                self.assertIn(checks.stun_methods(enemy), ("", "HS"))

    def test_grave_live_clock(self):
        from worlds.soh_extreme._vendor_oot_soh.LogicHelpers import GraveTime
        world = NS(player=1)
        state = NS(multiworld=NS(worlds={1: world}))
        for fallback in (False, True):
            rule = NS(resolve=lambda w: lambda st: fallback)
            entrance = GraveTime(rule, allow_day_pull=True)._instantiate(world)
            poe = GraveTime(rule)._instantiate(world)
            day = GraveTime(rule, night=False)._instantiate(world)
            for phase in (None, 0, 1):
                world._extreme_live_time = phase
                for flags in range(4):
                    world._extreme_live_time_flags = flags
                    self.assertEqual(entrance._evaluate(state), fallback if phase is None else bool(phase or flags & 2))
                    self.assertEqual(poe._evaluate(state), fallback if phase is None else phase == 1)
                    self.assertEqual(day._evaluate(state), fallback if phase is None else phase == 0)
