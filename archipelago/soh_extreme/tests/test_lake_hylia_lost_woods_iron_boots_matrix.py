"""Direct AST rule regression for lake/forest underwater rupees.

No AP imports needed: evaluate the actual serialized location lambdas, with
owned-inventory/option stubs mirroring LogicHelpers.can_use, can_swim, and
cross-age equipment. This tests the source rules, not a copied expression.
"""
import ast
import itertools
from pathlib import Path
from types import SimpleNamespace
import unittest

WORLD = Path(__file__).resolve().parents[1]
DIR = WORLD / "_vendor_oot_soh" / "location_access" / "overworld"
HELPERS = WORLD / "_vendor_oot_soh" / "LogicHelpers.py"
LAKE = (
    "LH_UNDERWATER_FRONT_RUPEE",
    "LH_UNDERWATER_MIDDLE_RUPEE",
    "LH_UNDERWATER_BACK_RUPEE",
)
WOODS = tuple("LW_UNDERWATER_SHORTCUT_RUPEE" + str(n) for n in range(1, 9))
ITEMS = SimpleNamespace(BRONZE_SCALE="Bronze Scale", SILVER_SCALE="Silver Scale", IRON_BOOTS="Iron Boots")


def source_lambdas(path):
    tree = ast.parse(path.read_text("utf8"), filename=str(path))
    rules = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name) or node.func.id != "add_locations":
            continue
        for pair in getattr(node.args[2], "elts", ()):  # (Locations.NAME, lambda bundle: ...)
            if not isinstance(pair, ast.Tuple) or len(pair.elts) != 2:
                continue
            location, expression = pair.elts
            if isinstance(location, ast.Attribute) and isinstance(expression, ast.Lambda):
                code = compile(ast.fix_missing_locations(ast.Expression(body=expression)), str(path), "eval")
                rules[location.attr] = code
    return rules


def swim_ok(state):
    return (not state["shuffle_swim"]) or state["swim"]


def has_item(item, state):
    if item == ITEMS.BRONZE_SCALE:
        return state["bronze"]
    if item == ITEMS.SILVER_SCALE:
        return state["silver"]
    raise AssertionError("Unexpected check item: " + repr(item))


def can_use(item, state):
    if item != ITEMS.IRON_BOOTS:
        raise AssertionError("Unexpected can_use item: " + repr(item))
    age_allows = state["age"] == "adult" or (
        state["cross_option"] and (state["cross_level"] >= 1 or state["child_unlock"])
    )
    return state["boots"] and age_allows and swim_ok(state)


def environment():
    return {
        "Items": ITEMS,
        "is_child": lambda s: s["age"] == "child",
        "can_swim": swim_ok,
        "has_item": has_item,
        "can_use": can_use,
    }


def expected(name, s):
    if s["age"] != "child" or not swim_ok(s):
        return False
    iron_route = can_use(ITEMS.IRON_BOOTS, s)
    if name == "LH_UNDERWATER_FRONT_RUPEE":
        return s["bronze"] or iron_route
    return (s["silver"] if name != "LH_UNDERWATER_FRONT_RUPEE" else s["bronze"]) or iron_route


class UnderwaterRupeeMatrix(unittest.TestCase):
    def test_iron_boots_helper_still_requires_swim_and_cross_age_option(self):
        helper = HELPERS.read_text("utf8")
        self.assertIn('if item == Items.IRON_BOOTS:', helper)
        boots_section = helper.split('if item == Items.IRON_BOOTS:', 1)[1].split('if item ==', 1)[0]
        self.assertIn('rule &= can_swim(bundle)', boots_section)
        use_section = helper.split('def can_use(', 1)[1].split('if item == Items.IRON_BOOTS:', 1)[0]
        self.assertIn('shuffle_cross_age_equipment', use_section)
        self.assertIn('Has("Progressive Cross-Age Equipment", 1)', use_section)

    def test_actual_lake_and_woods_rules_across_options_and_inventory(self):
        lake = source_lambdas(DIR / "lake_hylia.py")
        woods = source_lambdas(DIR / "lost_woods.py")
        for name in LAKE: self.assertIn(name, lake)
        for name in WOODS: self.assertIn(name, woods)
        env = environment()
        tested = 0
        for age, shuffle_swim, swim, boots, cross_option, cross_level, bronze, silver, climb in itertools.product(
            ("child", "adult"), (False, True), (False, True), (False, True),
            (False, True), (0, 1, 2), (False, True), (False, True), (False, True)
        ):
            state = dict(age=age, shuffle_swim=shuffle_swim, swim=swim, boots=boots,
                         cross_option=cross_option, cross_level=cross_level, child_unlock=False,
                         bronze=bronze, silver=silver, climb=climb)
            for name in LAKE + WOODS:
                code = lake[name] if name in lake else woods[name]
                actual = bool(eval(code, {"__builtins__": {}, **env})(state))
                want = bool(expected(name, state))
                self.assertEqual(actual, want, (name, state))
                tested += 1
        self.assertEqual(tested, 2*2*2*2*2*3*2*2*2*11)

    def test_independent_child_cross_age_unlock_for_lake_and_woods(self):
        lake = source_lambdas(DIR / "lake_hylia.py")
        woods = source_lambdas(DIR / "lost_woods.py")
        env = environment()
        for name in LAKE + WOODS:
            state = dict(age="child", shuffle_swim=True, swim=True, boots=True,
                         cross_option=True, cross_level=0, child_unlock=True,
                         bronze=False, silver=False, climb=False)
            code = lake[name] if name in lake else woods[name]
            self.assertTrue(eval(code, {"__builtins__": {}, **env})(state), name)
            state["swim"] = False
            self.assertFalse(eval(code, {"__builtins__": {}, **env})(state), name)

    def test_lake_front_rule_handles_boots_without_a_scale(self):
        lake = source_lambdas(DIR / "lake_hylia.py")
        env = environment()
        state = dict(age="child", shuffle_swim=True, swim=True, boots=True,
                     cross_option=True, cross_level=1, child_unlock=False,
                     bronze=False, silver=False, climb=True)
        self.assertTrue(eval(lake["LH_UNDERWATER_FRONT_RUPEE"], {"__builtins__": {}, **env})(state))
        state["cross_level"] = 0
        self.assertFalse(eval(lake["LH_UNDERWATER_FRONT_RUPEE"], {"__builtins__": {}, **env})(state))
        state["cross_level"] = 1
        state["swim"] = False
        self.assertFalse(eval(lake["LH_UNDERWATER_FRONT_RUPEE"], {"__builtins__": {}, **env})(state))


if __name__ == "__main__":
    unittest.main()
