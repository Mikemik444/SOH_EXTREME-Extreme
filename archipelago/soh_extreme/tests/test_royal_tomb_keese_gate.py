"""Royal Family's Tomb physical Keese-door regression.

This audit intentionally uses the actual source rules without importing AP or
creating a randomizer world, so it can run on developer machines with no
Archipelago installation. A native game build and seeded playthrough are still
required for full end-to-end verification.
"""
from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[3]
VENDOR = (ROOT / 'archipelago/soh_extreme/_vendor_oot_soh/'
          'location_access/overworld/graveyard.py')
NATIVE = ROOT / 'soh/Enhancements/randomizer/location_access/overworld/graveyard.cpp'
ENEMIES = ROOT / 'archipelago/soh_extreme/EnemyDropLocations.py'
DROP_RULES = ROOT / 'archipelago/soh_extreme/EnemyDropRules.py'


def _function(tree, name):
    found = [node for node in tree.body if isinstance(node, ast.FunctionDef)
             and node.name == name]
    if len(found) != 1:
        raise AssertionError(f'Expected exactly one {name}()')
    return found[0]


def _graveyard_check_lambdas():
    tree = ast.parse(VENDOR.read_text(encoding='utf-8'))
    method = _function(tree, 'set_region_rules')
    for call in ast.walk(method):
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                and call.func.id == 'add_locations'):
            continue
        if not (isinstance(call.args[0], ast.Attribute)
                and call.args[0].attr == 'GRAVEYARD_COMPOSERS_GRAVE'):
            continue
        rows = {}
        for entry in call.args[2].elts:
            name, fn = entry.elts
            rows[name.attr] = fn
        return rows
    raise AssertionError('Royal Family tomb location rule list missing')


class RoyalTombKeeseGateTests(unittest.TestCase):
    def test_four_physical_first_room_keese(self):
        if not ENEMIES.exists():
            self.skipTest('Finite enemy catalogue not present in isolated file bundle')
        tree = ast.parse(ENEMIES.read_text(encoding='utf-8'))
        matches = []
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == 'EnemyDropLocationData'):
                continue
            args = node.args
            if (ast.literal_eval(args[2]) == 65 and ast.literal_eval(args[3]) == 0
                    and ast.literal_eval(args[6]) == 19):
                matches.append((ast.literal_eval(args[0]), ast.literal_eval(args[5])))
        self.assertEqual(len(matches), 4)
        self.assertEqual(len({index for _, index in matches}), 4)

    def test_keese_clear_calls_combat_with_four_kills(self):
        tree = ast.parse(VENDOR.read_text(encoding='utf-8'))
        func = _function(tree, 'can_clear_royal_tomb_keese')
        captured = []
        ns = {
            'can_kill_enemy': lambda *a: captured.append(a) or 'COMBAT_OK',
            'Enemies': SimpleNamespace(KEESE='KEESE'),
            'EnemyDistance': SimpleNamespace(CLOSE='CLOSE'),
        }
        exec(compile(ast.fix_missing_locations(ast.Module(body=[func], type_ignores=[])),
                     str(VENDOR), 'exec'), ns)
        self.assertEqual(ns['can_clear_royal_tomb_keese']('BUNDLE'), 'COMBAT_OK')
        self.assertEqual(captured, [('BUNDLE', 'KEESE', 'CLOSE', True, 4)])

    def test_song_and_final_fairy_blocked_without_keese(self):
        checks = _graveyard_check_lambdas()
        required = ('SONG_FROM_ROYAL_FAMILYS_TOMB',
                    'GRAVEYARD_ROYAL_FAMILYS_TOMB_SUNS_SONG_FAIRY',
                    'GRAVEYARD_ROYAL_FAMILYS_TOMB_CHEST')
        self.assertTrue(set(required) <= checks.keys())

        def evaluate(name, keese, projectile=True, jumpslash=True, song=True, fire=True):
            ns = {
                'can_clear_royal_tomb_keese': lambda _: keese,
                'can_use_projectile': lambda _: projectile,
                'can_jump_slash': lambda _: jumpslash,
                'has_fire_source': lambda _: fire,
                'can_use': lambda item, _: song,
                'Items': SimpleNamespace(SUNS_SONG='SUNS_SONG'),
            }
            expression = ast.fix_missing_locations(ast.Expression(body=checks[name]))
            return eval(compile(expression, str(VENDOR), 'eval'), ns)('BUNDLE')

        self.assertFalse(evaluate(required[0], False))
        self.assertFalse(evaluate(required[0], True, projectile=False, jumpslash=False))
        self.assertTrue(evaluate(required[0], True))
        self.assertFalse(evaluate(required[1], False))
        self.assertTrue(evaluate(required[1], True))
        self.assertFalse(evaluate(required[1], True, song=False))
        # First-room torch chest is reachable even when the door is barred.
        self.assertTrue(evaluate(required[2], False))
        self.assertFalse(evaluate(required[2], False, fire=False))

    def test_native_song_and_fairy_gate_and_first_room_chest(self):
        source = NATIVE.read_text(encoding='utf-8')
        expected = {
            'RC_SONG_FROM_ROYAL_FAMILYS_TOMB': True,
            'RC_GRAVEYARD_ROYAL_FAMILYS_TOMB_SUN_FAIRY': True,
            'RC_GRAVEYARD_ROYAL_FAMILYS_TOMB_CHEST': False,
        }
        for check, needs_gate in expected.items():
            rows = [line for line in source.splitlines()
                    if 'LOCATION(' + check + ',' in line]
            self.assertEqual(len(rows), 1, check)
            self.assertEqual('CanKillEnemy(RE_KEESE, ED_CLOSE, true, 4)' in rows[0],
                             needs_gate, check)

    def test_inner_room_enemy_drops_inherit_keese_gate(self):
        source = DROP_RULES.read_text(encoding='utf-8')
        tree = ast.parse(source)
        func = _function(tree, 'enemy_drop_rule')
        target = [n for n in ast.walk(func) if isinstance(n, ast.If)
                  and 'entry.scene_id == 65 and entry.room == 1'
                  in ast.unparse(n.test).replace('0x41', '65')]
        self.assertEqual(len(target), 1)
        code = 'def apply(entry, gates, b):\n' + textwrap.indent(ast.unparse(target[0])+'\n', '    ')
        ns = {
            'can_kill_enemy': lambda *args: ('KeeseGate', args),
            'Enemies': SimpleNamespace(KEESE='KEESE'),
            'EnemyDistance': SimpleNamespace(CLOSE='CLOSE'),
        }
        exec(code, ns)
        for scene, room, should_gate in [(65, 0, False), (65, 1, True),
                                          (65, 2, False), (63, 1, False)]:
            gates = []
            ns['apply'](SimpleNamespace(scene_id=scene, room=room), gates, 'BUNDLE')
            self.assertEqual(bool(gates), should_gate, (scene, room))
            if should_gate:
                self.assertEqual(gates[0],
                                 ('KeeseGate', ('BUNDLE', 'KEESE', 'CLOSE', True, 4)))

    def test_all_three_redead_placements_are_in_inner_room(self):
        if not ENEMIES.exists():
            self.skipTest('Finite enemy catalogue not present in isolated file bundle')
        tree = ast.parse(ENEMIES.read_text(encoding='utf-8'))
        matches = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == 'EnemyDropLocationData':
                args = node.args
                if ast.literal_eval(args[2]) == 65 and ast.literal_eval(args[3]) == 1:
                    matches.append(ast.literal_eval(args[0]))
        self.assertEqual(len(matches), 3)
        self.assertTrue(all('Redead/Gibdo' in name for name in matches))


if __name__ == '__main__':
    unittest.main()
