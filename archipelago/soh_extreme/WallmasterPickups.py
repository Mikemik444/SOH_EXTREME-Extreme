"""Seed-specific Wallmaster pickup one-way routes.

Only finite native Wallmaster placements are sources. The fixed destination is
chosen during seed generation from reviewed bidirectional over-world arrival
points usable as both ages; no reverse edge is created. This intentionally
never turns a Wallmaster kill check into a pickup check.
"""
from importlib.resources import files
import json

from Options import OptionError
from . import EntranceSafety as Safety, EntranceMapIntegrity as Integrity
from .EnemyRoomLogic import NativeEnemyRegions
from rule_builder.rules import Has

SOURCES = tuple(json.loads(files(__package__).joinpath('WallmasterPickupSources.json').read_text()))
SAFE_ARRIVALS = frozenset(('KOKIRI_FOREST', 'HYRULE_FIELD', 'KAKARIKO_VILLAGE',
                            'THE_GRAVEYARD', 'MARKET', 'MARKET_ENTRANCE',
                            'LOST_WOODS', 'LON_LON_RANCH', 'GERUDO_VALLEY',
                            'CASTLE_GROUNDS', 'TOT_ENTRANCE'))
SOURCE_ROOMS = frozenset((row['scene'], row['room']) for row in SOURCES)


def _destinations(er):
    return tuple(row for row in er.CATALOG
                 if row['target'] in SAFE_ARRIVALS and row['category'] == 'overworld'
                 and row['reverse'] >= 0 and row['primary']
                 and Safety.arrival_age_mask(row['id']) == Safety.BOTH
                 and row['id'] not in (er.HF_LAKE_TO_FENCE, er.HF_FENCE_TO_LAKE)
                 and row['id'] not in er.WATER_SUBMERGED_ENDPOINTS
                 and not row.get('arrival_gate')
                 and row.get('gate') != 'swim')


def install(world, er):
    if not world.options.shuffle_wallmaster_pickups.value:
        world._wallmaster_pickup_map = {}
        return
    if not world.options.shuffle_one_way_entrances.value:
        raise OptionError('Wallmaster pickup shuffle requires Shuffle One-Way Entrances.')
    targets = _destinations(er)
    if not targets:
        raise OptionError('No reviewed, two-age-safe Wallmaster pickup destinations available')
    passthrough = (world.passthrough.get('entrance_randomizer', {}).get('wallmaster_pickups', {})
                   if world.using_ut else {})
    saved = passthrough.get('destinations') if world.using_ut else None
    if world.using_ut and not isinstance(saved, dict):
        raise OptionError('Universal Tracker is missing the seed Wallmaster pickup map')
    valid_ids = {row['id'] for row in targets}
    result = {}
    for row in SOURCES:
        key = (row['scene'], row['room'])
        if world.using_ut:
            dest = saved.get('%s.%s' % key)
            if type(dest) is not int or dest not in valid_ids:
                raise OptionError('Invalid or missing Universal Tracker Wallmaster pickup destination')
            target = er.ENDPOINTS[dest]
        else:
            target = world.random.choice(targets)
        result[key] = target['id']
        src = world.get_region(str(NativeEnemyRegions[row['region']]))
        dst = world.get_region(er.region_name(target['target']))
        edge = src.create_exit('EXTREME Wallmaster Pickup %s/%s' % key)
        # A Wallmaster cannot carry Link while its Soul prevents it spawning.
        enemy_mode = world.options.shuffle_enemy_soul.value
        if enemy_mode:
            rule = Has('Enemy Soul' if enemy_mode == 1 else 'Wallmaster Soul').resolve(world)
            world.register_rule_dependencies(rule)
            world._register_rule_indirects(rule, edge)
            edge.access_rule = rule
        edge.connect(dst)
    if world.using_ut and set(saved) != {'%s.%s' % (row['scene'], row['room']) for row in SOURCES}:
        raise OptionError('Unknown source in Universal Tracker Wallmaster pickup map')
    world._wallmaster_pickup_map = result


def native_settings(world):
    mapping = getattr(world, '_wallmaster_pickup_map', {})
    if not world.options.shuffle_wallmaster_pickups.value:
        return {'ShuffleWallmasterPickups': 0}
    expected = SOURCE_ROOMS
    if set(mapping) != expected:
        raise OptionError('Incomplete Wallmaster pickup routing: seed map does not cover all physical rooms')
    packed = {(scene << 8) | room: dst for (scene, room),dst in mapping.items()}
    result = {'ShuffleWallmasterPickups': 1, 'WallmasterPickupRouteCount': len(packed),
              'WallmasterPickupFingerprint': Integrity.fingerprint(packed)}
    result.update({'WallmasterPickup.%s.%s' % key: value for key,value in sorted(mapping.items())})
    return result


def slot_data(world):
    return {'one_way': True, 'destinations': {
        '%s.%s' % key: value for key,value in sorted(getattr(world, '_wallmaster_pickup_map', {}).items())}}
