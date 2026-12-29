"""Regress the MQ east plate using the actual route and switch evaluator."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest


WORLD = Path(__file__).resolve().parents[1]
WATER = "RR_WATER_TEMPLE_MQ_"
SOUTH, EAST = 330005001, 330005002


def solve(flags, *, south=True, high=True, swim=True, hook=True, hallway=True):
    # Isolate the room solver from Archipelago for standalone test discovery.
    tree = ast.parse((WORLD / "DarkQuest.py").read_text(encoding="utf-8"))
    body = [node for node in ast.walk(tree)
            if (isinstance(node, ast.FunctionDef) and node.name in ("_solve", "_route_rules"))
            or (isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "WATER_SWITCHES")]
    root = WATER + "MAIN"
    lower = WATER + "2F_CENTRAL_A"
    upper = WATER + "3F_CENTRAL_A"
    loop = WATER + ("LIZALFOS_LOOP_A" if high else "LIZALFOS_LOOP_LM")
    # Allow both approach edges to pass their equipment tests. Being on
    # 3F with the exit flag must never count as entry from the south.
    graph = {root: (5, [("E", upper, True), ("E", lower, south), ("E", loop, True)]),
             upper: (5, [("E", loop, True)]), lower: (5, []), loop: (5, [])}
    env = dict(WATER=WATER, DC="RR_DODONGOS_CAVERN_MQ_", ENTRY_RULES={5: True},
               GRAPH=graph, ROOTS={5: root}, DOOR_FLAGS={}, _CLEAR_ROUTES={}, ROOM_IDS={}, SWITCH_ACTIONS={}, CHEST_SWITCHES={},
               SWITCHES={SOUTH: (5, 0, 57, 0x12A, 0), EAST: (5, 0, 58, 0x12A, 0)},
               BY_DUNGEON={5: []}, ACTOR_RULES={5: []}, SILVER={},
               physical_rooms=lambda *_: {0, 20} if hallway else {0},
               switch_owned=lambda w, s, d, age, flag: flags is None or flag in flags)
    exec(compile(ast.Module(body, []), "DarkQuest.py", "exec"), env)
    options = SimpleNamespace(switch_flag_item=SimpleNamespace(value=flags is not None),
                              dungeon_recitals=SimpleNamespace(value=False))
    predicates = {("HasItem", ("RG_BRONZE_SCALE",)): lambda _: swim,
                  ("CanUse", ("RG_HOOKSHOT",)): lambda _: hook}
    layout = SimpleNamespace(d=5, p=1, world=SimpleNamespace(options=options), predicates=predicates)
    layout._route_rules = env["_route_rules"].__get__(layout)
    return env["_solve"](layout, SimpleNamespace(_soh_dark_rooms={}), None, 0) & {SOUTH, EAST}


class WaterEastPlate(unittest.TestCase):
    def test_entry_is_from_the_south(self):
        self.assertEqual(solve(set()), {SOUTH})
        self.assertEqual(solve({58}), {SOUTH})
        self.assertEqual(solve({57}), {SOUTH, EAST})
        self.assertEqual(solve(None), {SOUTH, EAST})
        self.assertNotIn(EAST, solve({57, 58}, south=False))
        self.assertNotIn(EAST, solve({57, 58}, hallway=False))

    def test_ascend_to_return_passage(self):
        self.assertNotIn(EAST, solve({57}, swim=False))
        self.assertIn(EAST, solve({57}, hook=False))
        self.assertNotIn(EAST, solve({57}, high=False, hook=False))
        self.assertIn(EAST, solve({57}, high=False, swim=False))


if __name__ == "__main__":
    unittest.main()
