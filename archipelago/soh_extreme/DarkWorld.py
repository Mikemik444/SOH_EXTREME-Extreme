"""Independent mirror-world checks. An address always resolves back to one physical source."""
from . import SceneTransitions
from . import DarkQuest
from .EnemyDropLocations import ENEMY_DROP_LOCATIONS
from .InteractionLocations import CHECKS
from .TorchChecks import TORCHES
from ._vendor_oot_soh.Enums import Items
from Options import OptionError
from ._vendor_oot_soh.Locations import SohLocation

OFFSET = 200_000_000
PREFIX = 'Dark World: '
# Keep the exterior market paths, castle grounds and Phantom Ganon.
NORMAL_SCENES = frozenset((0x0A, 0x0E, 0x0F, 0x19, 0x1A, 0x43, 0x4F))
NORMAL_ONLY = {
    424, *range(1117, 1135),  # tower boss key chest and upper tower pots
    1, 11, 23, 59, 60, 9700636,  # pocket, Rauru, Sheik, Light Arrows, pedestal, altar
    *range(9600725, 9600729), *range(10003179, 10003183)
}
for edge in SceneTransitions.CATALOG:
    if edge.get('source_scene') in NORMAL_SCENES or edge.get('target_scene') in NORMAL_SCENES:
        NORMAL_ONLY.update(edge['id'] + offset for offset in
                           (0, SceneTransitions.CHILD_CHECK_OFFSET, SceneTransitions.ADULT_CHECK_OFFSET))
for enemy in ENEMY_DROP_LOCATIONS:
    if enemy.scene_id in NORMAL_SCENES:
        NORMAL_ONLY.update(enemy.address + shift for shift in (0, 100_000, 20_000_000))
for check in CHECKS:
    if check.actor.get('scene_id') in NORMAL_SCENES:
        NORMAL_ONLY.update((check.id, check.opposite_id))
NORMAL_ONLY.update(key for key, _, _, _, scene, *_ in TORCHES if scene in NORMAL_SCENES)
MQ_SCENE_CHECKS = {key for key, _, _, _, scene, *_ in TORCHES if scene in DarkQuest.SCENES}
for edge in SceneTransitions.CATALOG:
    if edge.get('source_scene') in DarkQuest.SCENES and edge.get('door', -1) not in (None,-1):
        MQ_SCENE_CHECKS.update(edge['id'] + offset for offset in
                               (0, SceneTransitions.CHILD_CHECK_OFFSET, SceneTransitions.ADULT_CHECK_OFFSET))
for enemy in ENEMY_DROP_LOCATIONS:
    if enemy.scene_id in DarkQuest.SCENES:
        MQ_SCENE_CHECKS.update(enemy.address + shift for shift in (0, 100_000, 20_000_000))
for check in CHECKS:
    if check.actor.get('scene_id') in DarkQuest.SCENES:
        MQ_SCENE_CHECKS.update((check.id, check.opposite_id))



def _layout_bound_checks():
    # These checks have synthetic parents (Menu, enemy routes or an exterior)
    # so the parent region alone cannot identify their regular-layout actors.
    from . import DestructibleChecks, NpcSpeech
    ids = {row["id"] for row in DestructibleChecks.CHECKS if row["scene"] in DarkQuest.SCENES}
    dungeon_routes = tuple(d + "_" for d in DarkQuest.DUNGEONS)
    for npc in NpcSpeech.CATALOG:
        routes = npc.get("routes", ())
        if routes and all(r["region"].startswith(dungeon_routes) for r in routes):
            ids.add(npc["id"])
    # Both directions on the hand ledges require the regular Spirit Temple
    # interior path. Keep actual dungeon entrances and overworld crossings.
    hands = {"RR_SPIRIT_TEMPLE_LEFT_HAND_EXIT", "RR_SPIRIT_TEMPLE_RIGHT_HAND_EXIT"}
    for edge in SceneTransitions.CATALOG:
        if edge.get("source") in hands or edge.get("target") in hands:
            ids.update(edge["id"] + offset for offset in
                       (0, SceneTransitions.CHILD_CHECK_OFFSET, SceneTransitions.ADULT_CHECK_OFFSET))
    return ids


def physical_id(address):
    if 70_000_000 < address < 100_000_000:
        return address - 70_000_000
    if 60_000_000 < address < 60_001_000:
        return address - 60_000_000
    return address


def eligible(name, address):
    if not isinstance(address, int) or address <= 0 or address >= OFFSET:
        return False
    base = physical_id(address)
    if base in NORMAL_ONLY:
        return False
    return not str(name).startswith(("Ganon's Tower ", "Ganon's Castle Ganons Tower ",
                                     "Ganon's Castle Tower Boss Key Chest"))


def registry(normal):
    return {PREFIX + str(name): address + OFFSET for name, address in normal.items()
            if eligible(name, address)} | DarkQuest.REGISTRY


# Stable AP ids. A receipt's destination comes from its id, never its check.
ITEM_OFFSET = 430_000_000
INVENTORY = {}
SOULS = {}
CHARTS = {}
SILVERS = {}
QUEST = {}
NOTES = {}
EFFECTS = {row.effect_item: row for row in CHECKS if row.category == 'song' and row.actor['scene_id'] not in NORMAL_SCENES}


def register_inventory(items):
    INVENTORY.update({PREFIX + name: 400_000_000 + row.effect_id for name, row in EFFECTS.items()})
    for name, code in items.items():
        if not isinstance(code, int):
            continue
        if "Soul" in name and name != str(Items.GANONS_SOUL):
            # Ganon's final battle is in the normal world only.
            SOULS[name] = code
        elif 66 <= code <= 77 or 127 <= code <= 132:
            QUEST[name] = code
        elif 9500300 <= code <= 9500311:
            NOTES[name] = code
        elif 9500160 <= code <= 9500179:
            SILVERS[name] = code
        elif 78 <= code <= 97:
            CHARTS[PREFIX + name] = code
        else:
            continue
        INVENTORY[PREFIX + name] = ITEM_OFFSET + code


def split_inventory(world):
    if not world.options.add_dark_world.value:
        return False
    if not world.using_ut:
        return True
    return bool(world.passthrough.get("extreme_soh_cvars", {}).get("DarkWorldInventory", 0))


def silver_groups(mq):
    # Match IsSilverInPool and SilverTotal for the receiving layout, with
    # the original castle trials even when the other dungeons are MQ.
    if not mq:
        return {n: 5 for n, code in SILVERS.items() if code < 9500176}
    totals = {n: 5 for n in SILVERS if n in DarkQuest.SILVER.values() or n.startswith("Ganon's Castle Silver:")}
    totals.update(DarkQuest.EXTRA_SILVER)
    totals.update({"Shadow Silver: Spikes": 10, "Training Ground Silver: Lava": 6,
                   "Training Ground Silver: Water": 3})
    return totals


def inventory_settings(world):
    enabled = split_inventory(world)
    settings = {"DarkWorldInventory": int(enabled), "DarkStartCharts": int(enabled and world.options.maps_and_compasses.value == 0)}
    settings["DarkCastleProgress"] = int(getattr(world, "_dark_castle_progress", False))
    settings["DarkSilverProgress"] = (world.options.shuffle_silver.value
                                      if getattr(world, "_dark_silver_groups", None) else 0)
    if enabled:
        # Small signed-int masks let the item tracker list only enabled souls.
        active = getattr(world, "_dark_soul_names", ())
        for index, name in enumerate(sorted(SOULS, key=SOULS.get)):
            if name in active:
                key = "DarkSoulMask" + str(index // 30)
                settings[key] = settings.get(key, 0) | (1 << (index % 30))
    return settings


def inventory_rewards(world, added):
    # Mirror the actual configured pool, including preplaced and starting
    # normal receipts, without duplicating disabled regional/section options.
    active = {item.name for item in (*world.item_pool, *world.preplaced_items,
              *world.multiworld.precollected_items[world.player]) if item.name in SOULS}
    if world.options.dark_world_master_quest.value:
        active = {name for name in active if not name.startswith("Pot Soul - ") or
                  name[11:].replace("'", "") not in DarkQuest.TITLES or
                  name[11:].replace("'", "") in DarkQuest.MQ_POT_AREAS}
        active.update(DarkQuest.mq_souls(world))
    world._dark_soul_names = active
    result = [world.create_item(PREFIX + name) for name in sorted(active)]
    if world.options.song_check_locations.value:
        result.extend(world.create_item(PREFIX + name) for name, row in EFFECTS.items()
                      if not world.options.dark_world_master_quest.value or row.actor["scene_id"] not in DarkQuest.SCENES)
    # Medallions and melodies are never substituted for their normal counterparts.
    from .SongNotes import SONG_NOTE_LAYOUT, selected_song_names
    result.extend(world.create_item(PREFIX + n) for n, code in QUEST.items() if code >= 127)
    selected = selected_song_names(world.options)
    for name, length in SONG_NOTE_LAYOUT:
        if name in selected:
            result.extend(world.create_item(PREFIX + "Progressive " + name) for _ in range(length))
        else:
            result.append(world.create_item(PREFIX + name))
    return result


def chart_rewards(world, added):
    from ._vendor_oot_soh.Regions import map_and_compass_vanilla_mapping
    from ._vendor_oot_soh.Locations import location_data_table
    result = []
    mode = world.options.maps_and_compasses.current_key
    if mode == "start_with":
        return result  # Both snapshots inherit the starting maps and compasses.
    if mode == "anywhere":
        result.extend(world.create_item(name) for name in CHARTS)
        return result
    # Honour restricted chart placement within the selected dungeon layout.
    vanilla = {str(item): str(loc) for loc, item in map_and_compass_vanilla_mapping.items()}
    mq = {DarkQuest.NAMES[k][len(PREFIX):]: (d, kind) for k, (_, d, kind, _) in DarkQuest.CHECKS.items()}
    # Age pruning can leave only the adult copy of a vanilla chest. Its AP
    # address and label are distinct, but it shares the unsuffixed dungeon
    # record with the child copy. Use the same key for filtering and matching.
    def chart_source(loc):
        return loc.name[len(PREFIX):].removesuffix(" [Adult]").removesuffix(" [Child]")

    def dungeon(loc):
        name = chart_source(loc)
        if name in mq and world.options.dark_world_master_quest.value:
            return mq[name][0]
        info = location_data_table.get(name)
        if info is not None and info.dungeon_tag is not None:
            return next(((code - 78) % 10 for chart, code in CHARTS.items()
                         if location_data_table[vanilla[chart[len(PREFIX):]]].dungeon_tag == info.dungeon_tag), -1)
        return None
    slots = [(loc, dungeon(loc)) for loc in added if isinstance(loc, DarkQuest.QuestLocation)
             or (getattr(loc, 'source', None) and chart_source(loc) in location_data_table)]
    for name, code in CHARTS.items():
        index = (code - 78) % 10
        kind = "MAP" if code < 88 else "COMPASS"
        item = world.create_item(name)
        def matches(loc, d):
            if mode == "vanilla":
                base = chart_source(loc)
                return base == vanilla[name[len(PREFIX):]] or mq.get(base) == (index, kind)
            if mode == "own_dungeon":
                return d == index
            return (d is not None) == (mode == "any_dungeon")
        choices = [loc for loc,d in slots if loc.item is None and matches(loc,d) and loc.item_rule(item)]
        if not choices:
            raise OptionError(f"No legal {mode} location for {name}")
        world.random.choice(choices).place_locked_item(item)
    return result


class MirrorLocation(SohLocation):
    game = "SOH-EXTREME"

    def can_reach_as_age(self, state, age):
        return state.has(str(Items.LIGHT_MEDALLION), self.player) and self.source.can_reach_as_age(DarkQuest.dark_state(self.world_owner, state), age)


def _room_events(locations, mq, world=None):
    """Rebuild local progress without collecting physical items or victory."""
    overworld = {
        'Child Can Pass Time', 'Adult Can Pass Time',
        'HC OGC Rainbow Bridge Built', 'Kakariko Gate Open', 'Drain Well', "Dampe's Windmill Access",
        'Deliver Letter', 'King Zora Thawed', 'GF Gate Open', 'GTG Gate Open', 'Rescued All Carpenters',
        'GC Child Fire Lit', 'GC Woods Warp Open', 'GC Darunias Door Opened as Child',
        'GC Stop Rolling Goron As Adult', 'Showed Mido the Sword and Shield',
        'Wake Up Talon As Adult', 'Freed Epona', "Link's Cow Was Gifted", 'Child Scarecrow Unlocked', 'Adult Scarecrow Unlocked',
        'Could Play Bombchu Bowling', 'Can Buy From Carpet Merchant', 'Can Buy Beans',
        'Can Defeat Big Poe', 'Can Empty Big Poes',
    }
    bosses = {str(event): d for d, event in enumerate(DarkQuest.H.dungeon_events)} if mq and world else {}
    for loc in locations:
        item = loc.item
        if (loc.address is not None or item is None or item.code is not None or
                item.player != loc.player or not item.advancement):
            continue
        name = str(item.name)
        if name.startswith(('EXTREME Native Event: ', 'EXTREME Native Action: ')):
            # Each castle has an explicit completion event. Only replay the
            # intermediate switches and actions used to reach those events.
            if name.endswith('_TRIAL_CLEAR'):
                continue
            if not mq or str(loc.parent_region.name).startswith("EXTREME Enemy Route: Ganon's Castle "):
                yield loc
        elif (name in overworld or name.endswith((' Bean Planted', ' Carpenter Freed')) or
              name.startswith(('Sold ', 'Can Borrow '))):
            yield loc
        elif name in bosses:
            yield DarkQuest.boss_event(world, loc, bosses[name])
        elif (not mq and str(loc.parent_region.name).startswith(DarkQuest.TITLES)
              and not name.startswith(('Can ', 'Buy ', 'Gold Skulltula Token'))
              and name != 'Game Completed'):
            yield loc


def _shared_sources(world, locations, mq):
    # Shared supplies already available in the normal world stay available.
    # Dark sources add an alternative, never a network item or token.
    from .EnemyRoomLogic import RESOURCES
    supplies = set(RESOURCES.values())
    grouped = {}
    for loc in locations:
        item = loc.item
        if (loc.address is not None or not item or item.player != world.player or
                item.code is not None or not item.advancement):
            continue
        name = str(item.name)
        if name not in supplies and not name.startswith('Buy '):
            continue
        area = str(loc.parent_region.name).removeprefix('EXTREME Enemy Route: ').replace("'", "")
        if mq and area.startswith(DarkQuest.TITLES):
            continue
        grouped.setdefault(name, []).append(loc)
    if mq:
        for loc in DarkQuest.supply_events(world, RESOURCES):
            grouped.setdefault(loc.item.name, []).append(loc)
    return tuple((name, tuple(sources)) for name, sources in grouped.items())


def _shared_supply_available(world, state, name):
    # This is a source of shared supplies, never ownership of its local soul.
    # Test the unlock before building a dark view. A dark view must never call
    # back into itself while it is sweeping the alternative refill sources.
    p = world.player
    # A previously unlocked supply stays reachable. Archipelago verifies
    # addressless locations as well as checks under Full accessibility.
    if state.has(name, p):
        return True
    return (state.has(str(Items.LIGHT_MEDALLION), p)
            and getattr(state, '_dark_view_owner', None) is not world
            and DarkQuest.dark_state(world, state).has(name, p))


def _add_return_sources(world):
    # One addressless event per supply. Keep it outside _dark_room_events and
    # _dark_shared_sources, so it cannot provide its own prerequisite.
    from BaseClasses import ItemClassification
    from ._vendor_oot_soh.Items import SohItem
    menu = world.get_region('Menu')
    for name, _ in world._dark_shared_sources:
        event = SohLocation(world.player, f'Shared supply access - {name}', None, menu)
        event.place_locked_item(SohItem(name, ItemClassification.progression, None, world.player))
        event.access_rule = lambda state, name=name: _shared_supply_available(world, state, name)
        menu.locations.append(event)


def create(world):
    """Mirror the final physical manifest after age, room and entrance pruning."""
    if not world.options.add_dark_world.value:
        return
    from ._vendor_oot_soh import ShopItems

    active = set(world.passthrough.get('extreme_active_locations', ())) if world.using_ut else None
    reserved = set(map(str, ShopItems.get_vanilla_shop_locations(world)))
    labels = getattr(world, '_er_labels', {})
    world._er_labels = labels
    child_slots = set(getattr(world, '_age_child_slots', ()))
    locations = list(world.get_locations())
    mq = bool(world.options.dark_world_master_quest.value)
    added = []
    shared = []
    # Old seeds replay their exact server manifest, including pre-fix IDs.
    regular_only = _layout_bound_checks() if mq and active is None else set()
    for source in locations:
        base = source.address
        if not eligible(source.name, base) or str(source.name) in reserved:
            continue
        if mq:
            info = DarkQuest.shared_source(source, physical_id(base))
            if info:
                shared.append((source, *info))
                continue
            # During tracker replay the source may still have a stock parent
            # until connect_entrances installs its physical departure.
            # Replay still requires both the source and its exact mirror ID.
            if active is None and (physical_id(base) in regular_only
                                   or DarkQuest.replaces(source, physical_id(base))):
                continue
        if active is not None and base + OFFSET not in active:
            continue
        key = PREFIX + str(source.name)
        if world.location_name_to_id.get(key) != base + OFFSET:
            raise OptionError(f"Unregistered Dark World location {key}")
        other = MirrorLocation(world.player, key, base + OFFSET, source.parent_region)
        other.source = source
        other.world_owner = world
        # Apply the gate to direct rule queries too. Age-specific chests,
        # shops and switches additionally wrap can_reach_as_age on the source.
        other.access_rule = lambda state, src=source: (
            state.has(str(Items.LIGHT_MEDALLION), src.player) and src.access_rule(DarkQuest.dark_state(world, state)))
        other.item_rule = lambda item, src=source: (
            (item.player != src.player or item.name != str(Items.LIGHT_MEDALLION)) and src.item_rule(item))
        if hasattr(source, '_er_display_region'):
            other._er_display_region = source._er_display_region
        labels[other.address] = PREFIX + labels.get(base, str(source.name))
        if base in child_slots:
            child_slots.add(other.address)
        source.parent_region.locations.append(other)
        added.append(other)
    if mq:
        DarkQuest.add(world, active, labels, child_slots, added, shared)
    world._dark_castle_progress = (not world.using_ut or bool(
        world.passthrough.get("extreme_soh_cvars", {}).get("DarkCastleProgress", 0)))
    silver_mode = world.options.shuffle_silver.value
    if silver_mode in (1, 2) and (not world.using_ut or
            world.passthrough.get("extreme_soh_cvars", {}).get("DarkSilverProgress", 0)):
        world._dark_silver_groups = silver_groups(mq)
    else:
        world._dark_silver_groups = {}
    if split_inventory(world):
        world._dark_room_events = tuple(_room_events(locations, mq, world))
        # Reset both the ordinary and replacement event sources, then replay
        # only the actual layout. Time Travel is shared through the Light
        # World Temple of Time. Access to a time-passing area is local.
        reset = set(world._dark_room_events)
        if mq:
            reset.update(_room_events(locations, False, world))
        world._dark_reset_events = tuple(reset)
        world._dark_shared_sources = _shared_sources(world, locations, mq)
        _add_return_sources(world)
    world._age_child_slots = frozenset(child_slots)
    if active is not None:
        # set_rules validates the whole manifest after Expedition.add().
        return
    if world.options.switch_flag_item.value == 2:
        world._dark_switch_masks = {f"Dark{age}SwitchScenes": mask
                                    for age, mask in world._switch_scene_masks.items()}
    rewards = [world.create_item(n) for n in DarkQuest.item_names(world)]
    rewards.extend(inventory_rewards(world, added))
    for name, count in world._dark_silver_groups.items():
        copies = 1 if silver_mode == 2 else count + int(world.options.item_pool.current_key == "plentiful")
        rewards.extend(world.create_item(PREFIX + name) for _ in range(copies))
    if mq:
        probe = world.multiworld.get_all_state(allow_partial_entrances=True)
        for item in rewards:
            probe.collect(item, True)
        probe.sweep_for_advancements()
        # An age-specific slot is only valid if that age can both enter and
        # perform the action. Keep IDs stable for the other age and UT replay.
        # Nabooru is a shared boss-room actor with the original drop
        # rule. Its approach changes with the layout too. Without cross-age
        # equipment Child cannot always reach the MQ hookshot target.
        split_boss = {loc.address for loc, enemy, _ in world._enemy_checks
                      if enemy.scene_id == 23 and world.options.shuffle_enemy_drops.value in (2, 4)}
        for loc in list(added):
            quest = isinstance(loc, DarkQuest.QuestLocation)
            if not quest and loc.address - OFFSET not in split_boss:
                continue
            if loc.can_reach(probe):
                continue
            if quest and loc.slot_age is None:
                raise OptionError(f"No valid MQ path to {loc.name}")
            loc.parent_region.locations.remove(loc)
            labels.pop(loc.address, None)
            child_slots.discard(loc.address)
            added.remove(loc)
        world._age_child_slots = frozenset(child_slots)
        if world.options.switch_flag_item.value == 2:
            missing = DarkQuest.unused_switch_ages(world,probe)
            rewards = [item for item in rewards if item.name not in missing]
            # Include MQ-only scenes even when switch checks themselves are off.
            for age in ("Child", "Adult"):
                # Castle trials are outside the MQ scene set.
                mask = world._switch_scene_masks[age] & (1 << 13)
                for name, code in DarkQuest.MQ_FLAGS.items():
                    if f"{name} [{age}]" not in missing:
                        mask |= 1 << ((code - 420000000) // 64)
                world._dark_switch_masks[f"Dark{age}SwitchScenes"] = mask
    rewards.extend(chart_rewards(world, added))
    added = [loc for loc in added if loc.item is None]
    space = len(added) - len(rewards) - getattr(world, "_pending_switch_slots", 0)
    world._pending_switch_slots = 0
    if space < 0:
        world._remove_replaceable_items(-space)
        if world._pending_switch_slots:
            raise OptionError(f"Age-dependent switch flags need {world._pending_switch_slots} more checks "
                              "across both worlds. Enable additional checks or use shared flags.")
    rewards.extend(world.create_filler() for _ in range(space))
    world.item_pool.extend(rewards)
    world.multiworld.itempool.extend(rewards)
