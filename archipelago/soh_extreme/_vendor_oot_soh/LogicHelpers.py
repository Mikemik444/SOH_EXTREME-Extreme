from collections import Counter
import math
from typing import TYPE_CHECKING, Callable
from collections import Counter

from BaseClasses import CollectionState, ItemClassification as IC, MultiWorld, Location, Region
from .Locations import (SohLocation, scrubs_location_table, pots_overworld_location_table,
    pots_dungeon_location_table, crates_overworld_location_table, crates_dungeon_location_table)
from worlds.AutoWorld import LogicMixin, World
from .Enums import *
from .Items import SohItem, item_data_table, ItemType, no_rules_bottles, GroupTag, progressive_items
from rule_builder.rules import *
from rule_builder.field_resolvers import *
from .Options import *

if TYPE_CHECKING:
    from . import SohWorld

import logging
logger = logging.getLogger("SOH_OOT.Logic")

child_age_dependent_rules: dict[Regions, list[Rule.Resolved]] = {}
adult_age_dependent_rules: dict[Regions, list[Rule.Resolved]] = {}

class rule_wrapper:
    def __init__(self, parent_region: Regions, rule: Callable[[tuple[Regions, "SohWorld"]], Rule], world: "SohWorld"):
        self.parent_region = parent_region
        self.world = world
        self.rule = rule

    @staticmethod
    def wrap(parent_region: Regions, rule: Callable[[tuple[Regions, "SohWorld"]], Rule], world: "SohWorld") -> Rule:
        wrapper = rule_wrapper(parent_region, rule, world)
        return wrapper.evaluate()

    def evaluate(self) -> Rule:
        rule = self.rule((self.parent_region, self.world))
        return rule 


def test_for_age_check(rule: Rule, parent_region: Regions, world: "SohWorld") -> set[Ages]:
        ages: set[Ages] = set()
        if isinstance(rule, IsChild):
            ages.add(Ages.CHILD)
        elif isinstance(rule, IsAdult):
            ages.add(Ages.ADULT)
        elif isinstance(rule, WrapperRule):
            ages = test_for_age_check(rule.child, parent_region, world)
        elif isinstance(rule, NestedRule):
            ages = set()
            for sub_rule in rule.children:
                ages.update(test_for_age_check(sub_rule, parent_region, world))
        if Ages.CHILD in ages:
            if parent_region in child_age_dependent_rules:
                child_age_dependent_rules[parent_region].append(rule.resolve(world))
            else:
                child_age_dependent_rules[parent_region] = [rule.resolve(world)]
        if Ages.ADULT in ages:
            if parent_region in adult_age_dependent_rules:
                adult_age_dependent_rules[parent_region].append(rule.resolve(world))
            else:
                adult_age_dependent_rules[parent_region] = [rule.resolve(world)]
        return ages

def add_locations(parent_region: Regions, world: "SohWorld", locations: list[tuple[Locations, Rule | Callable[[tuple[Regions, "SohWorld"]], Rule]]]) -> None:
    mLocations : list[tuple[str, int | None, Rule | Callable[[CollectionState], bool]]] = list()
    for loc in locations:
        locationName = str(loc[0])
        # Physical parent for optional Gossip Read checks. Record this even
        # when the ordinary song-summoned Gossip Fairy is not shuffled.
        if loc[0].name.endswith('GOSSIP_STONE_FAIRY'):
            if not hasattr(world, '_extreme_gossip_stone_regions'):
                world._extreme_gossip_stone_regions = {}
            world._extreme_gossip_stone_regions[loc[0].name] = parent_region
        # Keep the same authored access predicate for ordinary, unshuffled
        # refill actors. This does not create an AP check or a logic event.
        if (loc[0] in scrubs_location_table or loc[0] in pots_overworld_location_table
                or loc[0] in pots_dungeon_location_table or loc[0] in crates_overworld_location_table
                or loc[0] in crates_dungeon_location_table):
            source_rule = (loc[1]((parent_region, world)) if callable(loc[1]) else loc[1]) if len(loc) > 1 else True_()
            if not hasattr(world, "_extreme_refill_source_rules"):
                world._extreme_refill_source_rules = {}
            world._extreme_refill_source_rules[locationName] = (parent_region, source_rule)
        if locationName in world.included_locations:
            locationAddress = world.included_locations.pop(loc[0]).loc_id
            # These stock predicates only operate the permanent chest switch.
            # gate_rewards adds its item. Room access and Open Chest still apply.
            if world.options.switch_flag_item.value and locationAddress in (254, 311, 312, 357, 358, 368):
                locationRule = True_()
            elif len(loc) > 1 and not world.options.true_no_logic:
                locationRule = loc[1]((parent_region, world)) if callable(loc[1]) else loc[1]
            else:
                locationRule = True_()
            mLocations.append((locationName, locationAddress, locationRule))

    if len(mLocations) > 0:
        # Create the whole batch of locations at once
        world.get_region(str(parent_region)).add_locations({mLoc[0]: mLoc[1] for mLoc in mLocations}, SohLocation)

        # Set rules
        for mLocation in mLocations:
            locationRule = mLocation[2]
            location: Location = world.get_location(mLocation[0])
            world.set_rule(location, locationRule)


def connect_regions(parent_region: Regions, world: "SohWorld", child_regions: list[tuple[Regions, Rule | Callable[[tuple[Regions, "SohWorld"]], Rule]]]) -> None:
    parentRegion: Region = world.get_region(str(parent_region))

    for region in child_regions:
        childRegion = world.get_region(region[0])
        
        if len(region) > 1 and not world.options.true_no_logic:
            regionRule = region[1]((parent_region, world)) if callable(region[1]) else region[1]  # type: ignore # noqa
        else:
            regionRule = True_()
        # Switch-flag effects change the physical shutter's traversal rule,
        # not every edge in its scene. All rooms reached behind this doorway
        # inherit the condition through the region graph automatically.
        if world.options.switch_flag_item.value:
            from ..SwitchDoors import item_for_pair
            shutter_item = item_for_pair(parent_region, region[0])
            if shutter_item is not None:
                if world.options.switch_flag_item.value == 2:
                    regionRule &= SwitchHas(shutter_item)
                else:
                    regionRule &= Has(shutter_item)
        world.create_entrance(parentRegion, childRegion, regionRule)


def add_events(parent_region: Regions, world: "SohWorld", events: list[tuple[StrEnum, Events | StrEnum, Rule | Callable[[tuple[Regions, "SohWorld"]], Rule]]]) -> None:
    parentRegion: Region = world.get_region(str(parent_region))

    for event in events:
        eventName = str(event[0])
        eventItemName = str(event[1])
        eventRule = event[2]((parent_region, world)) if callable(event[2]) else event[2]
        # test_for_age_check(eventRule, parent_region, world)
        parentRegion.add_event(eventName, eventItemName, eventRule, SohLocation, SohItem)


def extreme_requirement(bundle, option_name: str, item_name: str) -> Rule:
    """An unshuffled capability is innate; a shuffled capability needs its item.

    Used at the action itself, including event/resource rules. A location-only
    overlay cannot prevent a refill or room event from assuming a free action.
    """
    option = getattr(bundle[1].options, option_name, None)
    mode = int(option.value) if option is not None else 0
    if mode == 0:
        return True_()
    if mode in (2, 3) and option_name in ("shuffle_pot_soul", "shuffle_boulder_soul", "shuffle_rock_soul", "shuffle_npc_soul"):
        # The original SoH rules also gate events, refills and connections.
        # Those use this helper instead of the AP location-specific Soul
        # overlay. Regional seeds contain area-named Souls, never the global
        # item, so all native gates must resolve their physical source area.
        from ..RegionalObjectSouls import soul_for_area, area_from_region
        area = area_from_region(bundle[0])
        if option_name == "shuffle_rock_soul":
            from ..RegionalObjectSouls import rock_soul_for_area
            rock = rock_soul_for_area(mode, area)
            return Has(rock) if rock else True_()
        return Has(soul_for_area(item_name, mode, area))
    return Has(item_name)


def can_grab(bundle) -> Rule:
    return extreme_requirement(bundle, "shuffle_grab", "Grab / Power Bracelet")


def can_use_bunny_hood(bundle) -> Rule:
    """AP enables speed/jump; the vanilla mask quest must still supply the hood.

    Masks are not shuffled by this APWorld and cannot be worn as Adult.
    The borrowing event already includes Mask Shop access and quest progress.
    """
    return is_child(bundle) & has_item(Events.CAN_BORROW_BUNNY_HOOD, bundle)


def can_swim(bundle) -> Rule:
    return extreme_requirement(bundle, "shuffle_swim", "Swim")


def can_break_rocks(bundle) -> Rule:
    """Native CanBreakRocks: soul AND explosives, basic Grab, or usable Hammer.

    Do not change blast_or_smash: mud walls and other non-rock obstacles use it.
    """
    return extreme_requirement(bundle, "shuffle_rock_soul", "Rock Soul") & (
        has_explosives(bundle) | can_grab(bundle) | can_use(Items.MEGATON_HAMMER, bundle))


def can_break_dc_entrance_boulder(bundle) -> Rule:
    # Only Child has a bombstone here. The nearby Bomb Flower is usable
    # with the bracelet, whose item rule also checks shuffled Grab.
    return is_child(bundle) & extreme_requirement(bundle, "shuffle_boulder_soul", "Normal Boulder Soul") & (
        has_explosives(bundle) | has_item(Items.GORONS_BRACELET, bundle))


def can_pass_zr_front_boulders(bundle) -> Rule:
    # The river rocks spawn only for Child. The diving and hover routes
    # bypass the obstruction without collecting a boulder check.
    return (is_adult(bundle) | has_item(Items.SILVER_SCALE, bundle)
            | can_use(Items.HOVER_BOOTS, bundle)
            | (extreme_requirement(bundle, "shuffle_boulder_soul", "Normal Boulder Soul")
               & blast_or_smash(bundle)))


def can_climb(bundle) -> Rule:
    return extreme_requirement(bundle, "shuffle_climb", "Climb")


def can_crawl(bundle) -> Rule:
    # Child retains the ordinary Crawl logic. Adult crawling is an independent
    # ability when enabled; cross-age gear alone does not grant it.
    crawl = extreme_requirement(bundle, "shuffle_crawl", "Crawl")
    adult_enabled = getattr(bundle[1].options, "shuffle_adult_link_ability_to_crawl", None)
    if adult_enabled is not None and adult_enabled.value:
        return crawl & (is_child(bundle) | Has("Adult Link Crawl"))
    return crawl & is_child(bundle)



def has_animal_soul(bundle, animal: str) -> Rule:
    """Match native HasAnimalSoul: disabled, shared, or the exact species."""
    mode = getattr(bundle[1].options, "shuffle_animal_soul", None)
    if mode is None or not mode.value:
        return True_()
    return Has("Animal Soul" if mode.value == 1 else animal + " Soul")


@dataclasses.dataclass
class KokiriUpperArrival(CanReachRegion, game="SOH-EXTREME"):
    """The upper Lost Woods exit and the storm hole return land on the ledge."""
    class Resolved(CanReachRegion.Resolved):
        force_recalculate = True

        def _evaluate(self, state):
            world = state.multiworld.worlds[self.player]
            forest = world.get_region(self.region_name)
            mapping = getattr(world, '_er_mapping', {})
            for edge in forest.entrances:
                if edge.name.startswith('EXTREME Shuffled Entrance '):
                    source = int(edge.name.rsplit(' ', 1)[1])
                    # A source already on the ledge cannot get us up there.
                    if source in (286, 1819) or mapping.get(source, source) not in (646, 2075):
                        continue
                elif edge.parent_region.name not in (str(Regions.LW_FOREST_EXIT), str(Regions.KF_STORMS_GROTTO)):
                    continue
                if edge.can_reach(state):
                    return True
            return False


def can_reach_kf_upper_ledge(bundle) -> Rule:
    return can_climb(bundle) | KokiriUpperArrival(str(Regions.KOKIRI_FOREST))


def can_reach_zr_raised_ledge(bundle) -> Rule:
    """The high ledge shared by ZR's circle of rocks and two raised grottos.

    Child needs the Cucco crossing and ladder. Adult has a normal crossing,
    but adult equipment alone does not establish an actual adult route here.
    """
    return can_climb(bundle) & (
        is_adult(bundle) | (is_child(bundle) & can_grab(bundle) & has_animal_soul(bundle, "Cucco")))


def can_interact_path_blocker(bundle, language: str) -> Rule:
    """Compatibility helper: blocking collision never grants an NPC interaction."""
    return can_interact_npc(bundle, language)


def can_interact_npc(bundle, language: str) -> Rule:
    rule = extreme_requirement(bundle, "shuffle_npc_soul", "NPC Soul")
    mode = getattr(bundle[1].options, "shuffle_speak", None)
    if mode is not None and mode.value:
        rule &= Has("Speak" if mode.value == 1 else "Speak " + language)
    return rule


def can_interact_skull_kid(bundle) -> Rule:
    # Child Skull Kids become NPCs after initialization, but En_Skj (including
    # the invisible duet controller) also participates in the enemy soul system.
    rule = can_interact_npc(bundle, "Kokiri")
    options = bundle[1].options
    mode = getattr(options, "shuffle_enemy_soul", None)
    behavior = getattr(options, "enemy_soul_behavior", None)
    if mode is not None and mode.value and (behavior is None or behavior.value == 0):
        rule &= Has("Enemy Soul" if mode.value == 1 else "Skull Kid Soul")
    return rule


def can_use(item: Items, bundle: tuple[Regions, "SohWorld"]) -> Rule:
    rule : Rule = has_item(item, bundle)
    data = item_data_table

    # The unlock items only affect equipment-age logic for opt-in seeds.
    # Even a plando/foreign copy of the item must not enable an Off seed.
    cross_age_option = getattr(getattr(bundle[1], "options", None), "shuffle_cross_age_equipment", None)
    cross_age_enabled = bool(cross_age_option.value) if cross_age_option is not None else False

    if item in data:
        if data[item].adult_only:
            # This does NOT replace physical age checks on doors or events.
            age_rule = is_adult(bundle)
            rule &= (age_rule | Has("Progressive Cross-Age Equipment", 1) | Has("Child Can Use Adult Items")) if cross_age_enabled else age_rule

        if data[item].child_only:
            age_rule = is_child(bundle)
            rule &= (age_rule | Has("Progressive Cross-Age Equipment", 2) | Has("Adult Can Use Child Items")) if cross_age_enabled else age_rule

        if data[item].item_type == ItemType.magic:
            rule &= has_item(Items.MAGIC_SINGLE, bundle)

        if data[item].item_type == ItemType.song:
            rule &= can_play_song(item, bundle)

    if item in (Items.FIRE_ARROW, Items.ICE_ARROW, Items.LIGHT_ARROW):
        rule &= can_use(Items.FAIRY_BOW, bundle)

    # The managed tracker has the exact carried ammo. A protected last unit is
    # usable without a farm; an empty bag is not. Standalone generation retains
    # its established resource rules when no live inventory was supplied.
    if item in (Items.BOMBCHU_BAG, Items.BOMBCHUS_5, Items.BOMBCHUS_10, Items.BOMBCHUS_20):
        rule &= HasLiveAmmo(8, bombchu_refill(bundle))
    elif item in (Items.FAIRY_BOW, Items.PROGRESSIVE_BOW, Items.BIG_QUIVER, Items.BIGGEST_QUIVER, Items.QUIVER_INF):
        rule &= HasLiveAmmo(16, True_())
    elif item in (Items.PROGRESSIVE_BOMB_BAG, Items.BOMB_BAG, Items.BIG_BOMB_BAG,
                  Items.BIGGEST_BOMB_BAG, Items.BOMB_BAG_INF):
        rule &= HasLiveAmmo(4, True_())

    if item == Items.IRON_BOOTS:
        # EXTREME voids Link on water contact without Swim, including in Irons.
        # Boots are never a replacement for Swim in an underwater route.
        rule &= can_swim(bundle)

    if item == Items.MAGIC_BEAN:
        rule &= has_bean_soul(bundle)

    if item == Items.FISHING_POLE:
        # Pond access is not permission to start the owner's paid minigame.
        # All pond catches/prizes use this helper, in generation and UT alike.
        # Bottled overworld/grotto fish never use the rod and are unaffected.
        rule &= has_item(Items.CHILD_WALLET, bundle) & can_interact_npc(bundle, "Hylian")
        animal_mode = getattr(bundle[1].options, "shuffle_animal_soul", None)
        if animal_mode is not None and animal_mode.value:
            rule &= Has("Animal Soul" if animal_mode.value == 1 else "Fish Soul")

    if item == Items.EPONA:
        # Riding is an action, not possession of the song or a historical race
        # event. This helper is shared by every bridge/fence/minigame route.
        rule &= is_adult(bundle) & can_play_song(Items.EPONAS_SONG, bundle)
        mode = getattr(bundle[1].options, "shuffle_animal_soul", None)
        if mode is not None and mode.value:
            rule &= Has("Animal Soul" if mode.value == 1 else "Horse Soul")
    
    return rule

def can_use_any(names: list[Items], bundle: tuple[Regions, "SohWorld"]) -> Rule:
    rule: Rule
    for i in range(len(names)):
        if i == 0:
            rule = can_use(names[i], bundle)
        else:
            rule |= can_use(names[i], bundle) # type: ignore
    return rule # type: ignore


def has_scene_switch(event: StrEnum, scene: int, flag: int, bundle) -> Rule:
    """Resolve a local effect from inside its dungeon, independent of the check."""
    if bundle[1].options.switch_flag_item.value:
        from ..SwitchDoors import effect_name
        return SwitchHas(effect_name((scene, flag)))
    return has_item(event, bundle)


def has_item(item: Items | Events | StrEnum, bundle: tuple[Regions, "SohWorld"], count: int = 1) -> Rule:
    if item == Items.STICKS:
        # Receiving a shuffled bag/capacity upgrade fills it with sticks.
        # The unshuffled bag is only an innate capacity tier, not free ammo.
        grant_count = 1 if bundle[1].options.shuffle_deku_stick_bag.value else 2
        return has_item(Items.DEKU_STICK_BAG, bundle) & HasLiveAmmo(1,
            has_item(Events.CAN_FARM_STICKS, bundle)
            | Has(Items.PROGRESSIVE_STICK_CAPACITY, grant_count)
            | OptionFilter(StartWithStickAmmo, True))

    if item in (Items.BOMBCHU_BAG, Items.BOMBCHUS_5, Items.BOMBCHUS_10, Items.BOMBCHUS_20):
        return bombchus_enabled(bundle)

    if item == Items.NUTS:
        return HasLiveAmmo(2, has_item(Events.CAN_FARM_NUTS, bundle)) & has_item(Items.DEKU_NUT_BAG, bundle)

    if item == Items.MAGIC_BEAN:
        return HasAny(Items.MAGIC_BEAN_PACK, Events.CAN_BUY_BEANS)

    if item == Items.DEKU_SHIELD:
        return HasOwnedShield(1, Items.BUY_DEKU_SHIELD)

    if item == Items.HYLIAN_SHIELD:
        return HasOwnedShield(2, Items.BUY_HYLIAN_SHIELD)

    if item == Items.GORON_TUNIC:
        return HasAny(Items.BUY_GORON_TUNIC, Items.GORON_TUNIC)

    if item == Items.ZORA_TUNIC:
        return HasAny(Items.BUY_ZORA_TUNIC, Items.ZORA_TUNIC)

    if item == Items.SCARECROW:
        return scarecrows_song(bundle) & can_use(Items.HOOKSHOT, bundle)

    if item == Items.DISTANT_SCARECROW:
        return scarecrows_song(bundle) & can_use(Items.LONGSHOT, bundle)

    if item == Items.FISHING_POLE:
        return OptionFilter(ShuffleFishingPole, False) | Has(Items.FISHING_POLE)

    if item == Items.EPONA:
        return Has(Events.FREED_EPONA)

    if item in {Items.POCKET_EGG, Items.COJIRO, Items.ODD_MUSHROOM, Items.ODD_POTION, Items.POACHERS_SAW,
                Items.BROKEN_GORONS_SWORD, Items.PRESCRIPTION, Items.EYEBALL_FROG, Items.WORLDS_FINEST_EYEDROPS}:
        return OptionFilter(ShuffleAdultTradeItems, False) | Has(item)

    if item == Items.BOTTLE_WITH_BLUE_FIRE:
        return has_bottle(bundle) & (Has(Events.CAN_ACCESS_BLUE_FIRE) | Has(Items.BUY_BLUE_FIRE))

    if item == Items.BOTTLE_WITH_BLUE_POTION:
        return has_bottle(bundle) & Has(Items.BUY_BLUE_POTION)

    if item == Items.BOTTLE_WITH_BUGS:
        return has_bottle(bundle) & (Has(Events.CAN_ACCESS_BUGS) | Has(Items.BUY_BOTTLE_BUG))

    if item == Items.BOTTLE_WITH_FAIRY:
        return has_bottle(bundle) & (Has(Events.CAN_ACCESS_FAIRIES) | Has(Items.BUY_FAIRYS_SPIRIT))

    if item == Items.BOTTLE_WITH_FISH:
        return has_bottle(bundle) & (Has(Events.CAN_ACCESS_FISH) | Has(Items.BUY_FISH))

    if item == Items.BOTTLE_WITH_GREEN_POTION:
        return has_bottle(bundle) & Has(Items.BUY_GREEN_POTION)

    if item in (Items.BOTTLE_WITH_MILK, Items.BOTTLE_WITH_POE, Items.BOTTLE_WITH_RED_POTION, Items.EMPTY_BOTTLE):
        return has_bottle(bundle)

    for prog,non_progs in progressive_items.items():
        if item in non_progs:
            rule = Has(prog, non_progs.index(item) + 1)
            if item in (Items.GORONS_BRACELET, Items.SILVER_GAUNTLETS, Items.GOLDEN_GAUNTLETS):
                rule &= can_grab(bundle)
            return rule

    return Has(item, count)



@dataclasses.dataclass
class SwitchHas(Rule, game="SOH-EXTREME"):
    """Evaluate the physical flag in the age of this particular route."""
    name: str

    def _instantiate(self, world):
        if world.options.switch_flag_item.value != 2 or not self.name.startswith("Unlocked Switch: "):
            return Has(self.name).resolve(world)
        return self.Resolved(self.name, player=world.player, caching_enabled=False)

    class Resolved(Rule.Resolved):
        name: str
        force_recalculate = True

        def _evaluate(self, state):
            age = state._soh_extreme_age[self.player]
            if age == Ages.CHILD:
                return state.has(self.name + " [Child]", self.player)
            if age == Ages.ADULT:
                return state.has(self.name + " [Adult]", self.player)
            return False

        def item_dependencies(self):
            return {self.name + " [Child]": set(), self.name + " [Adult]": set()}

        def explain_str(self, state=None):
            return self.name + " (current age)"


@dataclasses.dataclass
class HasLiveAmmo(Rule, game="SOH-EXTREME"):
    """A live ammo bit guards use, while ownership remains a separate rule."""
    mask: int
    fallback: Rule

    def _instantiate(self, world: "SohWorld") -> Rule.Resolved:
        return self.Resolved(mask=self.mask, fallback=self.fallback.resolve(world),
                             player=world.player, caching_enabled=False)

    class Resolved(Rule.Resolved):
        mask: int
        fallback: Rule.Resolved
        force_recalculate = True

        def _evaluate(self, state: CollectionState) -> bool:
            world = state.multiworld.worlds[self.player]
            ammo = getattr(world, "_extreme_live_ammo", None)
            return bool(ammo & self.mask) if ammo is not None else self.fallback(state)

        def item_dependencies(self): return self.fallback.item_dependencies()
        def region_dependencies(self): return self.fallback.region_dependencies()
        def location_dependencies(self): return self.fallback.location_dependencies()
        def entrance_dependencies(self): return self.fallback.entrance_dependencies()
        def __str__(self): return "Carry usable ammunition"


@dataclasses.dataclass
class HasOwnedShield(Rule, game="SOH-EXTREME"):
    """Generation can plan purchases; the game-owned tracker knows actual equipment."""
    mask: int
    purchase: str

    def _instantiate(self, world: "SohWorld") -> Rule.Resolved:
        return self.Resolved(mask=self.mask, purchase=self.purchase, player=world.player,
                             caching_enabled=getattr(world, "rule_caching_enabled", False))

    class Resolved(Rule.Resolved):
        mask: int
        purchase: str
        force_recalculate = True

        def _evaluate(self, state: CollectionState) -> bool:
            world = state.multiworld.worlds[self.player]
            owned = getattr(world, "_extreme_live_shields", None)
            if owned is not None:
                return bool(owned & self.mask)
            return state.has(self.purchase, self.player)

        def item_dependencies(self) -> dict[str, set[int]]:
            return {self.purchase: {id(self)}}

        def __str__(self) -> str:
            return "Own Deku Shield" if self.mask == 1 else "Own Hylian Shield"


@dataclasses.dataclass
class CanAffordSlot(Rule, game="SOH-EXTREME"):
    location: Locations

    def _instantiate(self, world: "SohWorld") -> Rule.Resolved: # type: ignore
        return self.Resolved(location = self.location, player = world.player,
                             caching_enabled=getattr(world, "rule_caching_enabled", False))

    class Resolved(Rule.Resolved):
        location: Locations
        #player: int
        
        def _evaluate(self, state: CollectionState) -> bool:
            world = state.multiworld.worlds[self.player]
            wallet = get_wallet_for_shop_slot(self.location, world)[0] #type: ignore
            if wallet is None:
                return True
            prog_wallet_count = progressive_items[Items.PROGRESSIVE_WALLET].index(wallet) + 1
            return state.has(Items.PROGRESSIVE_WALLET, self.player, prog_wallet_count)

        def item_dependencies(self) -> dict[str, set[int]]:
            return {str(Items.PROGRESSIVE_WALLET): {id(self)}}
        
        @override
        def explain_json(self, state: CollectionState | None = None) -> list[JSONMessagePart]:
            if state is None:
                return [{"type": "text", "text": str(self)}]
            data = get_wallet_for_shop_slot(self.location, state.multiworld.worlds[self.player])
            if data[0] is None:
                return [{"type": "text", "text": "Free item (0 rupees); no wallet required"}]
            verb = "Missing " if state and not self(state) else "Has "
            messages: list[JSONMessagePart] = [{"type": "text", "text": verb}]
            if state:
                color = "green" if self(state) else "salmon"
                messages.append({"type": "color", "color": color, "text": data[0]})
                messages.append({"type": "text", "text": f" to buy item for "})
                messages.append({"type": "color", "color": "cyan", "text": str(data[1])})
                messages.append({"type": "text", "text": f" rupees"})
            else:
                messages.append({"type": "item_name", "flags": 0b001, "text": data[0], "player": self.player})
            return messages

        @override
        def explain_str(self, state: CollectionState | None = None) -> str:
            if state is None:
                return str(self)
            data = get_wallet_for_shop_slot(self.location, state.multiworld.worlds[self.player])
            if data[0] is None:
                return "Free item (0 rupees); no wallet required"
            prefix = "Has" if self(state) else "Missing"
            return f"{prefix} {data[0]} to buy item for {str(data[1])} rupees"

        @override
        def __str__(self) -> str:
            return f"Has wallet large enough to buy the item at {str(self.location)}"


def get_wallet_for_shop_slot(location: Locations, world: "SohWorld") -> tuple[str | None, int]:
    price = world.shop_prices.get(location, 500)
    # No wallet means zero capacity, which is enough for a free purchase.
    if price == 0:
        return None, price
    for wallet, amount in wallet_capacities.items():
        if amount >= price:
            return str(wallet), price

def can_afford_slot(slot: Locations, bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return CanAffordSlot(slot)


def scarecrows_song(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    # Free Scarecrow keeps its two-button shortcut. The learned song requires
    # all five buttons and access to its Child and Adult Lake Hylia events.
    return (can_use(Items.FAIRY_OCARINA, bundle) & has_enough_ocarina_buttons(bundle, 2)
            & (OptionFilter(SkipScarecrowsSong, True)
               | (has_enough_ocarina_buttons(bundle, 5)
                  & has_item(Events.CHILD_SCARECROW_UNLOCKED, bundle)
                  & has_item(Events.ADULT_SCARECROW_UNLOCKED, bundle))))


def has_bottle(bundle: tuple[Regions, "SohWorld"]) -> Rule:  # soup
    return has_bottle_count(1)

#Exists just to make the bottle rule somewhat more understandable in explains
@dataclasses.dataclass()
class HasBottleCount(WrapperRule, game="SOH-EXTREME"):
    count: int

    def _instantiate(self, world: World) -> Rule.Resolved:
        return self.Resolved(
            self.child.resolve(world),
            player=world.player,
            caching_enabled=getattr(world, "rule_caching_enabled", False),
            count = self.count
        )

    class Resolved(WrapperRule.Resolved):
        count: int
        
        @override
        def explain_json(self, state: CollectionState | None = None) -> list[JSONMessagePart]:
            verb = "Does not have " if state and not self(state) else "Has "
            messages: list[JSONMessagePart] = [{"type": "text", "text": verb}]
            bottles = "bottles" if self.count > 1 else "bottle"
            if state:
                messages.append({"type": "color", "color": "cyan", "text": f"{self.count} "})
                messages.append({"type": "text", "text": f"emptiable {bottles}"})
            else:
                messages.append({"type": "text", "text": f"at least {self.count} emptiable {bottles}"})
            return messages

        @override
        def explain_str(self, state: CollectionState | None = None) -> str:
            if state is None:
                return str(self)
            return f"{"Has" if self(state) else "Does not have"} {self.count} emptiable bottle{"s" if self.count > 1 else ""}"

        @override
        def __str__(self) -> str:
            return f"Has {self.count} bottle{"s" if self.count>1 else ""}"


def has_bottle_count(target_count: int) -> Rule:
    return HasBottleCount( \
        (HasAll(Events.DELIVER_LETTER, Events.CAN_EMPTY_BIG_POES) & HasFromList(*no_rules_bottles, Items.BOTTLE_WITH_BIG_POE, Items.BOTTLE_WITH_RUTOS_LETTER, count=target_count)) \
            | (Has(Events.DELIVER_LETTER) & HasFromList(*no_rules_bottles, Items.BOTTLE_WITH_RUTOS_LETTER, count=target_count)) \
            | (Has(Events.CAN_EMPTY_BIG_POES) & HasFromList(*no_rules_bottles, Items.BOTTLE_WITH_BIG_POE, count=target_count)) \
            | HasFromList(*no_rules_bottles, count=target_count) \
        , count = target_count)


def bombchu_refill(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return OptionFilter(BombchuDrops, True) | HasAny(Items.BUY_BOMBCHUS10, Items.BUY_BOMBCHUS20, Events.COULD_PLAY_BOWLING, Events.CARPET_MERCHANT)


def bombchus_enabled(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return Has(Items.BOMBCHU_BAG) | Has(Items.PROGRESSIVE_BOMB_BAG, options=[OptionFilter(BombchuBag, False)])


ocarina_buttons_required: dict[str, list[str]] = {
    Items.ZELDAS_LULLABY: [Items.OCARINA_CLEFT_BUTTON, Items.OCARINA_CRIGHT_BUTTON, Items.OCARINA_CUP_BUTTON],
    Items.EPONAS_SONG: [Items.OCARINA_CLEFT_BUTTON, Items.OCARINA_CRIGHT_BUTTON, Items.OCARINA_CUP_BUTTON],
    Items.PRELUDE_OF_LIGHT: [Items.OCARINA_CLEFT_BUTTON, Items.OCARINA_CRIGHT_BUTTON, Items.OCARINA_CUP_BUTTON],
    Items.SARIAS_SONG: [Items.OCARINA_CLEFT_BUTTON, Items.OCARINA_CRIGHT_BUTTON, Items.OCARINA_CDOWN_BUTTON],
    Items.SUNS_SONG: [Items.OCARINA_CRIGHT_BUTTON, Items.OCARINA_CUP_BUTTON, Items.OCARINA_CDOWN_BUTTON],
    Items.SONG_OF_TIME: [Items.OCARINA_A_BUTTON, Items.OCARINA_CRIGHT_BUTTON, Items.OCARINA_CDOWN_BUTTON],
    Items.BOLERO_OF_FIRE: [Items.OCARINA_A_BUTTON, Items.OCARINA_CRIGHT_BUTTON, Items.OCARINA_CDOWN_BUTTON],
    Items.REQUIEM_OF_SPIRIT: [Items.OCARINA_A_BUTTON, Items.OCARINA_CRIGHT_BUTTON, Items.OCARINA_CDOWN_BUTTON],
    Items.SONG_OF_STORMS: [Items.OCARINA_A_BUTTON, Items.OCARINA_CUP_BUTTON, Items.OCARINA_CDOWN_BUTTON],
    Items.MINUET_OF_FOREST: [Items.OCARINA_A_BUTTON, Items.OCARINA_CLEFT_BUTTON, Items.OCARINA_CRIGHT_BUTTON, Items.OCARINA_CUP_BUTTON],
    Items.SERENADE_OF_WATER: [Items.OCARINA_A_BUTTON, Items.OCARINA_CLEFT_BUTTON, Items.OCARINA_CRIGHT_BUTTON, Items.OCARINA_CDOWN_BUTTON],
    Items.NOCTURNE_OF_SHADOW: [Items.OCARINA_A_BUTTON, Items.OCARINA_CLEFT_BUTTON, Items.OCARINA_CRIGHT_BUTTON, Items.OCARINA_CDOWN_BUTTON],
}


@dataclasses.dataclass
class SongNotesComplete(Rule, game="SOH-EXTREME"):
    song: str

    def _instantiate(self, world: "SohWorld") -> Rule.Resolved:
        return self.Resolved(song=self.song, notes=world.SONG_NOTE_GROUPS[self.song],
                             player=world.player, caching_enabled=getattr(world, "rule_caching_enabled", False))

    class Resolved(Rule.Resolved):
        song: str
        notes: tuple[str, ...]
        player: int

        def _evaluate(self, state: CollectionState) -> bool:
            return (state.count(f"Progressive {self.song}", self.player) +
                    sum(state.has(note, self.player) for note in self.notes)) >= len(self.notes)

        def item_dependencies(self) -> dict[str, set[int]]:
            return {name: {id(self)} for name in (*self.notes, f"Progressive {self.song}")}

        def __str__(self) -> str:
            return f"Progressive {self.song}: {len(self.notes)} required"


def can_play_song(song: StrEnum, bundle: tuple[Regions, "SohWorld"]) -> Rule:
    # Full-song possession is produced by collect/remove only after the complete
    # note group when Individual Notes is enabled. The instrument and physical
    # buttons remain independent prerequisites even after that song is unlocked.
    world = bundle[1]
    from .SongShuffle import individual_notes_enabled
    learned = has_item(song, bundle)
    if individual_notes_enabled(world, song):
        # Do not let a stale or manually supplied full-song event bypass a
        # missing note. Completion, instrument, and buttons are independent.
        learned &= SongNotesComplete(str(song))
    return (can_use(Items.FAIRY_OCARINA, bundle) & learned
            & (OptionFilter(ShuffleOcarinaButtons, False)
               | HasAll(*ocarina_buttons_required[song])))


def has_explosives(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link has access to explosives (bombs or bombchus)."""
    return can_use_any([Items.BOMB_BAG, Items.BOMBCHU_BAG], bundle)


def blast_or_smash(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link can blast or smash obstacles."""
    return has_explosives(bundle) | can_use(Items.MEGATON_HAMMER, bundle)


def blue_fire(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link has access to blue fire."""
    return ((has_bottle(bundle) &
             (has_item(Events.CAN_ACCESS_BLUE_FIRE, bundle) |
              has_item(Items.BUY_BLUE_FIRE, bundle))) |
            (can_use(Items.ICE_ARROW, bundle) &
             OptionFilter(BlueFireArrows, True)))


def can_use_sword(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link can use any sword."""
    return can_use_any([Items.KOKIRI_SWORD, Items.MASTER_SWORD, Items.BIGGORONS_SWORD], bundle)


def has_projectile(bundle: tuple[Regions, "SohWorld"], age: Ages = Ages.null) -> Rule:
    """Check if Link has access to projectiles."""
    if age == Ages.CHILD:
        return has_explosives(bundle) | can_use_any([Items.FAIRY_SLINGSHOT, Items.BOOMERANG], bundle)
    elif age == Ages.ADULT:
        return has_explosives(bundle) | can_use_any([Items.HOOKSHOT, Items.FAIRY_BOW], bundle)
    else:  # "either"
        return has_explosives(bundle) | can_use_any([Items.FAIRY_SLINGSHOT, Items.BOOMERANG, Items.HOOKSHOT, Items.FAIRY_BOW], bundle)


def can_use_projectile(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return has_projectile(bundle)


def can_break_mud_walls(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return blast_or_smash(bundle) | (can_do_trick(Tricks.BLUE_FIRE_MUD_WALLS, bundle) & blue_fire(bundle))


def can_detonate_baby_dodongo(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Use a Baby Dodongo's death explosion at the DC southeast corridor wall."""
    mode = bundle[1].options.shuffle_enemy_soul.value
    soul = Has("Enemy Soul" if mode == 1 else "Baby Dodongo Soul") if mode else True_()
    # Damage-table preset 4 permits these weapons, but not Nuts or Din's Fire.
    weapon = can_jump_slash(bundle) | has_explosives(bundle) | can_use_any(
        [Items.FAIRY_SLINGSHOT, Items.FAIRY_BOW, Items.BOOMERANG, Items.HOOKSHOT], bundle)
    pot = (extreme_requirement(bundle, "shuffle_pot_soul", "Pot Soul")
           & extreme_requirement(bundle, "shuffle_grab", "Grab / Power Bracelet")
           & take_damage(bundle) & can_shield(bundle))
    return soul & (weapon | pot)


def can_get_deku_baba_sticks(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return can_use_sword(bundle) | can_use(Items.BOOMERANG, bundle)


def can_get_deku_baba_nuts(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return can_use_any([Items.FAIRY_SLINGSHOT, Items.FAIRY_BOW, Items.DINS_FIRE], bundle) | can_jump_slash(bundle) | has_explosives(bundle)


@dataclasses.dataclass
class IsAdult(Rule, game="SOH-EXTREME"):
    parent_region: Regions

    def _instantiate(self, world: "SohWorld") -> Rule.Resolved: # type: ignore
        return self.Resolved(parent_region = self.parent_region, player = world.player, caching_enabled=getattr(world, "rule_caching_enabled", False))

    class Resolved(Rule.Resolved):
        parent_region: Regions
        force_recalculate = True
        def _evaluate(self, state: CollectionState) -> bool:
            return state._soh_extreme_can_reach_as_age(self.parent_region, Ages.ADULT, self.player) # type: ignore

        def item_dependencies(self) -> dict[str, set[int]]:
            return {}
        
        def region_dependencies(self) -> dict[str, set[int]]:
            return {self.parent_region.value: {id(self)}}
        
        @override
        def explain_json(self, state: CollectionState | None = None) -> list[JSONMessagePart]:
            verb = "Can not " if state and not self(state) else "Can "
            messages: list[JSONMessagePart] = [{"type": "text", "text": verb}]
            if state:
                color = "green" if self(state) else "salmon"
                messages.append({"type": "text", "text": "reach "})
                messages.append({"type": "color", "color": "cyan", "text": f"{self.parent_region} "})
                messages.append({"type": "text", "text": "as "})
                messages.append({"type": "color", "color": color, "text": "Adult Link"})
            return messages
        
        @override
        def explain_str(self, state: CollectionState | None = None) -> str:
            if state is None:
                return str(self)
            prefix = "Can" if self(state) else "Can not"
            return f"{prefix} reach {str(self.parent_region)} as Adult Link"

        @override
        def __str__(self) -> str:
            return f"Can reach {str(self.parent_region)} as Adult Link"

@dataclasses.dataclass
class IsChild(Rule, game="SOH-EXTREME"):
    parent_region: Regions

    def _instantiate(self, world: "SohWorld") -> Rule.Resolved: # type: ignore
        return self.Resolved(parent_region = self.parent_region, player = world.player, caching_enabled=getattr(world, "rule_caching_enabled", False))

    class Resolved(Rule.Resolved):
        parent_region: Regions
        force_recalculate = True
        def _evaluate(self, state: CollectionState) -> bool:
            return state._soh_extreme_can_reach_as_age(self.parent_region, Ages.CHILD, self.player) # type: ignore

        def item_dependencies(self) -> dict[str, set[int]]:
            return {}
        
        def region_dependencies(self) -> dict[str, set[int]]:
            return {self.parent_region.value: {id(self)}}
        
        @override
        def explain_json(self, state: CollectionState | None = None) -> list[JSONMessagePart]:
            verb = "Can not " if state and not self(state) else "Can "
            messages: list[JSONMessagePart] = [{"type": "text", "text": verb}]
            if state:
                color = "green" if self(state) else "salmon"
                messages.append({"type": "text", "text": "reach "})
                messages.append({"type": "color", "color": "cyan", "text": f"{self.parent_region} "})
                messages.append({"type": "text", "text": "as "})
                messages.append({"type": "color", "color": color, "text": "Child Link"})
            return messages
        
        @override
        def explain_str(self, state: CollectionState | None = None) -> str:
            if state is None:
                return str(self)
            prefix = "Can" if self(state) else "Can not"
            return f"{prefix} reach {self.parent_region} as Child Link"

        @override
        def __str__(self) -> str:
            return f"Can reach {self.parent_region} as Child Link"

#Build the rules
def is_child(bundle: tuple[Regions, "SohWorld"]):
    return IsChild(bundle[0])

def is_adult(bundle: tuple[Regions, "SohWorld"]):
    return IsAdult(bundle[0])

@dataclasses.dataclass
class FrozenTimePhase(Rule, game="SOH-EXTREME"):
    """Use the save's current phase in the managed tracker, the seed phase in generation."""
    want_day: bool

    def _instantiate(self, world):
        return self.Resolved(want_day=self.want_day, player=world.player, caching_enabled=False)

    class Resolved(Rule.Resolved):
        want_day: bool
        force_recalculate = True

        def _evaluate(self, state):
            world = state.multiworld.worlds[self.player]
            phase = getattr(world, '_extreme_live_time', None)
            is_day = (phase == 0) if phase is not None else world.options.frozen_starting_time.value in (1, 2, 3)
            return is_day == self.want_day

        def __str__(self):
            return 'Current frozen daytime' if self.want_day else 'Current frozen nighttime'


def _time_access(bundle, want_day: bool) -> Rule:
    cycle = ((is_child(bundle) & has_item(Events.CHILD_CAN_PASS_TIME, bundle))
             | (is_adult(bundle) & has_item(Events.ADULT_CAN_PASS_TIME, bundle)))
    options = bundle[1].options
    flow = getattr(options, "shuffle_flow_of_time", None)
    if flow is None or not flow.value:
        return cycle
    # Random is resolved once by generate_early and restored from slot data.
    # Dusk (0xB555) is still daytime: the engine sets night after 0xC000.
    # Sun's Song selects a phase even with the passive clock frozen. Possession
    # alone is insufficient: can_play_song includes instrument, buttons and notes.
    return FrozenTimePhase(want_day) | (Has("Flow of Time") & cycle) | can_play_song(Items.SUNS_SONG, bundle)


def at_day(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return _time_access(bundle, True)


def at_night(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return _time_access(bundle, False)


@dataclasses.dataclass
class GraveTime(Rule, game="SOH-EXTREME"):
    """Use the current phase in managed trackers and attainable time in generation."""
    fallback: Rule
    night: bool = True
    allow_day_pull: bool = False

    def _instantiate(self, world):
        return self.Resolved(fallback=self.fallback.resolve(world), night=self.night,
                             allow_day_pull=self.allow_day_pull, player=world.player, caching_enabled=False)

    class Resolved(Rule.Resolved):
        fallback: Rule.Resolved
        night: bool
        allow_day_pull: bool
        force_recalculate = True

        def _evaluate(self, state):
            world = state.multiworld.worlds[self.player]
            phase = getattr(world, "_extreme_live_time", None)
            if phase is None:
                return self.fallback(state)
            # DayGravePull affects the stone only. It cannot spawn a daytime Poe.
            return phase == int(self.night) or (
                self.allow_day_pull and bool(getattr(world, "_extreme_live_time_flags", 0) & 2))

        def item_dependencies(self): return self.fallback.item_dependencies()
        def region_dependencies(self): return self.fallback.region_dependencies()
        def entrance_dependencies(self): return self.fallback.entrance_dependencies()
        def __str__(self): return "Graveyard " + ("night" if self.night else "day")


@dataclasses.dataclass
class FrozenClockWindow(Rule, game="SOH-EXTREME"):
    """Exact actor clock windows when passive time is frozen."""
    window: str

    def _instantiate(self, world):
        return self.Resolved(window=self.window, player=world.player, caching_enabled=False)

    class Resolved(Rule.Resolved):
        window: str
        force_recalculate = True

        def _evaluate(self, state):
            world = state.multiworld.worlds[self.player]
            clock = getattr(world, '_extreme_live_clock', None)
            if clock is None:
                clock = {1: 0x4555, 2: 0x8000, 3: 0xB555, 4: 0}.get(world.options.frozen_starting_time.value, 0x4555)
            if self.window == 'dawn':
                return 0x4555 <= clock < 0x5000
            if self.window == 'courtyard':
                # EnHeishi1's stationary guards spawn at 0xB889, before the
                # engine's night phase. Keep this boundary in tracker cache keys.
                phase = getattr(world, '_extreme_live_time', None)
                daytime = phase == 0 if phase is not None else 0x4555 <= clock <= 0xC000
                return daytime and 0x4555 <= clock < 0xB889
            if self.window == 'dampe':
                if getattr(world, '_extreme_live_time_flags', 0) & 1:
                    return clock > 0xC000 or clock < 0x4555
                return 0xC000 < clock < 0xE000
            if self.window == 'running_man_rest':
                return clock <= 0x3555 or clock > 0xD556
            raise ValueError('Unknown clock window: ' + self.window)


def at_clock_window(bundle, window: str) -> Rule:
    cycle = ((is_child(bundle) & has_item(Events.CHILD_CAN_PASS_TIME, bundle))
             | (is_adult(bundle) & has_item(Events.ADULT_CAN_PASS_TIME, bundle)))
    if not bundle[1].options.shuffle_flow_of_time.value:
        return cycle
    # Sun's Song can select dawn/evening outdoors or midnight in a static-time
    # overworld scene. The caller still owns its age, region and interaction gates.
    return FrozenClockWindow(window) | (Has('Flow of Time') & cycle) | can_play_song(Items.SUNS_SONG, bundle)


def starting_age(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return IsChild(bundle[0], options=[OptionFilter(StartingAge, StartingAge.option_child)]) | IsAdult(bundle[0], options=[OptionFilter(StartingAge, StartingAge.option_adult)])


def can_damage(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link can deal damage to enemies."""
    return (can_jump_slash(bundle) |
            has_explosives(bundle) |
            can_use_any([Items.FAIRY_SLINGSHOT, Items.FAIRY_BOW, Items.DINS_FIRE], bundle))


def can_attack(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link can attack enemies (damage or stun)."""
    return (can_damage(bundle) |
            can_use_any([Items.BOOMERANG, Items.HOOKSHOT], bundle))


def can_standing_shield(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link can use a shield for standing blocks."""
    return (can_use_any([Items.MIRROR_SHIELD, Items.DEKU_SHIELD], bundle) |
            (is_adult(bundle) & can_use(Items.HYLIAN_SHIELD, bundle)))


def can_shield(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link can use a shield for blocking or stunning."""
    return can_use_any([Items.MIRROR_SHIELD, Items.HYLIAN_SHIELD, Items.DEKU_SHIELD], bundle)


def take_damage(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Survive an ordinary one-heart hit (a single heart is not sufficient)."""
    return (can_use_any([Items.BOTTLE_WITH_FAIRY, Items.NAYRUS_LOVE], bundle)
            | effective_health_at_least(bundle, 2))


def survive_fall(bundle: tuple[Regions, "SohWorld"], damage_hearts: int = 2) -> Rule:
    """Survive a forced damaging drop. The landing cannot leave Link at 0 HP.

    Damage depends on drop height; audited short drops pass 1, severe
    dungeon falls use the conservative 2-heart requirement. Existing
    fairy / Nayru protections remain valid alternate survival methods.
    """
    if damage_hearts < 1:
        raise ValueError("A damaging fall must consume at least one heart")
    return (can_use_any([Items.BOTTLE_WITH_FAIRY, Items.NAYRUS_LOVE], bundle)
            | effective_health_at_least(bundle, damage_hearts + 1))


def can_bypass_gerudo_patrol(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Only guarded approaches need a card or usable ranged stun weapon.

    Unwatched fortress rooms and shuffled arrivals are *not* gated by
    this helper; placing it on whole regions would recreate softlocks.
    """
    # Guard actors do not spawn for Child Link. Entrance randomization can put
    # Child Link in the fortress, so never demand adult patrol equipment there.
    return (is_child(bundle)
            | (is_adult(bundle) & (has_item(Items.GERUDO_MEMBERSHIP_CARD, bundle)
                                   | can_use(Items.FAIRY_BOW, bundle))))


def can_do_trick(trick: Tricks, bundle: tuple[Regions, "SohWorld"]) -> Rule:
    # check if we have the trick enabled, the GLITCHED item is for Universal Tracker purposes.
    return OptionFilter(EnableAllTricks, True) | Has(Items.GLITCHED) | OptionFilter(TricksInLogic, trick.value, "contains")


def can_get_nighttime_gs(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return at_night(bundle) & (OptionFilter(SkullsSunSong, False) | can_use(Items.SUNS_SONG, bundle))


def can_break_pots(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Pot existence plus a break/lift method allowed in this scene.

    Possessing a weapon is insufficient in houses that disable its button.
    These region exceptions match sRestrictionFlags / native ItemUseAllowed;
    keep them here so both generation and UT use the same interaction rule.
    """
    soul = extreme_requirement(bundle, "shuffle_pot_soul", "Pot Soul")
    if bundle[0] in (Regions.KF_LINKS_HOUSE, Regions.KF_HOUSE_OF_TWINS,
                     Regions.KF_KNOW_IT_ALL_HOUSE, Regions.MARKET_MAN_IN_GREEN_HOUSE):
        # B and all combat C items are disabled; only lifting is available.
        return soul & can_grab(bundle)
    if bundle[0] == Regions.LLR_TALONS_HOUSE:
        # Lon Lon Buildings permits the B sword, but no combat C items.
        return soul & (can_grab(bundle) | can_use_sword(bundle))
    projectiles = [Items.BOOMERANG, Items.FAIRY_BOW, Items.FAIRY_SLINGSHOT]
    if bundle[0] != Regions.MARKET_GUARD_HOUSE:
        # Unlike the houses, the guardhouse allows normal combat except Hookshot.
        projectiles.append(Items.HOOKSHOT)
    return soul & (can_grab(bundle) | can_jump_slash(bundle) | has_explosives(bundle) |
                   can_use_any(projectiles, bundle))


def can_break_crates(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """A fixed crate needs its soul and Roll, explosives, or usable Hammer."""
    return extreme_requirement(bundle, "shuffle_crate_soul", "Crate Soul") & (
        extreme_requirement(bundle, "shuffle_roll", "Roll") |
        has_explosives(bundle) | can_use(Items.MEGATON_HAMMER, bundle))


def can_break_submerged_crate(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Break a fixed crate from the pool floor. Dry-side attacks are separate routes."""
    return (can_use(Items.IRON_BOOTS, bundle) &
            extreme_requirement(bundle, "shuffle_roll", "Roll") &
            extreme_requirement(bundle, "shuffle_crate_soul", "Crate Soul"))


def can_break_small_crates(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Small crates also support lifting and jumpslashes."""
    return extreme_requirement(bundle, "shuffle_crate_soul", "Crate Soul") & (
        extreme_requirement(bundle, "shuffle_roll", "Roll") | can_grab(bundle) |
        has_explosives(bundle) | can_jump_slash(bundle))


def can_bonk_trees(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """A tree soul does not supply the missing Roll action."""
    return extreme_requirement(bundle, "shuffle_tree_soul", "Tree Soul") & \
        extreme_requirement(bundle, "shuffle_roll", "Roll")


def can_hit_eye_targets(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link can hit eye switches/targets."""
    return can_use_any([Items.FAIRY_BOW, Items.FAIRY_SLINGSHOT], bundle)


def can_stun_deku(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link can stun Deku Scrubs."""
    return can_attack(bundle) | can_use(Items.NUTS, bundle) | can_reflect_nuts(bundle)


def can_reflect_nuts(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link can reflect Deku Nuts back at enemies."""
    return can_use(Items.DEKU_SHIELD, bundle) | (is_adult(bundle) & has_item(Items.HYLIAN_SHIELD, bundle))


def can_talk_hint_scrub(bundle) -> Rule:
    """Deku Tree's enemy scrub must surrender and finish its conversation.

    En_Hintnuts uses the enemy Deku Scrub Soul and becomes a BG actor while
    talking. It does not use merchant Scrub Soul or NPC Soul.
    """
    rule = has_extreme_enemy_soul(bundle, Enemies.MAD_SCRUB)
    mode = bundle[1].options.shuffle_speak.value
    if mode:
        rule &= Has("Speak" if mode == 1 else "Speak Deku")
    return rule


def deku_basement_torch(bundle) -> Rule:
    """The Room 3 floor plate lights Obj_Syokudai 0x03C2 (scene 0, flag 2)."""
    if not bundle[1].options.switch_flag_item.value:
        return True_()  # The plate is reachable on the lower platform.
    from ..SwitchDoors import effect_name
    return SwitchHas(effect_name((0, 2)))


def can_clear_deku_torch_web(bundle) -> Rule:
    # Web 5 (0x1080) checks burn flag 02 itself. Burning the cover
    # directly also clears it, but does not turn on the torch.
    return deku_basement_torch(bundle) | has_fire_source(bundle)


def can_burn_deku_scrub_web(bundle) -> Rule:
    # Web 4 (0x1FC9) covers Door 3. Neither an unlit stick nor an
    # ordinary arrow can ignite it without the lower platform's flame.
    return has_fire_source(bundle) | (deku_basement_torch(bundle) &
                                       can_use_any([Items.STICKS, Items.FAIRY_BOW], bundle))


def has_fire_source_with_torch(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link has a fire source that can be used with a torch."""
    return has_fire_source(bundle) | can_use(Items.STICKS, bundle)


def has_fire_source(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link has any fire source."""
    return can_use_any([Items.DINS_FIRE, Items.FIRE_ARROW], bundle)


def can_jump_slash_except_hammer(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link can perform a jump slash with any sword."""
    return can_use(Items.STICKS, bundle) | can_use_sword(bundle)


def can_jump_slash(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link can perform a jump slash at all"""
    return can_jump_slash_except_hammer(bundle) | can_use(Items.MEGATON_HAMMER, bundle)


def call_gossip_fairy_except_suns(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return can_use_any([Items.ZELDAS_LULLABY, Items.EPONAS_SONG, Items.SONG_OF_TIME], bundle)


def call_gossip_fairy(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return (call_gossip_fairy_except_suns(bundle) | can_use(Items.SUNS_SONG, bundle))


def can_break_lower_hives(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return extreme_requirement(bundle, "shuffle_beehive_soul", "Beehive Soul") & (
        can_break_upper_beehives(bundle) | can_use(Items.BOMB_BAG, bundle))


def can_break_upper_beehives(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return extreme_requirement(bundle, "shuffle_beehive_soul", "Beehive Soul") & (hookshot_or_boomerang(bundle) |
            (can_do_trick(Tricks.BOMBCHU_BEEHIVES, bundle) & can_use(Items.BOMBCHU_BAG, bundle)) |
            (OptionFilter(SlingbowBreakBeehives, True) & (can_use_any([Items.FAIRY_BOW, Items.FAIRY_SLINGSHOT], bundle))))


def can_open_storms_grotto(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    # Hidden holes must be discovered even when legacy trick flags are enabled.
    return can_use(Items.SONG_OF_STORMS, bundle) & has_item(Items.STONE_OF_AGONY, bundle)


def can_hit_at_range(bundle: tuple[Regions, "SohWorld"],
                     distance: EnemyDistance = EnemyDistance.CLOSE,
                     wall_or_floor: bool = True, in_water: bool = False) -> Rule:
    rule = False_()
    if distance == EnemyDistance.CLOSE:
        rule |= can_use(Items.MEGATON_HAMMER, bundle)
    if distance <= EnemyDistance.SHORT_JUMPSLASH:
        rule |= can_use(Items.KOKIRI_SWORD, bundle)
    if distance <= EnemyDistance.MASTER_SWORD_JUMPSLASH:
        rule |= can_use(Items.MASTER_SWORD, bundle)
    if distance <= EnemyDistance.LONG_JUMPSLASH:
        rule |= can_use_any([Items.BIGGORONS_SWORD, Items.STICKS], bundle)
    if distance <= EnemyDistance.BOMB_THROW and not in_water:
        rule |= can_use(Items.BOMB_BAG, bundle)
    if distance <= EnemyDistance.HOOKSHOT:
        wof = True_() if wall_or_floor else False_()
        rule |= can_use(Items.HOOKSHOT, bundle) | (wof & can_use(Items.BOMBCHUS_5, bundle))
    if distance <= EnemyDistance.LONGSHOT:
        rule |= can_use(Items.LONGSHOT, bundle)
    if distance <= EnemyDistance.FAR:
        rule |= can_use_any([Items.FAIRY_SLINGSHOT, Items.FAIRY_BOW], bundle)
    return rule

def _can_kill_enemy_combat(bundle: tuple[Regions, "SohWorld"], enemy: Enemies, distance: EnemyDistance = EnemyDistance.CLOSE,
                   wall_or_floor: bool = True, quantity: int = 1, timer: bool = False, in_water: bool = False) -> Rule:
    """
    Check if Link can kill a specific enemy at a given combat range.
    Based on the C++ Logic::CanKillEnemy implementation.

    Args:
        bundle: The standard bundle of state, regions, and the world class
        enemy: Enemy type (e.g., "gold_skulltula", "keese", etc.)
        distance: Combat range - "close", "short_jumpslash", "master_sword_jumpslash",
                     "long_jumpslash", "bomb_throw", "boomerang", "hookshot", "longshot", "far"
        wall_or_floor: Whether enemy is on wall or floor
        quantity: Number of enemies (for ammo considerations)
        timer: Whether there's a timer constraint
        in_water: Whether the fight is underwater
    """

    # Enemy-specific logic based on C++ implementation

    if enemy in [Enemies.GERUDO_GUARD, Enemies.BREAK_ROOM_GUARD]:
        return False_()
    #For some of the cases to use
    rule = False_()
    if enemy == Enemies.GOLD_SKULLTULA:
        rule = can_hit_at_range(bundle, distance, wall_or_floor, in_water)
        if distance <= EnemyDistance.LONGSHOT and wall_or_floor: 
            rule |= can_use(Items.BOMBCHUS_5, bundle)
        if distance <= EnemyDistance.BOOMERANG:
            rule |= can_use_any([Items.DINS_FIRE, Items.BOOMERANG], bundle)
        return rule
    if enemy == Enemies.BIG_SKULLTULA:
        rule = can_hit_at_range(bundle, distance, wall_or_floor, in_water)
        if distance <= EnemyDistance.BOOMERANG:
            rule |= can_use(Items.DINS_FIRE, bundle)
        return rule
    if enemy in [Enemies.GOHMA_LARVA, Enemies.MAD_SCRUB, Enemies.DEKU_BABA]:
        return can_attack(bundle)
    if enemy == Enemies.DODONGO:
        rule = can_use_sword(bundle) \
                | can_use_any([Items.MEGATON_HAMMER, Items.FAIRY_SLINGSHOT, Items.FAIRY_BOW], bundle) \
                | has_explosives(bundle)
        if quantity <= 5:
            rule |= can_use(Items.STICKS, bundle)
        return rule
    if enemy == Enemies.LIZALFOS:
        return (can_jump_slash(bundle)
                | can_use_any([Items.FAIRY_BOW, Items.FAIRY_SLINGSHOT], bundle)
                | has_explosives(bundle))

    if enemy in [Enemies.KEESE, Enemies.FIRE_KEESE]:
        rule = can_hit_at_range(bundle, distance, wall_or_floor, in_water)
        if distance == EnemyDistance.CLOSE:
            rule |= can_use(Items.KOKIRI_SWORD, bundle)
        if distance <= EnemyDistance.BOOMERANG:
            rule |= can_use(Items.BOOMERANG, bundle)
        if distance == EnemyDistance.SHORT_JUMPSLASH:
            rule |= can_use(Items.MEGATON_HAMMER, bundle)
        return rule
    if enemy == Enemies.BLUE_BUBBLE:
        return blast_or_smash(bundle) | can_use(Items.FAIRY_BOW, bundle) | \
            ((can_jump_slash_except_hammer(bundle) | can_use(Items.FAIRY_SLINGSHOT, bundle)) &
             (can_use(Items.NUTS, bundle) | hookshot_or_boomerang(bundle) | can_standing_shield(bundle)))

    if enemy == Enemies.DEAD_HAND:
        return can_use_sword(bundle) | (can_use(Items.STICKS, bundle) & can_do_trick(Tricks.BOTW_CHILD_DEADHAND, bundle))

    if enemy == Enemies.WITHERED_DEKU_BABA:
        # En_Karebaba's upright/spinning collider rejects sticks and hammer.
        return can_use_sword(bundle) | can_use(Items.BOOMERANG, bundle)

    if enemy in [Enemies.LIKE_LIKE, Enemies.FLOORMASTER]:
        return can_damage(bundle)

    if enemy == Enemies.STALFOS:
        rule = False_()
        if distance <= EnemyDistance.SHORT_JUMPSLASH:
            rule |= can_use_any([Items.MEGATON_HAMMER, Items.KOKIRI_SWORD], bundle)
        if distance <= EnemyDistance.MASTER_SWORD_JUMPSLASH:
            rule |= can_use(Items.MASTER_SWORD, bundle)
        if distance <= EnemyDistance.LONG_JUMPSLASH:
            rule |= can_use(Items.BIGGORONS_SWORD, bundle)
            if quantity <= 1:
                rule |= can_use(Items.STICKS, bundle)
        if distance <= EnemyDistance.BOMB_THROW and quantity <= 2 and not timer and not in_water:
            rule |= (can_use(Items.NUTS, bundle) | hookshot_or_boomerang(bundle)) & can_use(Items.BOMB_BAG, bundle)
        if distance <= EnemyDistance.HOOKSHOT and wall_or_floor:
            rule |= can_use(Items.BOMBCHUS_5, bundle)
        if distance <= EnemyDistance.FAR:
            rule |= can_use(Items.FAIRY_BOW, bundle)
        return rule

    if enemy == Enemies.IRON_KNUCKLE:
        return (can_use_sword(bundle) |
                can_use(Items.MEGATON_HAMMER, bundle) |
                has_explosives(bundle))

    if enemy == Enemies.FLARE_DANCER:
        return (can_use_any([Items.MEGATON_HAMMER, Items.HOOKSHOT], bundle)
                | (has_explosives(bundle)
                    & (can_jump_slash_except_hammer(bundle)
                         | can_use_any([Items.FAIRY_BOW, Items.FAIRY_SLINGSHOT, Items.BOOMERANG], bundle))))

    if enemy in [Enemies.WOLFOS, Enemies.WHITE_WOLFOS, Enemies.WALLMASTER]:
        return (can_jump_slash(bundle)
                | can_use_any([Items.FAIRY_BOW, Items.FAIRY_SLINGSHOT, Items.BOMBCHUS_5, Items.DINS_FIRE], bundle)
                | (can_use(Items.BOMB_BAG, bundle)
                    & can_use_any([Items.NUTS, Items.HOOKSHOT, Items.BOOMERANG], bundle)))

    if enemy == Enemies.GERUDO_WARRIOR:
        return can_jump_slash(bundle) | can_use(Items.FAIRY_BOW, bundle) | \
            (can_do_trick(Tricks.GF_WARRIOR_WITH_DIFFICULT_WEAPON, bundle) &
             can_use_any([Items.FAIRY_SLINGSHOT, Items.BOMBCHUS_5], bundle))

    if enemy in [Enemies.GIBDO, Enemies.REDEAD]:
        return can_jump_slash(bundle) | can_use(Items.DINS_FIRE, bundle)

    if enemy == Enemies.MEG:
        return can_use_any([Items.FAIRY_BOW, Items.HOOKSHOT], bundle) | has_explosives(bundle)

    if enemy == Enemies.ARMOS:
        return (blast_or_smash(bundle)
                | can_use_any([Items.MASTER_SWORD, Items.BIGGORONS_SWORD, Items.STICKS, Items.FAIRY_BOW], bundle)
                | (can_use_any([Items.NUTS, Items.HOOKSHOT, Items.BOOMERANG], bundle)
                    & can_use_any([Items.KOKIRI_SWORD, Items.FAIRY_SLINGSHOT], bundle)))

    if enemy == Enemies.GREEN_BUBBLE:
        return (can_jump_slash(bundle)
                | can_use_any([Items.FAIRY_BOW, Items.FAIRY_SLINGSHOT], bundle)
                | has_explosives(bundle))

    if enemy == Enemies.DINOLFOS:
        rule = can_jump_slash(bundle) | can_use_any([Items.FAIRY_BOW, Items.FAIRY_SLINGSHOT], bundle)
        if not timer:
            rule |= can_use(Items.BOMBCHUS_5, bundle)
        return rule
    if enemy == Enemies.TORCH_SLUG:
        return can_jump_slash(bundle) | has_explosives(bundle) | can_use(Items.FAIRY_BOW, bundle)

    if enemy == Enemies.FREEZARD:
        return (can_use_any([Items.MASTER_SWORD, Items.BIGGORONS_SWORD, Items.MEGATON_HAMMER, Items.STICKS,
                             Items.HOOKSHOT, Items.DINS_FIRE, Items.FIRE_ARROW], bundle)
                | has_explosives(bundle))

    if enemy == Enemies.SHELL_BLADE:
        return (can_jump_slash(bundle) | has_explosives(bundle)
                | can_use_any([Items.HOOKSHOT, Items.FAIRY_BOW, Items.DINS_FIRE], bundle))

    if enemy == Enemies.SPIKE:
        return (can_use_any([Items.MASTER_SWORD, Items.BIGGORONS_SWORD, Items.MEGATON_HAMMER, Items.STICKS,
                            Items.HOOKSHOT, Items.FAIRY_BOW, Items.DINS_FIRE], bundle)
                | has_explosives(bundle))

    if enemy == Enemies.STINGER:
        rule = can_hit_at_range(bundle, distance, wall_or_floor, in_water)
        if distance == EnemyDistance.SHORT_JUMPSLASH:
            rule |= can_use(Items.MEGATON_HAMMER, bundle)
        return rule
    
    if enemy == Enemies.BIG_OCTO:
        # If chasing octo is annoying but with rolls you can catch him, and you need rang to get into this room
        # without shenanigans anyway. Bunny makes it free
        # todo: should this have biggoron sword too?
        return can_use_any([Items.KOKIRI_SWORD, Items.STICKS, Items.MASTER_SWORD], bundle)

    if enemy == Enemies.GOHMA:
        return has_boss_soul(Items.GOHMAS_SOUL, bundle) & can_jump_slash(bundle) & \
            (can_use_any([Items.NUTS, Items.FAIRY_SLINGSHOT, Items.FAIRY_BOW], bundle)
             | hookshot_or_boomerang(bundle))

    if enemy == Enemies.KING_DODONGO:
        return (has_boss_soul(Items.KING_DODONGOS_SOUL, bundle) & can_jump_slash(bundle) &
                (can_use_any([Items.BOMB_BAG, Items.GORONS_BRACELET], bundle) |
                 (can_do_trick(Tricks.DC_DODONGO_CHU, bundle) & is_adult(bundle) & can_use(Items.BOMBCHUS_5, bundle))))

    if enemy == Enemies.BARINADE:
        return (has_boss_soul(Items.BARINADES_SOUL, bundle)
                & can_use(Items.BOOMERANG, bundle) & can_jump_slash_except_hammer(bundle))

    if enemy == Enemies.PHANTOM_GANON:
        return (has_boss_soul(Items.PHANTOM_GANONS_SOUL, bundle) & can_use_sword(bundle)
                & can_use_any([Items.HOOKSHOT, Items.FAIRY_BOW, Items.FAIRY_SLINGSHOT], bundle))

    if enemy == Enemies.VOLVAGIA:
        return has_boss_soul(Items.VOLVAGIAS_SOUL, bundle) & can_use(Items.MEGATON_HAMMER, bundle)

    if enemy == Enemies.MORPHA:
        return (has_boss_soul(Items.MORPHAS_SOUL, bundle) &
                (can_use(Items.HOOKSHOT, bundle) |
                (can_do_trick(Tricks.WATER_MORPHA_WITHOUT_HOOKSHOT, bundle) & has_item(Items.BRONZE_SCALE, bundle))) &
                (can_use_sword(bundle) | can_use(Items.MEGATON_HAMMER, bundle)))

    if enemy == Enemies.BONGO_BONGO:
        return has_boss_soul(Items.BONGO_BONGOS_SOUL, bundle) & \
            (can_use(Items.LENS_OF_TRUTH, bundle) | can_do_trick(Tricks.LENS_BONGO, bundle)) & can_use_sword(bundle) & \
            (can_use_any([Items.HOOKSHOT, Items.FAIRY_BOW, Items.FAIRY_SLINGSHOT], bundle) |
                can_do_trick(Tricks.SHADOW_BONGO, bundle))

    if enemy == Enemies.TWINROVA:
        return has_boss_soul(Items.TWINROVAS_SOUL, bundle) & can_use(Items.MIRROR_SHIELD, bundle) & \
            (can_use_sword(bundle) | can_use(Items.MEGATON_HAMMER, bundle))

    if enemy == Enemies.GANONDORF:
        # RANDOTODO: Trick to use hammer (no jumpslash) or stick (only jumpslash) instead of a sword to reflect the
        # energy ball and either of them regardless of jumpslashing to damage and kill ganondorf

        # Bottle is not taken into account since a sword, hammer or stick are required
        # for killing ganondorf and all of those can reflect the energy ball
        # This will not be the case once ammo logic in taken into account as
        # sticks are limited and using a bottle might become a requirement in that case
        return has_boss_soul(Items.GANONS_SOUL, bundle) & can_use(Items.LIGHT_ARROW, bundle) & can_use_sword(bundle)

    if enemy == Enemies.GANON:
        return has_boss_soul(Items.GANONS_SOUL, bundle) & can_use(Items.MASTER_SWORD, bundle)

    if enemy == Enemies.DARK_LINK:
        # RANDOTODO Dark link is buggy right now, retest when he is not
        return can_jump_slash(bundle) | can_use(Items.FAIRY_BOW, bundle)

    if enemy == Enemies.ANUBIS:
        # there's a restoration that allows beating them with mirror shield + some way to trigger their attack
        return has_fire_source(bundle)

    if enemy == Enemies.BEAMOS:
        return has_explosives(bundle)

    if enemy == Enemies.PURPLE_LEEVER:
        # dies on its own, so this is the conditions to spawn it (killing 10 normal leevers)
        # Sticks and Ice arrows work but will need ammo capacity logic
        # other methods can damage them but not kill them, and they run when hit, making them impractical
        return can_use_any([Items.MASTER_SWORD, Items.BIGGORONS_SWORD], bundle)

    if enemy == Enemies.TENTACLE:
        return can_use(Items.BOOMERANG, bundle)

    if enemy == Enemies.BARI:
        return (hookshot_or_boomerang(bundle)
                | can_use_any([Items.FAIRY_BOW, Items.STICKS, Items.MEGATON_HAMMER, Items.DINS_FIRE], bundle)
                | has_explosives(bundle)
                | (take_damage(bundle) & can_use_sword(bundle)))

    if enemy == Enemies.SHABOM:
        # RANDOTODO when you add better damage logic, you can kill this by taking hits
        return (can_use_any([Items.BOOMERANG, Items.NUTS, Items.DINS_FIRE, Items.ICE_ARROW], bundle)
                | can_jump_slash(bundle))

    if enemy == Enemies.OCTOROK:
        rule = can_reflect_nuts(bundle) | hookshot_or_boomerang(bundle) | can_use_any([Items.FAIRY_BOW, Items.FAIRY_SLINGSHOT, Items.BOMB_BAG], bundle)
        if wall_or_floor:
            rule |= can_use(Items.BOMBCHUS_5, bundle)
        return rule
    return False_()


def has_boss_soul(soul: Items, bundle: tuple[Regions, "SohWorld"]):
    # only check for possesion of gannons soul if the option 'on_plus_ganons' is selected
    if soul == Items.GANONS_SOUL:
        return OptionFilter(ShuffleBossSouls, [ShuffleBossSouls.option_off,ShuffleBossSouls.option_on], operator="in") | has_item(soul, bundle)
        
    return OptionFilter(ShuffleBossSouls, ShuffleBossSouls.option_off) | has_item(soul, bundle)


def can_pass_enemy(bundle: tuple[Regions, "SohWorld"], enemy: Enemies,
                   distance: EnemyDistance = EnemyDistance.CLOSE, wall_or_floor: bool = True) -> Rule:
    if enemy in {Enemies.GOLD_SKULLTULA, Enemies.GOHMA_LARVA, Enemies.LIZALFOS, Enemies.DODONGO, Enemies.MAD_SCRUB,
                 Enemies.KEESE, Enemies.FIRE_KEESE, Enemies.BLUE_BUBBLE, Enemies.DEAD_HAND, Enemies.DEKU_BABA,
                 Enemies.WITHERED_DEKU_BABA, Enemies.STALFOS, Enemies.FLARE_DANCER, Enemies.WOLFOS,
                 Enemies.WHITE_WOLFOS, Enemies.FLOORMASTER, Enemies.MEG, Enemies.ARMOS, Enemies.FREEZARD, Enemies.SPIKE,
                 Enemies.DARK_LINK, Enemies.ANUBIS, Enemies.WALLMASTER, Enemies.PURPLE_LEEVER, Enemies.OCTOROK}:
        return True_()

    if enemy == Enemies.GERUDO_GUARD:
        return (is_child(bundle) | (is_adult(bundle) & (
            can_do_trick(Tricks.PASS_GUARDS_WITH_NOTHING, bundle)
            | has_item(Items.GERUDO_MEMBERSHIP_CARD, bundle)
            | can_use_any([Items.FAIRY_BOW, Items.HOOKSHOT], bundle))))

    if enemy == Enemies.BREAK_ROOM_GUARD:
        return (is_child(bundle) | (is_adult(bundle) & (
            has_item(Items.GERUDO_MEMBERSHIP_CARD, bundle)
            | can_use_any([Items.FAIRY_BOW, Items.HOOKSHOT], bundle))))

    if enemy == Enemies.BIG_SKULLTULA:
        return (can_kill_enemy(bundle, enemy, distance, wall_or_floor)
                | can_use_any([Items.NUTS, Items.BOOMERANG], bundle))

    if enemy == Enemies.LIKE_LIKE:
        return (can_kill_enemy(bundle, enemy, distance, wall_or_floor)
                | can_use_any([Items.HOOKSHOT, Items.BOOMERANG], bundle))

    if enemy in [Enemies.GIBDO, Enemies.REDEAD]:
        return (can_kill_enemy(bundle, enemy, distance, wall_or_floor)
                | can_use_any([Items.HOOKSHOT, Items.SUNS_SONG], bundle))

    if enemy in [Enemies.IRON_KNUCKLE, Enemies.BIG_OCTO]:
        return can_kill_enemy(bundle, enemy, distance, wall_or_floor)

    if enemy == Enemies.GREEN_BUBBLE:
        return (can_kill_enemy(bundle, enemy, distance, wall_or_floor)
                | take_damage(bundle)
                | can_use_any([Items.NUTS, Items.BOOMERANG, Items.HOOKSHOT], bundle))

    return can_kill_enemy(bundle, enemy, distance, wall_or_floor)


def can_cut_shrubs(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Destroy a shrub; lifting grass additionally requires real Strength."""
    return (can_use_sword(bundle) | has_explosives(bundle) |
            can_use_any([Items.BOOMERANG, Items.MEGATON_HAMMER], bundle))



def can_collect_grass(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """En_Kusa: cut it, or lift with Grab AND Goron's Bracelet in either age.

    With shuffled Grab, physical Strength #1 grants only Grab; #2 grants the
    first real Strength tier. has_item follows that shift and also checks Grab.
    This matches the player's En_Kusa carry gate, not contact bushes.
    """
    return ((Has("Grass Soul") if bundle[1].options.shuffle_grass_soul.value == 1 else True_())
            & (can_cut_shrubs(bundle) | has_item(Items.GORONS_BRACELET, bundle)))


def hookshot_or_boomerang(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """Check if Link has hookshot or boomerang."""
    return can_use_any([Items.HOOKSHOT, Items.BOOMERANG], bundle)


def can_open_underwater_chest(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return (can_do_trick(Tricks.OPEN_UNDERWATER_CHEST, bundle) &
            can_use(Items.IRON_BOOTS, bundle) &
            can_use(Items.HOOKSHOT, bundle))


def can_open_overworld_door(key: Items, bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return OptionFilter(LockOverworldDoors, False) | has_item(Items.SKELETON_KEY, bundle) | has_item(key, bundle)


key_to_ring: dict[Items, Items] = {
    Items.FOREST_TEMPLE_SMALL_KEY: Items.FOREST_TEMPLE_KEY_RING,
    Items.FIRE_TEMPLE_SMALL_KEY: Items.FIRE_TEMPLE_KEY_RING,
    Items.WATER_TEMPLE_SMALL_KEY: Items.WATER_TEMPLE_KEY_RING,
    Items.BOTTOM_OF_THE_WELL_SMALL_KEY: Items.BOTTOM_OF_THE_WELL_KEY_RING,
    Items.SHADOW_TEMPLE_SMALL_KEY: Items.SHADOW_TEMPLE_KEY_RING,
    Items.GERUDO_FORTRESS_SMALL_KEY: Items.GERUDO_FORTRESS_KEY_RING,
    Items.TRAINING_GROUND_SMALL_KEY: Items.TRAINING_GROUND_KEY_RING,
    Items.SPIRIT_TEMPLE_SMALL_KEY: Items.SPIRIT_TEMPLE_KEY_RING,
    Items.GANONS_CASTLE_SMALL_KEY: Items.GANONS_CASTLE_KEY_RING,
    Items.TREASURE_GAME_SMALL_KEY: Items.TREASURE_GAME_KEY_RING,
}


def small_keys(key: Items, requiredAmount: int, bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return HasAny(Items.SKELETON_KEY, key_to_ring[key]) | Has(key, requiredAmount)


def can_get_enemy_drop(bundle: tuple[Regions, "SohWorld"], enemy: Enemies,
                       distance: EnemyDistance = EnemyDistance.CLOSE, aboveLink: bool = False) -> Rule:
    rule: Rule = can_kill_enemy(bundle, enemy, distance)
    if distance.value <= EnemyDistance.MASTER_SWORD_JUMPSLASH.value:
        return rule
    match enemy:
        case Enemies.GOLD_SKULLTULA:
            gs_rule: Rule = False_()
            if distance <= EnemyDistance.BOOMERANG:
                gs_rule |= can_use(Items.BOOMERANG, bundle)
            if distance <= EnemyDistance.HOOKSHOT:
                gs_rule |= can_use(Items.HOOKSHOT, bundle)
            if distance <= EnemyDistance.LONGSHOT:
                gs_rule |= can_use(Items.LONGSHOT, bundle)
            return rule & gs_rule
        case Enemies.KEESE:
            return rule
        case Enemies.FIRE_KEESE:
            return rule
        case _:
            if aboveLink:
                return rule
            default_rule: Rule = False_()
            if distance <= EnemyDistance.BOOMERANG:
                default_rule |= can_use(Items.BOOMERANG, bundle)
            if distance <= EnemyDistance.HOOKSHOT:
                default_rule |= can_use(Items.HOOKSHOT, bundle)
            if distance <= EnemyDistance.LONGSHOT:
                default_rule |= can_use(Items.LONGSHOT, bundle)
            return rule & default_rule
    return False_()

def can_detonate_bomb_flowers(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return can_use_any([Items.FAIRY_BOW, Items.DINS_FIRE], bundle) | has_explosives(bundle)


def can_detonate_upright_bomb_flower(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return (can_detonate_bomb_flowers(bundle)
            | has_item(Items.GORONS_BRACELET, bundle)
            | (can_do_trick(Tricks.BLUE_FIRE_MUD_WALLS, bundle)
                & blue_fire(bundle)
                & (effective_health_at_least(bundle, 1)
                     | can_use(Items.NAYRUS_LOVE, bundle))))

  
def get_group_name(item_group: GroupTag) -> str:
    return item_group.name.replace('_', " ")


def item_group_count_enough(item_group: str, count: int):
    return HasGroupUnique(item_group, count)


def has_enough_ocarina_buttons(bundle: tuple[Regions, "SohWorld"], amount: int) -> Rule:
    group_name = get_group_name(GroupTag.Ocarina_Button)
    # Duplicate copies of one button never make two playable pitches.
    return OptionFilter(ShuffleOcarinaButtons, False) | HasGroupUnique(group_name, amount)


def has_enough_stones(bundle: tuple[Regions, "SohWorld"], amount: int) -> Rule:
    group_name = get_group_name(GroupTag.Spiritual_Stone)
    return HasGroupUnique(group_name, amount)


def has_enough_medallions(amount: int) -> Rule:
    group_name = get_group_name(GroupTag.Medallion)
    return HasGroupUnique(group_name, amount)


dungeon_events: list[Events] = [Events.DEKU_TREE_COMPLETED, Events.DODONGOS_CAVERN_COMPLETED,
                                Events.JABU_JABUS_BELLY_COMPLETED, Events.FOREST_TEMPLE_COMPLETED,
                                Events.FIRE_TEMPLE_COMPLETED, Events.WATER_TEMPLE_COMPLETED,
                                Events.SPIRIT_TEMPLE_COMPLETED, Events.SHADOW_TEMPLE_COMPLETED]


def cleared_enough_dungeons(amount: int):
    return HasFromList(*dungeon_events, count=amount)


def has_bean_soul(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    """The soil actor needs its area soul for planting AND releasing bugs."""
    souls = {
        Regions.DMC_CENTRAL_LOCAL: "Death Mountain Crater Bean Soul",
        Regions.DEATH_MOUNTAIN_TRAIL: "Death Mountain Trail Bean Soul",
        Regions.DESERT_COLOSSUS: "Desert Colossus Bean Soul",
        Regions.GV_UPPER_STREAM: "Gerudo Valley Bean Soul",
        Regions.THE_GRAVEYARD: "Graveyard Bean Soul",
        Regions.KOKIRI_FOREST: "Kokiri Forest Bean Soul",
        Regions.LAKE_HYLIA: "Lake Hylia Bean Soul",
        Regions.LOST_WOODS: "Lost Woods Bridge Bean Soul",
        Regions.LW_BEYOND_MIDO: "Lost Woods Bean Soul",
        Regions.ZORA_RIVER: "Zora's River Bean Soul",
    }
    soul = souls.get(bundle[0])
    return extreme_requirement(bundle, "shuffle_bean_souls", soul) if soul else True_()


def can_spawn_soil_skull(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return is_child(bundle) & can_use(Items.BOTTLE_WITH_BUGS, bundle) & has_bean_soul(bundle)


def fire_timer_at_least(bundle: tuple[Regions, "SohWorld"], amount: int) -> Rule:
    return can_use(Items.GORON_TUNIC, bundle) | (HeartsAtLeast(amount=int(math.ceil(amount/8))) & can_do_trick(Tricks.FEWER_TUNIC_REQUIREMENTS, bundle))


def water_timer_at_least(bundle: tuple[Regions, "SohWorld"], amount: int) -> Rule:
    return can_swim(bundle) & (can_use(Items.ZORA_TUNIC, bundle) | (
        HeartsAtLeast(amount=int(math.ceil(amount/8))) & can_do_trick(Tricks.FEWER_TUNIC_REQUIREMENTS, bundle)))


@dataclasses.dataclass
class HeartsAtLeast(Rule, game="SOH-EXTREME"):
    amount: int
    def _instantiate(self, world: World) -> Rule.Resolved:
        return self.Resolved(player=world.player, amount = self.amount, caching_enabled=getattr(world, "rule_caching_enabled", False))
    class Resolved(Rule.Resolved):
        player: int
        amount: int
        def _evaluate(self, state: CollectionState) -> bool:
            return state._soh_extreme_heart_count[self.player] >= self.amount # type: ignore
        
        def item_dependencies(self) -> dict[str, set[int]]:
            return {str(item_id): {id(self)} for item_id in (Items.HEART_CONTAINER, Items.PIECE_OF_HEART, Items.PIECE_OF_HEART_WINNER)}
        
        @override
        def explain_json(self, state: CollectionState | None = None) -> list[JSONMessagePart]:
            verb = "Does not have " if state and not self(state) else "Has "
            messages: list[JSONMessagePart] = [{"type": "text", "text": verb}]
            if state:
                color = "green" if self(state) else "salmon"
                messages.append({"type": "color", "color": "cyan", "text": str(self.amount)})

                if self.amount > 1:
                    messages.append({"type": "color", "color": color, "text": " hearts "})
                else:
                    messages.append({"type": "color", "color": color, "text": " heart "})

                messages.append({"type": "text", "text": f"or more"})
            return messages
        
        @override
        def explain_str(self, state: CollectionState | None = None) -> str:
            if state is None:
                return str(self)
            prefix = "Has" if self(state) else "Does not have"
            return f"{prefix} {self.amount} or more"

        @override
        def __str__(self) -> str:
            return f"Has {self.amount} hearts or more"

def hearts_at_least(bundle: tuple[Regions, "SohWorld"], amount) -> Rule:
    return HeartsAtLeast(amount=amount)


def can_open_bomb_grotto(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return blast_or_smash(bundle) & has_item(Items.STONE_OF_AGONY, bundle)


def trade_quest_step(item: Items, bundle: tuple[Regions, "SohWorld"]) -> Rule:
    # If adult trade shuffle is off, it'll automatically assume the whole trade quest is complete as soon as claim check is obtained.

    rule: Rule = False_()
    # Since the original used fallthrough, we will loop through all trade quest items after this point too
    trade_items = [Items.POCKET_EGG, Items.COJIRO, Items.ODD_MUSHROOM, Items.ODD_POTION, Items.POACHERS_SAW, Items.BROKEN_GORONS_SWORD, Items.PRESCRIPTION, Items.WORLDS_FINEST_EYEDROPS, Items.CLAIM_CHECK]
    if item not in trade_items:
        return rule
    pos = trade_items.index(item)
    for i in range(pos, len(trade_items)):
        rule |= has_item(trade_items[i], bundle)
    return Filtered(has_item(Items.CLAIM_CHECK, bundle), options=[OptionFilter(ShuffleAdultTradeItems, False)]) \
        | Filtered(rule, options=[OptionFilter(ShuffleAdultTradeItems, True)])

@dataclasses.dataclass
class ItemsPlusGregEnough(Rule, game="SOH-EXTREME"):
    target: FieldResolver
    item_tag: GroupTag | list[Events]   # todo figure out a way to change dungeon events to a tag as well
    greg: FieldResolver
    def _instantiate(self, world: World) -> Rule.Resolved:
        world = cast("SohWorld", world)
        items = list()
        if isinstance(self.item_tag, list):
            items.extend(self.item_tag)
        else:
            for tag in self.item_tag:
                items.extend(world.item_name_groups[get_group_name(tag)])
        if self.greg.resolve(world) == 1: #reward, for both classes
            items.append(Items.GREG_THE_GREEN_RUPEE)
        return HasFromList(*items, count=self.target).resolve(world)

def can_build_rainbow_bridge(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    greg = FromOption(RainbowBridgeGregModifier)
    return OptionFilter(RainbowBridge, RainbowBridge.option_always_open) \
         | (OptionFilter(RainbowBridge, RainbowBridge.option_vanilla) & has_item(Items.SHADOW_MEDALLION, bundle) & has_item(Items.SPIRIT_MEDALLION, bundle) & can_use(Items.LIGHT_ARROW, bundle)) \
         | (OptionFilter(RainbowBridge, RainbowBridge.option_stones) & ItemsPlusGregEnough(target=FromOption(RainbowBridgeStonesRequired), item_tag=GroupTag.Spiritual_Stone, greg=greg)) \
         | (OptionFilter(RainbowBridge, RainbowBridge.option_medallions) & ItemsPlusGregEnough(target=FromOption(RainbowBridgeMedallionsRequired), item_tag=GroupTag.Medallion, greg=greg)) \
         | (OptionFilter(RainbowBridge, RainbowBridge.option_dungeon_rewards) & ItemsPlusGregEnough(target=FromOption(RainbowBridgeDungeonRewardsRequired), item_tag=GroupTag.Spiritual_Stone | GroupTag.Medallion, greg=greg)) \
         | (OptionFilter(RainbowBridge, RainbowBridge.option_dungeons) & ItemsPlusGregEnough(target=FromOption(RainbowBridgeDungeonsRequired), item_tag=dungeon_events, greg=greg)) \
         | (OptionFilter(RainbowBridge, RainbowBridge.option_tokens) & Has(Items.GOLD_SKULLTULA_TOKEN, count=FromOption(RainbowBridgeSkullTokensRequired))) \
         | (OptionFilter(RainbowBridge, RainbowBridge.option_greg) & Has(Items.GREG_THE_GREEN_RUPEE))


def can_trigger_lacs(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    if bundle[1].options.triforce_hunt.value:
        return has_item(Items.SHADOW_MEDALLION, bundle) & has_item(Items.SPIRIT_MEDALLION, bundle)
    greg = FromOption(GanonsCastleBossKeyGregModifier)
    return (OptionFilter(GanonsCastleBossKey, [GanonsCastleBossKey.option_vanilla, GanonsCastleBossKey.option_anywhere, GanonsCastleBossKey.option_lacs_vanilla], operator="in") & has_item(Items.SHADOW_MEDALLION, bundle) & has_item(Items.SPIRIT_MEDALLION, bundle)) \
         | (OptionFilter(GanonsCastleBossKey, GanonsCastleBossKey.option_lacs_stones) & ItemsPlusGregEnough(target=FromOption(GanonsCastleBossKeyStonesRequired), item_tag=GroupTag.Spiritual_Stone, greg=greg))\
         | (OptionFilter(GanonsCastleBossKey, GanonsCastleBossKey.option_lacs_medallions) & ItemsPlusGregEnough(target=FromOption(GanonsCastleBossKeyMedallionsRequired), item_tag=GroupTag.Medallion, greg=greg)) \
         | (OptionFilter(GanonsCastleBossKey, GanonsCastleBossKey.option_lacs_dungeon_rewards) & ItemsPlusGregEnough(target=FromOption(GanonsCastleBossKeyDungeonRewardsRequired), item_tag=GroupTag.Spiritual_Stone | GroupTag.Medallion, greg=greg)) \
         | (OptionFilter(GanonsCastleBossKey, GanonsCastleBossKey.option_lacs_dungeons) & ItemsPlusGregEnough(target=FromOption(GanonsCastleBossKeyDungeonsRequired), item_tag=dungeon_events, greg=greg)) \
         | (OptionFilter(GanonsCastleBossKey, GanonsCastleBossKey.option_lacs_skull_tokens) & Has(Items.GOLD_SKULLTULA_TOKEN, count=FromOption(GanonsCastleBossKeySkullTokensRequired)))



def effective_health_at_least(bundle: tuple[Regions, "SohWorld"], count: int) -> Rule:
    """Read the actual randomized heart total, never a constant placeholder.

    No damage multiplier option is currently exposed by SOH-EXTREME;
    requests here are in ordinary hearts. Heart changes invalidate rule
    caches through HeartsAtLeast's item dependencies.
    """
    if count <= 0:
        return True_()
    return HeartsAtLeast(amount=count)


def is_fire_loop_unlocked(bundle: tuple[Regions, "SohWorld"]) -> Rule:
    return False_(options=[OptionFilter(SmallKeyShuffle, [SmallKeyShuffle.option_anywhere, SmallKeyShuffle.option_overworld, SmallKeyShuffle.option_any_dungeon], operator="in")], filtered_resolution=True)


def can_ground_jump(bundle: tuple[Regions, "SohWorld"], hasBombFlower: bool = False) -> Rule:
    if hasBombFlower:
        return (can_do_trick(Tricks.GROUND_JUMP, bundle)
                & can_standing_shield(bundle)
                & (can_use(Items.BOMB_BAG, bundle) | has_item(Items.GORONS_BRACELET, bundle)))
    else:
        return (can_do_trick(Tricks.GROUND_JUMP, bundle)
                & can_standing_shield(bundle)
                & can_use(Items.BOMB_BAG, bundle))

def can_clear_stalagmite(bundle: tuple[Regions, "SohWorld"]):
    # Native explicitly accepts Giant's Knife, even though the general sword
    # helper intentionally omits this breakable weapon.
    return can_jump_slash(bundle) | has_explosives(bundle) | can_use(Items.GIANTS_KNIFE, bundle)


@dataclasses.dataclass
class CanWinTriforceHunt(Rule, game="SOH-EXTREME"):
    def _instantiate(self, world: "SohWorld") -> Rule.Resolved: # type: ignore
        return self.Resolved(player = world.player, caching_enabled=getattr(world, "rule_caching_enabled", False))

    class Resolved(Rule.Resolved):
        item_name: str = str(Items.TRIFORCE_PIECE)
        player: int
        def _evaluate(self, state: CollectionState) -> bool:
            return state.prog_items[self.player][self.item_name] >= cast("SohWorld", state.multiworld.worlds[self.player]).triforce_pieces_required

        def item_dependencies(self) -> dict[str, set[int]]:
            return {self.item_name: {id(self)}}
        
        @override
        def explain_json(self, state: CollectionState | None = None) -> list[JSONMessagePart]:
            amount = cast("SohWorld", state.multiworld.worlds[self.player]).triforce_pieces_required
            verb = "Does not have " if state and not self(state) else "Has "
            messages: list[JSONMessagePart] = [{"type": "text", "text": verb}]
            if state:
                color = "green" if self(state) else "salmon"
                messages.append({"type": "color", "color": "cyan", "text": str(amount)})

                if amount > 1:
                    messages.append({"type": "color", "color": color, "text": " Triforce Pieces "})
                else:
                    messages.append({"type": "color", "color": color, "text": " Triforce Piece "})

                messages.append({"type": "text", "text": f"or more"})
            return messages
        
        @override
        def explain_str(self, state: CollectionState | None = None) -> str:
            if state is None:
                return str(self)
            prefix = "Has" if self(state) else "Does not have"
            return f"{prefix} {str(cast("SohWorld", state.multiworld.worlds[self.player]).triforce_pieces_required)} Triforce Pieces or more"

        @override
        def __str__(self) -> str:
            return f"Has enough Triforce Pieces to win"


class SohHeartState(LogicMixin):
    # tracking how many hearts the player has instead of checking the collection state every time
    _soh_extreme_piece_of_heart_count: Counter[int]
    _soh_extreme_heart_count: Counter[int]

    def init_mixin(self, parent: MultiWorld):
        soh_players = list(parent.get_game_players(
            "SOH-EXTREME") + parent.get_game_groups("SOH-EXTREME"))
        self._soh_extreme_piece_of_heart_count = Counter()
        self._soh_extreme_heart_count = Counter({player: cast("SohWorld", parent.worlds[player]).options.starting_hearts.value for player in soh_players})

    def copy_mixin(self, ret: CollectionState) -> CollectionState:
        ret._soh_extreme_piece_of_heart_count = Counter(self._soh_extreme_piece_of_heart_count)  # type: ignore # noqa
        ret._soh_extreme_heart_count = Counter(self._soh_extreme_heart_count)  # type: ignore # noqa
        return ret


# SOH-EXTREME 0.11.12: use the same per-species souls for traversal and enemy
# locations. A room-clear event may not certify kills while its enemies are absent.
_EXTREME_ENEMY_SOULS = {
    Enemies.STALFOS: 'Stalfos Soul',
    Enemies.OCTOROK: 'Octorok Soul',
    Enemies.WALLMASTER: 'Wallmaster Soul',
    Enemies.DODONGO: 'Dodongo Soul',
    Enemies.KEESE: 'Keese Soul',
    Enemies.FIRE_KEESE: 'Keese Soul',
    Enemies.LIZALFOS: 'Lizalfos and Dinolfos Soul',
    Enemies.DINOLFOS: 'Lizalfos and Dinolfos Soul',
    Enemies.GOHMA_LARVA: 'Gohma Larva Soul',
    Enemies.SHABOM: 'Shabom Soul',
    Enemies.BARI: 'Biri and Bari Soul',
    Enemies.TORCH_SLUG: 'Torch Slug Soul',
    Enemies.ARMOS: 'Armos Soul',
    Enemies.DEKU_BABA: 'Deku Baba Soul',
    Enemies.WITHERED_DEKU_BABA: 'Deku Baba Soul',
    Enemies.MAD_SCRUB: 'Deku Scrub Soul',
    Enemies.BLUE_BUBBLE: 'Bubble Soul',
    Enemies.GREEN_BUBBLE: 'Bubble Soul',
    Enemies.BEAMOS: 'Beamos Soul',
    Enemies.FLOORMASTER: 'Floormaster Soul',
    Enemies.REDEAD: 'Redead and Gibdo Soul',
    Enemies.GIBDO: 'Redead and Gibdo Soul',
    Enemies.FLARE_DANCER: 'Flare Dancer Soul',
    Enemies.DEAD_HAND: 'Dead Hand Soul',
    Enemies.SHELL_BLADE: 'Shell Blade Soul',
    Enemies.LIKE_LIKE: 'Like Like Soul',
    Enemies.SPIKE: 'Spike Soul',
    Enemies.ANUBIS: 'Anubis Soul',
    Enemies.IRON_KNUCKLE: 'Iron Knuckle Soul',
    Enemies.FREEZARD: 'Freezard Soul',
    Enemies.STINGER: 'Stinger Soul',
    Enemies.WOLFOS: 'Wolfos Soul',
    Enemies.WHITE_WOLFOS: 'Wolfos Soul',
    Enemies.TENTACLE: 'Jabu Jabu Tentacle Soul',
    Enemies.DARK_LINK: 'Dark Link Soul',
    Enemies.GERUDO_WARRIOR: 'Gerudo Thief Soul',
    Enemies.MEG: 'Poe Sister Soul',
    Enemies.BIG_OCTO: 'Big Octo Soul',
    Enemies.PURPLE_LEEVER: 'Leever Soul',
}

def has_extreme_enemy_soul(bundle, enemy):
    options = bundle[1].options
    if enemy in (Enemies.GOLD_SKULLTULA, Enemies.BIG_SKULLTULA):
        option = getattr(options, "shuffle_skulltula_soul", None)
        return Has("Skulltula Soul") if option is not None and option.value else True_()
    mode = getattr(options, "shuffle_enemy_soul", None)
    if mode is None or not mode.value:
        return True_()
    if mode.value == 1:
        return Has("Enemy Soul")
    soul = _EXTREME_ENEMY_SOULS.get(enemy)
    return Has(soul) if soul is not None else True_()

def can_kill_enemy(bundle, enemy, distance=EnemyDistance.CLOSE, wall_or_floor=True,
                   quantity=1, timer=False, in_water=False):
    return has_extreme_enemy_soul(bundle, enemy) & _can_kill_enemy_combat(
        bundle, enemy, distance, wall_or_floor, quantity, timer, in_water)
