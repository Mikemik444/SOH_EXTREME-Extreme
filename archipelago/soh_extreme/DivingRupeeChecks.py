"""Physical Zora Diving Game AP checks (5 + 10 + 15 pickups, two extra clears).

The native pickup actor retains grabbedRupeesCounter even when its rupee
is an AP check. Same ID on replay => no duplicate item. The stage-1 Silver
Scale prize is the existing vanilla AP check, not a new duplicate.
"""
from ._vendor_oot_soh.Enums import Regions, Items
from ._vendor_oot_soh import LogicHelpers as H
from rule_builder.rules import Has
from Options import OptionError

BASE = 9822000
CLEAR_2 = 9822101
CLEAR_3 = 9822102
CHECKS = tuple(
    (f"Diving Game: Stage {stage} Rupee {index}", BASE + (stage-1)*16 + (index-1))
    for stage, count in ((1, 5), (2, 10), (3, 15))
    for index in range(1, count+1)
) + (("Diving Game: Stage 2 Complete", CLEAR_2),
     ("Diving Game: Stage 3 Complete", CLEAR_3))
NAME_TO_ID = dict(CHECKS)
assert len(NAME_TO_ID) == 32 and len(set(NAME_TO_ID.values())) == 32


def create_locations(world, regions):
    from . import SohExtremeLocation
    world._extreme_diving_rupees = ()
    if not world.options.shuffle_diving_game_rupees.value:
        return
    parent = regions.get(str(Regions.ZORAS_DOMAIN))
    if parent is None:
        raise OptionError('Diving game requires physical Zora Domain region')
    active = set(world.passthrough.get('extreme_active_locations', ())) if world.using_ut else None
    names = []
    for name, check_id in CHECKS:
        if active is not None and check_id not in active:
            continue
        parent.locations.append(SohExtremeLocation(world.player, name, check_id, parent))
        names.append(name)
    world._extreme_diving_rupees = tuple(names)


def install_rules(world):
    if not getattr(world, '_extreme_diving_rupees', ()):
        return
    bundle = (Regions.ZORAS_DOMAIN, world)
    # Same baseline as the existing Diving Minigame reward location, plus
    # Swim Soul when shuffled. Do not require owning Silver Scale to collect
    # stage-1 rupees: they are obtainable before the prize.
    rule = H.is_child(bundle) & H.has_item(Items.BRONZE_SCALE, bundle) & H.has_item(Items.CHILD_WALLET, bundle)
    if world.options.shuffle_swim.value:
        rule &= H.can_swim(bundle)
    if world.options.shuffle_npc_soul.value:
        rule &= Has('NPC Soul')
    if world.options.shuffle_speak.value:
        rule &= Has('Speak' if world.options.shuffle_speak.value == 1 else 'Speak Zora')
    for name in world._extreme_diving_rupees:
        world.set_rule(world.get_location(name), rule)
