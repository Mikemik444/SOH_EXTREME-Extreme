"""Exercise production dark view construction with a minimal local event graph."""
import ast
from collections import Counter
import copy
from pathlib import Path
from types import SimpleNamespace as NS
import unittest


def routine(file, name, *, parent=None, **symbols):
    path = Path(__file__).resolve().parents[1] / file
    tree = ast.parse(path.read_text(encoding="utf8"))
    if parent:
        tree = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == parent)
    func = next(n for n in ast.walk(tree)
                if isinstance(n, ast.FunctionDef) and n.name == name)
    func.body = [n for n in func.body if not isinstance(n, ast.ImportFrom)]
    exec(compile(ast.Module(body=[func], type_ignores=[]), str(path), 'exec'), symbols)
    return symbols[name]


class Event:
    def __init__(self, region, item, address=None, owner=1):
        self.parent_region = NS(name=region)
        self.item = NS(name=item, code=None, advancement=True, player=owner)
        self.player = 1
        self.address = address


class Inventory:
    def __init__(self):
        self.prog_items = {1: Counter()}
        self.locations_checked = set()
        self.advancements = set()
        self.rule_builder_cache = {1: {}}
        self.stale = {}
        self._soh_extreme_stale = {}
        self._soh_extreme_age = {}

    def copy(self):
        result = Inventory()
        result.prog_items = copy.deepcopy(self.prog_items)
        result.locations_checked = self.locations_checked.copy()
        result.advancements = self.advancements.copy()
        return result

    def _soh_extreme_invalidate(self, player):
        pass

    def sweep_for_advancements(self, locations):
        for loc in locations:
            if loc in self.advancements or loc in self.locations_checked:
                raise AssertionError("Copied room event was treated as collected")
            if self.prog_items[1]['Poe Sister Soul']:
                self.prog_items[1][loc.item.name] += 1
                self.advancements.add(loc)
                self.locations_checked.add(loc)


class DarkRoomTests(unittest.TestCase):
    def setUp(self):
        self.choose = routine('DarkWorld.py', '_room_events', DarkQuest=NS(TITLES=('Forest Temple',)))
        self.mirror = routine('DarkQuest.py', 'dark_state', split_inventory=lambda world: True,
                              SOULS=['Poe Sister Soul', 'Like Like Soul'], QUEST=[], NOTES=[], EFFECTS=[],
                              PREFIX='Dark World: ', SMALL={}, BOSS={}, NORMAL_FLAGS={},
                              Items=NS(SKELETON_KEY='Skeleton Key'), Ages=NS(null=0),
                              OVERWORLD_LOCKS=('Windmill Key', 'Treasure Game Key Ring'))
        self.event = Event('Forest Temple Green Poe Room', 'Defeated Amy')

    def test_skeleton_key_only_supplies_overworld_locks_in_dark_view(self):
        state = Inventory()
        world = NS(player=1)
        state.prog_items[1]['Skeleton Key'] = 1
        view = self.mirror(world, state)
        self.assertEqual(view.prog_items[1]['Windmill Key'], 1)
        self.assertEqual(view.prog_items[1]['Treasure Game Key Ring'], 1)
        self.assertFalse(view.prog_items[1]['Skeleton Key'])
        self.assertFalse(view.prog_items[1]['Forest Temple Key Ring'])
        self.assertEqual(state.prog_items[1], Counter({'Skeleton Key':1}))
        self.assertFalse(self.mirror(world, Inventory()).prog_items[1]['Windmill Key'])

    def test_local_silver_receipts_and_legacy_counts(self):
        group = 'Shadow Silver: Spikes'
        state = Inventory()
        state.prog_items[1][group] = 5
        state.prog_items[1]['Dark World: ' + group] = 2
        old = self.mirror(NS(player=1), state)
        self.assertEqual(old.prog_items[1][group], 5)
        view = self.mirror(NS(player=1, _dark_silver_groups={group: 10}), state.copy())
        self.assertEqual(view.prog_items[1][group], 2)
        self.assertEqual(state.prog_items[1][group], 5)

    def test_mq_waterfall_wonders_need_raised_blocks_only_from_below(self):
        import runpy
        graph = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'QuestGraph.py'))['GRAPH']
        water = 'RR_WATER_TEMPLE_MQ_'
        lower, upper = water + 'WATERFALL', water + 'WATERFALL_TOP'
        flags = set()
        usable = {'RG_LONGSHOT'}
        rule = routine('DarkQuest.py', 'water_route', WATER=water, shuffled=True,
                       owned=flags.__contains__, test=lambda cond: cond[1] in usable)
        targets = [row for row in graph[lower][1] if row[0] == 'L']
        self.assertEqual(len(targets), 6)
        for kind, name, cond in targets:
            self.assertEqual(cond, ('CanUse', 'RG_LONGSHOT'))
            flags.clear()
            self.assertFalse(rule(lower, kind, name, cond))
            flags.add(62)
            self.assertTrue(rule(lower, kind, name, cond))
            usable.clear()
            self.assertFalse(rule(lower, kind, name, cond))
            usable.add('RG_LONGSHOT')
            flags.clear()
            top = (kind, name, ('CanUse', 'RG_HOOKSHOT'))
            self.assertIn(top, graph[upper][1])
            self.assertIsNone(rule(upper, *top))
        self.assertIsNone(rule(lower, 'E', water+'OUTSIDE_WATERFALL', True))

    def test_layout_only_actions_never_cross_worlds(self):
        action = Event('Forest Temple', 'EXTREME Native Action: light')
        world = NS(player=1, _dark_room_events=(), _dark_reset_events=(action,))
        state = Inventory()
        state.prog_items[1][action.item.name] = 1
        state.locations_checked.add(action)
        state.advancements.add(action)
        view = self.mirror(world, state)
        self.assertNotIn(action, view.locations_checked)
        self.assertNotIn(action, view.advancements)
        self.assertNotIn(action.item.name, view.prog_items[1])
        self.assertEqual(state.prog_items[1][action.item.name], 1)

    def test_castle_only_uses_matching_switches_and_small_keys(self):
        flag = "Unlocked Switch: Ganon's Castle Room 2"
        mirror = routine('DarkQuest.py', 'dark_state', split_inventory=lambda w: True,
                         SOULS=['Scrub Soul'], QUEST=[], NOTES=[], EFFECTS=[],
                         PREFIX='Dark World: ', SMALL={}, BOSS={}, NORMAL_FLAGS={flag: 1},
                         SWITCH_SCENES={flag: 13}, CASTLE_KEY='Dark Key',
                         Items=NS(SKELETON_KEY='Skeleton Key', GANONS_CASTLE_SMALL_KEY='Key',
                                  GANONS_CASTLE_KEY_RING='Ring'), Ages=NS(null=0))
        for split in (False, True):
            for suffix in ('', ' [Child]', ' [Adult]'):
                world = NS(player=1, _dark_castle_progress=split)
                state = Inventory()
                state.prog_items[1].update(['Bow', 'Scrub Soul', 'Key', 'Key', 'Ring', flag+suffix])
                view = mirror(world, state)
                self.assertEqual(view.prog_items[1][flag+suffix], int(not split))
                self.assertEqual(view.prog_items[1]['Key'], 0 if split else 2)
                self.assertEqual(view.prog_items[1]['Ring'], int(not split))
                self.assertTrue(view.prog_items[1]['Bow'])
                self.assertFalse(view.prog_items[1]['Scrub Soul'])
                state.prog_items[1].clear()
                state.prog_items[1].update(['Dark World: Scrub Soul', 'Dark Key', 'Dark World: '+flag+suffix])
                state._dark_revision = 1
                view = mirror(world, state)
                self.assertEqual(view.prog_items[1][flag+suffix], int(split))
                self.assertEqual(view.prog_items[1]['Key'], int(split))
                self.assertTrue(view.prog_items[1]['Scrub Soul'])

    def test_mq_jabu_return_uses_only_dark_soul_and_shared_slingshot(self):
        path = (2, 7, 1)
        clear = routine('DarkQuest.py', '_can_clear', _CLEAR_EXITS={path: ('LIKE_LIKE',)})
        for light in (False, True):
            for dark in (False, True):
                for sling in (False, True):
                    state = Inventory()
                    state.prog_items[1].update({'Like Like Soul': int(light),
                                                'Dark World: Like Like Soul': int(dark),
                                                'Progressive Slingshot': int(sling)})
                    counts = self.mirror(NS(player=1), state).prog_items[1]
                    tests = {('CanKillEnemy', 'RE_LIKE_LIKE'): counts['Like Like Soul'],
                             ('CanUse', 'RG_FAIRY_SLINGSHOT'): counts['Progressive Slingshot']}
                    self.assertEqual(clear(path, tests.__getitem__), dark and sling)
                    self.assertEqual(state.prog_items[1]['Like Like Soul'], light)

    def test_spirit_mq_child_ledge_checks_hookshot_usability(self):
        source = 'RR_SPIRIT_TEMPLE_MQ_STATUE_ROOM_CHILD'
        target = 'RR_SPIRIT_TEMPLE_MQ_STATUE_ROOM_ADULT'
        for usable in (False, True):
            atoms = {('CanUse', 'RG_HOOKSHOT'): usable}
            allowed = routine('DarkQuest.py', 'allowed', parent='_route_rules', self=NS(d=6), shuffled=False,
                              ROOM_IDS={}, _CLEAR_ROUTES={}, test=atoms.__getitem__)
            self.assertEqual(allowed(source, 'E', target, ('&&', ('IsAdult',), ('CanUse', 'RG_HOOKSHOT'))), usable)

    def test_mq_directional_room_clears(self):
        import runpy
        base = Path(__file__).resolve().parents[1]
        physical = runpy.run_path(str(base / 'MQPhysical.py'))
        tree = ast.parse((base / 'DarkQuest.py').read_text(encoding='utf8'))
        exits = ast.literal_eval(next(n.value for n in tree.body if isinstance(n, ast.Assign)
                                      and getattr(n.targets[0], 'id', '') == '_CLEAR_EXITS'))
        clear = routine('DarkQuest.py', '_can_clear', _CLEAR_EXITS=exits)
        doors = {(scene, index): (a, b, kind, flag)
                 for scene, index, a, b, _, x, z, kind, flag, *_ in physical['DOOR_SIDES']}
        self.assertEqual((7, 11, 2, 1), doors[2, 7])
        self.assertNotIn((2, 7, 0), exits)
        jabu = (2, 7, 1)
        needs = {('CanUse', 'RG_FAIRY_SLINGSHOT'), ('CanKillEnemy', 'RE_LIKE_LIKE')}
        self.assertTrue(clear(jabu, needs.__contains__))
        for missing in needs:
            self.assertFalse(clear(jabu, (needs - {missing}).__contains__))
        for key, enemies in exits.items():
            scene, index, side = key
            a, b, kind, flag = doors[scene, index]
            self.assertIn((kind, side), {(1, 1), (7, 0), (2, 1)})
            self.assertTrue(clear(key, lambda atom: True))
            for enemy in enemies:
                missing = (('FlyingTileSoul',) if enemy == 'FLYING_FLOOR_TILE'
                           else ('CanKillEnemy', 'RE_' + enemy))
                self.assertFalse(clear(key, lambda atom: atom != missing), (key, enemy))

    def test_event_scope(self):
        castle = "EXTREME Enemy Route: Ganon's Castle Light Trial Boulder Room"
        action = Event(castle, 'EXTREME Native Action: a')
        rooms = [self.event, action, Event(castle, 'EXTREME Native Event: LOGIC_LIGHT_TRIAL_CLEAR'),
                 Event('Forest Temple', 'Gold Skulltula Token'), Event('Forest Temple', 'Can Access Fairies'),
                 Event('Forest Temple', 'Network location', 77), Event('Forest Temple', 'Foreign', owner=2)]
        self.assertEqual(list(self.choose(rooms, False)), [self.event, action])
        self.assertEqual(list(self.choose(rooms, True)), [action])

    def test_recompute_both_ways_and_restore(self):
        world = NS(player=1, _dark_room_events=[self.event])
        for normal in (False, True):
            state = Inventory()
            if normal:
                state.prog_items[1]['Poe Sister Soul'] = 1
                state.sweep_for_advancements([self.event])
            for revision, dark in enumerate((False, True, False)):
                state._dark_revision = revision
                state.prog_items[1]['Dark World: Poe Sister Soul'] = int(dark)
                view = self.mirror(world, state)
                self.assertIs(self.mirror(world, state), view)
                self.assertEqual(view.prog_items[1]['Defeated Amy'], int(dark))
                self.assertEqual(state.prog_items[1]['Defeated Amy'], int(normal))
                self.assertEqual(self.event in state.advancements, normal)
                self.assertEqual(self.event in view.advancements, dark)

    def test_overworld_progress_is_local_in_both_layouts(self):
        local = [Event('Overworld', name) for name in (
            'Deliver Letter', 'King Zora Thawed', 'Wake Up Talon As Adult', 'Rescued All Carpenters',
            'KF Bean Planted', 'TH Double Cell Carpenter Freed', 'HC OGC Rainbow Bridge Built',
            'Showed Mido the Sword and Shield', 'Sold Spooky Mask', 'Can Borrow Bunny Hood')]
        shared = [Event('Overworld', name) for name in (
            'Master Sword', 'Game Completed', 'Time Travel', 'Buy Deku Shield',
            'Gold Skulltula Token', 'Can Access Fish')]
        other = [Event('Overworld', 'KF Bean Planted', 77), Event('Overworld', 'Drain Well', owner=2)]
        for mq in (False, True):
            self.assertEqual(list(self.choose(local + shared + other, mq)), local)

    def test_local_shop_is_an_alternative_without_duplicating_shared_supplies(self):
        source = Event('Kokiri Forest', 'Buy Deku Shield')
        world = NS(player=1, _dark_room_events=(self.event,),
                   _dark_shared_sources=(('Buy Deku Shield', (source,)),))
        for light, dark in ((False, False), (False, True), (True, False), (True, True)):
            state = Inventory()
            state.prog_items[1]['Dark World: Poe Sister Soul'] = int(dark)
            if light:
                state.prog_items[1]['Buy Deku Shield'] = 1
                state.advancements.add(source)
            view = self.mirror(world, state)
            self.assertEqual(view.prog_items[1]['Buy Deku Shield'], int(light or dark))
            self.assertEqual(state.prog_items[1]['Buy Deku Shield'], int(light))

    def test_cached_events_reused_only_on_generation_branches(self):
        world = NS(player=1, _dark_room_events=(self.event,), using_ut=False)
        class GrowingInventory(Inventory):
            def copy(self):
                result = super().copy()
                sweep = result.sweep_for_advancements
                result.sweep_for_advancements = lambda locations: sweep(
                    loc for loc in locations if loc not in result.advancements)
                return result

        state = GrowingInventory()
        state._soh_dark_progress = {}
        state._soh_extreme_has_slotlock = False
        state.allow_partial_entrances = False
        state.prog_items[1]['Dark World: Poe Sister Soul'] = 1
        self.mirror(world, state)
        self.assertEqual(state._soh_dark_progress[1][1], (self.event,))
        state._dark_revision = 1
        # A warm event must not be counted twice on the next inventory gain.
        state.prog_items[1]['Bow'] = 1
        self.assertEqual(self.mirror(world, state).prog_items[1]['Defeated Amy'], 1)
        state._dark_revision = 2
        state.prog_items[1].clear()
        world.using_ut = True
        self.assertEqual(self.mirror(world, state).prog_items[1]['Defeated Amy'], 0)

    def test_return_requires_unlocked_world_and_a_dark_source(self):
        world = NS(player=1)
        dark_supplies = set()
        visits = []
        def view(owner, original):
            visits.append(owner)
            return NS(has=lambda name, player: name in dark_supplies and player == 1)

        available = routine('DarkWorld.py', '_shared_supply_available',
                            DarkQuest=NS(dark_state=view), Items=NS(LIGHT_MEDALLION='Light Medallion'))
        normal = set()
        state = NS(has=lambda name, player: name in normal and player == 1)
        fish = 'Can Access Fish'
        self.assertFalse(available(world, state, fish))
        self.assertEqual(visits, [])
        normal.add('Light Medallion')
        self.assertFalse(available(world, state, fish))
        dark_supplies.add(fish)
        self.assertTrue(available(world, state, fish))
        self.assertFalse(available(world, state, 'Can Access Blue Fire'))
        normal.add(fish)
        self.assertTrue(available(world, state, fish))
        normal.remove('Light Medallion')
        self.assertTrue(available(world, state, fish))
        normal.add('Light Medallion')
        normal.remove(fish)
        state._dark_view_owner = world
        self.assertFalse(available(world, state, fish))
        self.assertEqual(len(visits), 3)
