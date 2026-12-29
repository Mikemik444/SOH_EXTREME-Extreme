"""Check the child chamber gate independent of selected age and inventory projection."""
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch
from worlds.soh_extreme._vendor_oot_soh.location_access.overworld import goron_city as gc


class DaruniaDoor(unittest.TestCase):
    def test_child_requires_only_the_selected_unlock(self):
        for shuffled in (False, True):
            world = NS(options=NS(song_check_locations=NS(value=shuffled)))
            bundle = (gc.Regions.GORON_CITY, world)
            for child in (False, True):
                for effect in (False, True):
                    for song in (False, True):
                        with self.subTest(shuffled=shuffled, child=child, effect=effect, song=song), \
                             patch.object(gc, 'is_child', return_value=child), \
                             patch.object(gc, 'Has', return_value=effect) as has, \
                             patch.object(gc, 'can_use', return_value=song) as use:
                            result = gc.child_chamber_access(bundle)
                            self.assertEqual(result, child and (effect if shuffled else song))
                            if shuffled:
                                has.assert_called_once_with('Song Effect: Goron City Room 3')
                                use.assert_not_called()
                            else:
                                use.assert_called_once_with(gc.Items.ZELDAS_LULLABY, bundle)
                                has.assert_not_called()
