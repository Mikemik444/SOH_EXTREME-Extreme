"""Age-specific rewards for repeatable interactions. Base IDs never move."""
from . import NpcSpeech, GossipRead, InteractionLocations
from .ForkLocations import FORK_LOCATIONS, BREAKABLE_SIGNS, RETIRED_FORK_LOCATION_IDS
from .GrassSoulCatalog import GRASS_BY_AP_ID
from ._vendor_oot_soh.Locations import location_data_table, fairies_fountain_location_table

ADULT_OFFSET = 70_000_000
# The Royal Tomb marker is destroyed once for both ages. Its hook awards
# opening the tomb, not reading it. Keep that original shared reward.
OBJECTS = {loc.address: (loc.name, loc.family) for loc in FORK_LOCATIONS
           if loc.family in ("rock", "sign") and loc.rc != "RC_GY_ROYAL_TOMB_GRAVE"
           and loc.address not in RETIRED_FORK_LOCATION_IDS}
OBJECTS.update({info.loc_id: (str(name), "grass") for name, info in location_data_table.items()
                if info.loc_id in GRASS_BY_AP_ID})
OBJECTS.update({address: (name, "speech") for name, address in NpcSpeech.NAME_TO_ID.items()
                if address not in NpcSpeech.NEW_SEED_EXCLUSIONS})
OBJECTS.update({loc.address: (loc.name, loc.family) for loc in BREAKABLE_SIGNS})
OBJECTS.update({d.loc_id: (str(name), "fountain") for name, d in fairies_fountain_location_table.items()})
OBJECTS.update({address: (name, "gossip") for name, address in GossipRead.NAME_TO_ID.items()})
for check in InteractionLocations.CHECKS:
    if check.category == "switch":
        OBJECTS[check.id] = (check.name, "switch")
        if check.opposite_id:
            OBJECTS[check.opposite_id] = (check.opposite_name, "switch")
NAME_TO_ID = {name + " [Adult]": address + ADULT_OFFSET for address, (name, _) in OBJECTS.items()}


def enabled_families(world):
    o = world.options
    return {kind for kind, option in (("grass", o.shuffle_grass), ("rock", o.shuffle_rocks),
                                      ("sign", o.shuffle_signs), ("speech", o.npc_speech_sanity),
                                      ("break_sign", o.breakable_sign_checks),
                                      ("fountain", o.shuffle_fountain_fairies),
                                      ("gossip", o.gossip_stone_read_checks),
                                      ("switch", o.switch_sends_check))
            if option.current_key == "age_dependent"}


def include_source(world, address):
    """An Adult-only manifest still needs the original for exact rule composition."""
    if not world.using_ut or "extreme_active_locations" not in world.passthrough:
        return True
    active = world.passthrough["extreme_active_locations"]
    return address in active or (address in OBJECTS and address + ADULT_OFFSET in active)


def eligible(world):
    families = enabled_families(world)
    return ((name, address) for address, (name, kind) in OBJECTS.items() if kind in families)
