"""New feature contracts. Standalone tests also check native receipt/flag parity."""
import ast
import importlib.util
import re
import sys
import types
import unittest
from enum import IntEnum, IntFlag
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

WORLD = Path(__file__).resolve().parents[1]
ROOT = WORLD.parents[1]
NATIVE = ROOT / 'soh/Enhancements/randomizer'
CLIENT = ROOT / 'soh/Network/Archipelago/ArchipelagoClient.cpp'

class RockSoulTests(unittest.TestCase):
    def test_region_ids_receipt_order_and_mode(self):
        ro = (WORLD / 'RegionalObjectSouls.py').read_text('utf8')
        ap = (WORLD / '__init__.py').read_text('utf8')
        cpp = CLIENT.read_text('utf8')
        flags = (NATIVE / 'randomizerEnums/RandomizerInf.h').read_text('utf8')
        self.assertIn('"Rock Soul": 9503500', ro)
        self.assertIn('("Rock Soul", 9503500)', ap)
        self.assertIn('active_object_souls("Rock Soul", o.shuffle_rock_soul.value)', ap)
        self.assertIn('object_soul_for_location("Rock Soul", o.shuffle_rock_soul.value', ap)
        self.assertIn('AP_ITEM_ROCK_REGION_BASE = 9503500', cpp)
        self.assertIn('{AP_ITEM_ROCK_REGION_BASE, RAND_INF_ROCK_SOUL_REGION_0}', cpp)
        for i in range(32):
            self.assertEqual(flags.count(f'RANDO_ENUM_ITEM(RAND_INF_ROCK_SOUL_REGION_{i})'), 1)
        self.assertLess(flags.index('RAND_INF_ROCK_SOUL_REGION_31'),flags.index('RANDO_ENUM_ITEM(RAND_INF_MAX)'))
        self.assertLess(flags.index('RANDO_ENUM_ITEM(RAND_INF_MAX)'),flags.index('RANDO_ENUM_END(RandomizerInf)'))

    def test_native_rock_logic_has_separate_global_and_region_guards(self):
        native = (NATIVE / 'MegaSouls.cpp').read_text('utf8')
        logic = (NATIVE / 'logic.cpp').read_text('utf8')
        rock_actor = (NATIVE / 'ShuffleRocks.cpp').read_text('utf8')
        self.assertIn('MegaSoul_CanUseRockAtActor(const Actor* actor)',native)
        self.assertIn('RAND_INF_ROCK_SOUL_REGION_0',native)
        self.assertIn('Get() == 1 && !HasItem(RG_ROCK_SOUL)',logic)
        self.assertEqual(rock_actor.count('if (MegaSoul_ShouldHideActor(thisx)) return;'), 3)
        self.assertIn('if (MegaSoul_CanInteractWithActor(rockActor))', rock_actor)
        for actor in ('En_Ishi', 'Obj_Bombiwa', 'Obj_Hamishi'):
            path = ROOT / 'src/overlays/actors' / f'ovl_{actor}' / f'z_{actor.lower()}.c'
            source = path.read_text('utf8')
            self.assertNotRegex(source, r'Flags_GetRandomizerInf\(RAND_INF_\w*?(?:ROCK|BOULDER)_SOUL\)')
            gate = source.split('if (!MegaSoul_CanInteractWithActor(&this->actor)) {', 1)[1]
            locked, unlocked = gate.split('    }', 1)
            self.assertIn('return;', locked)
            self.assertNotIn('CollisionCheck_SetOC', locked)
            self.assertIn('CollisionCheck_SetOC', unlocked)
            if actor == 'En_Ishi':
                self.assertIn('Actor_OfferGetItem', unlocked)
        self.assertIn('LogicHasRockSoul(RandomizerCheckArea area)',(NATIVE/'location_access.h').read_text('utf8'))
        for source in (NATIVE / 'location_access/overworld').glob('*.cpp'):
            txt = source.read_text('utf8')
            self.assertNotRegex(txt, r'LogicHasRockSoul\(RCAREA_\w+\)\) && LogicHasRockSoul')
            self.assertNotRegex(txt,r'CanOpenBombGrotto\(\) && LogicHasRockSoul')

    def test_rock_area_pool_is_filtered(self):
        script=(WORLD/'RegionalObjectSouls.py').read_text('utf8')
        names=ast.literal_eval(next(node.value for node in ast.parse(script).body if isinstance(node,ast.Assign)
                               and any(isinstance(t,ast.Name) and t.id=='AREA_NAMES' for t in node.targets)))
        # Rock Souls cannot appear in all 32 regions when some lack small rocks.
        calls = re.findall(r'\("([^"]+)",',script)
        self.assertEqual(len(names),32)
        self.assertIn('rock_soul_areas() if kind == "Rock Soul"',script)

class ChestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Load the real AgeChests.py using shims for Archipelago's unavailable
        # runtime. This exercises actual option/filter/rule code, not a copy.
        phys = {}
        exec((WORLD/'PhysicalChestTypes.py').read_text('utf8'),phys)
        cls.phys = {id:type for id,type in phys['CHEST_TYPES_BY_AP_ID'].items() if 0<id<1000 and id !=47}
        records={}
        for line in (WORLD/'_vendor_oot_soh/Locations.py').read_text('utf8').splitlines():
            if 'SohLocData(' not in line: continue
            m=re.search(r'Locations\.(\w+):\s+SohLocData\((\d+)',line)
            if m and int(m.group(2)) in cls.phys:
                records[m.group(1)] = SimpleNamespace(loc_id=int(m.group(2)),
                         dungeon_tag=True if 'DungeonLocations.' in line else None)
        # Source table keys are user-visible names but actual content of the
        # mapping is what the option filtering uses.
        cls.record_names={f'Chest {id}':data for name,data in records.items() for id in (data.loc_id,)}

        mods={}
        def mod(name):
            obj=types.ModuleType(name); obj.__path__=[];mods[name]=obj;return obj
        parent=mod('soh_age_chest_test'); vendor=mod('soh_age_chest_test._vendor_oot_soh')
        b=mod('BaseClasses')
        class ItemClassification(IntFlag):
            filler=0; progression=1; useful=2
        b.ItemClassification=ItemClassification;b.CollectionState=object
        options=mod('Options'); options.OptionError=RuntimeError
        enum=mod('soh_age_chest_test._vendor_oot_soh.Enums')
        class Ages(IntEnum): CHILD=0;ADULT=1
        enum.Ages=Ages; cls.Ages=Ages
        locs=mod('soh_age_chest_test._vendor_oot_soh.Locations')
        locs.SohLocation=object;locs.LocTag=object;locs.location_data_table=cls.record_names
        physical=mod('soh_age_chest_test.PhysicalChestTypes')
        physical.CHEST_TYPES_BY_AP_ID=phys['CHEST_TYPES_BY_AP_ID']
        transition=mod('soh_age_chest_test.SceneTransitions')
        class AgeLocation:
            def __init__(self,player,name,address,parent,age):
                self.player=player;self.name=name;self.address=address
                self.parent_region=parent;self.age=age;self.access_rule=lambda state: True
            def can_reach_as_age(self,state,age):
                return age==self.age and self.access_rule(state)
        transition.AgeDependentTransitionLocation=AgeLocation
        cls._modules=mods
        with patch.dict(sys.modules,mods):
            spec=importlib.util.spec_from_file_location('soh_age_chest_test.AgeChests',WORLD/'AgeChests.py')
            active=importlib.util.module_from_spec(spec);sys.modules[spec.name]=active
            spec.loader.exec_module(active)
            cls.age=active

    def make_world(self,mode=2,using_ut=False):
        world=SimpleNamespace()
        world.options=SimpleNamespace(age_dependent_chests=SimpleNamespace(value=mode))
        world.using_ut=using_ut;world.passthrough={};world.player=1
        world.region=SimpleNamespace(locations=[])
        class Normal:
            def __init__(self,world,name,base):
                self.name=name;self.address=base;self.player=world.player
                self.parent_region=world.region
                self.access_rule=lambda state: True;self.item=None
            def can_reach_as_age(self,state,age): return self.access_rule(state)
            def can_reach(self,state):return any(self.can_reach_as_age(state,age) for age in (0,1))
        world.basics={key:Normal(world,key,data.loc_id) for key,data in self.record_names.items()}
        world.region.locations=list(world.basics.values())
        world.multiworld=SimpleNamespace(get_locations=lambda player: world.region.locations)
        return world

    def test_age_interaction_modes_and_manifest(self):
        # The standalone suite runs without an AP install. Supply just the
        # catalogues so the production selection and manifest code runs here.
        package = 'soh_age_chest_test'
        stub = SimpleNamespace
        catalog = [
            stub(name='Rock', address=9700011, family='rock', rc='RC_TEST_ROCK'),
            stub(name='Read', address=9700250, family='sign', rc='RC_TEST_SIGN'),
            stub(name='Wonder', address=9700029, family='wonder', rc='RC_WONDER'),
            stub(name='Royal', address=9700254, family='sign', rc='RC_GY_ROYAL_TOMB_GRAVE'),
            stub(name='Boulder', address=9700100, family='boulder', rc='RC_TEST_BOULDER'),
        ]
        modules = dict(self._modules)
        modules[package + '.ForkLocations'] = stub(FORK_LOCATIONS=catalog, BREAKABLE_SIGNS=[stub(name="Cut", address=12700001, family="break_sign")], RETIRED_FORK_LOCATION_IDS=set())
        modules[package + '.GrassSoulCatalog'] = stub(GRASS_BY_AP_ID={2036: (0, 12)})
        modules[package + '._vendor_oot_soh.Locations'] = stub(location_data_table={'Patch': stub(loc_id=2036)},
                                                   freestanding_overworld_location_table={'Green Rupee': stub(loc_id=1588)},
                                                   freestanding_dungeon_location_table={'Heart': stub(loc_id=1690)},
                                                   pots_overworld_location_table={'Pot': stub(loc_id=794)},
                                                   pots_dungeon_location_table={},
                                                   crates_overworld_location_table={'Crate': stub(loc_id=1411)},
                                                   crates_dungeon_location_table={}, no_logic_crates_location_table={},
                                                   fairies_fountain_location_table={"Fountain": stub(loc_id=1788)})
        modules[package + '.PhysicalChecks'] = stub(AGE_OBJECTS={})
        modules[package + '.GossipRead'] = stub(NAME_TO_ID={"Stone": 9780000})
        modules[package + '.InteractionLocations'] = stub(CHECKS=[
            stub(category="switch", name="Plate", id=9760000, opposite_name="Off", opposite_id=9761000),
            stub(category="song", name="Song", id=9770000)])
        modules[package + '.NpcSpeech'] = stub(NAME_TO_ID={'Talk': 10000000, 'Unavailable': 10000096},
                                                NEW_SEED_EXCLUSIONS={10000096})
        with patch.dict(sys.modules, modules):
            spec = importlib.util.spec_from_file_location(package + '.AgeInteractions', WORLD / 'AgeInteractions.py')
            ai = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(ai)
        self.assertEqual(ai.NAME_TO_ID, {'Patch [Adult]': 70002036, 'Rock [Adult]': 79700011,
                                         'Read [Adult]': 79700250, 'Talk [Adult]': 80000000,
                                         'Cut [Adult]': 82700001, 'Fountain [Adult]': 70001788,
                                         'Stone [Adult]': 79780000, 'Plate [Adult]': 79760000,
                                         'Off [Adult]': 79761000, 'Pot [Adult]': 70000794, 'Crate [Adult]': 70001411,
                                         'Wonder [Adult]': 79700029, 'Green Rupee [Adult]': 70001588})
        keys = ['shuffle_grass', 'shuffle_rocks', 'shuffle_signs', 'npc_speech_sanity',
                'breakable_sign_checks', 'shuffle_fountain_fairies', 'gossip_stone_read_checks', 'switch_sends_check',
                'shuffle_pots', 'shuffle_crates', 'shuffle_freestanding_items', 'shuffle_wonder_items']
        for mask in range(1 << len(keys)):
            opts = {key: stub(current_key='age_dependent' if mask & (1 << i) else 'true')
                    for i, key in enumerate(keys)}
            opts.update(stun_enemy_check=stub(value=0), age_dependent_shops=stub(value=0))
            actual = {name for name, address in ai.eligible(stub(options=stub(**opts)))}
            expected = {name for i, name in enumerate(('Patch', 'Rock', 'Read', 'Talk', 'Cut', 'Fountain',
                                                        'Stone', 'Plate', 'Pot', 'Crate', 'Green Rupee', 'Wonder')) if mask & (1 << i)}
            if 'Plate' in expected:
                expected.add('Off')
            self.assertEqual(actual, expected)
        world = stub(using_ut=True, passthrough={'extreme_active_locations': [80000000]})
        self.assertTrue(ai.include_source(world, 10000000))
        self.assertFalse(ai.include_source(world, 2036))

    def test_interaction_inherits_final_gates_and_adult_only_route(self):
        world = self.make_world(0, using_ut=True)
        base = next(iter(world.basics.values()))
        base.address, base.name = 2036, 'Patch'
        world._age_interaction_records = self.age._create_pairs(world, [('Patch', 2036)], 70_000_000)
        child, adult = world._age_interaction_records[0]
        world.region.locations.remove(base)
        base.parent_region = SimpleNamespace(locations=[base])
        base.access_rule = lambda items: 'Climb' in items and 'Grass Soul' in items
        self.age.install_rules(world)
        self.assertIs(adult.parent_region, base.parent_region)
        self.assertEqual(world._age_child_slots, {2036})
        for check, allowed, forbidden in [(child, self.Ages.CHILD, self.Ages.ADULT),
                                          (adult, self.Ages.ADULT, self.Ages.CHILD)]:
            self.assertFalse(check.can_reach_as_age({'Grass Soul'}, allowed))
            self.assertFalse(check.can_reach_as_age({'Climb'}, allowed))
            self.assertTrue(check.can_reach_as_age({'Climb', 'Grass Soul'}, allowed))
            self.assertFalse(check.can_reach_as_age({'Climb', 'Grass Soul'}, forbidden))
        world.passthrough['extreme_active_locations'] = [70002036]
        self.age.finalize_ut_manifest(world)
        self.assertEqual(base.parent_region.locations, [adult])

    def test_age_interaction_offset_matches_native_client(self):
        native = CLIENT.read_text('utf8')
        self.assertIn("kInteractionAdultOffset = 70'000'000LL", native)
        self.assertIn('rc != RC_GY_ROYAL_TOMB_GRAVE', native)
        self.assertIn('if (gAgeInteractions.Location(rcValue, true)) continue;', native)
        for family in ('Grass', 'Signs', 'Rocks', 'NpcSpeech'):
            self.assertIn('settingsSnapshot.at("AgeDependent' + family + '")', native)

    def test_age_chest_options_filter_dungeons(self):
        self.assertEqual(len(self.age.CHEST_IDS),168)
        self.assertEqual(len(self.age.eligible(self.make_world(0))),0)
        self.assertEqual(len(self.age.eligible(self.make_world(1))),28)
        self.assertEqual(len(self.age.eligible(self.make_world(2))),168)
        self.assertEqual(len(self.age.eligible(self.make_world(3))),140)

    def test_child_and_adult_states_remain_independent(self):
        world=self.make_world(2)
        self.age.create_locations(world)
        self.assertEqual(len(world._age_chest_records),168)
        self.age.install_rules(world)
        sample,adult=world._age_chest_records[0]
        self.assertEqual(adult.address,sample.address+60_000_000)
        self.assertTrue(sample.can_reach_as_age(None,self.Ages.CHILD))
        self.assertFalse(sample.can_reach_as_age(None,self.Ages.ADULT))
        self.assertFalse(adult.can_reach_as_age(None,self.Ages.CHILD))
        self.assertTrue(adult.can_reach_as_age(None,self.Ages.ADULT))
        # If the chest becomes gated by something during set_rules, both
        # variants inherit that very same final gate.
        sample2,adult2=world._age_chest_records[1]
        self.assertIs(adult2.access_rule, sample2.access_rule)

    def test_only_stock_locked_item_follows_reachable_age(self):
        world = self.make_world(2)
        self.age.create_locations(world)
        fixed, planned = object(), object()
        world.preplaced_items = [fixed]
        world.multiworld.get_all_state = lambda **kw: SimpleNamespace(sweep_for_advancements=lambda: None)
        for i, (base, adult) in enumerate(world._age_chest_records):
            base.locked = i < 2
            base.item = [fixed, planned][i] if i < 2 else None
            adult.item = None
            adult.place_locked_item = lambda item, loc=adult: setattr(loc, 'item', item)
            adult.can_reach = lambda state: True
            base.can_reach = lambda state: False
        self.age.route_vanilla_chests(world)
        first, second = world._age_chest_records[:2]
        self.assertIs(first[1].item, fixed)
        self.assertIsNone(first[0].item)
        self.assertFalse(first[0].locked)
        self.assertIs(second[0].item, planned)
        self.assertIsNone(second[1].item)

    def test_reparent_both_rewards_before_filtering_server_manifest(self):
        world = self.make_world(2, using_ut=True)
        self.age.create_locations(world)
        base, adult = world._age_chest_records[0]
        original = base.parent_region
        original.locations.remove(base)
        base.parent_region = SimpleNamespace(locations=[base])
        base._er_display_region = "physical room"
        base.access_rule = lambda state: state is True
        self.age.install_rules(world)
        self.assertIs(adult.parent_region, base.parent_region)
        self.assertNotIn(adult, original.locations)
        self.assertEqual(adult._er_display_region, base._er_display_region)
        self.assertFalse(adult.can_reach_as_age(False, self.Ages.ADULT))
        self.assertTrue(adult.can_reach_as_age(True, self.Ages.ADULT))
        world.passthrough = {"extreme_active_locations": [adult.address]}
        self.age.finalize_ut_manifest(world)
        self.assertEqual(adult.parent_region.locations, [adult])

    def test_age_chest_reconnect_does_not_consume_both_ages(self):
        client = CLIENT.read_text('utf8')
        # This bypass belongs only to age-split chests; ordinary shuffled
        # checks must still honor their one-shot native obtained flag.
        self.assertIn('if (loc->HasObtained() && !isAgeSplitChest) return;',client)
        self.assertIn('const bool isAgeSplitChest = SohExtreme::AgeChestLocation(',client)
        self.assertIn('AgeChestLocation(static_cast<RandomizerCheck>(rcValue)',client)
        self.assertIn('if (reportedLocations.find(apLocation) != reportedLocations.end())',client)
        native=(NATIVE/'ShuffleTreasureChestGame.cpp').read_text('utf8')
        self.assertIn('Archipelago_IsLocationSubmitted(ageId)',native)
        self.assertIn('*should = false; // NEVER consume the other age',native)

    def test_age_chest_ids_are_disjoint_from_transition_ids(self):
        script=(WORLD/'SceneTransitions.py').read_text('utf8')
        self.assertIn('CHILD_CHECK_OFFSET = 20_000_000',script)
        self.assertIn('ADULT_CHECK_OFFSET = 40_000_000',script)
        ids=set(self.age.NAME_TO_ID.values())
        self.assertEqual(len(ids),len(self.age.NAME_TO_ID))
        self.assertEqual(len(ids),168)
        self.assertTrue(all(60_000_000 < i < 60_001_000 for i in ids))

    def test_native_actor_mapping_matches_all_168_ap_chests(self):
        header=(NATIVE/'AgeChestLookup.h').read_text('utf8')
        mappings={int(ap) for ap in re.findall(r'case RC_\w+: return \{(\d+), (?:true|false)\};',header)}
        self.assertEqual(mappings,set(self.phys))
        self.assertIn('60000000LL',header)
        self.assertIn('mode == 1 && chest.dungeon',header)
        self.assertIn('mode == 3 && !chest.dungeon',header)
        cxx=(NATIVE/'ShuffleTreasureChestGame.cpp').read_text('utf8')
        self.assertIn('Archipelago_ReportLocation(ageId)',cxx)
        self.assertIn('VB_CHEST_CONSIDER_CHEST_OPEN, true',cxx)
        self.assertIn('VB_CHEST_SET_TREASURE_FLAG, true',cxx)
        self.assertIn('*should = false; // NEVER consume',cxx)
        self.assertIn('Archipelago_IsLocationSubmitted(ageId)',cxx)
        client=CLIENT.read_text('utf8')
        self.assertIn('AgeChestLocation(',client)
        self.assertIn('The native RC has a single HasObtained flag.',client)
        self.assertIn('AgeDependentChests',client)

if __name__=='__main__':
    unittest.main()
