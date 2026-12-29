"""First conversation identities, independent of shop shelves and NPC rewards.

IDs are permanent. Do not sort/renumber the catalogue when adding a character.
Old seeds retain SpeechLocations.py via their absent identity-version field.
"""
import json
from dataclasses import dataclass
from importlib.resources import files
from rule_builder.rules import And, Or, Has, CanReachRegion
from ._vendor_oot_soh import LogicHelpers as H
from ._vendor_oot_soh.Enums import Regions, Items, Events
from ._vendor_oot_soh.Options import FortressCarpenters

IDENTITY_VERSION = 2
CATALOG_REVISION = 1
# One-time story conversations can disappear permanently. Keep their catalogue
# identities for old seeds, but never place items on them in new seeds.
NEW_SEED_EXCLUSIONS = frozenset({10000096, 10000099})  # Nabooru, Princess Ruto
CATALOG = tuple(json.loads(files(__package__).joinpath("NpcSpeechCatalog.json").read_text(encoding="utf-8")))
NAME_TO_ID = {e["name"]: e["id"] for e in CATALOG}
BY_NAME = {e["name"]: e for e in CATALOG}
LANGUAGES = ("Deku", "Gerudo", "Goron", "Hylian", "Kokiri", "Zora")
# Every real conversation needs NPC Soul when it is shuffled. The Kokiri
# exit boy retains blocking collision while hidden, but has no talk exception.


@dataclass
class ConversationRegion(CanReachRegion, game="SOH-EXTREME"):
    """Region access under SohLocation's current child/adult evaluation.

    The generic region-rule cache has no age in its key. Do not reuse a child
    result for an adult route, or an adult result for a child-only NPC.
    """
    class Resolved(CanReachRegion.Resolved):
        force_recalculate = True


def identity_version(world):
    return int(world.passthrough.get("npc_speech_identity_version", 1)) if world.using_ut else IDENTITY_VERSION


def catalog_revision(world):
    return int(world.passthrough.get("npc_speech_catalog_revision", 0)) if world.using_ut else CATALOG_REVISION


def active_entries(world):
    from .AgeInteractions import include_source
    for e in CATALOG:
        if catalog_revision(world) >= 1 and e["id"] in NEW_SEED_EXCLUSIONS:
            continue
        # Skip Child Zelda begins with this first conversation completed and
        # closes the normal approach to the courtyard. Do not place a random
        # item behind a conversation that can no longer occur. Preserve a
        # previously generated server's explicit active-location manifest.
        if e["id"] == 10000100 and world.options.skip_child_zelda.value:
            if not (world.using_ut and e["id"] in
                    world.passthrough.get("extreme_active_locations", ())):
                continue
        if not include_source(world, e["id"]):
            continue
        # Native one-time scrubs are not spawned when Scrub Shuffle is off.
        if e.get("native_rc") in ("RC_LW_DEKU_SCRUB_NEAR_BRIDGE", "RC_HF_DEKU_SCRUB_GROTTO",
                                   "RC_LW_DEKU_SCRUB_GROTTO_FRONT") and not world.options.shuffle_scrubs.value:
            continue
        yield e


def scrub_conversation_parent(world, entry, stock_locations_by_name, native_resolver):
    """Resolve the physical scrub independently of whether its reward is shuffled.

    add_locations records each authored refill actor's parent even when its
    reward location is disabled. Reuse only that parent, not the reward's price
    or purchase rule. The conversation retains its own Soul/stun/speech gates.
    """
    from ._vendor_oot_soh.Locations import location_data_table
    stock_name = next((str(name) for name, data in location_data_table.items()
                       if data.loc_id == entry["anchor"]), None)
    anchor = stock_locations_by_name.get(stock_name)
    if anchor is not None:
        return anchor.parent_region
    source = getattr(world, "_extreme_refill_source_rules", {}).get(stock_name)
    if source is not None:
        return world.get_region(str(source[0]))
    # Keep the legacy resolver as a checked fallback; never place at Menu or
    # silently delete an NPC to conceal invalid catalogue data.
    return native_resolver(entry["native_region"])


def conversation_rule(world, entry, scrub_region=None):
    o = world.options
    rules = []
    if any(match[0] == "ACTOR_EN_SKJ" for match in entry["matches"]):
        rules.append(H.can_interact_skull_kid((Regions.LOST_WOODS, world)))
    if o.shuffle_speak.value == 1:
        rules.append(Has("Speak"))
    elif o.shuffle_speak.value == 2:
        rules.append(Or(*(Has("Speak " + lang) for lang in LANGUAGES)) if entry["language"] == "Any"
                     else Has("Speak " + entry["language"]))
    routes = entry["routes"]
    if entry.get("native_rc"):
        # Native identity carries the exact grotto/dungeon parent. No money,
        # wallet, shop stock, or reward-specific requirements for a conversation.
        if o.shuffle_npc_soul.value:
            rules.append(H.extreme_requirement((Regions(scrub_region), world), "shuffle_npc_soul", "NPC Soul"))
        region = Regions(scrub_region)
        b = (region, world)
        rules.append(H.can_stun_deku(b))
        if o.shuffle_business_scrub_soul.value:
            rules.append(Has("Scrub Soul"))
        # These surface merchants only spawn as child. Lost Woods grotto
        # merchants are present in both ages; sharing the LW prefix does not
        # give them the surface actors' age restriction.
        rc = entry["native_rc"]
        if rc in ("RC_DMC_DEKU_SCRUB", "RC_LW_DEKU_SCRUB_NEAR_BRIDGE",
                  "RC_LW_DEKU_SCRUB_NEAR_DEKU_THEATER_LEFT", "RC_LW_DEKU_SCRUB_NEAR_DEKU_THEATER_RIGHT") or \
                rc.startswith(("RC_DEKU_TREE_", "RC_JABU_JABUS_BELLY_")):
            rules.append(H.is_child(b))
        return And(*rules)
    alternatives = []
    for route in routes:
        # Skip Child Zelda completes these one-time castle/forest conversations.
        # Their repeatable alternatives elsewhere retain their own physical gates.
        if "before_child_zelda" in route["gates"] and o.skip_child_zelda.value:
            continue
        # Fast mode pre-rescues carpenters 1/2/3; free mode pre-rescues all
        # four. Only actors still in prison provide a prison conversation.
        # Keep every identity: pre-rescued carpenters can be met in the tent
        # and their childhood Kakariko conversations remain the same checks.
        if "carpenter_prison" in route["gates"]:
            carpenter = entry["matches"][0][3]
            if (o.fortress_carpenters.value == FortressCarpenters.option_free or
                    (o.fortress_carpenters.value == FortressCarpenters.option_fast and carpenter != 0)):
                continue
        region = Regions[route["region"]]
        b = (region, world)
        # SohLocation evaluates its rules with an age already selected. In that
        # context IsChild/IsAdult only check the age; they do not test the named
        # region. These NPCs have Menu as their parent to support moving actors,
        # so every alternative must explicitly require its physical region too.
        gates = [ConversationRegion(str(region)),
                 H.is_child(b) if route["age"] == "child" else H.is_adult(b)
                 if route["age"] == "adult" else (H.is_child(b) | H.is_adult(b))]
        if region == Regions.GC_DARUNIAS_CHAMBER and route["age"] == "child":
            from ._vendor_oot_soh.location_access.overworld.goron_city import child_chamber_access
            gates.append(child_chamber_access(b))
        if o.shuffle_npc_soul.value:
            gates.append(H.extreme_requirement(b, "shuffle_npc_soul", "NPC Soul"))
        if route["time"] != "either":
            gates.append(H.at_day(b) if route["time"] == "day" else H.at_night(b))
        if entry['id'] == 10000012 and route['region'] == 'THE_GRAVEYARD':
            gates.append(H.at_clock_window(b, 'dampe'))
        for gate in route["gates"]:
            if gate == "climb":
                if o.shuffle_climb.value: gates.append(Has("Climb"))
            elif gate == "swim": gates.append(H.can_swim(b))
            elif gate == "blue_fire": gates.append(H.blue_fire(b))
            elif gate == "before_child_zelda": pass  # Presence filtered above.
            elif gate == "reflect": gates.append(H.can_reflect_nuts(b))
            elif gate == "Deku Scrub Soul":
                if o.shuffle_enemy_soul.value:
                    gates.append(Has("Enemy Soul" if o.shuffle_enemy_soul.value == 1 else gate))
            elif gate == "carpenters":
                # Rescuing every carpenter does NOT protect Link from Gerudo
                # patrols. Only the Membership Card makes these guarded NPC
                # conversations safe; a ranged stun is a traversal bypass,
                # not the authority to talk to the guards or residents.
                # Keep region, age, language and NPC Soul gates above intact.
                gates.append(H.has_item(Items.GERUDO_MEMBERSHIP_CARD, b))
            elif gate == "carpenter_prison":
                pass  # First talk through the bars precedes the fight/key/rescue.
            elif gate == "carpenter_tent":
                carpenter = entry["matches"][0][3]
                if not (o.fortress_carpenters.value == FortressCarpenters.option_free or
                        (o.fortress_carpenters.value == FortressCarpenters.option_fast and carpenter != 0)):
                    gates.append(H.has_item(Events.RESCUED_ALL_CARPENTERS, b))
            elif gate == "stop_goron":
                gates.append(H.has_explosives(b) | (H.is_adult(b) &
                    (H.has_item(Items.GORONS_BRACELET, b) | H.can_use(Items.FAIRY_BOW, b))))
            elif gate == "bow":
                # The archery host can be SPOKEN TO without playing archery.
                # Its 1000/1500-point item checks independently require Bow,
                # Epona and the other minigame prerequisites.
                if entry["id"] != 10000027:
                    gates.append(H.can_use(Items.FAIRY_BOW, b))
            elif gate == "sarias_song": gates.append(H.can_use(Items.SARIAS_SONG, b))
            elif gate == "ocarina": gates.append(H.can_use(Items.FAIRY_OCARINA, b))
            elif gate == "midos_house":
                gates.append(ConversationRegion(str(Regions.KF_MIDOS_HOUSE)) &
                             H.is_child((Regions.KF_MIDOS_HOUSE, world)))
            elif gate == "theater_mask": gates.append(H.has_item(Events.CAN_BORROW_SKULL_MASK, b))
            else: gates.append(Has(gate))
        alternatives.append(And(*gates))
    rules.append(Or(*alternatives))
    return And(*rules)


def display_region(location):
    if hasattr(location, "_er_display_region"): return location._er_display_region
    name = location.name.removesuffix(" [Adult]")
    entry = BY_NAME.get(name)
    if entry and entry["routes"]:
        age = "adult" if name != location.name else "child" if getattr(
            location, "_extreme_age_child_guard", False) else None
        route = next((r for r in entry["routes"] if not age or r["age"] in (age, "either")),
                     entry["routes"][0])
        return str(Regions[route["region"]])
    return str(location.parent_region.name) if location.parent_region else ""
