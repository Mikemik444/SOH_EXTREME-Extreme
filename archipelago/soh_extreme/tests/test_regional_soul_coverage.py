"""Verify Soul membership against the physical tables without an AP installation."""
import ast
from enum import IntFlag
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

WORLD = Path(__file__).resolve().parents[1]


class SoulCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grass = runpy.run_path(str(WORLD / "GrassSoulCatalog.py"))
        # Read the native names/tags used by the census. No AP game modules
        # need to be initialized or imported by this test.
        vendor = WORLD / "_vendor_oot_soh"
        def enum_entries(filename, enum):
            tree = ast.parse((vendor / filename).read_text("utf-8"))
            node = next(c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == enum)
            return {n.targets[0].id: n.value for n in node.body
                    if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
        regions = {name: v.value for name, v in enum_entries("Enums.py", "Regions").items()
                   if isinstance(v, ast.Constant)}
        tags = IntFlag("LocTag", {k: 1 << i for i, k in enumerate(enum_entries("Locations.py", "LocTag"))})
        locations = {}
        tree = ast.parse((vendor / "Locations.py").read_text("utf-8"))
        for call in ast.walk(tree):
            if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                    and call.func.id == "SohLocData" and len(call.args) >= 2):
                continue
            if "LocTag.Scrub" in ast.unparse(call.args[1]):
                tag = eval(compile(ast.Expression(call.args[1]), "<tags>", "eval"), {"LocTag": tags})
                locations[str(len(locations))] = SimpleNamespace(tags=tag)
        cls.modules = {
            "soul_test._vendor_oot_soh.Locations": SimpleNamespace(LocTag=tags, location_data_table=locations),
            "soul_test._vendor_oot_soh.Enums": SimpleNamespace(Regions=regions),
            "soul_test.NpcSpeech": SimpleNamespace(CATALOG=json.loads((WORLD / "NpcSpeechCatalog.json").read_text("utf-8"))),
        }
        cls.obj = {"__package__": "soul_test"}
        with patch.dict(sys.modules, cls.modules):
            exec(compile((WORLD / "RegionalObjectSouls.py").read_bytes(), "RegionalObjectSouls.py", "exec"), cls.obj)

    def test_physical_npcs_and_legacy_pool(self):
        active = self.obj["active_souls"]
        with patch.dict(sys.modules, self.modules):
            live = active("NPC Soul", 2)
            self.assertEqual(active("NPC Soul", 3), ("NPC Soul",) + live)
        omitted = {"Bottom of the Well", "Forest Temple", "Water Temple", "Shadow Temple",
                   "Gerudo Training Ground", "Zora's Fountain"}
        legacy = active("NPC Soul", 2, revision=0)
        self.assertEqual(len(legacy), 32)
        self.assertEqual(live, tuple(n for n in legacy if n.split(" - ")[1] not in omitted))
        self.assertEqual(active("NPC Soul", 1), ("NPC Soul",))
        self.assertEqual(active("NPC Soul", 0), ())

    def test_ceiling_obstacle_has_a_receipt(self):
        with patch.dict(self.obj["active_souls"].__globals__, boulder_soul_areas=lambda kind: {"Spirit Temple"}):
            active = self.obj["active_souls"]
            self.assertEqual(active("Normal Boulder Soul", 2), ("Normal Boulder Soul - Spirit Temple",))
            self.assertEqual(active("Normal Boulder Soul", 2, revision=0), ())
        route = WORLD / "_vendor_oot_soh/location_access/dungeons/spirit_temple.py"
        self.assertIn('"shuffle_boulder_soul", "Normal Boulder Soul"', route.read_text("utf-8"))

    def test_grass_regions_preserve_receipt_indices(self):
        g = self.grass
        actual = g["active_soul_items"](2, 5)
        expected = {g["region_item"](area) for _, area in g["GRASS_BY_AP_ID"].values()}
        self.assertEqual(set(actual), expected)
        self.assertNotIn("Grass Soul Jabu-Jabu's Belly", actual)
        self.assertIn("Grass Soul Jabu-Jabu's Belly", g["active_soul_items"](2, 5, revision=0))
        self.assertEqual(g["active_soul_items"](4, 5), ("Grass Soul",) + actual)

    def test_all_section_sizes(self):
        g = self.grass
        for size in range(1, 51):
            expected = {g["soul_for_grass_location"](loc, 3, size) for loc in g["GRASS_BY_AP_ID"]}
            generated = g["active_soul_items"](3, size)
            self.assertEqual(set(generated), expected)
            self.assertEqual(len(generated), len(expected))
            self.assertEqual(len(g["active_soul_items"](3, size, revision=0)),
                             (len(g["GRASS_RECEIPTS"]) + size - 1) // size)
