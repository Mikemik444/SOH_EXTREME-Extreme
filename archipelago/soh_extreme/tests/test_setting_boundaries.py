"""Behaviour of the setting boundaries in both APWorld generation and replay."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS
import unittest

WORLD = Path(__file__).resolve().parents[1]


def functions(module, names, **namespace):
    # Standalone source checkout tests. Run the shipped functions without a
    # globally installed copy of the world shadowing this checkout.
    path = WORLD / (module + '.py')
    entries = [node for node in ast.parse(path.read_text(encoding='utf8')).body
               if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {node.name for node in entries} == set(names)
    exec(compile(ast.Module(body=entries, type_ignores=[]), str(path), 'exec'), namespace)
    return NS(**{name: namespace[name] for name in names})


class SettingBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        graph = ast.parse((WORLD / 'QuestGraph.py').read_text(encoding='utf8'))
        checks = next(ast.literal_eval(node.value) for node in graph.body
                      if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                      and node.targets[0].id == 'CHECKS')
        cls.rows = {key: value for key, value in checks.items() if value[2] in ('Sign', 'SCRUB')}
        cls.rules = functions('DarkQuest', ['base_candidates', 'enabled', 'split'],
                              CHECKS=cls.rows, NAMES={k: k for k in cls.rows}, CHESTS=set(),
                              chest=lambda k: False, free_rupee=lambda k: False)

    def test_sign_and_scrub_catalogues_including_legacy(self):
        self.assertEqual(len(self.rows), 6)
        for signs in range(5):
            for scrubs in range(3):
                for legacy in (True, False):
                    with self.subTest(signs=signs, scrubs=scrubs, legacy=legacy):
                        options = NS(shuffle_signs=NS(value=signs), shuffle_scrubs=NS(value=scrubs))
                        slots = list(self.rules.base_candidates(options, legacy))
                        sign = [split for k, _, _, _, split in slots if self.rows[k][2] == 'Sign']
                        expected = signs != 0 if legacy else signs in (1, 3, 4)
                        self.assertEqual(sign, [signs == (2 if legacy else 4)] if expected else [])
                        count = sum(self.rows[k][2] == 'SCRUB' for k, *_ in slots)
                        self.assertEqual(count, 5 if (scrubs != 0 if legacy else scrubs == 2) else 0)

    def test_fixed_reward_survives_goal_validation(self):
        objective = functions('EntranceRandomizer', ['_entrance_objective_met'])._entrance_objective_met
        for win in (True, False):
            world = NS(player=1, multiworld=NS(has_beaten_game=lambda state, p: win))
            blocked = NS(can_reach=lambda state: False)
            accessible = NS(can_reach=lambda state: True)
            self.assertFalse(objective(world, None, True, [blocked], []))
            self.assertEqual(objective(world, None, True, [accessible], [blocked]), win)
            self.assertEqual(objective(world, None, True, [], [blocked]), win)

    def test_fixed_tokens_without_numeric_addresses(self):
        fixed = functions('EntranceRandomizer', ['_fixed_full_check'],
                          LocationProgressType=NS(EXCLUDED=1))._fixed_full_check
        loc = NS(address=None, locked=True, item=object(), name='LH GS Lab Crate')
        self.assertTrue(fixed(loc, {loc.name: 100}))
        self.assertFalse(fixed(loc, {}))
        loc.address, loc.progress_type = 100, 0
        self.assertTrue(fixed(loc, {}))
        loc.locked, loc.item = False, None
        self.assertFalse(fixed(loc, {}))
        loc.progress_type = 1
        self.assertTrue(fixed(loc, {}))

    def test_ice_arrow_downgrade(self):
        path = WORLD / '_vendor_oot_soh' / 'ItemPool.py'
        branch, = [node for node in ast.walk(ast.parse(path.read_text(encoding='utf8')))
                   if isinstance(node, ast.If) and 'blue_fire_arrows' in ast.unparse(node.test)
                   and 'Items.ICE_ARROW' in ast.unparse(node.body[0])]
        condition = compile(ast.Expression(branch.test), str(path), 'eval')
        for blue in (False, True):
            for stun in (0, 1, 2):
                world = NS(options=NS(blue_fire_arrows=blue, stun_enemy_check=stun))
                self.assertEqual(eval(condition, {'world': world}), not (blue or stun))


if __name__ == '__main__':
    unittest.main()
