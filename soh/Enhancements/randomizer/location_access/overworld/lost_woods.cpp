#include "soh/Enhancements/randomizer/location_access.h"
#include "soh/Enhancements/randomizer/entrance.h"

using namespace Rando;

static bool CanInteractWithSkullKid() {
    const auto ctx = Rando::Context::GetInstance();
    const auto mode = ctx->GetOption(RSK_SHUFFLE_ENEMY_SOUL).Get();
    // Child actors change to NPC category; the duet controller remains a prop.
    // All use En_Skj's enemy-soul update gate in Gone Until Found mode.
    return (!ctx->GetOption(RSK_SHUFFLE_NPC_SOUL) || logic->HasItem(RG_NPC_SOUL)) &&
           (!ctx->GetOption(RSK_SHUFFLE_SPEAK) || logic->HasItem(RG_SPEAK_KOKIRI)) &&
           (mode == 0 || ctx->GetOption(RSK_ENEMY_SOUL_BEHAVIOR).Get() != 0 ||
            logic->HasItem(mode == 1 ? RG_ENEMY_SOUL : RG_ENEMY_SOUL_SKULL_KID));
}

void RegionTable_Init_LostWoods() {
    // clang-format off
    areaTable[RR_LW_FOREST_EXIT] = Region("LW Forest Exit", SCENE_LOST_WOODS, {}, {}, {
        //Exits
        ENTRANCE(RR_KF_OUTSIDE_LOST_WOODS, true),
    });

    areaTable[RR_THE_LOST_WOODS] = Region("Lost Woods", SCENE_LOST_WOODS, {
        //Events
        EVENT_ACCESS(LOGIC_PLANT_LOST_WOODS_BRIDGE_BEAN, CanPlantBean(RG_LOST_WOODS_BRIDGE_BEAN_SOUL)),
        EVENT_ACCESS(LOGIC_FAIRY_ACCESS,                 logic->IsChild && logic->BeanPlanted(LOGIC_PLANT_LOST_WOODS_BRIDGE_BEAN) && logic->CanUse(RG_SONG_OF_STORMS)),
        EVENT_ACCESS(LOGIC_BUG_ACCESS,                   logic->IsChild && logic->CanCutShrubs()),
        EVENT_ACCESS(LOGIC_SOLD_SKULL_MASK,              CanInteractWithSkullKid() && logic->IsChild && logic->HasItem(RG_SKULL_MASK) && logic->CanUse(RG_SARIAS_SONG) && logic->HasItem(RG_CHILD_WALLET) && logic->HasItem(RG_SPEAK_KOKIRI) && logic->HasItem(RG_SPEAK_HYLIAN)),
    }, {
        //Locations
        LOCATION(RC_LW_SKULL_KID,                       CanInteractWithSkullKid() && logic->IsChild && logic->CanUse(RG_SARIAS_SONG)),
        LOCATION(RC_LW_TRADE_COJIRO,                    logic->IsAdult && logic->CanUse(RG_COJIRO)),
        //I cannot think of a case where you can use Odd pot but not Cojiro to reset the quadrant should you have both. If one exists, add it to logic
        LOCATION(RC_LW_TRADE_ODD_POTION,                logic->IsAdult && logic->CanUse(RG_ODD_POTION)),
                                                                                                              //all 5 buttons are logically required for memory game
                                                                                                              //because the chances of being able to beat it
                                                                                                              //every time you attempt it are as follows:
                                                                                                              //0 or 1 button(s) => 0%
                                                                                                              //2 buttons        => 0.15625%
                                                                                                              //3 buttons        => 3.75%
                                                                                                              //4 buttons        => 25.3125%
                                                                                                              //5 buttons        => 100%
        LOCATION(RC_LW_OCARINA_MEMORY_GAME,             CanInteractWithSkullKid() && logic->IsChild && logic->HasItem(RG_FAIRY_OCARINA) && logic->OcarinaButtons() >= 5),
        LOCATION(RC_LW_TARGET_IN_WOODS,                 logic->IsChild && logic->CanUse(RG_FAIRY_SLINGSHOT)),
        LOCATION(RC_LW_GS_BEAN_PATCH_NEAR_BRIDGE,       logic->CanSpawnSoilSkull(RG_LOST_WOODS_BRIDGE_BEAN_SOUL) && logic->CanAttack()),
        // Both Silver Scale diving and usable Iron Boots can reach these underwater rupees.
        // CanUse(Iron Boots) includes the current age-equipment unlock and shuffled Swim.
        LOCATION(RC_LW_SHORTCUT_RUPEE_1,                logic->IsChild && ((logic->HasItem(RG_BRONZE_SCALE) && logic->HasItem(RG_SILVER_SCALE)) || logic->CanUse(RG_IRON_BOOTS))),
        LOCATION(RC_LW_SHORTCUT_RUPEE_2,                logic->IsChild && ((logic->HasItem(RG_BRONZE_SCALE) && logic->HasItem(RG_SILVER_SCALE)) || logic->CanUse(RG_IRON_BOOTS))),
        LOCATION(RC_LW_SHORTCUT_RUPEE_3,                logic->IsChild && ((logic->HasItem(RG_BRONZE_SCALE) && logic->HasItem(RG_SILVER_SCALE)) || logic->CanUse(RG_IRON_BOOTS))),
        LOCATION(RC_LW_SHORTCUT_RUPEE_4,                logic->IsChild && ((logic->HasItem(RG_BRONZE_SCALE) && logic->HasItem(RG_SILVER_SCALE)) || logic->CanUse(RG_IRON_BOOTS))),
        LOCATION(RC_LW_SHORTCUT_RUPEE_5,                logic->IsChild && ((logic->HasItem(RG_BRONZE_SCALE) && logic->HasItem(RG_SILVER_SCALE)) || logic->CanUse(RG_IRON_BOOTS))),
        LOCATION(RC_LW_SHORTCUT_RUPEE_6,                logic->IsChild && ((logic->HasItem(RG_BRONZE_SCALE) && logic->HasItem(RG_SILVER_SCALE)) || logic->CanUse(RG_IRON_BOOTS))),
        LOCATION(RC_LW_SHORTCUT_RUPEE_7,                logic->IsChild && ((logic->HasItem(RG_BRONZE_SCALE) && logic->HasItem(RG_SILVER_SCALE)) || logic->CanUse(RG_IRON_BOOTS))),
        LOCATION(RC_LW_SHORTCUT_RUPEE_8,                logic->IsChild && ((logic->HasItem(RG_BRONZE_SCALE) && logic->HasItem(RG_SILVER_SCALE)) || logic->CanUse(RG_IRON_BOOTS))),
        LOCATION(RC_LW_BEAN_SPROUT_NEAR_BRIDGE_FAIRY_1, logic->IsChild && logic->BeanPlanted(LOGIC_PLANT_LOST_WOODS_BRIDGE_BEAN) && logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_LW_BEAN_SPROUT_NEAR_BRIDGE_FAIRY_2, logic->IsChild && logic->BeanPlanted(LOGIC_PLANT_LOST_WOODS_BRIDGE_BEAN) && logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_LW_BEAN_SPROUT_NEAR_BRIDGE_FAIRY_3, logic->IsChild && logic->BeanPlanted(LOGIC_PLANT_LOST_WOODS_BRIDGE_BEAN) && logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_LW_SHORTCUT_STORMS_FAIRY,           logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_LW_GRASS_1,                         logic->CanCollectGrass()),
        LOCATION(RC_LW_GRASS_2,                         logic->CanCollectGrass()),
        LOCATION(RC_LW_GRASS_3,                         logic->CanCollectGrass()),
        LOCATION(RC_LW_BOULDER_BY_GORON_CITY,           logic->BlastOrSmash()),
        LOCATION(RC_LW_WONDER_BACK_SKULL_KIDS_GRASS_1,  logic->IsChild),
        LOCATION(RC_LW_WONDER_BACK_SKULL_KIDS_GRASS_2,  logic->IsChild),
        LOCATION(RC_LW_WONDER_FRONT_SKULL_KIDS_GRASS,   logic->IsChild),
    }, {
        //Exits
        ENTRANCE(RR_LW_FOREST_EXIT,           true),
        ENTRANCE(RR_LW_UNDER_BRIDGE,          true),
        ENTRANCE(RR_GC_WOODS_WARP,            true),
        ENTRANCE(RR_LW_BRIDGE,                (logic->IsAdult && (logic->BeanPlanted(LOGIC_PLANT_LOST_WOODS_BRIDGE_BEAN) || (ctx->GetTrickOption(RT_LW_BRIDGE) && logic->CanJumpslash()))) || logic->CanUse(RG_HOVER_BOOTS) || logic->BunnyHood() || logic->CanUse(RG_LONGSHOT)),
        ENTRANCE(RR_ZR_FROM_SHORTCUT,         logic->HasItem(RG_SILVER_SCALE) || logic->CanUse(RG_IRON_BOOTS) || (ctx->GetTrickOption(RT_LOST_WOOD_NAVI_DIVE) && logic->IsChild && logic->HasItem(RG_BRONZE_SCALE) && logic->CanJumpslash())),
        // Adult Mido still blocks while hidden; playing his song must lead to a real Kokiri conversation.
        ENTRANCE(RR_LW_BEYOND_MIDO,           logic->IsChild || (logic->CanUse(RG_SARIAS_SONG) && logic->CanSpeakToPathBlockingNpc(RG_SPEAK_KOKIRI)) || ctx->GetTrickOption(RT_LW_MIDO_BACKFLIP)),
        ENTRANCE(RR_LW_NEAR_SHORTCUTS_GROTTO, AnyAgeTime([]{return (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_LOST_WOODS));})),
    });   
    
    areaTable[RR_LW_UNDER_BRIDGE] = Region("Lost Woods Under the Bridge", SCENE_LOST_WOODS, {
        //Events
        EVENT_ACCESS(LOGIC_FAIRY_ACCESS,  logic->CallGossipFairyExceptSuns()),
    }, {
        //Locations
        LOCATION(RC_LW_DEKU_SCRUB_NEAR_BRIDGE, logic->IsChild && logic->CanStunDeku() && logic->HasItem(RG_SPEAK_DEKU) && GetCheckPrice() <= GetWalletCapacity()),
        LOCATION(RC_LW_GOSSIP_STONE_FAIRY,     logic->CallGossipFairyExceptSuns()),
        LOCATION(RC_LW_GOSSIP_STONE_FAIRY_BIG, logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_LW_GOSSIP_STONE,           true),
    }, {
        //Exits
        ENTRANCE(RR_LW_BRIDGE,      logic->CanUse(RG_LONGSHOT)),
        ENTRANCE(RR_THE_LOST_WOODS, logic->CanClimbLadder()),
    });

    areaTable[RR_LW_BEYOND_MIDO] = Region("LW Beyond Mido", SCENE_LOST_WOODS, {
        //Events
        EVENT_ACCESS(LOGIC_PLANT_LOST_WOODS_THEATER_BEAN, CanPlantBean(RG_LOST_WOODS_BEAN_SOUL)),
        EVENT_ACCESS(LOGIC_FAIRY_ACCESS,                  logic->CanUse(RG_STICKS) || (logic->IsChild && logic->BeanPlanted(LOGIC_PLANT_LOST_WOODS_THEATER_BEAN) && logic->CanUse(RG_SONG_OF_STORMS))),
    }, {
        //Locations
        LOCATION(RC_LW_DEKU_SCRUB_NEAR_DEKU_THEATER_RIGHT, logic->IsChild && logic->CanStunDeku() && logic->HasItem(RG_SPEAK_DEKU) && GetCheckPrice() <= GetWalletCapacity()),
        LOCATION(RC_LW_DEKU_SCRUB_NEAR_DEKU_THEATER_LEFT,  logic->IsChild && logic->CanStunDeku() && logic->HasItem(RG_SPEAK_DEKU) && GetCheckPrice() <= GetWalletCapacity()),
        LOCATION(RC_LW_GS_ABOVE_THEATER,                   logic->IsAdult && ((logic->BeanPlanted(LOGIC_PLANT_LOST_WOODS_THEATER_BEAN) && logic->CanGetEnemyDrop(RE_GOLD_SKULLTULA)) || (ctx->GetTrickOption(RT_LW_GS_BEAN) && logic->CanUse(RG_HOOKSHOT) && (logic->CanUse(RG_LONGSHOT) || logic->CanUse(RG_FAIRY_BOW) || logic->CanUse(RG_FAIRY_SLINGSHOT) || logic->CanUse(RG_BOMBCHU_5) || logic->CanUse(RG_DINS_FIRE)))) && logic->CanGetNightTimeGS()),
        LOCATION(RC_LW_GS_BEAN_PATCH_NEAR_THEATER,         logic->CanSpawnSoilSkull(RG_LOST_WOODS_BEAN_SOUL) && (logic->CanGetEnemyDrop(RE_GOLD_SKULLTULA) || (ctx->GetOption(RSK_SHUFFLE_SCRUBS).Is(RO_SCRUBS_OFF) && logic->CanReflectNuts()))),
        LOCATION(RC_LW_BOULDER_RUPEE,                      LogicHasBoulderSoul(RCAREA_LOST_WOODS, RAND_INF_BOULDER_SOUL, RAND_INF_NORMAL_BOULDER_SOUL_REGION_0) && logic->BlastOrSmash()),
        LOCATION(RC_LW_BEAN_SPROUT_NEAR_THEATER_FAIRY_1,   logic->IsChild && logic->BeanPlanted(LOGIC_PLANT_LOST_WOODS_THEATER_BEAN) && logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_LW_BEAN_SPROUT_NEAR_THEATER_FAIRY_2,   logic->IsChild && logic->BeanPlanted(LOGIC_PLANT_LOST_WOODS_THEATER_BEAN) && logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_LW_BEAN_SPROUT_NEAR_THEATER_FAIRY_3,   logic->IsChild && logic->BeanPlanted(LOGIC_PLANT_LOST_WOODS_THEATER_BEAN) && logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_LW_GRASS_4,                            logic->CanCollectGrass()),
        LOCATION(RC_LW_GRASS_5,                            logic->CanCollectGrass()),
        LOCATION(RC_LW_GRASS_6,                            logic->CanCollectGrass()),
        LOCATION(RC_LW_GRASS_7,                            logic->CanCollectGrass()),
        LOCATION(RC_LW_GRASS_8,                            logic->CanCollectGrass()),
        LOCATION(RC_LW_GRASS_9,                            logic->CanCollectGrass()),
        LOCATION(RC_LW_BOULDER_BY_SACRED_FOREST_MEADOW,    logic->BlastOrSmash()),
        LOCATION(RC_LW_RUPEE_BOULDER,                      logic->BlastOrSmash()),
        LOCATION(RC_LW_MEADOW_BUTTERFLY_FAIRY,             logic->IsChild && logic->CanUse(RG_STICKS)),
    }, {
        //Exits
        ENTRANCE(RR_LW_FOREST_EXIT,   true),
        ENTRANCE(RR_THE_LOST_WOODS,   logic->IsChild || (logic->CanUse(RG_SARIAS_SONG) && logic->CanSpeakToPathBlockingNpc(RG_SPEAK_KOKIRI))),
        ENTRANCE(RR_SFM_ENTRYWAY,     true),
        ENTRANCE(RR_DEKU_THEATER,     !ctx->GetOption(RSK_SHUFFLE_SHOVEL) || logic->HasItem(RG_SHOVEL)),
        ENTRANCE(RR_LW_SCRUBS_GROTTO, AnyAgeTime([]{return (logic->CanBreakRocks() && LogicHasRockSoul(RCAREA_LOST_WOODS));})),
    });

    areaTable[RR_LW_NEAR_SHORTCUTS_GROTTO] = Region("LW Near Shortcuts Grotto", SCENE_GROTTOS, grottoEvents, {
        //Locations
        LOCATION(RC_LW_NEAR_SHORTCUTS_GROTTO_CHEST,                  logic->HasItem(RG_OPEN_CHEST)),
        LOCATION(RC_LW_NEAR_SHORTCUTS_GROTTO_FISH,                   logic->HasBottle()),
        LOCATION(RC_LW_NEAR_SHORTCUTS_GROTTO_GOSSIP_STONE_FAIRY,     logic->CallGossipFairy()),
        LOCATION(RC_LW_NEAR_SHORTCUTS_GROTTO_GOSSIP_STONE_FAIRY_BIG, logic->CanUse(RG_SONG_OF_STORMS)),
        LOCATION(RC_LW_NEAR_SHORTCUTS_GROTTO_GOSSIP_STONE,           true),
        LOCATION(RC_LW_NEAR_SHORTCUTS_GROTTO_BEEHIVE_LEFT,           logic->CanBreakLowerBeehives()),
        LOCATION(RC_LW_NEAR_SHORTCUTS_GROTTO_BEEHIVE_RIGHT,          logic->CanBreakLowerBeehives()),
        LOCATION(RC_LW_NEAR_SHORTCUTS_GROTTO_GRASS_1,                logic->CanCollectGrass()),
        LOCATION(RC_LW_NEAR_SHORTCUTS_GROTTO_GRASS_2,                logic->CanCollectGrass()),
        LOCATION(RC_LW_NEAR_SHORTCUTS_GROTTO_GRASS_3,                logic->CanCollectGrass()),
        LOCATION(RC_LW_NEAR_SHORTCUTS_GROTTO_GRASS_4,                logic->CanCollectGrass()),
        LOCATION(RC_LW_TUNNEL_GROTTO_BUTTERFLY_FAIRY,                logic->CanUse(RG_STICKS)),
    }, {
        //Exits
        ENTRANCE(RR_THE_LOST_WOODS, true),
    });

    areaTable[RR_DEKU_THEATER] = Region("Deku Theater", SCENE_GROTTOS, {}, {
        //Locations
        // Both rewards come from EnDntJiji, hidden by NPC Soul. Skull Mask
        // starts his textbox automatically; Mask of Truth needs Deku speech.
        LOCATION(RC_DEKU_THEATER_SKULL_MASK,    logic->CanUse(RG_SKULL_MASK) && (!ctx->GetOption(RSK_SHUFFLE_NPC_SOUL) || logic->HasItem(RG_NPC_SOUL))),
        LOCATION(RC_DEKU_THEATER_MASK_OF_TRUTH, logic->CanUse(RG_MASK_OF_TRUTH) && logic->HasItem(RG_SPEAK_DEKU) && (!ctx->GetOption(RSK_SHUFFLE_NPC_SOUL) || logic->HasItem(RG_NPC_SOUL))),
        LOCATION(RC_LW_THEATER_RECTANGLE_SIGN,  (!ctx->GetOption(RSK_SHUFFLE_SHOVEL) || logic->HasItem(RG_SHOVEL)) && logic->CanRead()),
    }, {
        //Exits
        ENTRANCE(RR_LW_BEYOND_MIDO, true),
    });

    areaTable[RR_LW_SCRUBS_GROTTO] = Region("LW Scrubs Grotto", SCENE_GROTTOS, {}, {
        //Locations
        LOCATION(RC_LW_DEKU_SCRUB_GROTTO_REAR,      logic->CanStunDeku() && logic->HasItem(RG_SPEAK_DEKU) && GetCheckPrice() <= GetWalletCapacity()),
        LOCATION(RC_LW_DEKU_SCRUB_GROTTO_FRONT,     logic->CanStunDeku() && logic->HasItem(RG_SPEAK_DEKU) && GetCheckPrice() <= GetWalletCapacity()),
        LOCATION(RC_LW_DEKU_SCRUB_GROTTO_BEEHIVE,   logic->CanBreakUpperBeehives()), 
        LOCATION(RC_LW_DEKU_SCRUB_GROTTO_SUN_FAIRY, logic->CanUse(RG_SUNS_SONG)),
    }, {
        //Exits
        ENTRANCE(RR_LW_BEYOND_MIDO, true),
    });

    areaTable[RR_LW_BRIDGE_FROM_FOREST] = Region("LW Bridge From Forest", SCENE_LOST_WOODS, {}, {
        //Locations
        LOCATION(RC_LW_GIFT_FROM_SARIA, true),
    }, {
        //Exits
        ENTRANCE(RR_LW_BRIDGE, true),
    });

    areaTable[RR_LW_BRIDGE] = Region("LW Bridge", SCENE_LOST_WOODS, {}, {}, {
        //Exits
        ENTRANCE(RR_KOKIRI_FOREST,  true),
        // SOH-EXTREME 0.7.55: Closed Forest is a hard physical barrier.
        // Keep the native Check Tracker/finder aligned with AP generation even
        // when RR_LW_BRIDGE is reached through an alternate Lost Woods route.
        ENTRANCE(RR_HYRULE_FIELD,   ctx->GetOption(RSK_FOREST).IsNot(RO_CLOSED_FOREST_ON) ||
                                    logic->Get(LOGIC_DEKU_TREE_CLEAR)),
        ENTRANCE(RR_THE_LOST_WOODS, logic->CanUse(RG_LONGSHOT)),
    });

    // clang-format on
}
