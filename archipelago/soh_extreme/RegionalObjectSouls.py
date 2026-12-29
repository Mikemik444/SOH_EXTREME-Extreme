"""Area-scoped Pot and Boulder Souls; order matches native RCAREA enums/receipts.

Pot/Boulder Sanity never affects these gates. One Soul unlocks its corresponding
physical category in one named map area, regardless of whether sanity is on.
"""
from __future__ import annotations

from functools import lru_cache

from ._vendor_oot_soh.Locations import LocTag, location_data_table

AREA_NAMES = ('Kokiri Forest', 'Lost Woods', 'Sacred Forest Meadow', 'Hyrule Field', 'Lake Hylia', 'Gerudo Valley', 'Gerudo Fortress', 'Haunted Wasteland', 'Desert Colossus', 'Hyrule Market', 'Hyrule Castle', 'Kakariko Village', 'Graveyard', 'Death Mountain Trail', 'Goron City', 'Death Mountain Crater', "Zora's River", "Zora's Domain", "Zora's Fountain", 'Lon Lon Ranch', 'Deku Tree', "Dodongo's Cavern", "Jabu Jabu's Belly", 'Forest Temple', 'Fire Temple', 'Water Temple', 'Spirit Temple', 'Shadow Temple', 'Bottom of the Well', 'Ice Cavern', 'Gerudo Training Ground', "Ganon's Castle")
BASE_IDS = {"Pot Soul": 9503000, "Normal Boulder Soul": 9503100,
            "Silver Boulder Soul": 9503200, "Golden Boulder Soul": 9503300, "Red Boulder Soul": 9503400, "Rock Soul": 9503500, "NPC Soul": 9503600}

# These aliases are the actual official AP location-tag spelling.
TAG_ALIASES = {"Deku Tree": "Great_Deku_Tree", "Hyrule Market": "Hyrule_Market",
 "Haunted Wasteland": "Haunted_Wasteland", "Jabu Jabu's Belly": "Jabu_Jabus_Belly",
 "Dodongo's Cavern": "Dodongos_Cavern", "Ganon's Castle": "Ganons_Castle",
 "Zora's River": "Zoras_River", "Zora's Domain": "Zoras_Domain",
 "Zora's Fountain": "Zoras_Fountain", "Gerudo Training Ground": "Gerudo_Training_Ground"}

@lru_cache(maxsize=1)
def npc_soul_areas():
    """Physical speakers, including non-shuffled scrubs and story actors."""
    from types import SimpleNamespace
    from .NpcSpeech import CATALOG
    from ._vendor_oot_soh.Enums import Regions

    # Keep actors such as Ruto and Nabooru even where the one-shot speech
    # reward is excluded. Their roles in the dungeon still exist.
    areas = {area_from_region(Regions[route["region"]])
             for conversation in CATALOG for route in conversation["routes"]}
    tags = (LocTag.Scrub | LocTag.Shop | LocTag.Merchant | LocTag.Trade_Location |
            LocTag.Shooting_Minigame | LocTag.House_of_Skulltula_Reward)
    for name, info in location_data_table.items():
        if (info.tags or LocTag(0)) & tags:
            areas.add(area_for_location(SimpleNamespace(name=name, parent_region=SimpleNamespace(name=""))))
    # Sheik's Serenade reward has no repeatable NPC speech entry.
    areas.add("Ice Cavern")
    return frozenset(areas)


def active_souls(kind, mode, *, revision=1, extra_pot_areas=()):
    """Create regional Souls only where their physical interaction exists.

    The physical census is independent of Boulder Sanity: turning boulder
    checks off must not remove Souls needed to traverse boulder-gated routes.
    """
    if mode == 0:
        return ()
    if mode == 1:
        return (kind,)
    if mode in (2, 3):
        areas = (boulder_soul_areas(kind) if kind in BOULDER_SOUL_KINDS else
                 rock_soul_areas() if kind == "Rock Soul" else
                 pot_soul_areas() if kind == "Pot Soul" else
                 npc_soul_areas() if kind == "NPC Soul" and revision else AREA_NAMES)
        if kind == "Pot Soul" and extra_pot_areas:
            # MQ can add physical pots in an otherwise empty area (e.g. GTG).
            # Keep the cached regular census and existing area receipt IDs intact.
            areas = areas.union(extra_pot_areas)
        if not revision and kind == "Normal Boulder Soul":
            areas = areas - {"Spirit Temple"}
        regional = tuple(f"{kind} - {area}" for area in AREA_NAMES if area in areas)
        return ((kind,) + regional) if mode == 3 else regional
    raise ValueError(f"Unknown {kind} mode: {mode}")


BOULDER_SOUL_KINDS = frozenset((
    "Normal Boulder Soul", "Red Boulder Soul", "Silver Boulder Soul", "Golden Boulder Soul"
))


def boulder_soul_areas(kind):
    """Physical-area census of the four non-interchangeable boulder actors.

    Fork boulder checks are tied to actual actors, not to the shuffled check
    destination. Entrances count too, including covered grottos when their
    boulder sanity check has been disabled. The two Gold-Gauntlets obstacles
    are non-check obstructions in Castle Grounds / Ganon's Castle. The heavy
    block in GTG is a *Silver Gauntlets push block*, not a golden boulder.
    """
    if kind not in BOULDER_SOUL_KINDS:
        raise ValueError(f"Not a Boulder Soul category: {kind!r}")

    from .ForkLocations import FORK_LOCATIONS
    from .BoulderEntrances import ENDPOINT_SOUL_KINDS
    from importlib.resources import files
    import json

    def classify(rc):
        if "SILVER_BOULDER" in rc:
            return "Silver Boulder Soul"
        if "GOLDEN_BOULDER" in rc or "GOLD_BOULDER" in rc:
            return "Golden Boulder Soul"
        if any(token in rc for token in ("BRONZE_BOULDER", "RED_BOULDER", "HAMISHI")):
            return "Red Boulder Soul"
        return "Normal Boulder Soul"

    areas = {area_from_region(str(fork.region)) for fork in FORK_LOCATIONS
             if fork.family == "boulder" and classify(fork.rc) == kind}

    # Physical covered entrances have to count even when their object sanity
    # checks are disabled. Only source endpoints matter with shuffled entrances.
    if kind in ENDPOINT_SOUL_KINDS.values():
        catalog = json.loads(files(__package__).joinpath('EntranceCatalog.json').read_text(encoding='utf-8'))
        for entry in catalog:
            if ENDPOINT_SOUL_KINDS.get(entry['id']) == kind:
                areas.add(area_from_region(entry['source']))

    if kind == "Normal Boulder Soul":
        # Bg_Jya_Bombchuiwa seals the child-climb sunlight shaft. This
        # vanilla route is gated even though the actor has no sanity check.
        areas.add("Spirit Temple")

    if kind == "Golden Boulder Soul":
        # The Golden-Gauntlets moveable obstruction at the fairy fountain and
        # the one inside Ganon's Castle are not in ForkLocations (not checks).
        areas.update(("Hyrule Castle", "Ganon's Castle"))

    if not areas <= set(AREA_NAMES):
        raise ValueError(f"Unknown physical area(s) for {kind}: {areas - set(AREA_NAMES)!r}")
    return frozenset(areas)

def pot_soul_areas():
    """Native physical Pot locations, independent of pot-check shuffle options.

    Do not generate Pot Souls for empty areas.  Read directly from official
    location tags, retaining the original AREA_NAMES order/receipt IDs.
    Unshuffled physical pots remain gated even when their sanity is disabled.
    """
    pot_tag = LocTag.Pot
    areas = set()
    for data in location_data_table.values():
        tags = data.tags or LocTag(0)
        if not (tags & pot_tag):
            continue
        for area in AREA_NAMES:
            key = TAG_ALIASES.get(area, area.replace(" ", "_").replace("'", ""))
            tag = getattr(LocTag, key, None)
            if tag is not None and tags & tag:
                areas.add(area)
                break
        else:
            # Native pot checks inside the Gerudo hideout belong to GF.
            if tags & getattr(LocTag, 'Thieves_Hideout', LocTag(0)):
                areas.add('Gerudo Fortress')
            else:
                raise ValueError('Pot check has no registered physical area: '+str(tags))
    return frozenset(areas)


@lru_cache(maxsize=1)
def rock_soul_areas():
    """Areas containing real small rocks or rock-covered entrances.

    A Rock Soul is not filler for an area with no small En_Ishi objects.
    Include native rock sanity checks and bug rocks even when those check
    families are disabled; entrances may remain blocked by those rocks.
    """
    from .ForkLocations import FORK_LOCATIONS
    areas = {area_from_region(str(fork.region)) for fork in FORK_LOCATIONS
             if fork.family == "rock"}
    for name, info in location_data_table.items():
        if "BUG ROCK" not in name.upper():
            continue
        tags = info.tags or LocTag(0)
        for area in AREA_NAMES:
            key = TAG_ALIASES.get(area, area.replace(" ", "_").replace("'", ""))
            tag = getattr(LocTag, key, None)
            if tag is not None and tags & tag:
                areas.add(area)
                break
    # Small-rock-blocked entrances also count even when their sanity checks
    # are disabled.  Do not count boulder-covered entrances here: Lost Woods
    # entrances 1817/1818 use Normal Boulder Soul, NOT small Rock Soul.
    from .BoulderEntrances import ENDPOINT_SOUL_KINDS
    from importlib.resources import files
    import json
    catalog = json.loads(files(__package__).joinpath('EntranceCatalog.json').read_text(encoding='utf-8'))
    for entry in catalog:
        if ENDPOINT_SOUL_KINDS.get(entry['id']) == "Rock Soul":
            areas.add(area_from_region(entry['source']))
    if not areas <= set(AREA_NAMES):
        raise ValueError(f"Unrecognized physical Rock Soul area(s): {areas-set(AREA_NAMES)!r}")
    return frozenset(areas)


def rock_soul_for_area(mode, area):
    """Never require a regional item that the physical-object census omits."""
    if mode == 0: return None
    if mode == 1: return "Rock Soul"
    if mode in (2, 3):
        if area not in rock_soul_areas(): return None
        return soul_for_area("Rock Soul", mode, area)
    raise ValueError(f"Invalid Rock Soul mode: {mode}")


def soul_for_area(kind, mode, area):
    if not mode: return None
    if mode == 1: return kind
    if mode not in (2, 3): raise ValueError(f"Unknown {kind} mode: {mode}")
    if area not in AREA_NAMES:
        raise ValueError(f"Unknown regional {kind} area: {area!r}")
    return f"{kind} - {area}"

@lru_cache(maxsize=1)
def _fork_physical_source_regions():
    # Avoid rescanning all 727 fork checks each time an NPC, rock or pot rule
    # is installed.  These Regions are fixed source identities, independent
    # of entrance randomization, AP parents and tracker display labels.
    from .ForkLocations import FORK_LOCATIONS
    return {entry.name: entry.region for entry in FORK_LOCATIONS}


def area_for_location(location, fork_location=None):
    # Explicit records and fork-native location IDs are authoritative. They
    # correctly resolve "EXTREME Mk Beggar Blue Fire" to Hyrule Market even
    # when the location name lacks a standard geographical abbreviation.
    if fork_location is not None:
        return area_from_region(fork_location.region)
    if location.name.startswith("EXTREME "):
        source_region = _fork_physical_source_regions().get(location.name)
        if source_region is not None:
            return area_from_region(source_region)
    data = location_data_table.get(location.name)
    if data is not None:
        tags = data.tags or LocTag(0)
        # Dungeon categories take priority when both dungeon and geographic tags exist.
        for area in AREA_NAMES[20:]:
            tag = getattr(LocTag, TAG_ALIASES.get(area, area.replace(' ', '_').replace("'", '')), None)
            if tag is not None and tags & tag: return area
        for area in AREA_NAMES[:20]:
            tag = getattr(LocTag, TAG_ALIASES.get(area, area.replace(' ', '_').replace("'", '')), None)
            if tag is not None and tags & tag: return area
        if tags & getattr(LocTag, 'Temple_of_Time', LocTag(0)):
            return 'Hyrule Market'
        if tags & getattr(LocTag, 'Outside_Ganons_Castle', LocTag(0)):
            return 'Hyrule Castle'
        if tags & getattr(LocTag, 'Thieves_Hideout', LocTag(0)):
            return 'Gerudo Fortress'
    region = str(fork_location.region if fork_location is not None else location.parent_region.name).upper()
    normalized_region = region.replace("_", " ").replace("'", "")
    # Unlike location tags ("Zoras_River"), the parent of the unshuffled
    # Magic Bean Salesman event is the singular stock "Zora River".
    if normalized_region == "ZORA RIVER":
        return "Zora's River"
    # Ganon's Tower, its stairs/pot room and Ganondorf's lair belong to the
    # Ganon's Castle Soul area.  The fork uses RR_GANONS_TOWER_* rather than
    # RR_GANONS_CASTLE_* for these physical rooms.
    name = location.name.upper()
    if ("GANON'S TOWER" in name or "GANONS TOWER" in normalized_region
            or "GANONDORF'S LAIR" in name or "GANONDORFS LAIR" in normalized_region
            or region.startswith("RR_GANONS_TOWER_")):
        return "Ganon's Castle"
    # Prefer the native logical area, not whatever entrance randomization moved
    # its *entrance* to.  Region names are region-graph identities.
    for area in sorted(AREA_NAMES, key=len, reverse=True):
        key = TAG_ALIASES.get(area, area.replace(' ', '_').replace("'", '')).upper()
        if key in region or key.replace("_", " ") in normalized_region: return area
    # Shared scene aliases from the fork's typed location naming scheme.
    name = location.name.upper()
    prefixes = {"MK": "Hyrule Market", "MKT": "Hyrule Market",
      "KF": "Kokiri Forest", "LW": "Lost Woods", "SFM": "Sacred Forest Meadow",
      "HF": "Hyrule Field", "LH": "Lake Hylia", "GV": "Gerudo Valley", "GF": "Gerudo Fortress",
      "WASTELAND": "Haunted Wasteland", "COLOSSUS": "Desert Colossus",
      "MARKET": "Hyrule Market", "HC": "Hyrule Castle", "KAK": "Kakariko Village",
      "GY": "Graveyard", "DMT": "Death Mountain Trail", "GC": "Goron City",
      "DMC": "Death Mountain Crater", "ZR": "Zora's River", "ZD": "Zora's Domain",
      "ZF": "Zora's Fountain", "LLR": "Lon Lon Ranch", "DEKU": "Deku Tree",
      "DODONGOS": "Dodongo's Cavern", "JABU": "Jabu Jabu's Belly",
      "FOREST": "Forest Temple", "FIRE": "Fire Temple", "WATER": "Water Temple",
      "SPIRIT": "Spirit Temple", "SHADOW": "Shadow Temple", "BOTW": "Bottom of the Well",
      "ICE": "Ice Cavern", "GTG": "Gerudo Training Ground", "GANONS": "Ganon's Castle"}
    if name.startswith("EXTREME "): name = name[8:]
    for prefix, area in prefixes.items():
        if (name.startswith(prefix + " ") or region == prefix or region.startswith(prefix + " ")
                or region.startswith("RR_" + prefix + "_")):
            return area
    # Certain native/fork names use historical physical-area names instead
    # of the short AP prefixes.
    for candidate in (region, name):
        if candidate.startswith("THIEVES HIDEOUT"):
            return "Gerudo Fortress"
        if candidate.startswith(("DEATH MOUNTAIN SUMMIT",)):
            return "Death Mountain Trail"
        if candidate.startswith(("TOT ENTRANCE", "BEYOND DOOR OF TIME", "MASTER SWORD PEDESTAL")):
            return "Hyrule Market"
        if candidate.startswith(("CASTLE GROUNDS", "OGC ")):
            return "Hyrule Castle"
    raise ValueError(f"Cannot identify a regional Soul area for {location.name!r}")

def soul_for_location(kind, mode, location, fork_location=None):
    return soul_for_area(kind, mode,
                         area_for_location(location, fork_location) if mode in (2, 3) else None)


def area_from_region(region):
    """Resolve a stock SoH or fork region to its *physical* Soul area.

    Stock regions frequently use abbreviated prefixes (HC, KF, DMC, etc.),
    while fork-native regions also contain RR_ and underscore-delimited IDs.
    Never use a shuffled entrance destination as the area's identity.
    """
    name = str(region)
    normalized = name.upper().replace("'", "").replace("_", " ").strip()
    if normalized.startswith("RR "):
        normalized = normalized[3:]

    # Named native subregions often do not begin with an overworld prefix.
    # These represent physical map areas and must not inherit the region at
    # the other end of a randomized entrance.
    if normalized.startswith("THIEVES HIDEOUT"):
        return "Gerudo Fortress"
    if normalized in ("TOT ENTRANCE", "BEYOND DOOR OF TIME", "MASTER SWORD PEDESTAL"):
        return "Hyrule Market"
    if normalized == "CASTLE GROUNDS":
        return "Hyrule Castle"
    if normalized in ("MARKET", "THE MARKET", "HYRULE MARKET"):
        return "Hyrule Market"
    if normalized in ("GRAVEYARD", "THE GRAVEYARD"):
        return "Graveyard"
    if normalized.startswith("OGC "):
        return "Hyrule Castle"
    if normalized == "DEATH MOUNTAIN SUMMIT":
        return "Death Mountain Trail"
    if normalized.startswith("ZORA RIVER"):
        return "Zora's River"
    if normalized.startswith("ZORAS DOMAIN"):
        return "Zora's Domain"
    if normalized.startswith("ZORAS FOUNTAIN"):
        return "Zora's Fountain"

    prefixes = {
        "KF": "Kokiri Forest", "LW": "Lost Woods", "SFM": "Sacred Forest Meadow",
        "HF": "Hyrule Field", "LH": "Lake Hylia", "GV": "Gerudo Valley",
        "GF": "Gerudo Fortress", "GTG": "Gerudo Training Ground",
        "HC": "Hyrule Castle", "KAK": "Kakariko Village", "GY": "Graveyard",
        "DMT": "Death Mountain Trail", "GC": "Goron City",
        "DMC": "Death Mountain Crater", "ZR": "Zora's River",
        "ZD": "Zora's Domain", "ZF": "Zora's Fountain",
        "LLR": "Lon Lon Ranch", "DEKU": "Deku Tree",
        "DC": "Dodongo's Cavern", "JABU": "Jabu Jabu's Belly",
        "BOTW": "Bottom of the Well", "ICE": "Ice Cavern",
        "MARKET": "Hyrule Market", "WASTELAND": "Haunted Wasteland",
        "COLOSSUS": "Desert Colossus", "GANONS": "Ganon's Castle",
        "GANON": "Ganon's Castle", "FOREST": "Forest Temple",
        "FIRE": "Fire Temple", "WATER": "Water Temple",
        "SPIRIT": "Spirit Temple", "SHADOW": "Shadow Temple",
    }
    for prefix, area in prefixes.items():
        if normalized == prefix or normalized.startswith(prefix + " "):
            return area
    if normalized.startswith(("GANONS TOWER", "GANONDORFS LAIR")):
        return "Ganon's Castle"
    if normalized.startswith("TEMPLE OF TIME"):
        return "Hyrule Market"
    if normalized.startswith("OUTSIDE GANONS CASTLE"):
        return "Hyrule Castle"
    location = type("RegionalSoulLocation", (), {
        "name": name,
        "parent_region": type("RegionalSoulRegion", (), {"name": name})(),
    })()
    return area_for_location(location)
