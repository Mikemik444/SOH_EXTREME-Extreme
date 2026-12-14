"""Check both actual Zora River shortcut edge rules against the same physical route.

This uses the production AST expressions and mocks only the equipment/setting
helpers. It is *not* a substitute for world-generation or live physics tests.
"""
from __future__ import annotations

import ast
import itertools
from pathlib import Path
from types import SimpleNamespace
import unittest

WORLD = Path(__file__).resolve().parents[1]
SOURCE = WORLD / "_vendor_oot_soh/location_access/overworld/zoras_river.py"
HELPERS = WORLD / "_vendor_oot_soh/LogicHelpers.py"


def edge_rules():
    tree = ast.parse(SOURCE.read_text(encoding="utf8"), filename=str(SOURCE))
    rules = {}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "connect_regions" and len(node.args) >= 3):
            continue
        source, pairs = node.args[0], node.args[2]
        if not isinstance(source, ast.Attribute):
            continue
        for pair in getattr(pairs, "elts", []):
            if (isinstance(pair, ast.Tuple) and len(pair.elts) == 2
                    and isinstance(pair.elts[0], ast.Attribute)
                    and isinstance(pair.elts[1], ast.Lambda)):
                dest = pair.elts[0].attr
                fn = compile(ast.fix_missing_locations(ast.Expression(pair.elts[1])), str(SOURCE), "eval")
                rules[(source.attr, dest)] = fn
    return rules


def can_swim(s):
    return not s["shuffle_swim"] or s["swim"]


def can_use(item, state):
    assert item == "Iron Boots"
    can_equip = state["age"] == "adult" or (
        state["cross_setting"] and
        (state["progressive_cross_age"] >= 1 or state["child_unlock"])
    )
    return bool(state["boots"] and can_equip and can_swim(state))


class ZoraShortcutRegression(unittest.TestCase):
    def test_reverse_routes_match_actual_deep_water_requirements(self):
        rules = edge_rules()
        targets = (("ZORA_RIVER", "ZR_FROM_SHORTCUT"),
                   ("ZR_FROM_SHORTCUT", "ZORA_RIVER"),
                   ("ZR_FROM_SHORTCUT", "LOST_WOODS"))
        for target in targets:
            self.assertIn(target, rules)
        items = SimpleNamespace(SILVER_SCALE="Silver Scale", IRON_BOOTS="Iron Boots")
        env = {"__builtins__": {}, "Items": items,
               "has_item": lambda item, st: st["silver"] if item == "Silver Scale" else None,
               "can_use": can_use}
        evaluations = 0
        for age, shuffle_swim, swim, boots, cross_setting, progressive, child_unlock, silver, bronze, fairy, climb in itertools.product(
            ("child", "adult"), (False, True), (False, True), (False, True),
            (False, True), (0, 1, 2), (False, True), (False, True),
            (False, True), (False, True), (False, True)):
            state = dict(age=age, shuffle_swim=shuffle_swim, swim=swim, boots=boots,
                         cross_setting=cross_setting, progressive_cross_age=progressive,
                         child_unlock=child_unlock, silver=silver, bronze=bronze,
                         fairy=fairy, climb=climb)
            # Deliberately do not treat grab, health, Bronze Scale, or Climb as
            # sufficient substitutes for usable Iron Boots or Silver Scale.
            expected = bool(silver or can_use("Iron Boots", state))
            for target in targets:
                actual = bool(eval(rules[target], env)(state))
                self.assertEqual(actual, expected, (target, state))
                evaluations += 1
        self.assertEqual(evaluations, 3 * 2**10 * 3)

    def test_iron_boots_swim_and_age_constraints_are_preserved(self):
        helpers = HELPERS.read_text(encoding="utf8")
        self.assertIn('if item == Items.IRON_BOOTS:', helpers)
        self.assertIn('rule &= can_swim(bundle)', helpers.split('if item == Items.IRON_BOOTS:', 1)[1][:250])
        self.assertIn('Has("Progressive Cross-Age Equipment", 1)', helpers)

    def test_no_zero_health_tautology_in_stock_region_connections(self):
        sources = WORLD / "_vendor_oot_soh/location_access"
        for source in sources.rglob('*.py'):
            tree = ast.parse(source.read_text(encoding="utf8"), filename=str(source))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'hearts_at_least':
                    if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                        self.assertGreater(node.args[1].value, 0,
                            f"Unconditional health>=0 gate in {source.relative_to(WORLD)}:{node.lineno}")


if __name__ == "__main__":
    unittest.main()
