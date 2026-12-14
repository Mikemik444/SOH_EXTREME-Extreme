from ...LogicHelpers import *

if TYPE_CHECKING:
    from ... import SohWorld


class EventLocations(StrEnum):
    ZR_BUG_GRASS = "ZR Bug Grass"
    MAGIC_BEAN_SALESMAN_SHOP = "Magic Bean Salesman Shop"
    ZR_OPEN_GROTTO_GOSSIP_STONE_SONG_FAIRY = "ZR Upper Grotto Gossip Stone Song Fairy"
    ZR_OPEN_GROTTO_BUTTERFLY_FAIRY = "ZR Upper Grotto Butterfly Fairy"
    ZR_OPEN_GROTTO_BUG_GRASS = "ZR Upper Grotto Bug Grass"
    ZR_OPEN_GROTTO_POND_FISH = "ZR Upper Grotto Pond Fish"
    ZR_BEAN_PATCH = "ZR Bean Patch"
    ZR_DAY_NIGHT_CYCLE_CHILD = "ZR Day Night Cycle Child"
    ZR_DAY_NIGHT_CYCLE_ADULT = "ZR Day Night Cycle Adult"


class LocalEvents(StrEnum):
    ZR_BEAN_PLANTED = "ZR Bean Planted"


def can_collect_near_domain_heart(bundle):
    """Boomerang replaces the final jump, not the climb to its throwing spot.

    The grown bean is a separate adult approach. Its event requires actual
    child access with beans and the matching soil soul when shuffled.
    """
    # Keep each entire route in one age branch. Once both ages are available,
    # adult bean access must not combine with child's Boomerang or Cucco.
    cucco = can_grab(bundle) & has_animal_soul(bundle, "Cucco")
    child = (is_child(bundle) & can_climb(bundle) & (can_swim(bundle) | cucco)
             & (cucco | can_use(Items.BOOMERANG, bundle)))
    adult = (is_adult(bundle) & (can_climb(bundle) | has_item(LocalEvents.ZR_BEAN_PLANTED, bundle))
             & (can_use(Items.HOVER_BOOTS, bundle) | can_do_trick(Tricks.ZR_UPPER, bundle)))
    return child | adult


def set_region_rules(world: "SohWorld") -> None:
    # ZR Front
    # Events
    add_events(Regions.ZR_FRONT, world, [
        (EventLocations.ZR_DAY_NIGHT_CYCLE_CHILD,
         Events.CHILD_CAN_PASS_TIME, lambda bundle: is_child(bundle)),
        (EventLocations.ZR_DAY_NIGHT_CYCLE_ADULT,
         Events.ADULT_CAN_PASS_TIME, lambda bundle: is_adult(bundle)),
    ])
    # Locations
    add_locations(Regions.ZR_FRONT, world, [
        (Locations.ZR_GS_TREE, lambda bundle: is_child(bundle) & can_bonk_trees(bundle) &
         can_kill_enemy(bundle, Enemies.GOLD_SKULLTULA)),
        (Locations.ZR_NEAR_TREE_GRASS1, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_NEAR_TREE_GRASS2, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_NEAR_TREE_GRASS3, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_NEAR_TREE_GRASS4, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_NEAR_TREE_GRASS5, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_NEAR_TREE_GRASS6, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_NEAR_TREE_GRASS7, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_NEAR_TREE_GRASS8, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_NEAR_TREE_GRASS9, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_NEAR_TREE_GRASS10, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_NEAR_TREE_GRASS11, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_NEAR_TREE_GRASS12, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_TREE, lambda bundle: is_child(
            bundle) & can_bonk_trees(bundle)),

    ])
    # Connections
    connect_regions(Regions.ZR_FRONT, world, [
        (Regions.ZORA_RIVER, lambda bundle: can_pass_zr_front_boulders(bundle)),
        (Regions.HYRULE_FIELD, lambda bundle: True_())
    ])

    # Zora River
    # Events
    add_events(Regions.ZORA_RIVER, world, [
        (EventLocations.ZR_BUG_GRASS, Events.CAN_ACCESS_BUGS,
         lambda bundle: can_cut_shrubs(bundle) & (is_child(bundle) | can_use(Items.HOVER_BOOTS, bundle) | can_do_trick(Tricks.ZR_LOWER, bundle))),
        (EventLocations.ZR_BEAN_PATCH, LocalEvents.ZR_BEAN_PLANTED,
         lambda bundle: is_child(bundle) & can_use(Items.MAGIC_BEAN, bundle)),
    ])
    # Only when selling vanilla item (beans)
    if world.options.shuffle_merchants.value == 0 or world.options.shuffle_merchants.value == 2:
        add_events(Regions.ZORA_RIVER, world, [
            (EventLocations.MAGIC_BEAN_SALESMAN_SHOP, Events.CAN_BUY_BEANS,
             lambda bundle: is_child(bundle) & has_item(Items.CHILD_WALLET, bundle))
        ])
    # Locations
    add_locations(Regions.ZORA_RIVER, world, [
        (Locations.ZR_MAGIC_BEAN_SALESMAN, lambda bundle: is_child(
            bundle) & can_afford_slot(Locations.ZR_MAGIC_BEAN_SALESMAN, bundle)),
        (Locations.ZR_FROGS_OCARINA_GAME, lambda bundle: (is_child(bundle) &
                                                          can_use(Items.SONG_OF_STORMS, bundle) &
                                                          can_use(Items.SONG_OF_TIME, bundle) &
                                                          can_use(Items.ZELDAS_LULLABY, bundle) &
                                                          can_use(Items.SUNS_SONG, bundle) &
                                                          can_use(Items.EPONAS_SONG, bundle) &
                                                          can_use(Items.SARIAS_SONG, bundle))),
        (Locations.ZR_FROGS_IN_THE_RAIN, lambda bundle: is_child(bundle) &
         can_use(Items.SONG_OF_STORMS, bundle)),
        (Locations.ZR_FROGS_ZELDAS_LULLABY, lambda bundle: is_child(bundle) &
         can_use(Items.ZELDAS_LULLABY, bundle)),
        (Locations.ZR_FROGS_EPONAS_SONG, lambda bundle: is_child(bundle) &
         can_use(Items.EPONAS_SONG, bundle)),
        (Locations.ZR_FROGS_SARIAS_SONG, lambda bundle: is_child(bundle) &
         can_use(Items.SARIAS_SONG, bundle)),
        (Locations.ZR_FROGS_SUNS_SONG, lambda bundle: is_child(bundle) &
         can_use(Items.SUNS_SONG, bundle)),
        (Locations.ZR_FROGS_SONG_OF_TIME, lambda bundle: is_child(bundle) &
         can_use(Items.SONG_OF_TIME, bundle)),
        (Locations.ZR_NEAR_OPEN_GROTTO_FREESTANDING_POH, lambda bundle:
         (is_child(bundle) & can_grab(bundle) & has_animal_soul(bundle, "Cucco")) |
         can_use(Items.HOVER_BOOTS, bundle)
         | (is_adult(bundle)
             & can_do_trick(Tricks.ZR_LOWER, bundle))),
        (Locations.ZR_NEAR_DOMAIN_FREESTANDING_POH, can_collect_near_domain_heart),
        (Locations.ZR_GS_LADDER, lambda bundle: is_child(bundle)
         & can_attack(bundle)
         & can_get_nighttime_gs(bundle)),
        (Locations.ZR_GS_NEAR_RAISED_GROTTOS, lambda bundle: is_adult(bundle) &
         (can_use(Items.LONGSHOT, bundle)
          | (can_reach_zr_raised_ledge(bundle) &
             (can_use(Items.HOOKSHOT, bundle) | can_use(Items.BOOMERANG, bundle)))) &
         can_get_nighttime_gs(bundle)),
        (Locations.ZR_GS_ABOVE_BRIDGE, lambda bundle: is_adult(bundle) &
         can_use(Items.HOOKSHOT, bundle) &
         can_get_nighttime_gs(bundle)),
        (Locations.ZR_BEAN_SPROUT_FAIRY1, lambda bundle: is_child(bundle)
         & can_use(Items.MAGIC_BEAN, bundle)
         & can_use(Items.SONG_OF_STORMS, bundle)),
        (Locations.ZR_BEAN_SPROUT_FAIRY2, lambda bundle: is_child(bundle)
         & can_use(Items.MAGIC_BEAN, bundle)
         & can_use(Items.SONG_OF_STORMS, bundle)),
        (Locations.ZR_BEAN_SPROUT_FAIRY3, lambda bundle: is_child(bundle)
         & can_use(Items.MAGIC_BEAN, bundle)
         & can_use(Items.SONG_OF_STORMS, bundle)),
        (Locations.ZR_NEAR_GROTTOS_GOSSIP_STONE_FAIRY,
         lambda bundle: can_reach_zr_raised_ledge(bundle) & call_gossip_fairy(bundle)),
        (Locations.ZR_NEAR_GROTTOS_GOSSIP_STONE_BIG_FAIRY,
         lambda bundle: can_reach_zr_raised_ledge(bundle) & can_use(Items.SONG_OF_STORMS, bundle)),
        (Locations.ZR_NEAR_DOMAIN_GOSSIP_STONE_FAIRY,
         lambda bundle: call_gossip_fairy(bundle)),
        (Locations.ZR_NEAR_DOMAIN_GOSSIP_STONE_BIG_FAIRY,
         lambda bundle: can_use(Items.SONG_OF_STORMS, bundle)),
        (Locations.ZR_BENEATH_DOMAIN_RED_LEFT_RUPEE, lambda bundle: is_adult(bundle) &
         (has_item(Items.BRONZE_SCALE, bundle) |
          can_use(Items.IRON_BOOTS, bundle) |
          can_use(Items.BOOMERANG, bundle))),
        (Locations.ZR_BENEATH_DOMAIN_RED_MIDDLE_LEFT_RUPEE, lambda bundle: is_adult(bundle) &
         (has_item(Items.BRONZE_SCALE, bundle) |
          can_use(Items.IRON_BOOTS, bundle) |
          can_use(Items.BOOMERANG, bundle))),
        (Locations.ZR_BENEATH_DOMAIN_RED_MIDDLE_RIGHT_RUPEE, lambda bundle: is_adult(bundle) &
         (has_item(Items.BRONZE_SCALE, bundle) |
          can_use(Items.IRON_BOOTS, bundle) |
          can_use(Items.BOOMERANG, bundle))),
        (Locations.ZR_BENEATH_DOMAIN_RED_RIGHT_RUPEE, lambda bundle: is_adult(bundle) &
         (has_item(Items.BRONZE_SCALE, bundle) |
          can_use(Items.IRON_BOOTS, bundle) |
          can_use(Items.BOOMERANG, bundle))),
    (Locations.ZR_NEAR_FREESTANDING_POH_GRASS,
         lambda bundle: can_collect_grass(bundle)
            & is_child(bundle)
            & can_grab(bundle)
            & has_animal_soul(bundle, "Cucco")),
    ])
    # Connections
    connect_regions(Regions.ZORA_RIVER, world, [
        # Downstream: after reaching the upper river from the Lost Woods
        # underwater shortcut or Zora's Domain, Link can drop into the stream
        # and follow it toward Hyrule Field. The FRONT -> RIVER direction
        # below is the upstream entrance and retains its obstacle gate.
        # In EXTREME, water contact requires Swim when that ability is shuffled.
        (Regions.ZR_FRONT, lambda bundle: can_swim(bundle)),
        (Regions.ZR_OPEN_GROTTO, lambda bundle: can_reach_zr_raised_ledge(bundle)),
        (Regions.ZR_FAIRY_GROTTO, lambda bundle:
         can_reach_zr_raised_ledge(bundle) & can_break_rocks(bundle)),
        (Regions.ZR_FROM_SHORTCUT, lambda bundle: has_item(
            Items.SILVER_SCALE, bundle) | can_use(Items.IRON_BOOTS, bundle)),
        (Regions.ZR_STORMS_GROTTO, lambda bundle: can_open_storms_grotto(bundle)),
        (Regions.ZR_BEHIND_WATERFALL, lambda bundle: OptionFilter(SleepingWaterfall, SleepingWaterfall.option_open) |
         (Has("Song Effect: Zora's River - Open the Waterfall") if world.options.song_check_locations.value
          else can_use(Items.ZELDAS_LULLABY, bundle)) |
         (is_child(bundle) &
          can_do_trick(Tricks.ZR_CUCCO, bundle)) |
         (is_adult(bundle) &
          can_use(Items.HOVER_BOOTS, bundle) &
          can_do_trick(Tricks.ZR_HOVERS, bundle)))

    ])
    # Events

    # ZR From Shortcut
    # Connections
    connect_regions(Regions.ZR_FROM_SHORTCUT, world, [
        # This is the underwater Lost Woods -> Zora River shortcut. Hearts,
        # a Fairy, or Bronze Scale cannot traverse the deep-water tunnel.
        # Match the reverse connection and native RR_ZR_FROM_SHORTCUT access:
        # Silver Scale or actually usable Iron Boots (including cross-age
        # permission and the separate shuffled Swim requirement).
        (Regions.ZORA_RIVER, lambda bundle: has_item(Items.SILVER_SCALE, bundle) |
         can_use(Items.IRON_BOOTS, bundle)),
        (Regions.LOST_WOODS, lambda bundle: has_item(Items.SILVER_SCALE, bundle) |
         can_use(Items.IRON_BOOTS, bundle))

    ])

    # ZR Behind Waterfall
    # Connections
    connect_regions(Regions.ZR_BEHIND_WATERFALL, world, [
        (Regions.ZORA_RIVER, lambda bundle: True_()),
        (Regions.ZORAS_DOMAIN, lambda bundle: True_())
    ])

    # ZR Open Grotto
    # Events
    add_events(Regions.ZR_OPEN_GROTTO, world, [
        (EventLocations.ZR_OPEN_GROTTO_GOSSIP_STONE_SONG_FAIRY,
         Events.CAN_ACCESS_FAIRIES, lambda bundle: (call_gossip_fairy(bundle))),
        (EventLocations.ZR_OPEN_GROTTO_BUTTERFLY_FAIRY, Events.CAN_ACCESS_FAIRIES,
         lambda bundle: (can_use(Items.STICKS, bundle))),
        (EventLocations.ZR_OPEN_GROTTO_BUG_GRASS, Events.CAN_ACCESS_BUGS,
         lambda bundle: (can_cut_shrubs(bundle))),
        (EventLocations.ZR_OPEN_GROTTO_POND_FISH,
         Events.CAN_ACCESS_FISH, lambda bundle: True_())
    ])
    # Locations
    add_locations(Regions.ZR_OPEN_GROTTO, world, [
        (Locations.ZR_OPEN_GROTTO_CHEST, lambda bundle: True_()),
        (Locations.ZR_OPEN_GROTTO_FISH, lambda bundle: has_bottle(bundle)),
        (Locations.ZR_OPEN_GROTTO_GOSSIP_STONE_FAIRY,
         lambda bundle: call_gossip_fairy(bundle)),
        (Locations.ZR_OPEN_GROTTO_GOSSIP_STONE_BIG_FAIRY,
         lambda bundle: can_use(Items.SONG_OF_STORMS, bundle)),
        (Locations.ZR_OPEN_GROTTO_BEEHIVE_LEFT,
         lambda bundle: can_break_lower_hives(bundle)),
        (Locations.ZR_OPEN_GROTTO_BEEHIVE_RIGHT,
         lambda bundle: can_break_lower_hives(bundle)),
        (Locations.ZR_OPEN_GROTTO_GRASS1, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_OPEN_GROTTO_GRASS2, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_OPEN_GROTTO_GRASS3, lambda bundle: can_collect_grass(bundle)),
        (Locations.ZR_OPEN_GROTTO_GRASS4, lambda bundle: can_collect_grass(bundle))
    ])
    # Connections
    connect_regions(Regions.ZR_OPEN_GROTTO, world, [
        (Regions.ZORA_RIVER, lambda bundle: True_())
    ])

    # ZR Fairy Grotto
    # Locations
    add_locations(Regions.ZR_FAIRY_GROTTO, world, [
        (Locations.ZR_FAIRY_GROTTO_FAIRY1, lambda bundle: True_()),
        (Locations.ZR_FAIRY_GROTTO_FAIRY2, lambda bundle: True_()),
        (Locations.ZR_FAIRY_GROTTO_FAIRY3, lambda bundle: True_()),
        (Locations.ZR_FAIRY_GROTTO_FAIRY4, lambda bundle: True_()),
        (Locations.ZR_FAIRY_GROTTO_FAIRY5, lambda bundle: True_()),
        (Locations.ZR_FAIRY_GROTTO_FAIRY6, lambda bundle: True_()),
        (Locations.ZR_FAIRY_GROTTO_FAIRY7, lambda bundle: True_()),
        (Locations.ZR_FAIRY_GROTTO_FAIRY8, lambda bundle: True_())
    ])
    # Connections
    connect_regions(Regions.ZR_FAIRY_GROTTO, world, [
        (Regions.ZORA_RIVER, lambda bundle: True_())
    ])

    # ZR Storms Grotto
    # Locations
    add_locations(Regions.ZR_STORMS_GROTTO, world, [
        (Locations.ZR_DEKU_SCRUB_GROTTO_FRONT,
         lambda bundle: can_stun_deku(bundle) & can_afford_slot(Locations.ZR_DEKU_SCRUB_GROTTO_FRONT, bundle)),
        (Locations.ZR_DEKU_SCRUB_GROTTO_REAR,
         lambda bundle: can_stun_deku(bundle) & can_afford_slot(Locations.ZR_DEKU_SCRUB_GROTTO_REAR, bundle)),
        (Locations.ZR_STORMS_GROTTO_BEEHIVE,
         lambda bundle: can_break_upper_beehives(bundle))

    ])
    # Connections
    connect_regions(Regions.ZR_STORMS_GROTTO, world, [
        (Regions.ZORA_RIVER, lambda bundle: True_())
    ])
