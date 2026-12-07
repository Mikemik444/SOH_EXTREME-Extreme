"""Regressions for the actual Lower Lizalfos false-positive in AP tracker.

These are source and catalog tests, not a live SOH gameplay test.  The
critical invariant is that no late set_rules() overlay replaces the
physical switch-shutter entrance predicate assembled in connect_regions().
"""
from __future__ import annotations

import ast
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT.parents[1]/'soh/Enhancements/randomizer/location_access/dungeons/dodongos_cavern.cpp'


class DodongosSwitchEntranceRegression(unittest.TestCase):
    def test_no_final_rule_replacement_of_lower_lizalfos_gate(self):
        source = (ROOT/'__init__.py').read_text(encoding='utf-8')
        tree = ast.parse(source)
        for call in (node for node in ast.walk(tree) if isinstance(node, ast.Call)):
            if (isinstance(call.func, ast.Attribute) and call.func.attr == 'set_rule'
                    and isinstance(call.func.value, ast.Name)
                    and call.func.value.id == 'self'):
                expr = ast.get_source_segment(source, call) or ''
                self.assertNotIn('DODONGOS_CAVERN_NEAR_LOWER_LIZALFOS', expr)
        self.assertNotIn('"DODONGOS CAVERN SE CORRIDOR"', source)
        self.assertIn('physically cataloged Room 1 Flag 54', source)

    def test_physical_entrance_is_flag_gated_and_only_one_direction(self):
        from importlib.util import spec_from_file_location, module_from_spec
        import sys, types
        name = '_soh_dodongos_switch_fixture'
        pkg = types.ModuleType(name)
        pkg.__path__ = [str(ROOT)]
        pkg.__spec__ = spec_from_file_location(name, ROOT/'__init__.py', submodule_search_locations=[str(ROOT)])
        sys.modules[name] = pkg
        try:
            spec = spec_from_file_location(name+'.SwitchDoors', ROOT/'SwitchDoors.py')
            module = module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
            incoming = module.item_for_pair('RR_DODONGOS_CAVERN_SE_CORRIDOR',
                                            'RR_DODONGOS_CAVERN_NEAR_LOWER_LIZALFOS')
            outgoing = module.item_for_pair('RR_DODONGOS_CAVERN_NEAR_LOWER_LIZALFOS',
                                            'RR_DODONGOS_CAVERN_SE_CORRIDOR')
            self.assertEqual(incoming, "Unlocked Switch: Dodongo's Cavern Room 1 (Flag 54)")
            self.assertIsNone(outgoing)
        finally:
            for key in list(sys.modules):
                if key == name or key.startswith(name+'.'):
                    sys.modules.pop(key, None)

    def test_live_shared_entrance_builder_rejects_uncollected_switch_effect(self):
        # Compile the actual connect_regions implementation, replacing only its
        # relative import with the already loaded catalog helper. This tests
        # the executable predicate instead of matching source text alone.
        from importlib.util import spec_from_file_location, module_from_spec
        import sys, types
        name = '_soh_dodongos_gate_behavior'
        package = types.ModuleType(name)
        package.__path__ = [str(ROOT)]
        package.__spec__ = spec_from_file_location(name, ROOT/'__init__.py', submodule_search_locations=[str(ROOT)])
        sys.modules[name] = package
        try:
            spec = spec_from_file_location(name+'.SwitchDoors', ROOT/'SwitchDoors.py')
            module = module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)

            class Rule:
                def __init__(self, fn): self.fn = fn
                def __call__(self, inventory): return self.fn(inventory)
                def __and__(self, other): return Rule(lambda inventory: self(inventory) and other(inventory))
                def __iand__(self, other): return self & other
            def Has(name): return Rule(lambda inventory: name in inventory)
            class Opt:
                def __init__(self, value): self.value = value
            class World:
                def __init__(self, shuffled):
                    self.options = types.SimpleNamespace(true_no_logic=False, switch_flag_item=Opt(shuffled))
                    self.edges = {}
                def get_region(self, region): return region
                def create_entrance(self, source, dest, rule): self.edges[(source, dest)] = rule
            source = (ROOT/'_vendor_oot_soh/LogicHelpers.py').read_text('utf-8')
            tree = ast.parse(source)
            definition = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                              and node.name == 'connect_regions')
            definition.returns = None
            for arg in definition.args.args: arg.annotation = None
            script = ast.unparse(definition).replace('from ..SwitchDoors import item_for_pair',
                                                       'item_for_pair = catalog_item_for_pair')
            namespace = {
                'Rule':Rule, 'Has':Has, 'True_':lambda:Rule(lambda inv:True),
                'catalog_item_for_pair':module.item_for_pair,
            }
            exec(script, namespace)
            builder = namespace['connect_regions']
            src = 'RR_DODONGOS_CAVERN_SE_CORRIDOR'
            dst = 'RR_DODONGOS_CAVERN_NEAR_LOWER_LIZALFOS'
            switch = "Unlocked Switch: Dodongo's Cavern Room 1 (Flag 54)"
            for shuffled in (True, False):
                world = World(shuffled)
                builder(src, world, [(dst, lambda bundle: Has('Grab / Power Bracelet'))])
                builder(dst, world, [(src, lambda bundle: Rule(lambda inv: True))])
                barred = world.edges[(src,dst)]
                return_rule = world.edges[(dst,src)]
                self.assertFalse(barred(set()))
                self.assertEqual(barred({'Grab / Power Bracelet'}), not shuffled)
                self.assertFalse(barred({switch}))
                self.assertTrue(barred({'Grab / Power Bracelet',switch}))
                self.assertTrue(return_rule(set()))
                # Exercise every catalogued switch-barred shutter through
                # the same executable connect_regions function. No gate may
                # be bypassed by its source region merely being reachable.
                import json as _json
                all_rows = _json.loads((ROOT/'EntranceCatalog.json').read_text('utf-8'))
                all_fronts = [row for row in all_rows
                    if row.get('door',-1)>=0 and row.get('actor')==46
                    and row.get('side')==1 and ((row.get('params',0)>>6)&15)==2
                    and module.item_for_endpoint(row)]
                self.assertEqual(len(all_fronts),23)
                for row in all_fronts:
                    door_src, door_dst = row['source'], row['target']
                    if (door_src,door_dst) == (src,dst): continue
                    door_world = World(shuffled)
                    builder(door_src,door_world,[(door_dst,lambda bundle: Has('Physical Access'))])
                    predicate = door_world.edges[(door_src,door_dst)]
                    needed = module.item_for_endpoint(row)
                    self.assertFalse(predicate(set()))
                    self.assertEqual(predicate({'Physical Access'}),not shuffled,needed)
                    self.assertFalse(predicate({needed}))
                    self.assertTrue(predicate({'Physical Access',needed}))
        finally:
            for key in list(sys.modules):
                if key == name or key.startswith(name+'.'):
                    sys.modules.pop(key, None)

    def test_stock_and_native_graph_keep_grab_and_switch_separate(self):
        stock = (ROOT/'_vendor_oot_soh/location_access/dungeons/dodongos_cavern.py').read_text('utf-8')
        helper = (ROOT/'_vendor_oot_soh/LogicHelpers.py').read_text('utf-8')
        self.assertIn('(Regions.DODONGOS_CAVERN_NEAR_LOWER_LIZALFOS, lambda bundle: can_grab(bundle))', stock)
        self.assertIn('shutter_item = item_for_pair(parent_region, region[0])', helper)
        self.assertIn('regionRule &= Has(shutter_item)', helper)
        native = NATIVE.read_text('utf-8')
        self.assertIn('logic->HasItem(RG_POWER_BRACELET)) && Archipelago_ShouldAllowSwitchFlag(1, 54)', native)
        graph = json.loads((ROOT/'EnemyRoomGraph.json').read_text('utf-8'))
        se = graph['RR_DODONGOS_CAVERN_SE_CORRIDOR']
        matches = [edge for edge in se['exits'] if edge['target']=='RR_DODONGOS_CAVERN_NEAR_LOWER_LIZALFOS']
        self.assertEqual(len(matches), 1)
        self.assertIn('RG_POWER_BRACELET', matches[0]['condition'])
        room = (ROOT/'EnemyRoomLogic.py').read_text('utf-8')
        self.assertIn("item_for_pair(source, edge['target'])", room)

if __name__ == '__main__': unittest.main()
