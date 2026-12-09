"""Physical first-destruction checks exported from the supplied oot.o2r.

No check is credited for merely acquiring a switch flag, reaching a room,
or visiting a scene. Native actors report only after their break/burn handler
has run. Only unambiguously identified non-MQ actors and confirmed Goron City wall positions are registered. The Dodongo's Cavern
entrance boulder is tracked as its own obstacle, not as a wall.
"""
import json
from importlib.resources import files
from Options import OptionError
from rule_builder.rules import Has
from .EnemyRoomLogic import NativeEnemyRegions, event_item
from .RegionalObjectSouls import soul_for_area
from ._vendor_oot_soh import LogicHelpers as H
from ._vendor_oot_soh.Enums import Items, Regions

CHECKS=tuple(json.loads(files(__package__).joinpath('DestructibleCheckCatalog.json').read_text())['checks'])
NAME_TO_ID={row['name']:row['id'] for row in CHECKS}


def enabled(world,row):
    if row['kind']=='web':
        requested=bool(world.options.web_destruction_checks.value)
    else:
        setting=world.options.bombable_wall_checks.value
        requested=setting in (1,3) if row['region'].startswith('RR_') else setting in (2,3)
    if not requested:return False
    if world.using_ut:
        return row['id'] in world.passthrough.get('extreme_active_locations',())
    return True


def create_locations(world, regions):
    from . import SohExtremeLocation
    world._extreme_destructibles={}
    for row in CHECKS:
        if not enabled(world,row):continue
        name=str(NativeEnemyRegions[row['region']]) if row['region'].startswith('RR_') else str(Regions[row['region']])
        parent=regions.get(name)
        if parent is None:raise OptionError('Missing native region for destructible '+row['name'])
        loc=SohExtremeLocation(world.player,row['name'],row['id'],parent)
        parent.locations.append(loc)
        world._extreme_destructibles[row['name']]=row


def install_rules(world):
    for name,row in getattr(world,'_extreme_destructibles',{}).items():
        location=world.get_location(name)
        # The native room route (including shuffled entrances/doors/keys/switches)
        # is inherited by location.parent_region.  Add only the destruction action.
        region_for_rule=(Regions.DEKU_TREE_ENTRYWAY if row['scene']==0 else
                Regions.DODONGOS_CAVERN_ENTRYWAY if row['scene']==1 else
                Regions.FIRE_TEMPLE_ENTRYWAY if row['scene']==4 else
                Regions.WATER_TEMPLE_ENTRYWAY if row['scene']==5 else
                Regions.SPIRIT_TEMPLE_ENTRYWAY if row['scene']==6 else
                Regions[row['region']])
        bundle=(region_for_rule,world)
        if row['kind']=='web':
            if row['method']=='floor_web':
                # Use the SAME native event used by traversal. These webs can
                # burn or be broken from above, which is not Fire-only.
                flag=('LOGIC_DEKU_TREE_1F_BROKE_WEB' if row['room']==0
                      else 'LOGIC_DEKU_TREE_B1_BROKE_WEB')
                rule=Has(event_item(flag))
            else:
                rule=H.has_fire_source_with_torch(bundle)
        elif row['method']=='blast_or_smash':
            # Deku Tree B1: this is a real Bg_Breakwall behind the torch/web
            # approach, not a loose Rock or Boulder Soul actor. Match the
            # native entrance predicate, even if the door is shuffled.
            rule=(H.has_fire_source_with_torch(bundle) |
                  H.can_use(Items.FAIRY_BOW,bundle)) & H.blast_or_smash(bundle)
        elif row['method']=='dmt_bombstone':
            # This is Bg_Spot16_Bombstone, NOT a generic bombable wall.
            # Keep the real source obstacle's Normal Boulder Soul, including
            # the Death Mountain Trail regional variant, alongside explosives.
            rule=H.has_explosives(bundle)
            mode=world.options.shuffle_boulder_soul.value
            if mode:
                rule=rule & Has(soul_for_area('Normal Boulder Soul', mode,
                                             'Death Mountain Trail'))
        else:
            # Physical breakable wall/floor checks allow the Megaton Hammer
            # wherever the game lets that actor be destroyed by hammer impact.
            # Keep the separate DMT entrance boulder rule above explosives-only.
            rule=H.blast_or_smash(bundle)
        world.set_rule(location,rule)
