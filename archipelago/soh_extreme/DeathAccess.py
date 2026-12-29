"""Local Game Overs need a repeatable source of lethal damage.

The five milestone IDs are shared. Neither a network death, a void-out,
nor the existence of a shuffled enemy reward is evidence of local damage.
"""
from . import DarkQuest, EntranceRandomizer, Medallions
from .EnemyDropLocations import ENEMY_DROP_LOCATIONS, ENEMY_UNUSED_OBJECT_IDS
from .EnemyDropRules import encounter_key, enemy_drop_rule
from .EnemyRoomLogic import resolve_enemy_region
from .RegionalObjectSouls import active_souls
from ._vendor_oot_soh import LogicHelpers as H
from ._vendor_oot_soh.Enums import Ages, Items, Regions as R
from rule_builder.rules import HasAny

# Actors which can attack Link without first having to be killed. Do not
# infer this from a drop or stun check (e.g. pots, scripted encounters,
# Wallmasters that only carry Link away, or friendly actors).
HOSTILES = frozenset({
    "Keese Soul", "Tektite Soul", "Bubble Soul", "Guay Soul", "Redead and Gibdo Soul",
    "Octorok Soul", "Deku Baba Soul", "Beamos Soul", "Biri and Bari Soul", "Torch Slug Soul",
    "Stalfos Soul", "Lizalfos and Dinolfos Soul", "Wolfos Soul", "Freezard Soul",
    "Leever Soul", "Stinger Soul", "Deku Scrub Soul", "Peahat Soul", "Moblin Soul",
    "Tailpasaran Soul", "Floormaster Soul", "Stalchild Soul", "Baby Dodongo Soul",
    "Shell Blade Soul", "Spike Soul", "Gohma Larva Soul", "Dead Hand Soul",
})
BOSSES = (Items.GOHMAS_SOUL, Items.KING_DODONGOS_SOUL, Items.BARINADES_SOUL,
          Items.PHANTOM_GANONS_SOUL, Items.VOLVAGIAS_SOUL, Items.MORPHAS_SOUL,
          Items.TWINROVAS_SOUL, Items.BONGO_BONGOS_SOUL)


def build_rule(world):
    p, options = world.player, world.options
    outside, temples, bosses = [], [], []
    forest = []
    regions = {str(r.name): r for r in world.get_regions()}

    def add(group, name, rule=None):
        test = rule.resolve(world) if rule is not None else None
        if test is not None:
            world.register_rule_dependencies(test)
        group.append((regions[str(name)], test))

    # The environmental timer can expire with the normal tunic equipped.
    for area in (R.DMC_UPPER_NEARBY, R.DMC_CENTRAL_NEARBY, R.DMC_LOWER_NEARBY):
        add(outside, area)
    add(temples, R.FIRE_TEMPLE_FIRST_ROOM)
    add(outside, R.KAK_WATCHTOWER, H.can_climb((R.KAK_WATCHTOWER, world)))
    for area in (R.LAKE_HYLIA, R.LH_LAB, R.ZORAS_FOUNTAIN, R.ZORAS_DOMAIN):
        rule = H.can_use(Items.IRON_BOOTS, (area, world))  # includes Swim and cross-age equipment
        if area == R.ZORAS_DOMAIN:
            rule &= H.is_child((area, world))
        add(outside, area, rule)

    # The rolling Kokiri boulder is behind the crawlspace. A rock soul,
    # a different area's boulder soul or just reaching the forest won't do.
    kf = (R.KOKIRI_FOREST, world)
    boulder = H.can_crawl(kf) & H.is_child(kf)
    mode = options.shuffle_boulder_soul.value
    if mode:
        eligible = ("Normal Boulder Soul", "Normal Boulder Soul - Kokiri Forest")
        boulder &= HasAny(*(name for name in active_souls("Normal Boulder Soul", mode)
                            if name in eligible))
    add(outside, R.KOKIRI_FOREST, boulder)

    # Only ordinary outdoor regions where explosives can be equipped.
    # can_use also consults ammo and reachable refill sources in live trackers.
    for area in (R.KOKIRI_FOREST, R.LOST_WOODS, R.SACRED_FOREST_MEADOW, R.HYRULE_FIELD,
                 R.KAKARIKO_VILLAGE, R.THE_GRAVEYARD, R.DEATH_MOUNTAIN_TRAIL,
                 R.GORON_CITY, R.ZORA_RIVER, R.LAKE_HYLIA, R.GERUDO_VALLEY,
                 R.DESERT_COLOSSUS, R.ZORAS_FOUNTAIN, R.ZORAS_DOMAIN):
        add(outside, area, H.has_explosives((area, world)))

    seen = set()
    for entry in ENEMY_DROP_LOCATIONS:
        if entry.address in ENEMY_UNUSED_OBJECT_IDS or entry.actor_id == 0x192:
            continue
        if entry.soul_item not in HOSTILES and entry.actor_id != 0x37:
            continue
        key = encounter_key(entry)
        if key in seen:
            continue
        seen.add(key)
        area = resolve_enemy_region(entry.region_token)
        group = temples if entry.scene_id in DarkQuest.SCENES else outside
        add(group, area, enemy_drop_rule(world, entry, taking_damage=True))
        if entry.scene_id == 3:
            forest.append(group[-1])
    for dungeon, soul in enumerate(BOSSES):
        room = R[DarkQuest.DUNGEONS[dungeon] + "_BOSS_ROOM"]
        add(bosses, room, H.has_boss_soul(soul, (room, world)))

    mq = []
    if options.add_dark_world.value and options.dark_world_master_quest.value:
        # The Fire Temple entrance itself is hot, including shuffled entrances.
        add(mq, R.FIRE_TEMPLE_ENTRYWAY)
        if EntranceRandomizer.enabled(world):
            # The installed MQ entrance edges select the actual boss rooms.
            mq.extend(bosses)
        else:
            for d, (_, soul) in enumerate(bosses):
                trigger = "RR_" + DarkQuest.DUNGEONS[d] + "_BOSS_ENTRYWAY"
                def encounter(view, dungeon=d, key=trigger, present=soul):
                    return (present(view)
                            and (dungeon not in DarkQuest.BOSS or view.has(DarkQuest.BOSS[dungeon], p))
                            and key in world._dark_layouts[dungeon].reachable(view, view._soh_extreme_age[p]))
                mq.append((regions[str(DarkQuest.ENTRIES[d])], encounter))

    dark_groups = (outside, mq) if mq else (outside, temples, bosses)

    def available(view, age, *groups):
        original = view._soh_extreme_age[p]
        view._soh_extreme_age[p] = age
        try:
            return any(region.can_reach(view) and (test is None or test(view))
                       for group in groups for region, test in group)
        finally:
            view._soh_extreme_age[p] = original

    def by_age(state, age):
        if available(state, age, outside, temples, bosses):
            return True
        if options.add_dark_world.value and state.has("Light Medallion", p):
            dark = DarkQuest.dark_state(world, state)
            # Never import vanilla temple spawns into a Master Quest layout.
            if available(dark, age, *dark_groups):
                return True
        if options.enable_medallion_except_light_has_effects.value:
            # Direct starts can expose the Forest boss (Fire) or Forest
            # Temple (Spirit). Later stages cannot be unlocked without a fight.
            for run, (_, medal) in Medallions.RUNS.items():
                if Medallions.can_start(state, p, medal, world):
                    view = Medallions.course_state(world, state, run)
                    if available(view, age, (bosses[3],), forest if run == Medallions.SPIRIT else ()):
                        return True
        return False

    def reachable(state):
        age = state._soh_extreme_age[p]
        if age == Ages.null:
            return by_age(state, Ages.CHILD) or by_age(state, Ages.ADULT)
        return by_age(state, age)

    return reachable
