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
from .EnemyRoomLogic import NativeEnemyRegions, NativeRoomCompiler, event_item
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
            elif row['id'] == 9821003:
                rule=H.can_burn_deku_scrub_web(bundle)
            elif row['id'] == 9821004:
                rule=H.can_clear_deku_torch_web(bundle)
            elif row['room'] == 2:
                # The Slingshot Room has no lit torch. An unlit stick or a
                # normal arrow alone cannot ignite its hanging web.
                rule=H.has_fire_source(bundle)
            else:
                rule=H.has_fire_source_with_torch(bundle)
                # The two back-lobby exits have their own permanently lit torch.
                if row['id'] in (9821005, 9821006):
                    rule=rule | H.can_use(Items.FAIRY_BOW,bundle)
        elif row['method']=='blast_or_smash':
            # Deku Tree B1: this is a real Bg_Breakwall behind the torch/web
            # approach, not a loose Rock or Boulder Soul actor. Match the
            # native entrance predicate, even if the door is shuffled.
            rule=(H.has_fire_source_with_torch(bundle) |
                  H.can_use(Items.FAIRY_BOW,bundle)) & H.blast_or_smash(bundle)
        elif row['method']=='dmt_bombstone':
            # Reaching the open entrance as Adult never breaks the Child actor.
            rule=H.can_break_dc_entrance_boulder(bundle)
        elif row['id'] == 9820028:
            # Adult has a sliding shutter opened by the rolling Goron.
            # Opening it cannot report the Child wall destruction.
            from ._vendor_oot_soh.location_access.overworld.goron_city import can_break_shop_wall
            rule=can_break_shop_wall(bundle)
        elif row['scene'] == 62:
            rule=H.can_break_mud_walls(bundle)
        elif row['actor'] == 208:
            rule=H.blast_or_smash(bundle)
        elif row['actor'] == 89:
            # Bg_Breakwall accepts explosion or hammer swing (0x48).
            rule=H.blast_or_smash(bundle)
        else:
            # The other wall actors test for an explosive actor or 0x08.
            rule=H.has_explosives(bundle)
            if row['id'] == 9820015:
                # Destroy the floor on the main side before diving to the
                # cage. Use the same low-water logic as native room travel,
                # including shuffled water effects and door settings.
                low=NativeRoomCompiler(world).expr('logic->WaterLevel(WL_LOW)',row['region'])
                rule=rule & low
            elif row['scene'] == 97:
                # Same approach as the Gossip Stone behind the cracked wall.
                rule=rule & (H.fire_timer_at_least(bundle,16) | H.hearts_at_least(bundle,3))
        world.set_rule(location,rule)
