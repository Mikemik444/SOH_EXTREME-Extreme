"""Room 3 regression for the normal Water Temple and its run copies."""
import ast
import json
from pathlib import Path
import unittest

WORLD = Path(__file__).resolve().parents[1]


def table(module, name):
    tree = ast.parse((WORLD / module).read_text(encoding="utf-8"))
    return next(ast.literal_eval(node.value) for node in tree.body
                if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == name)


class SouthLowerCage(unittest.TestCase):
    def test_plate_then_crystal_then_bars(self):
        graph = json.loads((WORLD / "EnemyRoomGraph.json").read_text(encoding="utf-8"))
        anchors = table("InteractionLogic.py", "_PHYSICAL_SWITCH_ANCHORS")
        gates = table("SwitchDoors.py", "ROUTE_SWITCHES")
        main, steps, far, cage = ("RR_WATER_TEMPLE_" + part for part in
                                  ("MAIN", "NEAR_CAGE_STEPS", "NEAR_CAGE", "GS_CAGE"))
        self.assertEqual(anchors[9760029][:5], (5, 3, 8, 26, steps))
        self.assertEqual(anchors[9760030][:5], (5, 3, 11, 39, far))
        edges = {(source, edge["target"]): edge["condition"]
                 for source, row in graph.items() for edge in row["exits"]}
        self.assertIn((main, steps), edges)
        self.assertNotIn((main, far), edges)
        self.assertNotIn((main, steps), gates)
        self.assertNotIn((far, steps), gates)
        self.assertIn("RG_HOOKSHOT", edges[steps, far])
        self.assertIn("CanJumpslash", edges[far, cage])
        self.assertEqual(gates[steps, far], (5, 26))
        self.assertEqual(gates[far, cage], (5, 39))

        # Neither ownership of the gate flag nor the return edge from the
        # cage can provide an alternate way to reach the crystal.
        def reachable(flags):
            seen = {main}
            for _ in range(3):
                for pair in edges:
                    src, dst = pair
                    if src in seen and dst in (steps, far, cage) and (
                            pair not in gates or gates[pair] in flags):
                        seen.add(dst)
            return seen

        self.assertEqual(reachable(set()), {main, steps})
        self.assertEqual(reachable({(5, 39)}), {main, steps})
        self.assertEqual(reachable({(5, 26)}), {main, steps, far})
        self.assertEqual(reachable({(5, 26), (5, 39)}), {main, steps, far, cage})


if __name__ == "__main__":
    unittest.main()
