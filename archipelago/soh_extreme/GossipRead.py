"""First-time talk checks for uniquely identified Gossip Stones.

Unlike Gossip Stone Fairy checks, these require only physical access and the
actual stone conversation. The statue is an ACTORCAT_PROP and its native talk
handler does not require shuffled NPC Speak, Song, or Stone of Agony.

40 physically identifiable stones are enabled. The 4 Temple of Time Path
statues use the exact scene+params match from the native randomizer's
special-case actor table, including daytime, nighttime and ruined exterior
variants. Zora's Fountain uses the native runtime hint parameters for
both layouts, since its two static HintStone records use the same placeholder.
"""
import json
from importlib.resources import files
from ._vendor_oot_soh.Enums import Regions, Items
from ._vendor_oot_soh import LogicHelpers as H
from rule_builder.rules import True_, CanReachRegion
from Options import OptionError

CHECKS = tuple(json.loads(files(__package__).joinpath('GossipReadCatalog.json').read_text())['checks'])
NAME_TO_ID = {c['name']: c['id'] for c in CHECKS}


def active(world, check):
    if not world.options.gossip_stone_read_checks.value:
        return False
    if world.using_ut:
        from .AgeInteractions import include_source
        return include_source(world, check['id'])
    return True


def create_locations(world, actual_regions):
    from . import SohExtremeLocation
    parents = getattr(world, '_extreme_gossip_stone_regions', {})
    world._extreme_gossip_read_checks = {}
    for c in CHECKS:
        if not active(world, c):
            continue
        member = parents.get(c['fairy'])
        if member is None:
            # Quest-specific stones can be absent (e.g., Dodongo's Cavern MQ).
            # Absent from the active seed means no location, not a Menu fallback.
            if not world.using_ut and c['quest'] != 'BOTH':
                continue
            raise OptionError('Gossip Read check has no physically authored region: '+c['name'])
        region = actual_regions.get(str(member))
        if region is None:
            raise OptionError('Gossip Read check has no active AP region: '+c['name'])
        loc = SohExtremeLocation(world.player, c['name'], c['id'], region)
        region.locations.append(loc)
        world._extreme_gossip_read_checks[c['name']] = c


def gerudo_valley_stone_access(bundle):
    """Reach the lower Gerudo Valley stone using one physical, valid route.

    A three-heart fall, Swim, or a Child Cucco glide (Cucco Soul + Grab
    when those abilities are shuffled) reaches the stone. Merely reaching
    the Gerudo Valley scene as Child is not sufficient. Keep this check-level
    rule even if a randomized entrance marks its parent region reachable.
    """
    return (
        H.hearts_at_least(bundle, 3)
        | H.can_swim(bundle)
        | (H.is_child(bundle) & H.has_animal_soul(bundle, "Cucco") & H.can_grab(bundle))
    )


def install_rules(world):
    for name, c in getattr(world, '_extreme_gossip_read_checks', {}).items():
        location = world.get_location(name)
        b = (Regions(location.parent_region.name), world)
        fairy = c['fairy']
        # Preserve the non-song traversal requirements authored on the
        # co-located stock Gossip Stone Fairy, without requiring a song to talk.
        if fairy == 'GC_MAZE_GOSSIP_STONE_FAIRY':
            rule = H.extreme_requirement(b, "shuffle_boulder_soul", "Normal Boulder Soul") & (H.blast_or_smash(b) | H.can_use(Items.SILVER_GAUNTLETS, b))
        elif fairy == 'DMC_GOSSIP_STONE_FAIRY':
            rule = H.has_explosives(b) & (H.fire_timer_at_least(b,16) | H.hearts_at_least(b,3))
        elif fairy == 'ZR_NEAR_GROTTOS_GOSSIP_STONE_FAIRY':
            rule = H.can_reach_zr_raised_ledge(b)
        elif fairy == 'DODONGOS_CAVERN_GOSSIP_STONE_FAIRY':
            rule = H.can_break_mud_walls(b) | H.has_item(Items.GORONS_BRACELET,b)
        elif fairy == 'GV_GOSSIP_STONE_FAIRY':
            rule = gerudo_valley_stone_access(b)
        elif fairy == 'KF_GOSSIP_STONE_FAIRY':
            # The stone overlooking Kokiri Forest is on the Lost Woods ledge.
            # Reach it by climbing from Kokiri Forest OR arriving by a real
            # route into Lost Woods (including shuffled entrances/shortcuts).
            # Do not treat reaching the main Kokiri Forest region as sufficient.
            rule = H.can_reach_kf_upper_ledge(b)
        else:
            rule = True_()
        world.set_rule(location,rule)
