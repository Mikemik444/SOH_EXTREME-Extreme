"""Age-specific combat and physical encounter gates for the finite spawn catalogue.

The catalogue's parent region supplies traversal. No location is made reachable
from Menu, or matched by death position. Dungeon checks use the native room/floor graph exported with this release.
Room traversal and encounter activation are distinct from the enemy kill rule.
"""
from rule_builder.rules import Has, And, Or, True_, False_
from Options import OptionError
from ._vendor_oot_soh.Enums import Regions, Items, Tricks, Enemies, EnemyDistance
from ._vendor_oot_soh.LogicHelpers import (
    SwitchHas, GraveTime,
    can_use, has_item, has_explosives, is_child, is_adult, extreme_requirement,
    has_fire_source_with_torch, can_play_song, can_do_trick, can_talk_hint_scrub, at_day, at_night,
    can_kill_enemy,
)
from .EnemyRoomLogic import resolve_enemy_region, event_item, ENEMY_ROOM_MAP


def encounter_key(entry):
    """Within one world these fields determine the complete encounter rule."""
    room = ENEMY_ROOM_MAP.get(str(entry.address))
    physical = (room['native_region'], room['condition']) if room is not None else None
    return (entry.region_token, physical, entry.actor_id, entry.soul_item, entry.scene_id,
            entry.room, entry.grotto_id, entry.spawn_mask, entry.combat, entry.encounter_gate)


def enemy_drop_rule(world, entry, stun=None, phase=None, *, taking_damage=False):
    o = world.options
    region = resolve_enemy_region(entry.region_token)
    if region is None:
        raise OptionError(f"No physical AP region for {entry.name}: {entry.region_token}")
    b = (region, world)
    gates = []
    room = ENEMY_ROOM_MAP.get(str(entry.address))
    if room is not None:
        if room['native_region'] != entry.region_token:
            raise OptionError(f"Mismatched native enemy room mapping: {entry.name}")
        gates.append(world._extreme_room_compiler.expr(room['condition'], entry.region_token))
    if entry.actor_id in (0x037, 0x095):
        if o.shuffle_skulltula_soul.value:
            gates.append(Has("Skulltula Soul"))
    elif o.shuffle_enemy_soul.value == 1:
        gates.append(Has("Enemy Soul"))
    elif o.shuffle_enemy_soul.value == 2:
        if not entry.soul_item:
            raise OptionError(f"Missing enemy soul mapping: {entry.name}")
        gates.append(Has(entry.soul_item))
    if entry.actor_id == 0x192:  # En_Hintnuts: defeat fires after the conversation.
        gates.append(can_talk_hint_scrub(b))
    if entry.grotto_id >= 0 and o.shuffle_shovel.value:
        gates.append(Has("Shovel"))
    if entry.scene_id == 0x22 and not taking_damage:  # Market Ruins: combat C-button items are disabled.
        # The eight ReDeads need a usable adult B-button sword. Owning Hammer,
        # sticks or magic elsewhere does not make them usable in this scene.
        gates.append(can_use(Items.MASTER_SWORD, b) | can_use(Items.BIGGORONS_SWORD, b))

    # Four Keese in the Royal Family's Tomb entrance must be defeated to lift
    # the door to room 1. Room-0 Keese are deliberately NOT gated behind
    # themselves. ReDead drops in room 1 inherit this physical progression.
    # The parent region supplies the actual tomb entrance, including shuffled song effects.
    if entry.scene_id == 0x41 and entry.room == 1:
        gates.append(can_kill_enemy(b, Enemies.KEESE, EnemyDistance.CLOSE, True, 4))

    # Build each branch from only that age's usable weapons. Combining a generic
    # "child reachable" with an independently adult-reachable Bow was unsound.
    def age_combat(adult):
        # Taking a hit still needs the actual encounter, including age,
        # time, souls and any earlier gates. No kill weapon is required.
        if taking_damage:
            return True_()
        if stun:
            from .PhysicalChecks import stun_rule
            return stun_rule(b, stun)
        # can_use handles direction-specific cross-age equip unlocks. The
        # `adult` parameter still represents the actor/room's real age.
        sword = (can_use(Items.MASTER_SWORD, b) | can_use(Items.BIGGORONS_SWORD, b)
                 | can_use(Items.KOKIRI_SWORD, b))
        melee = sword | can_use(Items.MEGATON_HAMMER, b) | can_use(Items.STICKS, b)
        sticks = can_use(Items.STICKS, b)
        hammer = can_use(Items.MEGATON_HAMMER, b)
        sling = can_use(Items.FAIRY_SLINGSHOT, b)
        nuts = can_use(Items.NUTS, b)
        bow = can_use(Items.FAIRY_BOW, b)
        hook = can_use(Items.HOOKSHOT, b) | can_use(Items.LONGSHOT, b)
        rang = can_use(Items.BOOMERANG, b)
        ranged = bow | hook | sling | rang
        explosive = has_explosives(b)
        fire = can_use(Items.DINS_FIRE, b) | can_use(Items.FIRE_ARROW, b)
        reflect = can_use(Items.HYLIAN_SHIELD, b) | can_use(Items.DEKU_SHIELD, b)
        # Enemy-specific damage and activation rules, reviewed against the actor
        # damage tables and native CanKillEnemy. A stunning hit is not a kill.
        standing_shield = (can_use(Items.HYLIAN_SHIELD, b) | can_use(Items.MIRROR_SHIELD, b)) if adult else reflect
        combat = {
            "sword": sword,
            "tektite": melee | sling | bow,
            "peahat": melee | sling | bow | hook,
            # Native En_Peehat: params == 0 is the airborne larva-spawning
            # variant. The parent can rise out of child melee reach; ranged
            # damage is needed to defeat the actual parent (not its larvae).
            # These spawns are child-only: Slingshot works normally. Bow or
            # Hookshot/Longshot work for Child only after the equipment unlock.
            "peahat_flying": sling | bow | hook,
            "shabom": melee | rang | nuts | can_use(Items.DINS_FIRE, b) | (can_use(Items.ICE_ARROW, b) if adult else False_()),
            "jellyfish": rang | bow | hook,
            "tailpasaran": rang | sticks,
            "stinger": sling | bow | hook,
            "bubble": melee | sling | bow | explosive,
            "blue_bubble": explosive | hammer | bow | ((sword | sticks | sling) & (nuts | hook | rang | standing_shield)),
            "armos": explosive | hammer | bow | sticks | (sword if adult else (sword & (nuts | hook | rang))),
            "dead_hand": sword | (sticks & can_do_trick(Tricks.BOTW_CHILD_DEADHAND, b)),
            "dead_hand_arm": sword | sticks,
            "spike": (sword if adult else False_()) | hammer | sticks | hook | bow | explosive | can_use(Items.DINS_FIRE, b),
            "freezard": (sword if adult else False_()) | hammer | sticks | hook | explosive | fire,
            "baby_dodongo": melee | ranged | explosive,
            "contact": True_(), "melee": melee, "ranged": ranged,
            "ranged_or_melee": ranged | melee, "reflect_nuts": reflect,
            "explosive": explosive, "explosive_or_melee": explosive | melee,
            "hookshot_and_melee": hook & melee, "hookshot_or_melee": hook | melee,
            "boomerang_and_melee": rang & melee, "boomerang": rang,
            "sword_or_boomerang": sword | rang,
            "fire": fire, "fire_or_melee": fire | melee, "bow": bow,
        }.get(entry.combat)
        if entry.encounter_gate == "anubis" and entry.scene_id == 6 and entry.room in (17, 27):
            # The flame curtain is an alternative to supplying one's own fire.
            # Room 17 uses a floor plate, room 27 a crystal or thrown pot.
            from .SwitchDoors import effect_name
            flag = 58 if entry.room == 17 else 57
            curtain = SwitchHas(effect_name((6, flag))) if o.switch_flag_item.value else True_()
            if entry.room == 27:
                curtain &= world._extreme_room_compiler.expr(
                    'CanHitSwitch() || HasItem(RG_POWER_BRACELET)', entry.region_token)
            combat |= curtain
        if combat is None:
            raise OptionError(f"Unknown enemy combat rule {entry.combat!r} for {entry.name}")
        if entry.encounter_gate == "peahat_larva":
            combat &= melee
        return combat

    def time_available(night):
        if phase is None and not o.shuffle_flow_of_time.value:
            return True_()
        # Use the same current-save phase and usable-song rules as NPCs and doors.
        return at_night(b) if night else at_day(b)

    ages = []
    for adult in (False, True):
        mask = (entry.spawn_mask >> (2 if adult else 0)) & 3
        if not mask:
            continue
        tod = True_() if mask == 3 else time_available(mask == 2)
        ages.append((is_adult(b) if adult else is_child(b)) & tod & age_combat(adult))
    gates.append(Or(*ages) if ages else False_())
    if entry.scene_id == 0x3F and phase is not None:
        # The ReDead drop is selected at defeat. The grave has a fixed clock
        # and Sun's Song stuns the enemy without changing the time inside.
        gates.append(GraveTime(True_(), night=phase))

    # En_Peehat remains loaded at night, but both adult Peahat variants stay
    # buried and only spawn larvae when struck. Defeating those offspring does
    # not complete the parent placement's check. Spawn presence is not the
    # same as being able to expose and defeat its vulnerable root.
    if entry.actor_id == 0x01D:
        gates.append(time_available(False))

    def grab():
        return Has("Grab / Power Bracelet") if o.shuffle_grab.value else True_()

    gate = entry.encounter_gate
    if gate == "amy":
        gates.append(grab())
    elif gate == "meg":
        gates.extend(Has(event_item(event)) for event in (
            "LOGIC_FOREST_JOELLE", "LOGIC_FOREST_BETH", "LOGIC_FOREST_AMY"))
    elif gate == "forest_block_top":
        gates.extend((is_adult(b), has_item(Items.GORONS_BRACELET, b)))
        if o.shuffle_climb.value:
            gates.append(Has("Climb"))
    elif gate == "coffin":
        gates.append(has_fire_source_with_torch(b) | can_use(Items.FAIRY_BOW, b))
    elif gate == "composer":
        # The two Composer Brothers are summoned by interacting with their
        # graves. Without Sign Soul, neither defeat check is obtainable.
        if o.shuffle_sign_soul.value:
            gates.append(Has("Sign Soul"))
        if o.shuffle_npc_soul.value:
            gates.append(extreme_requirement(b, "shuffle_npc_soul", "NPC Soul"))
        if o.shuffle_speak.value:
            gates.append(Has("Speak" if o.shuffle_speak.value == 1 else "Speak Hylian"))
    elif gate == "grave":
        gates.extend((grab(), GraveTime(at_night(b))))
    elif gate == "swim":
        gates.append(has_item(Items.BRONZE_SCALE, b))
    elif gate == "gv_lower_current":
        # The dry ledge is outside these Octoroks' surfacing range. Swim only
        # reaches the current; Iron Boots provide footing inside that range.
        # Player_UseItem permits Hookshot/Longshot underwater while grounded,
        # not Bow. can_use(IRON_BOOTS) retains EXTREME's Swim requirement.
        gates.append(can_use(Items.IRON_BOOTS, b) & can_use(Items.HOOKSHOT, b))
    elif gate == "water_pillar_bottom":
        gates.append(world._extreme_room_compiler.expr(
            "CanUse(RG_IRON_BOOTS) && CanUse(RG_HOOKSHOT)", entry.region_token))
    elif gate == "water_torch_room":
        gates.append(world._extreme_room_compiler.expr(
            "WaterLevel(WL_LOW) || (CanUse(RG_IRON_BOOTS) && CanUse(RG_HOOKSHOT))",
            entry.region_token))
    elif gate == "gtg_underwater":
        # The doorway and chest are on the dry upper ledge. These four Shell
        # Blades are on the pool bottom, behind the Song of Time blocks.
        # Underwater combat permits a grounded Hookshot, not the melee branch.
        gates.append(world._extreme_room_compiler.expr(
            "CanUse(RG_SONG_OF_TIME) && CanUse(RG_IRON_BOOTS) "
            "&& CanUse(RG_HOOKSHOT) && WaterTimer() >= 16", entry.region_token))
    elif gate == "night":
        gates.append(time_available(True))
    elif gate not in ("", "anubis", "sfm_moblin", "peahat_larva"):
        raise OptionError(f"Unknown encounter gate {gate!r} for {entry.name}")

    # Room-specific switches, block approaches and earlier combat rooms are
    # inherited from the native graph. Do not require Slingshot for the first
    # Baby Dodongos or confuse the boss-maze rooms with the upper Lizalfos loop.
    if entry.scene_id == 0x0C:
        gates.append(has_item(Items.GERUDO_MEMBERSHIP_CARD, b))
    # Ruto must be able to reach/activate the Big Octo platform.
    if entry.soul_item == "Big Octo Soul":
        gates.append(grab())
        if o.shuffle_npc_soul.value:
            gates.append(extreme_requirement(b, "shuffle_npc_soul", "NPC Soul"))
        if o.shuffle_speak.value:
            gates.append(Has("Speak" if o.shuffle_speak.value == 1 else "Speak Zora"))
    return And(*gates)
