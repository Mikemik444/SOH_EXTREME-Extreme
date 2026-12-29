"""Keep the Water Temple boss-key Skulltula tied to actual firing positions."""
import ast
from pathlib import Path
import json
import unittest


WORLD = Path(__file__).resolve().parents[1]
VENDOR = WORLD / "_vendor_oot_soh/location_access/dungeons/water_temple.py"


def routes():
    graph = json.loads((WORLD / "DungeonLocationRoutes.json").read_text(encoding="utf8"))
    return {row["region"]: " ".join(row["condition"].split()).replace("logic->", "")
            for row in graph["589"]}


class WaterCanalTests(unittest.TestCase):
    def test_no_lower_child_or_unconditional_upper_shortcut(self):
        # Stock Boulders Upper also accepts Hover + Iron Boots without
        # crossing the gated shutter. Neither old entrance should survive.
        stock = VENDOR.read_text(encoding="utf8")
        connections = [node for node in ast.walk(ast.parse(stock)) if isinstance(node, ast.Tuple)
                       and node.elts and getattr(node.elts[0], 'attr', '') == 'WATER_TEMPLE_NEAR_BOSS_KEY_CHEST_GS']
        self.assertFalse(connections)
        self.assertIn("Locations.WATER_TEMPLE_GS_NEAR_BOSS_KEY_CHEST", stock)
        self.assertEqual(routes()['RR_WATER_TEMPLE_BOULDERS_SOUTH'],
                         'IsAdult && CanGetEnemyDrop(RE_GOLD_SKULLTULA, ED_LONGSHOT)')
        for room in ('BOULDER_CANAL', 'BEHIND_CANAL'):
            self.assertIn('CanUse(RG_IRON_BOOTS) && CanGetEnemyDrop(RE_GOLD_SKULLTULA, ED_HOOKSHOT)',
                          routes()['RR_WATER_TEMPLE_' + room])
        self.assertIn('CanGetEnemyDrop(RE_GOLD_SKULLTULA, ED_BOOMERANG)',
                      routes()['RR_WATER_TEMPLE_CANAL_ALCOVE'])

    def test_stock_uses_the_same_room_graph_as_entrance_shuffle(self):
        compiler = (WORLD / "EnemyRoomLogic.py").read_text(encoding="utf8")
        self.assertRegex(compiler, r'if not enabled\(w\):\s+for route in DUNGEON_ROUTES\["589"\]:')
        self.assertIn('Regions.WATER_TEMPLE_NEAR_BOSS_KEY_CHEST_GS, self.expr(route["condition"], room)', compiler)
        self.assertEqual(len(routes()), 4)


if __name__ == '__main__':
    unittest.main()
