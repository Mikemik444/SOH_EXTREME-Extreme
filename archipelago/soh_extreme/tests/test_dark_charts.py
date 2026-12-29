"""Chart placement must work if only one age can reach the vanilla chest."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS
import unittest


class DarkChartTests(unittest.TestCase):
    def test_restricted_map_on_surviving_age(self):
        # Import the actual routine in isolation using a minimal dungeon table.
        source = Path(__file__).resolve().parents[1] / 'DarkWorld.py'
        fn = next(n for n in ast.parse(source.read_text(encoding="utf8")).body
                  if isinstance(n, ast.FunctionDef) and n.name == 'chart_rewards')
        fn.body = [n for n in fn.body if not isinstance(n, ast.ImportFrom)]
        chart = 'Dark World: Ice Cavern Map'
        chest = 'Ice Cavern Map Chest'
        namespace = dict(CHARTS={chart: 87}, PREFIX='Dark World: ', OptionError=ValueError,
                         DarkQuest=NS(NAMES={}, CHECKS={}, QuestLocation=type('Quest', (), {})),
                         map_and_compass_vanilla_mapping={chest: 'Ice Cavern Map'},
                         location_data_table={chest: NS(dungeon_tag='Ice Cavern')})
        exec(compile(ast.Module(body=[fn], type_ignores=[]), str(source), 'exec'), namespace)
        for mode in ('vanilla', 'own_dungeon', 'any_dungeon'):
            for suffix in ('', ' [Child]', ' [Adult]'):
                with self.subTest(mode=mode, suffix=suffix):
                    world = NS(options=NS(maps_and_compasses=NS(current_key=mode),
                                          dark_world_master_quest=NS(value=0)),
                               random=NS(choice=lambda options: options[0]), create_item=str)
                    placed = []
                    slot = NS(name='Dark World: ' + chest + suffix, source=NS(name=chest + suffix),
                              item=None, item_rule=lambda item: True, place_locked_item=placed.append)
                    self.assertEqual(namespace['chart_rewards'](world, [slot]), [])
                    self.assertEqual(placed, [chart])
                    slot.item_rule = lambda item: False
                    with self.assertRaisesRegex(ValueError, 'No legal'):
                        namespace['chart_rewards'](world, [slot])

    def test_mq_mixed_pool_preserves_old_routes(self):
        source = Path(__file__).resolve().parents[1] / 'EntranceRandomizer.py'
        fn = next(n for n in ast.parse(source.read_text(encoding='utf8')).body
                  if isinstance(n, ast.FunctionDef) and n.name == 'mixed_categories')
        enabled = {'bosses', 'dungeons', 'dungeon_doors', 'overworld'}
        ns = dict(enabled_categories=lambda world: enabled.copy())
        exec(compile(ast.Module(body=[fn], type_ignores=[]), str(source), 'exec'), ns)
        world = NS(options=NS(mixed_entrance_pools=NS(value={'all'}), add_dark_world=True,
                              dark_world_master_quest=True), using_ut=False)
        pools = ns['mixed_categories']
        self.assertEqual(pools(world), enabled - {'dungeon_doors', 'bosses'})
        world.options.dark_world_master_quest = False
        self.assertEqual(pools(world), enabled)
        world.options.dark_world_master_quest = True
        world.options.add_dark_world = False
        self.assertEqual(pools(world), enabled)
        world.options.add_dark_world = True
        world.using_ut = True
        world.passthrough = {'entrance_randomizer': {}}
        self.assertEqual(pools(world), enabled)
        for effective in (enabled, enabled - {'dungeon_doors', 'bosses'}):
            world.passthrough['entrance_randomizer']['effective_mixed_categories'] = sorted(effective)
            self.assertEqual(pools(world), effective)

    def test_mq_boss_departure_uses_current_layout_and_age(self):
        source = Path(__file__).resolve().parents[1] / 'DarkQuest.py'
        fn = next(n for n in ast.parse(source.read_text(encoding='utf8')).body
                  if isinstance(n, ast.FunctionDef) and n.name == '_connect_mq_boss_routes')
        fn.body = [n for n in fn.body if not isinstance(n, ast.ImportFrom)]
        er = NS(enabled=lambda w: True, region_name=str)
        ns = dict(er=er, DUNGEONS=['WATER_TEMPLE'], Ages=NS(CHILD=1, ADULT=2, null=0))
        exec(compile(ast.Module(body=[fn], type_ignores=[]), str(source), 'exec'), ns)
        normal = NS(name='Normal approach', access_rule=lambda state: True)
        boss = NS(entrances=[normal])
        exit_edge = NS(connect=lambda target: self.assertIs(target, boss))
        entry = NS(create_exit=lambda name: exit_edge)
        world = NS(player=1, get_region=lambda name: boss if 'BOSS' in name else entry)
        def solve(state, age):
            state._soh_dark_rooms['temporary'] = True
            return {'RR_WATER_TEMPLE_BOSS_ENTRYWAY'} if age == 2 and state.has_switch else set()
        ns['_connect_mq_boss_routes'](world, [NS(reachable=solve)])
        state = NS(_soh_extreme_age={1: 1}, _soh_dark_rooms={'keep': True}, has_switch=True)
        self.assertTrue(normal.access_rule(state))
        self.assertFalse(exit_edge.access_rule(state))
        state._dark_view_owner = world
        self.assertFalse(normal.access_rule(state))
        self.assertFalse(exit_edge.access_rule(state))
        state._soh_extreme_age[1] = 2
        self.assertTrue(exit_edge.access_rule(state))
        state.has_switch = False
        self.assertFalse(exit_edge.access_rule(state))
        self.assertEqual(state._soh_dark_rooms, {'keep': True})
