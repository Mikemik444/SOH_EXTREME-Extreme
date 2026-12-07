#include "soh/Enhancements/randomizer/location_access.h"
#include "soh/Enhancements/randomizer/entrance.h"

using namespace Rando;

// Approach to the upper river path. A projectile can collect the PoH only
// after reaching its throwing position; it cannot replace this ladder route.
static bool CanReachZrUpperPath() {
    return ((logic->IsAdult || logic->HasItem(RG_BRONZE_SCALE) ||
             (logic->IsChild && logic->HasAnimalSoul(RG_ANIMAL_SOUL_CUCCO) &&
              logic->HasItem(RG_POWER_BRACELET)) || logic->CanUse(RG_HOVER_BOOTS)) &&
            logic->CanClimbLadder()) ||
           (logic->IsAdult && logic->BeanPlanted(LOGIC_PLANT_ZORAS_RIVER_BEAN));
}

// Reaching the river/ladder subregion does not by itself reach this high ledge,
// which holds the circle of rocks and the Open/Fairy grotto entrances.
// Child needs a live Cucco and Grab; Adult can make the crossing. Both routes
// still need the ladder, including when the broader subregion has bean access.
static bool CanReachZrUpperCircle() {
    return logic->CanClimbLadder() &&
           (logic->IsAdult || (logic->IsChild && logic->HasAnimalSoul(RG_ANIMAL_SOUL_CUCCO) &&
                               logic->HasItem(RG_POWER_BRACELET)));
}

void RegionTable_Init_ZoraRiver() {
    // clang-format off
    areaTable[RR_ZR_FRONT] = Region("ZR Front", SCENE_ZORAS_RIVER, {}, {
        //Locations
        LOCATION(RC_ZR_GS_TREE,              logic->IsChild && logic->CanKillEnemy(RE_GOLD_SKULLTULA, ED_CLOSE) && logic->CanBonkTrees()),
        LOCATION(RC_ZR_GRASS_1,              logic->CanCollectGrass()),
        LOCATION(RC_ZR_GRASS_2,              logic->CanCollectGrass()),
        LOCATION(RC_ZR_GRASS_3,              logic->CanCollectGrass()),
        LOCATION(RC_ZR_GRASS_4,              logic->CanCollectGrass()),
        LOCATION(RC_ZR_GRASS_5,              logic->CanCollectGrass()),
        LOCATION(RC_ZR_GRASS_6,              logic->CanCollectGrass()),
        LOCATION(RC_ZR_GRASS_7,              logic->CanCollectGrass()),
        LOCATION(RC_ZR_GRASS_8,              logic->CanCollectGrass()),
        LOCATION(RC_ZR_GRASS_9,              logic->CanCollectGrass()),
        LOCATION(RC_ZR_GRASS_10,             logic->CanCollectGrass()),
        LOCATION(RC_ZR_GRASS_11,             logic->CanCollectGrass()),
        LOCATION(RC_ZR_GRASS_12,             logic->CanCollectGrass()),
        LOCATION(RC_ZR_BOULDER_1,            logic->IsChild && logic->BlastOrSmash()),
        LOCATION(RC_ZR_BOULDER_2,            logic->IsChild && logic->BlastOrSmash()),
        LOCATION(RC_ZR_BOULDER_3,            logic->IsChild && logic->BlastOrSmash()),
        LOCATION(RC_ZR_BOULDER_4,            logic->IsChild && logic->BlastOrSmash()),
        LOCATION(RC_ZR_TREE,                 logic->IsChild && logic->CanBonkTrees()),
        // Require backflip with Iron Boots
        LOCATION(RC_ZR_WONDER_LOWER_RIVER_1, logic->IsChild && (logic->HasItem(RG_BRONZE_SCALE) || logic->CanUse(RG_IRON_BOOTS) || (ctx->GetTrickOption(RT_VOIDOUT_COLLECTION) && logic->CanVoid()))),
        LOCATION(RC_ZR_WONDER_LOWER_RIVER_2, logic->IsChild && (logic->HasItem(RG_BRONZE_SCALE) || logic->CanUse(RG_IRON_BOOTS) || (ctx->GetTrickOption(RT_VOIDOUT_COLLECTION) && logic->CanVoid()))),
        LOCATION(RC_ZR_WONDER_LOWER_RIVER_3, logic->IsChild && (logic->HasItem(RG_BRONZE_SCALE) || logic->CanUse(RG_IRON_BOOTS) || (ctx->GetTrickOption(RT_VOIDOUT_COLLECTION) && logic->CanVoid()))),
        LOCATION(RC_ZR_WONDER_LOWER_RIVER_4, logic->IsChild && (logic->HasItem(RG_BRONZE_SCALE) || logic->CanUse(RG_IRON_BOOTS) || (ctx->GetTrickOption(RT_VOIDOUT_COLLECTION) && logic->CanVoid()))),
    }, {
        //Exits
        // The entrance has bombable boulders. Rock Soul/Grab cannot replace
        // Boulder Soul; Cucco Soul cannot substitute for entrance access.
        ENTRANCE(RR_ZORAS_RIVER,  logic->IsAdult || logic->HasItem(RG_SILVER_SCALE) ||
                                  ((LogicHasBoulderSoul(RCAREA_ZORAS_RIVER, RAND_INF_BOULDER_SOUL, RAND_INF_NORMAL_BOULDER_SOUL_REGION_0) && logic->BlastOrSmash())) ||
                                  logic->CanUse(RG_HOVER_BOOTS)),
        ENTRANCE(RR_HYRULE_FIELD, true),
    });

    areaTable[RR_ZORAS_RIVER] = Region("Zora River", SCENE_ZORAS_RIVER, {
        //Events
        EVENT_ACCESS(LOGIC_PLANT_ZORAS_RIVER_BEAN, CanPlantBean(RG_ZORAS_RIVER_BEAN_SOUL)),
        EVENT_ACCESS(LOGIC_FAIRY_ACCESS,           logic->CallGossipFairy() || (logic->IsChild && logic->CanUse(RG_STICKS)) || (logic->IsChild && logic->BeanPlanted(LOGIC_PLANT_ZORAS_RIVER_BEAN) && logic->CanUse(RG_SONG_OF_STORMS))),
    }, {
        //Locations
        LOCATION(RC_ZR_MAGIC_BEAN_SALESMAN,                  logic->IsChild && logic->HasItem(RG_SPEAK_HYLIAN) && GetCheckPrice() <= GetWalletCapacity()),
        LOCATION(RC_ZR_FROGS_OCARINA_GAME,                   logic->IsChild && logic->CanUse(RG_ZELDAS_LULLABY) && logic->CanUse(RG_SARIAS_SONG) && logic->CanUse(RG_SUNS_SONG) && logic->CanUse(RG_EPONAS_SONG) && logic->CanUse(RG_SONG_OF_TIME) && logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_ZR_FROGS_IN_THE_RAIN,                    logic->IsChild && logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_ZR_FROGS_ZELDAS_LULLABY,                 logic->IsChild && logic->CanUse(RG_ZELDAS_LULLABY)),
        LOCATION(RC_ZR_FROGS_EPONAS_SONG,                    logic->IsChild && logic->CanUse(RG_EPONAS_SONG)),
        LOCATION(RC_ZR_FROGS_SARIAS_SONG,                    logic->IsChild && logic->CanUse(RG_SARIAS_SONG)),
        LOCATION(RC_ZR_FROGS_SUNS_SONG,                      logic->IsChild && logic->CanUse(RG_SUNS_SONG)),
        LOCATION(RC_ZR_FROGS_SONG_OF_TIME,                   logic->IsChild && logic->CanUse(RG_SONG_OF_TIME)),
        LOCATION(RC_ZR_NEAR_OPEN_GROTTO_FREESTANDING_POH,    (logic->IsChild && logic->HasAnimalSoul(RG_ANIMAL_SOUL_CUCCO) && logic->HasItem(RG_POWER_BRACELET)) || logic->CanUse(RG_HOVER_BOOTS) || (logic->IsAdult && ctx->GetTrickOption(RT_ZR_LOWER))),
        LOCATION(RC_ZR_NEAR_DOMAIN_FREESTANDING_POH,         CanReachZrUpperPath() && ((logic->IsChild && logic->HasAnimalSoul(RG_ANIMAL_SOUL_CUCCO) && logic->HasItem(RG_POWER_BRACELET)) || logic->CanUse(RG_BOOMERANG) || logic->CanUse(RG_HOVER_BOOTS) || (logic->IsAdult && ctx->GetTrickOption(RT_ZR_UPPER)))),
        LOCATION(RC_ZR_GS_LADDER,                            logic->IsChild && logic->CanKillEnemy(RE_GOLD_SKULLTULA, ED_SHORT_JUMPSLASH) && logic->CanGetNightTimeGS()),
        LOCATION(RC_ZR_GS_NEAR_RAISED_GROTTOS,               logic->IsAdult && logic->CanGetEnemyDrop(RE_GOLD_SKULLTULA, ED_LONGSHOT) && logic->CanGetNightTimeGS()),
        LOCATION(RC_ZR_GS_ABOVE_BRIDGE,                      logic->IsAdult && logic->CanGetEnemyDrop(RE_GOLD_SKULLTULA, ED_HOOKSHOT) && logic->CanGetNightTimeGS()),
        LOCATION(RC_ZR_BEAN_SPROUT_FAIRY_1,                  logic->IsChild && logic->BeanPlanted(LOGIC_PLANT_ZORAS_RIVER_BEAN) && logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_ZR_BEAN_SPROUT_FAIRY_2,                  logic->IsChild && logic->BeanPlanted(LOGIC_PLANT_ZORAS_RIVER_BEAN) && logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_ZR_BEAN_SPROUT_FAIRY_3,                  logic->IsChild && logic->BeanPlanted(LOGIC_PLANT_ZORAS_RIVER_BEAN) && logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_ZR_NEAR_DOMAIN_GOSSIP_STONE_FAIRY,       logic->CallGossipFairy()),
        LOCATION(RC_ZR_NEAR_DOMAIN_GOSSIP_STONE_FAIRY_BIG,   logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_ZR_BENEATH_WATERFALL_LEFT_RUPEE,         logic->IsAdult && (logic->HasItem(RG_BRONZE_SCALE) || logic->CanUse(RG_IRON_BOOTS) || logic->CanUse(RG_BOOMERANG) || (ctx->GetTrickOption(RT_VOIDOUT_COLLECTION) && logic->CanVoid()))),
        LOCATION(RC_ZR_BENEATH_WATERFALL_MIDDLE_LEFT_RUPEE,  logic->IsAdult && (logic->HasItem(RG_BRONZE_SCALE) || logic->CanUse(RG_IRON_BOOTS) || logic->CanUse(RG_BOOMERANG) || (ctx->GetTrickOption(RT_VOIDOUT_COLLECTION) && logic->CanVoid()))),
        LOCATION(RC_ZR_BENEATH_WATERFALL_MIDDLE_RIGHT_RUPEE, logic->IsAdult && (logic->HasItem(RG_BRONZE_SCALE) || logic->CanUse(RG_IRON_BOOTS) || logic->CanUse(RG_BOOMERANG) || (ctx->GetTrickOption(RT_VOIDOUT_COLLECTION) && logic->CanVoid()))),
        LOCATION(RC_ZR_BENEATH_WATERFALL_RIGHT_RUPEE,        logic->IsAdult && (logic->HasItem(RG_BRONZE_SCALE) || logic->CanUse(RG_IRON_BOOTS) || logic->CanUse(RG_BOOMERANG) || (ctx->GetTrickOption(RT_VOIDOUT_COLLECTION) && logic->CanVoid()))),
        LOCATION(RC_ZR_CIRCLE_ROCK_1,                        (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_CIRCLE_ROCK_2,                        (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_CIRCLE_ROCK_3,                        (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_CIRCLE_ROCK_4,                        (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_CIRCLE_ROCK_5,                        (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_CIRCLE_ROCK_6,                        (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_CIRCLE_ROCK_7,                        (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_CIRCLE_ROCK_8,                        (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_ROCK,                                 (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_UNDERWATER_ROCK_1,                    logic->HasItem(RG_BRONZE_SCALE) &&
                                                             (logic->CanUse(RG_BOMBCHU_5) || (logic->CanUse(RG_BOMB_BAG) && ctx->GetTrickOption(RT_BOMB_DETONATION)) || (logic->IsAdult && logic->HasItem(RG_POWER_BRACELET)))),
        LOCATION(RC_ZR_UNDERWATER_ROCK_2,                    logic->HasItem(RG_BRONZE_SCALE) &&
                                                             (logic->CanUse(RG_BOMBCHU_5) || (logic->CanUse(RG_BOMB_BAG) && ctx->GetTrickOption(RT_BOMB_DETONATION)) || (logic->IsAdult && logic->HasItem(RG_POWER_BRACELET)))),
        LOCATION(RC_ZR_UNDERWATER_ROCK_3,                    logic->HasItem(RG_BRONZE_SCALE) &&
                                                             (logic->CanUse(RG_BOMBCHU_5) || (logic->CanUse(RG_BOMB_BAG) && ctx->GetTrickOption(RT_BOMB_DETONATION)) || (logic->IsAdult && logic->HasItem(RG_POWER_BRACELET)))),
        LOCATION(RC_ZR_UNDERWATER_ROCK_4,                    logic->HasItem(RG_BRONZE_SCALE) &&
                                                             (logic->CanUse(RG_BOMBCHU_5) || (logic->CanUse(RG_BOMB_BAG) && ctx->GetTrickOption(RT_BOMB_DETONATION)) || (logic->IsAdult && logic->HasItem(RG_POWER_BRACELET)))),
        // Child-only pillar grass: carrying the Cucco is part of the route even with a Boomerang.
        LOCATION(RC_ZR_NEAR_FREESTANDING_POH_GRASS,          logic->IsChild && logic->HasItem(RG_BRONZE_SCALE) && logic->HasAnimalSoul(RG_ANIMAL_SOUL_CUCCO) && logic->HasItem(RG_POWER_BRACELET) && logic->CanCutShrubs()),
        LOCATION(RC_ZR_NEAR_ROCK_CIRCLE_BUTTERFLY_FAIRY,     logic->IsChild && logic->CanUse(RG_STICKS)),
        LOCATION(RC_ZR_WATERFALL_BUTTERFLY_FAIRY,            logic->IsChild && logic->CanUse(RG_STICKS)),
        LOCATION(RC_ZR_SLEEPLESS_WATERFALL_PLAQUE,           logic->CanRead()),
        LOCATION(RC_ZR_WONDER_BEFORE_LADDER_1,               logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_BEFORE_LADDER_2,               logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_BEFORE_LADDER_3,               logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_BEFORE_LADDER_4,               logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_BEFORE_LADDER_5,               logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_BEFORE_LADDER_6,               logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_FROG_BRIDGE_1,                 logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_FROG_BRIDGE_2,                 logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_FROG_BRIDGE_3,                 logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_LOWER_LAND_BRIDGE_1,           logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_LOWER_LAND_BRIDGE_2,           logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_LOWER_LAND_BRIDGE_3,           logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_LOWER_LAND_BRIDGE_4,           logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_NEAR_CUCCO_1,                  logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_NEAR_CUCCO_2,                  logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_WONDER_NEAR_CUCCO_3,                  logic->IsChild && logic->HasItem(RG_BRONZE_SCALE)),
        LOCATION(RC_ZR_NEAR_DOMAIN_GOSSIP_STONE,             true),
    }, {
        //Exits
        // Child crossing from ZR Front requires the deep-dive route (Silver Scale),
        // Boulder Soul + a blast/smash method, or Hover Boots (if usable).
        // Grab + Cucco Soul is for the heart pieces after reaching upper ZR.
        ENTRANCE(RR_ZR_FRONT,            logic->IsAdult || logic->HasItem(RG_SILVER_SCALE) ||
                                         ((LogicHasBoulderSoul(RCAREA_ZORAS_RIVER, RAND_INF_BOULDER_SOUL, RAND_INF_NORMAL_BOULDER_SOUL_REGION_0) && logic->BlastOrSmash())) ||
                                         logic->CanUse(RG_HOVER_BOOTS)),
        ENTRANCE(RR_ZR_ATOP_LADDER,      CanReachZrUpperPath()),
        ENTRANCE(RR_ZR_PILLAR,           (logic->IsChild && logic->HasAnimalSoul(RG_ANIMAL_SOUL_CUCCO) && logic->HasItem(RG_POWER_BRACELET)) || logic->CanUse(RG_HOVER_BOOTS) || (logic->IsAdult && (ctx->GetTrickOption(RT_ZR_LOWER) || logic->BunnyHood()))),
        ENTRANCE(RR_ZR_FROM_SHORTCUT,    logic->HasItem(RG_SILVER_SCALE) || logic->CanUse(RG_IRON_BOOTS)),
        ENTRANCE(RR_ZR_STORMS_GROTTO,    logic->CanOpenStormsGrotto()),
        //possible with adult + bunny, but too precise for unintuitive
        ENTRANCE(RR_ZR_BEHIND_WATERFALL, ctx->GetOption(RSK_SLEEPING_WATERFALL).Is(RO_WATERFALL_OPEN) || AnyAgeTime([]{return logic->CanUse(RG_ZELDAS_LULLABY);}) || (logic->IsChild && logic->HasAnimalSoul(RG_ANIMAL_SOUL_CUCCO) && ctx->GetTrickOption(RT_ZR_CUCCO) && logic->HasItem(RG_POWER_BRACELET)) || (logic->IsAdult && logic->CanUse(RG_HOVER_BOOTS) && ctx->GetTrickOption(RT_ZR_HOVERS))),
    });

    areaTable[RR_ZR_ATOP_LADDER] = Region("ZR Atop Ladder", SCENE_ZORAS_RIVER, {
        //Events
        EVENT_ACCESS(LOGIC_FAIRY_ACCESS, logic->CallGossipFairy()),
    }, {
        //Locations
        // Broad ladder-region access (including the bean route) is not access
        // to this ledge. The separate Longshot route from below remains above.
        LOCATION(RC_ZR_GS_NEAR_RAISED_GROTTOS,              CanReachZrUpperCircle() && logic->IsAdult && logic->CanGetEnemyDrop(RE_GOLD_SKULLTULA, ED_BOOMERANG) && logic->CanGetNightTimeGS()),
        LOCATION(RC_ZR_NEAR_GROTTOS_GOSSIP_STONE_FAIRY,     CanReachZrUpperCircle() && logic->CallGossipFairy()),
        LOCATION(RC_ZR_NEAR_GROTTOS_GOSSIP_STONE_FAIRY_BIG, CanReachZrUpperCircle() && logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_ZR_UPPER_CIRCLE_BOULDER,                CanReachZrUpperCircle() && logic->BlastOrSmash()),
        LOCATION(RC_ZR_UPPER_CIRCLE_ROCK_1,                 CanReachZrUpperCircle() && (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_UPPER_CIRCLE_ROCK_2,                 CanReachZrUpperCircle() && (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_UPPER_CIRCLE_ROCK_3,                 CanReachZrUpperCircle() && (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_UPPER_CIRCLE_ROCK_4,                 CanReachZrUpperCircle() && (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_UPPER_CIRCLE_ROCK_5,                 CanReachZrUpperCircle() && (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_UPPER_CIRCLE_ROCK_6,                 CanReachZrUpperCircle() && (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_UPPER_CIRCLE_ROCK_7,                 CanReachZrUpperCircle() && (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        LOCATION(RC_ZR_UPPER_CIRCLE_ROCK_8,                 CanReachZrUpperCircle() && (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER))),
        // These Wonder actors are physically above the Zora River ladder.
        // Keeping them in this subregion makes Check Finder inherit the actual
        // Climb/Swim/Cucco+Grab route instead of treating broad upper-ZR access
        // as sufficient. They are child-only actors.
        LOCATION(RC_ZR_WONDER_AFTER_LADDER_1,               logic->IsChild),
        LOCATION(RC_ZR_WONDER_AFTER_LADDER_2,               logic->IsChild),
        LOCATION(RC_ZR_WONDER_AFTER_LADDER_3,               logic->IsChild),
        LOCATION(RC_ZR_WONDER_NEAR_DOMAIN_1,                logic->IsChild),
        LOCATION(RC_ZR_WONDER_NEAR_DOMAIN_2,                logic->IsChild),
        LOCATION(RC_ZR_WONDER_NEAR_DOMAIN_3,                logic->IsChild),
        LOCATION(RC_ZR_WONDER_NEAR_DOMAIN_4,                logic->IsChild),
        LOCATION(RC_ZR_NEAR_GROTTOS_GOSSIP_STONE,           true),
    }, {
        //Exits
        ENTRANCE(RR_ZORAS_RIVER,     true),
        ENTRANCE(RR_ZR_PILLAR,       (logic->IsChild && logic->HasAnimalSoul(RG_ANIMAL_SOUL_CUCCO) && logic->HasItem(RG_POWER_BRACELET)) || logic->CanUse(RG_HOVER_BOOTS) || (logic->BunnyHood() && (logic->IsAdult || logic->CanJumpslash()))),
        ENTRANCE(RR_ZR_OPEN_GROTTO,  CanReachZrUpperCircle()),
        ENTRANCE(RR_ZR_FAIRY_GROTTO, CanReachZrUpperCircle() && AnyAgeTime([]{return (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_ZORAS_RIVER));})),
    });

    areaTable[RR_ZR_PILLAR] = Region("ZR Pillar", SCENE_ZORAS_RIVER, {
        //Events
        EVENT_ACCESS(LOGIC_BUG_ACCESS, logic->CanCutShrubs()),
    }, {
        //Locations
        LOCATION(RC_ZR_NEAR_OPEN_GROTTO_FREESTANDING_POH, (logic->IsChild && logic->HasAnimalSoul(RG_ANIMAL_SOUL_CUCCO) && logic->HasItem(RG_POWER_BRACELET)) || logic->CanUse(RG_HOVER_BOOTS) || (logic->IsAdult && ctx->GetTrickOption(RT_ZR_LOWER))),
        LOCATION(RC_ZR_NEAR_FREESTANDING_POH_GRASS,       logic->IsChild && logic->HasItem(RG_BRONZE_SCALE) && logic->HasAnimalSoul(RG_ANIMAL_SOUL_CUCCO) && logic->HasItem(RG_POWER_BRACELET) && logic->CanCutShrubs()),
        // These four Wonder actors are on the pillar route. Child access to
        // this subregion requires the Cucco route (Animal/Cucco Soul when
        // shuffled) plus Grab/Power Bracelet, matching the physical game.
        LOCATION(RC_ZR_WONDER_PILLARS_1,                   logic->IsChild),
        LOCATION(RC_ZR_WONDER_PILLARS_2,                   logic->IsChild),
        LOCATION(RC_ZR_WONDER_PILLARS_3,                   logic->IsChild),
        LOCATION(RC_ZR_WONDER_PILLARS_4,                   logic->IsChild),
    }, {
        //Exits
        ENTRANCE(RR_ZORAS_RIVER, true),
    });

    areaTable[RR_ZR_FROM_SHORTCUT] = Region("ZR From Shortcut", SCENE_ZORAS_RIVER, {}, {}, {
        //Exits
        // This deep-water shortcut can be traversed with Silver Scale OR
        // usable Iron Boots, including Ageless Iron Boots as Child. CanUse()
        // still applies the Swim and age/equipment restrictions. Bronze Scale
        // alone and CanVoid do not provide this route.
        ENTRANCE(RR_ZORAS_RIVER,    logic->HasItem(RG_SILVER_SCALE) || logic->CanUse(RG_IRON_BOOTS)),
        ENTRANCE(RR_THE_LOST_WOODS, logic->HasItem(RG_SILVER_SCALE) || logic->CanUse(RG_IRON_BOOTS)),
    });

    areaTable[RR_ZR_BEHIND_WATERFALL] = Region("ZR Behind Waterfall", SCENE_ZORAS_RIVER, {}, {}, {
        //Exits
        ENTRANCE(RR_ZORAS_RIVER,  true),
        ENTRANCE(RR_ZORAS_DOMAIN, true),
    });

    areaTable[RR_ZR_OPEN_GROTTO] = Region("ZR Open Grotto", SCENE_GROTTOS, grottoEvents, {
        //Locations
        LOCATION(RC_ZR_OPEN_GROTTO_CHEST,                  logic->HasItem(RG_OPEN_CHEST)),
        LOCATION(RC_ZR_OPEN_GROTTO_FISH,                   logic->HasBottle()),
        LOCATION(RC_ZR_OPEN_GROTTO_GOSSIP_STONE_FAIRY,     logic->CallGossipFairy()),
        LOCATION(RC_ZR_OPEN_GROTTO_GOSSIP_STONE_FAIRY_BIG, logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_ZR_OPEN_GROTTO_GOSSIP_STONE,           true),
        LOCATION(RC_ZR_OPEN_GROTTO_BEEHIVE_LEFT,           logic->CanBreakLowerBeehives()),
        LOCATION(RC_ZR_OPEN_GROTTO_BEEHIVE_RIGHT,          logic->CanBreakLowerBeehives()),
        LOCATION(RC_ZR_OPEN_GROTTO_GRASS_1,                logic->CanCollectGrass()),
        LOCATION(RC_ZR_OPEN_GROTTO_GRASS_2,                logic->CanCollectGrass()),
        LOCATION(RC_ZR_OPEN_GROTTO_GRASS_3,                logic->CanCollectGrass()),
        LOCATION(RC_ZR_OPEN_GROTTO_GRASS_4,                logic->CanCollectGrass()),
        LOCATION(RC_ZR_OPEN_GROTTO_BUTTERFLY_FAIRY,        logic->CanUse(RG_STICKS)),
    }, {
        //Exits
        ENTRANCE(RR_ZR_ATOP_LADDER, true),
    });

    areaTable[RR_ZR_FAIRY_GROTTO] = Region("ZR Fairy Grotto", SCENE_GROTTOS, {
        //Event
        EVENT_ACCESS(LOGIC_FAIRY_ACCESS, true),
    }, {
        //Locations
        LOCATION(RC_ZR_FAIRY_GROTTO_FAIRY_1, true),
        LOCATION(RC_ZR_FAIRY_GROTTO_FAIRY_2, true),
        LOCATION(RC_ZR_FAIRY_GROTTO_FAIRY_3, true),
        LOCATION(RC_ZR_FAIRY_GROTTO_FAIRY_4, true),
        LOCATION(RC_ZR_FAIRY_GROTTO_FAIRY_5, true),
        LOCATION(RC_ZR_FAIRY_GROTTO_FAIRY_6, true),
        LOCATION(RC_ZR_FAIRY_GROTTO_FAIRY_7, true),
        LOCATION(RC_ZR_FAIRY_GROTTO_FAIRY_8, true),
    }, {
        //Exits
        ENTRANCE(RR_ZR_ATOP_LADDER, true),
    });

    areaTable[RR_ZR_STORMS_GROTTO] = Region("ZR Storms Grotto", SCENE_GROTTOS, {}, {
        //Locations
        LOCATION(RC_ZR_DEKU_SCRUB_GROTTO_REAR,    logic->CanStunDeku() && logic->HasItem(RG_SPEAK_DEKU) && GetCheckPrice() <= GetWalletCapacity()),
        LOCATION(RC_ZR_DEKU_SCRUB_GROTTO_FRONT,   logic->CanStunDeku() && logic->HasItem(RG_SPEAK_DEKU) && GetCheckPrice() <= GetWalletCapacity()),
        LOCATION(RC_ZR_DEKU_SCRUB_GROTTO_BEEHIVE, logic->CanBreakUpperBeehives()),
    }, {
        //Exits
        ENTRANCE(RR_ZORAS_RIVER, true),
    });

    // clang-format on
}
