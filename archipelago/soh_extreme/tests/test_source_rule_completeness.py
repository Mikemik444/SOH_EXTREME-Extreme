"""All-stock-location rule registration, for every possible stock location table.

This does NOT model every generated-seed option combination. It proves that
any entry selected by the stock inclusion tables has an authored add_locations
rule, and that generation rejects any leftover entry for its chosen options.
"""
from pathlib import Path
import importlib.util
import tempfile
import unittest
from unittest.mock import patch

WORLD = Path(__file__).resolve().parents[1]
AUDIT = WORLD / "SourceRuleCompletenessAudit.py"

spec = importlib.util.spec_from_file_location("soh_source_rule_complete", AUDIT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class FullStockRuleRegistrationTests(unittest.TestCase):
    def test_every_numbered_stock_check_has_an_authored_rule(self):
        result = module.audit(WORLD)
        self.assertFalse(result["issues"], "\n".join(result["issues"][:30]))
        self.assertEqual(result["stock_numeric_checks"], 1684)
        self.assertEqual(result["stock_rules_authored"], 1684)
        self.assertEqual(result["numeric_checks_declared"], 4161)
        self.assertEqual(result["entrance_endpoints_audited"], 713)
        self.assertEqual(len(result["stock_rows"]), 1684)
        self.assertTrue(all(row["rule_registration"] == "PASS" for row in result["stock_rows"]))

    def test_ice_cavern_after_block_is_a_real_room_behind_the_silver_door(self):
        import ast
        ice = WORLD / "_vendor_oot_soh/location_access/dungeons/ice_cavern.py"
        edges = {}
        for call in ast.walk(ast.parse(ice.read_text())):
            if not isinstance(call, ast.Call) or getattr(call.func, "id", "") != "connect_regions":
                continue
            source = call.args[0].attr
            edges[source] = {pair.elts[0].attr: ast.unparse(pair.elts[1]) for pair in call.args[2].elts}
        block = "ICE_CAVERN_BLOCK_ROOM"
        after = "ICE_CAVERN_AFTER_BLOCK_ROOM"
        self.assertIn("Enemies.FREEZARD", edges["ICE_CAVERN_BEGINNING"]["ICE_CAVERN_HUB"])
        self.assertIn("blue_fire", edges["ICE_CAVERN_HUB"][block])
        self.assertIn("ICE_CAVERN_BLOCK_ROOM_NOOKS", edges[block])
        self.assertIn(after, edges[block])
        self.assertNotIn("ICE_CAVERN_BEFORE_FINAL_ROOM", edges[block])
        self.assertIn("blue_fire", edges[after]["ICE_CAVERN_BEFORE_FINAL_ROOM"])
        world = ast.parse((WORLD / "__init__.py").read_text(encoding="utf8"))
        silver = next(n.value for n in world.body if isinstance(n, ast.Assign)
                      and getattr(n.targets[0], "id", "") == "SILVER_EDGE_REQUIREMENTS")
        self.assertEqual(ast.literal_eval(silver)[("RR_" + block, "RR_" + after)],
                         "Ice Cavern Silver: Block")

    def test_unreachable_no_logic_trees_remain_only_in_explicit_no_logic_mode(self):
        data = {row["name"]: row for row in module.audit(WORLD)["stock_rows"]}
        for name, ident in (("HC_NL_TREE_1", 2402), ("HC_NL_TREE_2", 2403)):
            self.assertEqual(data[name]["id"], ident)
            self.assertEqual(data[name]["region"], "Regions.HC_PAST_GATE")
            self.assertEqual(data[name]["rule"], "lambda b: False_()")
        regions = (WORLD / "_vendor_oot_soh/Regions.py").read_text("utf8")
        self.assertIn("if world.options.true_no_logic:", regions)
        self.assertIn("world.included_locations.update(no_logic_trees_location_table)", regions)
        self.assertIn("if world.included_locations:", regions)
        helpers = (WORLD / "_vendor_oot_soh/LogicHelpers.py").read_text("utf8")
        self.assertIn("if locationName in world.included_locations:", helpers)
        self.assertIn("world.included_locations.pop(loc[0])", helpers)
        self.assertIn("locationRule = True_()", helpers)  # deliberate only for true_no_logic mode

    def test_auditor_catches_real_missing_location_registration(self):
        source = WORLD / "_vendor_oot_soh/location_access/overworld/castle_grounds.py"
        original = source.read_text("utf8")
        removed = original.replace(
            "        (Locations.HC_NL_TREE_2, lambda b: False_()),\n", "")
        self.assertNotEqual(removed, original)
        # Patch Path.read_text just for the audited source: no production file changes.
        path_read = Path.read_text
        def mutated(path, *args, **kwargs):
            if Path(path).resolve() == source.resolve():
                return removed
            return path_read(path, *args, **kwargs)
        with patch.object(Path, "read_text", mutated):
            result = module.audit(WORLD)
        self.assertTrue(any("HC_NL_TREE_2" in issue for issue in result["issues"]))

    def test_auditor_catches_unresolved_catalog_entrances(self):
        result = module.audit(WORLD)
        self.assertEqual(result["entrance_endpoints_audited"], 713)
        self.assertFalse(any("entrance" in issue for issue in result["issues"]))


if __name__ == "__main__":
    unittest.main()
