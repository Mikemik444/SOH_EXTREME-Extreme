"""Exercise crate actions independently of full-inventory reachability."""
from __future__ import annotations

import ast
import itertools
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest


WORLD = Path(__file__).resolve().parents[1]
VENDOR = WORLD / "_vendor_oot_soh"


def lab_rules():
    # Use the shipped location predicates and helpers with Boolean item tests.
    helpers = ast.parse((VENDOR / "LogicHelpers.py").read_text(encoding="utf-8"))
    helpers.body = [f for f in helpers.body if isinstance(f, ast.FunctionDef) and
                    f.name in ("can_break_crates", "can_break_submerged_crate")]
    env = dict(Items=SimpleNamespace(IRON_BOOTS="boots", HOOKSHOT="hook", MEGATON_HAMMER="hammer"),
               can_use=lambda item, bag: item in bag,
               extreme_requirement=lambda bag, option, item: option not in bag or item in bag,
               has_explosives=lambda bag: "explosives" in bag)
    exec(compile(helpers, "LogicHelpers.py", "exec"), env)
    tree = ast.parse((VENDOR / "location_access/overworld/lake_hylia.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Tuple) and len(node.elts) == 2:
            name, pred = node.elts
            if isinstance(name, ast.Attribute) and name.attr in ("LH_LAB_CRATE", "LH_GS_LAB_CRATE"):
                env[name.attr] = eval(compile(ast.Expression(pred), "lake_hylia.py", "eval"), env)
    return env


class SubmergedCrateTests(unittest.TestCase):
    def test_lab_roll_soul_boots_and_hookshot(self):
        rules = lab_rules()
        flags = ("shuffle_roll", "Roll", "shuffle_crate_soul", "Crate Soul",
                 "boots", "hook", "explosives", "hammer")
        for row in itertools.product((False, True), repeat=len(flags)):
            bag = set(itertools.compress(flags, row))
            roll, soul = not row[0] or row[1], not row[2] or row[3]
            wet = soul and roll and "boots" in bag
            with self.subTest(inventory=bag):
                self.assertEqual(rules["LH_LAB_CRATE"](bag), wet)
                self.assertEqual(rules["LH_GS_LAB_CRATE"](bag), wet and "hook" in bag)
                self.assertEqual(rules["can_break_crates"](bag),
                                 soul and (roll or "explosives" in bag or "hammer" in bag))

    def test_mq_pool_floor_and_dry_routes(self):
        graph = runpy.run_path(str(WORLD / "QuestGraph.py"))["GRAPH"]
        rooms = {
            "PILLAR_B1": ("CENTRAL_PILLAR_LOWER_CRATE", 14),
            "DRAGON_ROOM_TUNNEL": ("DRAGON_ROOM_SUBMERGED_CRATE", 4),
            "TRIANGLE_TORCH_ROOM": ("TRIPLE_TORCH_ROOM_SUBMERGED_CRATE", 6),
            "CRATE_VORTEX_BED_N": ("WHIRLPOOL_SUBMERGED_CRATE", 3),
            "CRATE_VORTEX_BED_S": ("WHIRLPOOL_SUBMERGED_CRATE", 3),
            "LIZALFOS_LOOP_A": ("LIZALFOS_HALLWAY", 8),
        }
        def rules(room, prefix):
            return {key: str(rule) for kind, key, rule in graph["RR_WATER_TEMPLE_MQ_" + room][1]
                    if kind == "L" and key.startswith("RC_WATER_TEMPLE_MQ_" + prefix)
                    and "_CRATE_" in key and "_GATE_" not in key}

        for room, (prefix, count) in rooms.items():
            paths = rules(room, prefix)
            self.assertEqual(len(paths), count, room)
            for key, rule in paths.items():
                self.assertIn("CanBreakSubmergedCrate", rule, key)
        dry = rules("LIZALFOS_LOOP_LM", "LIZALFOS_HALLWAY")
        self.assertEqual(dry.keys(), rules("LIZALFOS_LOOP_A", "LIZALFOS_HALLWAY").keys())
        for key, rule in dry.items():
            self.assertIn("CanBreakCrates", rule, key)
            self.assertNotIn("CanBreakSubmergedCrate", rule, key)
        for room, prefix, count in (("CRATE_VORTEX_ROOM", "WHIRLPOOL_SUBMERGED_CRATE", 6),
                                    ("TRIANGLE_TORCH_TOP_STEP", "TRIPLE_TORCH_ROOM_SUBMERGED_CRATE", 4),
                                    ("TRIANGLE_TORCH_ROOM", "TRIPLE_TORCH_ROOM_SUBMERGED_CRATE", 2)):
            attacks = [r for r in rules(room, prefix).values() if "RG_BOMBCHU_5" in r]
            self.assertEqual(len(attacks), count, room)
            for rule in attacks:
                self.assertIn("CanBreakCrates", rule)


if __name__ == "__main__":
    unittest.main()
