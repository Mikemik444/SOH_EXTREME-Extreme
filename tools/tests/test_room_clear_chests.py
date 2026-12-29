"""Regression checks for the combat rules on four room-clear rewards."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from worlds.soh_extreme._vendor_oot_soh import LogicHelpers as H
from worlds.soh_extreme._vendor_oot_soh.location_access.dungeons import (
    forest_temple, fire_temple, jabujabus_belly, gerudo_training_ground,
)


class RoomClearChests(unittest.TestCase):
    def test_required_souls(self):
        for dungeon, name, souls in (
            (forest_temple, "FOREST_TEMPLE_FLOORMASTER_CHEST", {"Floormaster Soul"}),
            (jabujabus_belly, "JABU_JABUS_BELLY_BOOMERANG_CHEST", {"Stinger Soul"}),
            (fire_temple, "FIRE_TEMPLE_FLARE_DANCER_CHEST", {"Flare Dancer Soul"}),
            (gerudo_training_ground, "GERUDO_TRAINING_GROUND_HAMMER_ROOM_CLEAR_CHEST",
             {"Keese Soul", "Torch Slug Soul"}),
        ):
            rules = {}
            def capture(region, world, pairs):
                rules.update(pairs)
            with patch.object(dungeon, "add_locations", capture), patch.object(dungeon, "connect_regions"), \
                    patch.object(dungeon, "add_events"):
                dungeon.set_region_rules(None)
            chest = rules[getattr(dungeon.Locations, name)]
            for mode in (0, 1, 2):
                option = SimpleNamespace(value=mode)
                world = SimpleNamespace(options=SimpleNamespace(shuffle_enemy_soul=option))
                required = (set(), {"Enemy Soul"}, souls)[mode]
                for missing in (None, "Enemy Soul", *souls):
                    # Isolate the soul gate. Ruto, combat capability and reaching
                    # the upper platform are available in every case.
                    with self.subTest(chest=name, mode=mode, missing=missing), \
                            patch.object(H, "Has", side_effect=lambda item: item != missing), \
                            patch.object(H, "True_", return_value=True), \
                            patch.object(H, "_can_kill_enemy_combat", return_value=True), \
                            patch.object(dungeon, "has_item", return_value=True), \
                            patch.object(dungeon, "is_adult", return_value=True), \
                            patch.object(dungeon, "can_ground_jump", return_value=True), \
                            patch.object(dungeon, "can_use", return_value=True):
                        self.assertEqual(chest((None, world)), missing not in required)
