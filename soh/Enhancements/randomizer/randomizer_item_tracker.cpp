#include <algorithm>
#include <cstdio>
#include <cstring>
#include "soh/Network/Archipelago/ArchipelagoClient.h"
#include <map>
#include <string>
#include <vector>

#include <libultraship/controller/controldeck/ControlDeck.h>

#include "randomizer_check_objects.h"
#include "randomizer_check_tracker.h"
#include "randomizer_item_tracker.h"
#include "randomizer_tracker_windows.h"
#include "soh/Enhancements/game-interactor/GameInteractor.h"
#include "soh/Network/Archipelago/ArchipelagoC.h"
#include "soh/Enhancements/randomizer/dungeon.h"
#include "soh/Enhancements/randomizer/item.h"
#include "soh/Enhancements/randomizer/randomizerEnums.h"
#include "soh/OTRGlobals.h"
#include "soh/ResourceManagerHelpers.h"
#include "soh/SaveManager.h"
#include "soh/SohGui/SohGui.hpp"
#include "soh/SohGui/SohMenu.h"
#include "ShuffleSilver.h"
#include "EnemySoulIcons.h"
#include "ApItemArt.h"
#include <fast/resource/type/Texture.h>
#include "static_data.h"
#include "soh/SohGui/UIWidgets.hpp"
#include "soh/util.h"
#include "soh/Enhancements/randomizer/randomizer.h"
#include "soh/Enhancements/randomizer/dungeon.h"

#include <fast/Fast3dGui.h>

extern "C" {
#include <z64.h>
#include "variables.h"
#include "functions.h"
#include "macros.h"
extern PlayState* gPlayState;
}

void DrawEquip(ItemTrackerItem item);
void DrawItem(ItemTrackerItem item);
void DrawDungeonItem(ItemTrackerItem item);
void DrawBottle(ItemTrackerItem item);
void DrawQuest(ItemTrackerItem item);
void DrawSong(ItemTrackerItem item);

int itemTrackerSectionId;

using namespace UIWidgets;

bool shouldUpdateVectors = true;
// The regional flags use the same physical-area ordering as RegionalObjectSouls.py.
// A regional Soul is not a global unlock: show its actual owned regions.
static const char* const kObjectSoulAreaNames[32] = {
    "Kokiri Forest", "Lost Woods", "Sacred Forest Meadow", "Hyrule Field",
    "Lake Hylia", "Gerudo Valley", "Gerudo Fortress", "Haunted Wasteland",
    "Desert Colossus", "Hyrule Market", "Hyrule Castle", "Kakariko Village",
    "Graveyard", "Death Mountain Trail", "Goron City", "Death Mountain Crater",
    "Zora's River", "Zora's Domain", "Zora's Fountain", "Lon Lon Ranch",
    "Deku Tree", "Dodongo's Cavern", "Jabu Jabu's Belly", "Forest Temple",
    "Fire Temple", "Water Temple", "Spirit Temple", "Shadow Temple",
    "Bottom of the Well", "Ice Cavern", "Gerudo Training Ground", "Ganon's Castle"
};

// These bitsets follow RegionalObjectSouls.active_souls in AP area order.
// Revision zero predates the Spirit Temple normal boulder and NPC filtering.
static uint32_t ObjectSoulAreas(RandomizerInf first) {
    const bool current = CVarGetInteger(CVAR_RANDOMIZER_SETTING("RegionalSoulCatalogRevision"), 0) >= 1;
    switch (first) {
        case RAND_INF_ROCK_SOUL_REGION_0: return 0x0003FD39u;
        case RAND_INF_POT_SOUL_REGION_0:
            // MQ adds a regional pot receipt for Gerudo Training Ground.
            return CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkWorldMasterQuest"), 0) ? 0xFFEEDEC9u : 0xBFEEDEC9u;
        case RAND_INF_NORMAL_BOULDER_SOUL_REGION_0: return current ? 0x1405E52Au : 0x1005E52Au;
        case RAND_INF_SILVER_BOULDER_SOUL_REGION_0: return 0x00044D28u;
        case RAND_INF_RED_BOULDER_SOUL_REGION_0: return 0x0000E428u;
        case RAND_INF_GOLDEN_BOULDER_SOUL_REGION_0: return 0x80000400u;
        case RAND_INF_NPC_SOUL_REGION_0:
            return ~static_cast<uint32_t>(CVarGetInteger(CVAR_RANDOMIZER_SETTING("NpcSoulFreeAreas"), 0));
        default: return 0;
    }
}

static const char* const kGrassSoulAreaNames[] = {
    "Bottom of the Well", "Death Mountain Crater", "Death Mountain Trail", "Deku Tree",
    "Dodongo's Cavern", "Graveyard", "Hyrule Castle", "Hyrule Field", "Jabu-Jabu's Belly",
    "Kakariko Village", "Kokiri Forest", "Lake Hylia", "Lost Woods", "Market", "Zora's River"
};

struct SoulLayout {
    int mode = 0;
    RandomizerInf first = RAND_INF_MAX;
    uint32_t areas = 0;
    bool grass = false;
    bool Combined() const { return mode == (grass ? 4 : 3); }
    bool Sections() const { return grass && mode == 3; }
};

static SoulLayout GetSoulLayout(RandomizerGet rg) {
    RandomizerInf first = RAND_INF_MAX;
    int mode = 0;
    switch (rg) {
        case RG_ROCK_SOUL:
            mode = RAND_GET_OPTION(RSK_SHUFFLE_ROCK_SOUL).Get();
            first = RAND_INF_ROCK_SOUL_REGION_0;
            break;
        case RG_POT_SOUL:
            mode = RAND_GET_OPTION(RSK_SHUFFLE_POT_SOUL).Get();
            first = RAND_INF_POT_SOUL_REGION_0;
            break;
        case RG_NPC_SOUL:
            mode = RAND_GET_OPTION(RSK_SHUFFLE_NPC_SOUL).Get();
            first = RAND_INF_NPC_SOUL_REGION_0;
            break;
        case RG_GRASS_SOUL:
            mode = RAND_GET_OPTION(RSK_SHUFFLE_GRASS_SOUL).Get();
            first = mode == 3 ? RAND_INF_GRASS_SOUL_SECTION_0 : RAND_INF_GRASS_SOUL_REGION_0;
            break;
        case RG_NORMAL_BOULDER_SOUL: first = RAND_INF_NORMAL_BOULDER_SOUL_REGION_0; break;
        case RG_RED_BOULDER_SOUL: first = RAND_INF_RED_BOULDER_SOUL_REGION_0; break;
        case RG_SILVER_BOULDER_SOUL: first = RAND_INF_SILVER_BOULDER_SOUL_REGION_0; break;
        case RG_GOLDEN_BOULDER_SOUL: first = RAND_INF_GOLDEN_BOULDER_SOUL_REGION_0; break;
        default: return {};
    }
    const bool grass = rg == RG_GRASS_SOUL;
    if (!grass && rg != RG_NPC_SOUL && rg != RG_POT_SOUL && rg != RG_ROCK_SOUL)
        mode = RAND_GET_OPTION(RSK_SHUFFLE_BOULDER_SOUL).Get();
    if (mode < 2) return {};
    const bool ap = Archipelago_IsCurrentSaveFile();
    const bool current = ap && CVarGetInteger(CVAR_RANDOMIZER_SETTING("RegionalSoulCatalogRevision"), 0) >= 1;
    const uint32_t areas = grass ? (current ? 0x7EFFu : 0x7FFFu) : ap ? ObjectSoulAreas(first) : 0xFFFFFFFFu;
    return {mode, first, areas, grass};
}

static void DescribeSoulProgress(const SoulLayout& layout, std::string& itemName, bool& hasItem) {
    if (layout.mode < 2) return;
    if (layout.Combined()) {
        // A lit global icon means the player received the actual global item.
        itemName = "Global " + itemName + (hasItem ? " (received)" : " (missing)");
        return;
    }
    const auto [mode, first, areas, grass] = layout;
    const bool sections = layout.Sections();
    const bool current = Archipelago_IsCurrentSaveFile() && CVarGetInteger(CVAR_RANDOMIZER_SETTING("RegionalSoulCatalogRevision"), 0) >= 1;
    int slots = grass ? 15 : 32;
    if (sections) {
        // The final 77 entries in GrassSoulCatalog are MQ-only. Their old
        // indices still exist on legacy saves, including partial last groups.
        const int size = std::max(1, static_cast<int>(RAND_GET_OPTION(RSK_GRASS_SOUL_SECTION_COUNT).Get()));
        slots = ((current ? 267 : 344) + size - 1) / size;
    }
    int total = 0, count = 0;
    std::string names;
    for (int i = 0; i < slots; ++i) {
        if (!sections && !(areas & (1u << i))) continue;
        ++total;
        if (!Flags_GetRandomizerInf(static_cast<RandomizerInf>(first + i))) continue;
        ++count;
        if (count > 1) names += (count - 1) % (sections ? 12 : 3) == 0 ? "\n" : ", ";
        names += sections ? std::to_string(i + 1) : grass ? kGrassSoulAreaNames[i] : kObjectSoulAreaNames[i];
    }
    hasItem = count > 0;
    itemName += " (" + std::to_string(count) + "/" + std::to_string(total) + (sections ? " sections)" : " regions)");
    if (count) itemName += "\n" + names;
}

std::vector<ItemTrackerItem> mainWindowItems = {};

static WidgetInfo backgroundColor;
static WidgetInfo windowTypeWidget;
static WidgetInfo ammoTracking;
static WidgetInfo keyTracking;
static WidgetInfo triforcePieceCount;
static WidgetInfo dungeonItemTracking;
static WidgetInfo gregTracking;
static WidgetInfo triforcePieceTracking;
static WidgetInfo beanSoulsTracking;
static WidgetInfo bossSoulsTracking;
static WidgetInfo megaSoulsTracking;
static WidgetInfo trackerRegionalSouls;
static WidgetInfo animalSoulsTracking;
static WidgetInfo enemySoulsTracking;
static WidgetInfo jabberNutsTracking;
static WidgetInfo ocarinaButtonTracking;
static WidgetInfo overworldKeysTracking;
static WidgetInfo silverRupeeTracking;
static WidgetInfo fishingPoleTracking;
static WidgetInfo trackerSongNotes;
static WidgetInfo trackerSwitchFlags;
extern "C" int64_t Archipelago_DarkSongEffect(int64_t id, int scene);
extern "C" unsigned Archipelago_WorldQuest(bool dark);
extern "C" int Archipelago_WorldCharts(int scene, bool dark);
extern "C" const char* Archipelago_WorldSoul(int index, bool* normal, bool* dark);
static WidgetInfo trackerDarkSouls;
static WidgetInfo trackerDarkKeys;
static WidgetInfo trackerDarkSwitchFlags;
static WidgetInfo trackerSongEffects;
static WidgetInfo trackerAbilities;
static WidgetInfo personalNotesWiget;
static WidgetInfo hookshotIdentWidget;
static WidgetInfo openChestIdentWidget;

namespace SohGui {
extern std::shared_ptr<SohMenu> mSohMenu;
}

std::vector<ItemTrackerItem> inventoryItems = {
    ITEM_TRACKER_ITEM(ITEM_STICK, "", 0, DrawItem),       ITEM_TRACKER_ITEM(ITEM_NUT, "", 0, DrawItem),
    ITEM_TRACKER_ITEM(ITEM_BOMB, "", 0, DrawItem),        ITEM_TRACKER_ITEM(ITEM_BOW, "", 0, DrawItem),
    ITEM_TRACKER_ITEM(ITEM_ARROW_FIRE, "", 0, DrawItem),  ITEM_TRACKER_ITEM(ITEM_DINS_FIRE, "", 0, DrawItem),
    ITEM_TRACKER_ITEM(ITEM_SLINGSHOT, "", 0, DrawItem),   ITEM_TRACKER_ITEM(ITEM_OCARINA_FAIRY, "", 0, DrawItem),
    ITEM_TRACKER_ITEM(ITEM_BOMBCHU, "", 0, DrawItem),     ITEM_TRACKER_ITEM(ITEM_HOOKSHOT, "", 0, DrawItem),
    ITEM_TRACKER_ITEM(ITEM_ARROW_ICE, "", 0, DrawItem),   ITEM_TRACKER_ITEM(ITEM_FARORES_WIND, "", 0, DrawItem),
    ITEM_TRACKER_ITEM(ITEM_BOOMERANG, "", 0, DrawItem),   ITEM_TRACKER_ITEM(ITEM_LENS, "", 0, DrawItem),
    ITEM_TRACKER_ITEM(ITEM_BEAN, "", 0, DrawItem),        ITEM_TRACKER_ITEM(ITEM_HAMMER, "", 0, DrawItem),
    ITEM_TRACKER_ITEM(ITEM_ARROW_LIGHT, "", 0, DrawItem), ITEM_TRACKER_ITEM(ITEM_NAYRUS_LOVE, "", 0, DrawItem),
    ITEM_TRACKER_ITEM(ITEM_BOTTLE, "", 0, DrawBottle),    ITEM_TRACKER_ITEM(ITEM_BOTTLE, "", 1, DrawBottle),
    ITEM_TRACKER_ITEM(ITEM_BOTTLE, "", 2, DrawBottle),    ITEM_TRACKER_ITEM(ITEM_BOTTLE, "", 3, DrawBottle),
    ITEM_TRACKER_ITEM(ITEM_POCKET_EGG, "", 0, DrawItem),  ITEM_TRACKER_ITEM(ITEM_MASK_KEATON, "", 0, DrawItem),
};

std::vector<ItemTrackerItem> equipmentItems = {
    ITEM_TRACKER_ITEM(ITEM_SWORD_KOKIRI, "", 1 << 0, DrawEquip),
    ITEM_TRACKER_ITEM(ITEM_SWORD_MASTER, "", 1 << 1, DrawEquip),
    ITEM_TRACKER_ITEM(ITEM_SWORD_BGS, "", 1 << 2, DrawEquip),
    ITEM_TRACKER_ITEM(ITEM_TUNIC_KOKIRI, "", 1 << 8, DrawEquip),
    ITEM_TRACKER_ITEM(ITEM_TUNIC_GORON, "", 1 << 9, DrawEquip),
    ITEM_TRACKER_ITEM(ITEM_TUNIC_ZORA, "", 1 << 10, DrawEquip),
    ITEM_TRACKER_ITEM(ITEM_SHIELD_DEKU, "", 1 << 4, DrawEquip),
    ITEM_TRACKER_ITEM(ITEM_SHIELD_HYLIAN, "", 1 << 5, DrawEquip),
    ITEM_TRACKER_ITEM(ITEM_SHIELD_MIRROR, "", 1 << 6, DrawEquip),
    ITEM_TRACKER_ITEM(ITEM_BOOTS_KOKIRI, "", 1 << 12, DrawEquip),
    ITEM_TRACKER_ITEM(ITEM_BOOTS_IRON, "", 1 << 13, DrawEquip),
    ITEM_TRACKER_ITEM(ITEM_BOOTS_HOVER, "", 1 << 14, DrawEquip),
};

std::vector<ItemTrackerItem> miscItems = {
    ITEM_TRACKER_ITEM(ITEM_BRACELET, "", 0, DrawItem),
    ITEM_TRACKER_ITEM(ITEM_SCALE_SILVER, "", 0, DrawItem),
    ITEM_TRACKER_ITEM(ITEM_WALLET_ADULT, "", 0, DrawItem),
    ITEM_TRACKER_ITEM(ITEM_HEART_CONTAINER, "", 0, DrawItem),
    ITEM_TRACKER_ITEM(ITEM_HEART_PIECE, "", 0, DrawItem),
    ITEM_TRACKER_ITEM(ITEM_MAGIC_SMALL, "", 0, DrawItem),
    ITEM_TRACKER_QUEST(QUEST_GERUDO_CARD, "", 1 << 22, DrawQuest),
    ITEM_TRACKER_QUEST(QUEST_SKULL_TOKEN, "", 1 << 23, DrawQuest),
    ITEM_TRACKER_QUEST(QUEST_STONE_OF_AGONY, "", 1 << 21, DrawQuest),
};

std::vector<ItemTrackerItem> dungeonRewardStones = {
    ITEM_TRACKER_QUEST(QUEST_KOKIRI_EMERALD, "", 1 << 18, DrawQuest),
    ITEM_TRACKER_QUEST(QUEST_GORON_RUBY, "", 1 << 19, DrawQuest),
    ITEM_TRACKER_QUEST(QUEST_ZORA_SAPPHIRE, "", 1 << 20, DrawQuest),
};

std::vector<ItemTrackerItem> dungeonRewardMedallions = {
    ITEM_TRACKER_QUEST(QUEST_MEDALLION_FOREST, "", 1 << 0, DrawQuest),
    ITEM_TRACKER_QUEST(QUEST_MEDALLION_FIRE, "", 1 << 1, DrawQuest),
    ITEM_TRACKER_QUEST(QUEST_MEDALLION_WATER, "", 1 << 2, DrawQuest),
    ITEM_TRACKER_QUEST(QUEST_MEDALLION_SPIRIT, "", 1 << 3, DrawQuest),
    ITEM_TRACKER_QUEST(QUEST_MEDALLION_SHADOW, "", 1 << 4, DrawQuest),
    ITEM_TRACKER_QUEST(QUEST_MEDALLION_LIGHT, "", 1 << 5, DrawQuest),
};

std::vector<ItemTrackerItem> dungeonRewards = {};

std::vector<ItemTrackerItem> songItems = {
    ITEM_TRACKER_QUEST(QUEST_SONG_LULLABY, "", 0, DrawSong),  ITEM_TRACKER_QUEST(QUEST_SONG_EPONA, "", 0, DrawSong),
    ITEM_TRACKER_QUEST(QUEST_SONG_SARIA, "", 0, DrawSong),    ITEM_TRACKER_QUEST(QUEST_SONG_SUN, "", 0, DrawSong),
    ITEM_TRACKER_QUEST(QUEST_SONG_TIME, "", 0, DrawSong),     ITEM_TRACKER_QUEST(QUEST_SONG_STORMS, "", 0, DrawSong),
    ITEM_TRACKER_QUEST(QUEST_SONG_MINUET, "", 0, DrawSong),   ITEM_TRACKER_QUEST(QUEST_SONG_BOLERO, "", 0, DrawSong),
    ITEM_TRACKER_QUEST(QUEST_SONG_SERENADE, "", 0, DrawSong), ITEM_TRACKER_QUEST(QUEST_SONG_REQUIEM, "", 0, DrawSong),
    ITEM_TRACKER_QUEST(QUEST_SONG_NOCTURNE, "", 0, DrawSong), ITEM_TRACKER_QUEST(QUEST_SONG_PRELUDE, "", 0, DrawSong),
};

std::vector<ItemTrackerItem> gregItems = {
    ITEM_TRACKER_ITEM(ITEM_RUPEE_GREEN, "", 0, DrawItem),
};

std::vector<ItemTrackerItem> triforcePieces = {
    ITEM_TRACKER_RG(RG_TRIFORCE_PIECE, "", 0, DrawItem),
};

std::vector<ItemTrackerItem> rocsFeather = {
    ITEM_TRACKER_RG(RG_ROCS_FEATHER, "", 0, DrawItem),
};

std::vector<ItemTrackerItem> swimItems = {
    ITEM_TRACKER_RG_CUSTOM(RG_BRONZE_SCALE, "Swim", ITEM_SCALE_SILVER, 0, DrawItem),
};

std::vector<ItemTrackerItem> crawlItems = {
    ITEM_TRACKER_RG(RG_CRAWL, "", 0, DrawItem),
};

std::vector<ItemTrackerItem> climbItems = {
    ITEM_TRACKER_RG(RG_CLIMB, "", 0, DrawItem),
};

std::vector<ItemTrackerItem> grabItems = {
    ITEM_TRACKER_RG(RG_POWER_BRACELET, "", 0, DrawItem),
};

std::vector<ItemTrackerItem> openChestItems = {
    ITEM_TRACKER_RG(RG_OPEN_CHEST, "", 0, DrawItem),
};

// SOH-EXTREME progression items that were added after the original tracker.
// Reuse existing registered inventory textures so these never depend on a new asset path.
std::vector<ItemTrackerItem> rollItems = {
    ITEM_TRACKER_RG(RG_ROLL, "ROLL", 0, DrawItem),
};

std::vector<ItemTrackerItem> crossAgeItems = {
    ITEM_TRACKER_RG(RG_PROGRESSIVE_CROSS_AGE_EQUIPMENT, "AGE", 0, DrawItem),
};

std::vector<ItemTrackerItem> flowOfTimeItems = {
    ITEM_TRACKER_RG_CUSTOM(RG_FLOW_OF_TIME, "TIME", ITEM_SONG_SUN, 0, DrawItem),
};

std::vector<ItemTrackerItem> beanSoulItems = {
    ITEM_TRACKER_RG(RG_DEATH_MOUNTAIN_CRATER_BEAN_SOUL, "DMC", 0, DrawItem),
    ITEM_TRACKER_RG(RG_DEATH_MOUNTAIN_TRAIL_BEAN_SOUL, "DMT", 0, DrawItem),
    ITEM_TRACKER_RG(RG_DESERT_COLOSSUS_BEAN_SOUL, "DC", 0, DrawItem),
    ITEM_TRACKER_RG(RG_GERUDO_VALLEY_BEAN_SOUL, "GV", 0, DrawItem),
    ITEM_TRACKER_RG(RG_GRAVEYARD_BEAN_SOUL, "GY", 0, DrawItem),
    ITEM_TRACKER_RG(RG_KOKIRI_FOREST_BEAN_SOUL, "KF", 0, DrawItem),
    ITEM_TRACKER_RG(RG_LAKE_HYLIA_BEAN_SOUL, "LH", 0, DrawItem),
    ITEM_TRACKER_RG(RG_LOST_WOODS_BRIDGE_BEAN_SOUL, "LWB", 0, DrawItem),
    ITEM_TRACKER_RG(RG_LOST_WOODS_BEAN_SOUL, "LWT", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ZORAS_RIVER_BEAN_SOUL, "ZR", 0, DrawItem),
};

std::vector<ItemTrackerItem> bossSoulItems = {
    ITEM_TRACKER_RG(RG_GOHMA_SOUL, "GOHMA", 0, DrawItem),
    ITEM_TRACKER_RG(RG_KING_DODONGO_SOUL, "KD", 0, DrawItem),
    ITEM_TRACKER_RG(RG_BARINADE_SOUL, "BARI", 0, DrawItem),
    ITEM_TRACKER_RG(RG_PHANTOM_GANON_SOUL, "PG", 0, DrawItem),
    ITEM_TRACKER_RG(RG_VOLVAGIA_SOUL, "VOLV", 0, DrawItem),
    ITEM_TRACKER_RG(RG_MORPHA_SOUL, "MORPH", 0, DrawItem),
    ITEM_TRACKER_RG(RG_BONGO_BONGO_SOUL, "BONGO", 0, DrawItem),
    ITEM_TRACKER_RG(RG_TWINROVA_SOUL, "TWIN", 0, DrawItem),
    ITEM_TRACKER_RG(RG_GANON_SOUL, "GANON", 0, DrawItem),
};

std::vector<ItemTrackerItem> megaSoulItems = {
    ITEM_TRACKER_RG(RG_ENEMY_SOUL, "ENEMY", 0, DrawItem),
    ITEM_TRACKER_RG(RG_NPC_SOUL, "NPC", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ANIMAL_SOUL, "ANIMAL", 0, DrawItem),
    ITEM_TRACKER_RG(RG_POT_SOUL, "POT", 0, DrawItem),
    ITEM_TRACKER_RG(RG_CRATE_SOUL, "CRATE", 0, DrawItem),
    ITEM_TRACKER_RG(RG_GRASS_SOUL, "GRASS", 0, DrawItem),
    ITEM_TRACKER_RG(RG_NORMAL_BOULDER_SOUL, "BOULDER", 0, DrawItem),
    ITEM_TRACKER_RG(RG_SILVER_BOULDER_SOUL, "SILVER", 0, DrawItem),
    ITEM_TRACKER_RG(RG_GOLDEN_BOULDER_SOUL, "GOLD", 0, DrawItem),
    ITEM_TRACKER_RG(RG_RED_BOULDER_SOUL, "RED", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ROCK_SOUL, "ROCK", 0, DrawItem),
    ITEM_TRACKER_RG(RG_TREE_SOUL, "TREE", 0, DrawItem),
    ITEM_TRACKER_RG(RG_BEEHIVE_SOUL, "HIVE", 0, DrawItem),
    ITEM_TRACKER_RG(RG_SIGN_SOUL, "SIGN", 0, DrawItem),
    ITEM_TRACKER_RG(RG_SKULLTULA_SOUL, "SKULL", 0, DrawItem),
    ITEM_TRACKER_RG(RG_BUSINESS_SCRUB_SOUL, "SCRUB", 0, DrawItem),
    ITEM_TRACKER_RG(RG_SHOVEL, "SHOVEL", 0, DrawItem),
};

std::vector<ItemTrackerItem> animalSoulItems = {
    ITEM_TRACKER_RG(RG_ANIMAL_SOUL_COW, "COW", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ANIMAL_SOUL_CUCCO, "CUCCO", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ANIMAL_SOUL_DOG, "DOG", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ANIMAL_SOUL_FISH, "FISH", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ANIMAL_SOUL_BUG, "BUG", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ANIMAL_SOUL_BUTTERFLY, "BUTTER", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ANIMAL_SOUL_FROG, "FROG", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ANIMAL_SOUL_HORSE, "HORSE", 0, DrawItem),
};

std::vector<ItemTrackerItem> enemySoulItems = {
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_STALFOS, "STAL", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_OCTOROK, "OCTO", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_WALLMASTER, "WALL", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_DODONGO, "DOD", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_KEESE, "KEESE", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_TEKTITE, "TEK", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_PEAHAT, "PEA", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_LIZALFOS_DINOLFOS, "LIZ", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_GOHMA_LARVA, "LARVA", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_SHABOM, "SHAB", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_BABY_DODONGO, "BABY", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_BIRI_BARI, "BIRI", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_TAILPASARAN, "TAIL", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_TORCH_SLUG, "SLUG", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_MOBLIN, "MOB", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_ARMOS, "ARMOS", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_DEKU_BABA, "BABA", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_DEKU_SCRUB, "DSCRUB", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_BUBBLE, "BUB", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_BEAMOS, "BEAM", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_FLOORMASTER, "FLOOR", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_REDEAD_GIBDO, "DEAD", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_FLARE_DANCER, "FLARE", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_DEAD_HAND, "HAND", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_SHELL_BLADE, "SHELL", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_LIKE_LIKE, "LIKE", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_SPIKE, "SPIKE", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_ANUBIS, "ANUB", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_IRON_KNUCKLE, "IK", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_SKULL_KID, "SKID", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_FLYING_POT, "FPOT", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_FREEZARD, "FREEZ", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_STINGER, "STING", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_WOLFOS, "WOLF", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_GUAY, "GUAY", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_JABU_TENTACLE, "TENT", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_DARK_LINK, "DLINK", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_DOOR_TRAP, "DOOR", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_FLYING_FLOOR_TILE, "TILE", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_GERUDO_THIEF, "THIEF", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_POE_SISTER, "SISTR", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_POE, "POE", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_LEEVER, "LEEV", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_STALCHILD, "STALC", 0, DrawItem),
    ITEM_TRACKER_RG(RG_ENEMY_SOUL_BIG_OCTO, "BOCTO", 0, DrawItem),

    // Skulltula Soul is a dedicated SOH-EXTREME Soul rather than one of the
    // individual Enemy Soul enum entries, but it governs ordinary Skulltulas and
    // Gold Skulltulas.  Show it in the Enemy Soul tracker so ownership is obvious.
    ITEM_TRACKER_RG(RG_SKULLTULA_SOUL, "SKULL", 0, DrawItem),
};

std::vector<ItemTrackerItem> jabbernutItems = {
    ITEM_TRACKER_RG_CUSTOM(RG_SPEAK_DEKU, "DEKU", ITEM_NUT, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SPEAK_GERUDO, "GERUDO", ITEM_NUT, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SPEAK_GORON, "GORON", ITEM_NUT, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SPEAK_HYLIAN, "HYLIAN", ITEM_NUT, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SPEAK_KOKIRI, "KOKIRI", ITEM_NUT, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SPEAK_ZORA, "ZORA", ITEM_NUT, 0, DrawItem),
};

std::vector<ItemTrackerItem> ocarinaButtonItems = {
    // Hack for right now, just gonna draw ocarina buttons as ocarinas.
    // Will replace with other macro once we have a custom texture
    ITEM_TRACKER_RG_CUSTOM(RG_OCARINA_A_BUTTON, "A", ITEM_OCARINA_TIME, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_OCARINA_C_UP_BUTTON, "C-U", ITEM_OCARINA_TIME, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_OCARINA_C_DOWN_BUTTON, "C-D", ITEM_OCARINA_TIME, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_OCARINA_C_LEFT_BUTTON, "C-L", ITEM_OCARINA_TIME, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_OCARINA_C_RIGHT_BUTTON, "C-R", ITEM_OCARINA_TIME, 0, DrawItem),
};

std::vector<ItemTrackerItem> overworldKeyItems = {
    // Hack for right now, just gonna overworld keys as dungeon keys.
    // Will replace with other macro once we have a custom texture
    ITEM_TRACKER_RG_CUSTOM(RG_GUARD_HOUSE_KEY, "GUARD", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_MARKET_BAZAAR_KEY, "MKBAZ", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_MARKET_POTION_SHOP_KEY, "MKPOT", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_MASK_SHOP_KEY, "MASK", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_MARKET_SHOOTING_GALLERY_KEY, "MKSHO", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_BOMBCHU_BOWLING_KEY, "BOWL", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_TREASURE_CHEST_GAME_BUILDING_KEY, "TREASU", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_BOMBCHU_SHOP_KEY, "CHUSHO", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_RICHARDS_HOUSE_KEY, "RICH", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_ALLEY_HOUSE_KEY, "ALLEY", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_KAK_BAZAAR_KEY, "KAKBAZ", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_KAK_POTION_SHOP_KEY, "KAKPO", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_BOSS_HOUSE_KEY, "BOSS", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_GRANNYS_POTION_SHOP_KEY, "GRANNY", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SKULLTULA_HOUSE_KEY, "SKULL", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_IMPAS_HOUSE_KEY, "IMPAS", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_WINDMILL_KEY, "WIND", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_KAK_SHOOTING_GALLERY_KEY, "KAKSHO", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_DAMPES_HUT_KEY, "DAMPES", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_TALONS_HOUSE_KEY, "TALONS", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_STABLES_KEY, "STABLE", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_BACK_TOWER_KEY, "TOWER", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_HYLIA_LAB_KEY, "LAB", ITEM_KEY_SMALL, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_FISHING_HOLE_KEY, "FISH", ITEM_KEY_SMALL, 0, DrawItem),
};

std::vector<ItemTrackerItem> fishingPoleItems = { ITEM_TRACKER_ITEM(ITEM_FISHING_POLE, "", 0, DrawItem) };

std::vector<ItemTrackerItem> silverRupeeItems = {
    ITEM_TRACKER_RG_CUSTOM(RG_ICE_CAVERN_SILVER_BLADES, "ICBlad", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_ICE_CAVERN_SILVER_BLOCK, "ICBlok", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_BOTW_SILVER, "BotW", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_GTG_SILVER_SLOPE, "GTGSlo", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_GTG_SILVER_LAVA, "GTGLva", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_GTG_SILVER_WATER, "GTGWtr", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SPIRIT_SILVER_CHILD, "SpiChd", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SPIRIT_SILVER_SUN, "SpiSun", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SPIRIT_SILVER_BOULDERS, "SpiBol", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SHADOW_SILVER_BLADES, "ShaBla", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SHADOW_SILVER_PIT, "ShaPit", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SHADOW_SILVER_SPIKES, "ShaSpk", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_GANONS_CASTLE_SILVER_LIGHT, "LhtTri", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_GANONS_CASTLE_SILVER_FOREST, "ForTri", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_GANONS_CASTLE_SILVER_FIRE, "FirTri", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_GANONS_CASTLE_SILVER_SPIRIT, "SpiTri", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_DODONGOS_CAVERN_MQ_SILVER, "DC", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SHADOW_MQ_SILVER_INVISIBLE_BLADES, "ShaInv", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SPIRIT_MQ_SILVER_LOBBY, "SpiLob", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_SPIRIT_MQ_SILVER_BIG_WALL, "SpiWal", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_GANONS_CASTLE_MQ_SILVER_WATER, "WatTri", ITEM_RUPEE_SILVER, 0, DrawItem),
    ITEM_TRACKER_RG_CUSTOM(RG_GANONS_CASTLE_MQ_SILVER_SHADOW, "ShaTri", ITEM_RUPEE_SILVER, 0, DrawItem),
};

std::vector<ItemTrackerDungeon> itemTrackerDungeonsWithMapsHorizontal = {
    { SCENE_DEKU_TREE, { ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_DODONGOS_CAVERN, { ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_JABU_JABU, { ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_FOREST_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS, ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_FIRE_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS, ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_WATER_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS, ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_SPIRIT_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS, ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_SHADOW_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS, ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_INSIDE_GANONS_CASTLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS } },
    { SCENE_BOTTOM_OF_THE_WELL, { ITEM_KEY_SMALL, ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_ICE_CAVERN, { ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_GERUDO_TRAINING_GROUND, { ITEM_KEY_SMALL } },
};

std::vector<ItemTrackerDungeon> itemTrackerDungeonsHorizontal = {
    { SCENE_FOREST_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS } },
    { SCENE_FIRE_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS } },
    { SCENE_WATER_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS } },
    { SCENE_SPIRIT_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS } },
    { SCENE_SHADOW_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS } },
    { SCENE_INSIDE_GANONS_CASTLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS } },
    { SCENE_BOTTOM_OF_THE_WELL, { ITEM_KEY_SMALL } },
    { SCENE_GERUDO_TRAINING_GROUND, { ITEM_KEY_SMALL } },
};

std::vector<ItemTrackerDungeon> itemTrackerDungeonsWithMapsCompact = {
    { SCENE_FOREST_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS, ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_FIRE_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS, ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_WATER_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS, ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_SPIRIT_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS, ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_SHADOW_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS, ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_BOTTOM_OF_THE_WELL, { ITEM_KEY_SMALL, ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_DEKU_TREE, { ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_DODONGOS_CAVERN, { ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_JABU_JABU, { ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_ICE_CAVERN, { ITEM_DUNGEON_MAP, ITEM_COMPASS } },
    { SCENE_INSIDE_GANONS_CASTLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS } },
    { SCENE_GERUDO_TRAINING_GROUND, { ITEM_KEY_SMALL } },
};

std::vector<ItemTrackerDungeon> itemTrackerDungeonsCompact = {
    { SCENE_FOREST_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS } },
    { SCENE_FIRE_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS } },
    { SCENE_WATER_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS } },
    { SCENE_SPIRIT_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS } },
    { SCENE_SHADOW_TEMPLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS } },
    { SCENE_INSIDE_GANONS_CASTLE, { ITEM_KEY_SMALL, ITEM_KEY_BOSS } },
    { SCENE_BOTTOM_OF_THE_WELL, { ITEM_KEY_SMALL } },
    { SCENE_GERUDO_TRAINING_GROUND, { ITEM_KEY_SMALL } },
    { SCENE_THIEVES_HIDEOUT, { ITEM_KEY_SMALL } },
};

std::map<uint16_t, std::string> itemTrackerDungeonShortNames = {
    { SCENE_FOREST_TEMPLE, "FRST" },   { SCENE_FIRE_TEMPLE, "FIRE" },           { SCENE_WATER_TEMPLE, "WATR" },
    { SCENE_SPIRIT_TEMPLE, "SPRT" },   { SCENE_SHADOW_TEMPLE, "SHDW" },         { SCENE_BOTTOM_OF_THE_WELL, "BOTW" },
    { SCENE_DEKU_TREE, "DEKU" },       { SCENE_DODONGOS_CAVERN, "DCVN" },       { SCENE_JABU_JABU, "JABU" },
    { SCENE_ICE_CAVERN, "ICE" },       { SCENE_INSIDE_GANONS_CASTLE, "GANON" }, { SCENE_GERUDO_TRAINING_GROUND, "GTG" },
    { SCENE_THIEVES_HIDEOUT, "HIDE" },
};

std::vector<ItemTrackerItem> dungeonItems = {};

std::unordered_map<uint32_t, ItemTrackerItem> actualItemTrackerItemMap = {
    { ITEM_BOTTLE, ITEM_TRACKER_ITEM(ITEM_BOTTLE, "", 0, DrawItem) },
    { ITEM_BIG_POE, ITEM_TRACKER_ITEM(ITEM_BIG_POE, "", 0, DrawItem) },
    { ITEM_BLUE_FIRE, ITEM_TRACKER_ITEM(ITEM_BLUE_FIRE, "", 0, DrawItem) },
    { ITEM_BUG, ITEM_TRACKER_ITEM(ITEM_BUG, "", 0, DrawItem) },
    { ITEM_FAIRY, ITEM_TRACKER_ITEM(ITEM_FAIRY, "", 0, DrawItem) },
    { ITEM_FISH, ITEM_TRACKER_ITEM(ITEM_FISH, "", 0, DrawItem) },
    { ITEM_POTION_GREEN, ITEM_TRACKER_ITEM(ITEM_POTION_GREEN, "", 0, DrawItem) },
    { ITEM_POE, ITEM_TRACKER_ITEM(ITEM_POE, "", 0, DrawItem) },
    { ITEM_POTION_RED, ITEM_TRACKER_ITEM(ITEM_POTION_RED, "", 0, DrawItem) },
    { ITEM_POTION_BLUE, ITEM_TRACKER_ITEM(ITEM_POTION_BLUE, "", 0, DrawItem) },
    { ITEM_MILK_BOTTLE, ITEM_TRACKER_ITEM(ITEM_MILK_BOTTLE, "", 0, DrawItem) },
    { ITEM_MILK_HALF, ITEM_TRACKER_ITEM(ITEM_MILK_HALF, "", 0, DrawItem) },
    { ITEM_LETTER_RUTO, ITEM_TRACKER_ITEM(ITEM_LETTER_RUTO, "", 0, DrawItem) },

    { ITEM_HOOKSHOT, ITEM_TRACKER_ITEM(ITEM_HOOKSHOT, "", 0, DrawItem) },
    { ITEM_LONGSHOT, ITEM_TRACKER_ITEM(ITEM_LONGSHOT, "", 0, DrawItem) },

    { ITEM_OCARINA_FAIRY, ITEM_TRACKER_ITEM(ITEM_OCARINA_FAIRY, "", 0, DrawItem) },
    { ITEM_OCARINA_TIME, ITEM_TRACKER_ITEM(ITEM_OCARINA_TIME, "", 0, DrawItem) },

    { ITEM_MAGIC_SMALL, ITEM_TRACKER_ITEM(ITEM_MAGIC_SMALL, "", 0, DrawItem) },
    { ITEM_MAGIC_LARGE, ITEM_TRACKER_ITEM(ITEM_MAGIC_LARGE, "", 0, DrawItem) },

    { ITEM_WALLET_ADULT, ITEM_TRACKER_ITEM(ITEM_WALLET_ADULT, "", 0, DrawItem) },
    { ITEM_WALLET_GIANT, ITEM_TRACKER_ITEM(ITEM_WALLET_GIANT, "", 0, DrawItem) },

    { ITEM_BRACELET, ITEM_TRACKER_ITEM(ITEM_BRACELET, "", 0, DrawItem) },
    { ITEM_GAUNTLETS_SILVER, ITEM_TRACKER_ITEM(ITEM_GAUNTLETS_SILVER, "", 0, DrawItem) },
    { ITEM_GAUNTLETS_GOLD, ITEM_TRACKER_ITEM(ITEM_GAUNTLETS_GOLD, "", 0, DrawItem) },

    { ITEM_SCALE_SILVER, ITEM_TRACKER_ITEM(ITEM_SCALE_SILVER, "", 0, DrawItem) },
    { ITEM_SCALE_GOLDEN, ITEM_TRACKER_ITEM(ITEM_SCALE_GOLDEN, "", 0, DrawItem) },

    { ITEM_WEIRD_EGG, ITEM_TRACKER_ITEM(ITEM_WEIRD_EGG, "", 0, DrawItem) },
    { ITEM_CHICKEN, ITEM_TRACKER_ITEM(ITEM_CHICKEN, "", 0, DrawItem) },
    { ITEM_LETTER_ZELDA, ITEM_TRACKER_ITEM(ITEM_LETTER_ZELDA, "", 0, DrawItem) },
    { ITEM_MASK_KEATON, ITEM_TRACKER_ITEM(ITEM_MASK_KEATON, "", 0, DrawItem) },
    { ITEM_MASK_SKULL, ITEM_TRACKER_ITEM(ITEM_MASK_SKULL, "", 0, DrawItem) },
    { ITEM_MASK_SPOOKY, ITEM_TRACKER_ITEM(ITEM_MASK_SPOOKY, "", 0, DrawItem) },
    { ITEM_MASK_BUNNY, ITEM_TRACKER_ITEM(ITEM_MASK_BUNNY, "", 0, DrawItem) },
    { ITEM_MASK_GORON, ITEM_TRACKER_ITEM(ITEM_MASK_GORON, "", 0, DrawItem) },
    { ITEM_MASK_ZORA, ITEM_TRACKER_ITEM(ITEM_MASK_ZORA, "", 0, DrawItem) },
    { ITEM_MASK_GERUDO, ITEM_TRACKER_ITEM(ITEM_MASK_GERUDO, "", 0, DrawItem) },
    { ITEM_MASK_TRUTH, ITEM_TRACKER_ITEM(ITEM_MASK_TRUTH, "", 0, DrawItem) },
    { ITEM_SOLD_OUT, ITEM_TRACKER_ITEM(ITEM_SOLD_OUT, "", 0, DrawItem) },

    { ITEM_POCKET_EGG, ITEM_TRACKER_ITEM(ITEM_POCKET_EGG, "", 0, DrawItem) },
    { ITEM_POCKET_CUCCO, ITEM_TRACKER_ITEM(ITEM_POCKET_CUCCO, "", 0, DrawItem) },
    { ITEM_COJIRO, ITEM_TRACKER_ITEM(ITEM_COJIRO, "", 0, DrawItem) },
    { ITEM_ODD_MUSHROOM, ITEM_TRACKER_ITEM(ITEM_ODD_MUSHROOM, "", 0, DrawItem) },
    { ITEM_ODD_POTION, ITEM_TRACKER_ITEM(ITEM_ODD_POTION, "", 0, DrawItem) },
    { ITEM_SAW, ITEM_TRACKER_ITEM(ITEM_SAW, "", 0, DrawItem) },
    { ITEM_SWORD_BROKEN, ITEM_TRACKER_ITEM(ITEM_SWORD_BROKEN, "", 0, DrawItem) },
    { ITEM_PRESCRIPTION, ITEM_TRACKER_ITEM(ITEM_PRESCRIPTION, "", 0, DrawItem) },
    { ITEM_FROG, ITEM_TRACKER_ITEM(ITEM_FROG, "", 0, DrawItem) },
    { ITEM_EYEDROPS, ITEM_TRACKER_ITEM(ITEM_EYEDROPS, "", 0, DrawItem) },
    { ITEM_CLAIM_CHECK, ITEM_TRACKER_ITEM(ITEM_CLAIM_CHECK, "", 0, DrawItem) },
};

std::vector<uint32_t> buttonMap = {
    BTN_A, BTN_B, BTN_CUP,   BTN_CDOWN, BTN_CLEFT, BTN_CRIGHT, BTN_L,
    BTN_Z, BTN_R, BTN_START, BTN_DUP,   BTN_DDOWN, BTN_DLEFT,  BTN_DRIGHT,
};

typedef enum {
    ITEM_TRACKER_NUMBER_NONE,
    ITEM_TRACKER_NUMBER_CURRENT_CAPACITY_ONLY,
    ITEM_TRACKER_NUMBER_CURRENT_AMMO_ONLY,
    ITEM_TRACKER_NUMBER_CAPACITY,
    ITEM_TRACKER_NUMBER_AMMO,
} ItemTrackerNumberOption;

typedef enum {
    KEYS_COLLECTED_MAX,
    KEYS_CURRENT_COLLECTED_MAX,
    KEYS_CURRENT_MAX,
} ItemTrackerKeysNumberOption;

typedef enum {
    TRIFORCE_PIECE_COLLECTED_REQUIRED,
    TRIFORCE_PIECE_COLLECTED_REQUIRED_MAX,
} ItemTrackerTriforcePieceNumberOption;

typedef enum {
    SECTION_DISPLAY_HIDDEN,
    SECTION_DISPLAY_MAIN_WINDOW,
    SECTION_DISPLAY_SEPARATE,
} ItemTrackerDisplayType;

typedef enum {
    SECTION_DISPLAY_EXTENDED_HIDDEN,
    SECTION_DISPLAY_EXTENDED_MAIN_WINDOW,
    SECTION_DISPLAY_EXTENDED_MISC_WINDOW,
    SECTION_DISPLAY_EXTENDED_SEPARATE
} ItemTrackerExtendedDisplayType;

typedef enum {
    SECTION_DISPLAY_MINIMAL_HIDDEN,
    SECTION_DISPLAY_MINIMAL_SEPARATE,
} ItemTrackerMinimalDisplayType;

struct ItemTrackerNumbers {
    int currentCapacity;
    int maxCapacity;
    int currentAmmo;
};

static ImVector<char> itemTrackerNotes;
uint32_t notesIdleFrames = 0;
bool notesNeedSave = false;
const uint32_t notesMaxIdleFrames = 40; // two seconds of game time, since OnGameFrameUpdate is used to tick

static bool presetLoaded = false;
static std::unordered_map<std::string, ImVec2> presetPos;
static std::unordered_map<std::string, ImVec2> presetSize;

void TrackSilverRupees(std::vector<ItemTrackerItem>* trackList) {
    for (auto silverRupee : silverRupeeItems) {
        RandomizerGet rg = static_cast<RandomizerGet>(silverRupee.id);
        if ((gSaveContext.gameMode != GAMEMODE_NORMAL && silverRupee.id <= RG_GANONS_CASTLE_SILVER_SPIRIT) ||
            (IsSilverInPool(rg) && (Rando::StaticData::constantSilvers.contains(rg) ||
                                    CheckTracker::IsAreaSpoiled(Rando::StaticData::silverToArea[rg])))) {
            trackList->push_back(silverRupee);
        }
    }
    if (gSaveContext.gameMode == GAMEMODE_NORMAL && !CheckTracker::AreAllSilversSpoiled()) {
        trackList->push_back({ (uint32_t)ITEMTYPE_SILVER, ITEM_KIND_DUMMY, "????", "ITEM_RUPEE_SILVER",
                               "ITEM_RUPEE_SILVER_Faded", 0, DrawItem });
    }
}

// Ganon's soul is shuffled separately from the other boss souls
static void TrackBossSouls(std::vector<ItemTrackerItem>* trackList) {
    bool bossSouls = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_BOSS_SOULS);
    bool ganonSoul = IS_RANDO && RAND_GET_OPTION(RSK_GANONS_SOUL).IsNot(RO_GANONS_SOUL_STARTWITH);
    for (auto bossSoul : bossSoulItems) {
        if (bossSoul.id == RG_GANON_SOUL ? ganonSoul : bossSouls) {
            trackList->push_back(bossSoul);
        }
    }
}

static void TrackMegaSouls(std::vector<ItemTrackerItem>* trackList) {
    if (IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_BUSH_SOUL)) {
        trackList->push_back({ RAND_INF_BUSH_SOUL, ITEM_KIND_SPECIAL, "BUSH", "RG_GRASS_SOUL",
                               "RG_GRASS_SOUL_Faded", 0, DrawItem });
    }
    for (auto soul : megaSoulItems) {
        bool enabled = false;
        switch (soul.id) {
            case RG_ENEMY_SOUL:
                enabled = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_ENEMY_SOUL).Is(1);
                break;
            case RG_NPC_SOUL:
                enabled = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_NPC_SOUL);
                break;
            case RG_ANIMAL_SOUL:
                enabled = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_ANIMAL_SOUL).Is(1);
                break;
            case RG_POT_SOUL:
                enabled = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_POT_SOUL);
                break;
            case RG_CRATE_SOUL:
                enabled = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_CRATE_SOUL);
                break;
            case RG_GRASS_SOUL:
                enabled = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_GRASS_SOUL);
                break;
            case RG_NORMAL_BOULDER_SOUL:
            case RG_SILVER_BOULDER_SOUL:
            case RG_GOLDEN_BOULDER_SOUL:
            case RG_RED_BOULDER_SOUL:
                enabled = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_BOULDER_SOUL);
                break;
            case RG_ROCK_SOUL:
                enabled = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_ROCK_SOUL);
                break;
            case RG_TREE_SOUL:
                enabled = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_TREE_SOUL);
                break;
            case RG_BEEHIVE_SOUL:
                enabled = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_BEEHIVE_SOUL);
                break;
            case RG_SIGN_SOUL:
                enabled = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_SIGN_SOUL);
                break;
            case RG_SKULLTULA_SOUL:
                enabled = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_SKULLTULA_SOUL);
                break;
            case RG_BUSINESS_SCRUB_SOUL:
                enabled = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_BUSINESS_SCRUB_SOUL);
                break;
            case RG_SHOVEL:
                enabled = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_SHOVEL);
                break;
            default:
                break;
        }
        if (enabled) {
            trackList->push_back(soul);
        }
    }
}

void TrackAnimalSouls(std::vector<ItemTrackerItem>* trackList) {
    if (IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_ANIMAL_SOUL).Is(2)) {
        trackList->insert(trackList->end(), animalSoulItems.begin(), animalSoulItems.end());
    }
}

void TrackEnemySouls(std::vector<ItemTrackerItem>* trackList) {
    if (IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_ENEMY_SOUL).Is(2)) {
        trackList->insert(trackList->end(), enemySoulItems.begin(), enemySoulItems.end());
    }
}

void DrawName(std::string str, ImU32 color) {
    int iconSize = CVarGetInteger(CVAR_TRACKER_ITEM("IconSize"), 36);
    ImVec2 p = ImGui::GetCursorScreenPos();
    ImGui::SetCursorScreenPos(
        ImVec2(p.x + (iconSize >> 1) - (ImGui::CalcTextSize(str.c_str()).x / 2), p.y - (iconSize + 13)));
    ImGui::PushStyleColor(ImGuiCol_Text, color);
    ImGui::Text("%s", str.c_str());
    ImGui::PopStyleColor();
}

void ItemTrackerOnFrame() {
    if (notesNeedSave && notesIdleFrames <= notesMaxIdleFrames) {
        notesIdleFrames++;
    }
}

bool IsValidSaveFile() {
    bool validSave = gSaveContext.fileNum >= 0 && gSaveContext.fileNum <= 2;
    return validSave;
}

bool HasSong(ItemTrackerItem item) {
    assert(item.kind == ITEM_KIND_QUEST);
    return GameInteractor::IsSaveLoaded() ? ((1 << item.id) & gSaveContext.inventory.questItems) : false;
}

bool HasQuestItem(ItemTrackerItem item) {
    assert(item.kind == ITEM_KIND_QUEST);
    return GameInteractor::IsSaveLoaded() ? (item.data & gSaveContext.inventory.questItems) : false;
}

bool HasEquipment(ItemTrackerItem item) {
    assert(item.kind == ITEM_KIND_ITEM);
    return GameInteractor::IsSaveLoaded() ? (item.data & gSaveContext.inventory.equipment) : false;
}

void ItemTracker_LoadFromPreset(const nlohmann::json& trackerInfo) {
    presetLoaded = true;
    for (auto window : itemTrackerWindowIDs) {
        if (trackerInfo.contains(window)) {
            const nlohmann::json& windowInfo = trackerInfo.at(window);
            presetPos[window] = { windowInfo.at("pos").at("x"), windowInfo.at("pos").at("y") };
            presetSize[window] = { windowInfo.at("size").at("width"), windowInfo.at("size").at("height") };
        }
    }
}

ItemTrackerNumbers GetItemCurrentAndMax(ItemTrackerItem item) {
    ItemTrackerNumbers result;
    result.currentCapacity = 0;
    result.maxCapacity = 0;
    result.currentAmmo = 0;

    if (item.kind == ITEM_KIND_ITEM) {
        switch (item.id) {
            case ITEM_STICK:
                result.currentCapacity = CUR_CAPACITY(UPG_STICKS);
                result.maxCapacity = 30;
                result.currentAmmo = AMMO(ITEM_STICK);
                break;
            case ITEM_NUT:
                result.currentCapacity = CUR_CAPACITY(UPG_NUTS);
                result.maxCapacity = 40;
                result.currentAmmo = AMMO(ITEM_NUT);
                break;
            case ITEM_BOMB:
                result.currentCapacity = CUR_CAPACITY(UPG_BOMB_BAG);
                result.maxCapacity = 40;
                result.currentAmmo = AMMO(ITEM_BOMB);
                break;
            case ITEM_BOW:
                result.currentCapacity = CUR_CAPACITY(UPG_QUIVER);
                result.maxCapacity = 50;
                result.currentAmmo = AMMO(ITEM_BOW);
                break;
            case ITEM_SLINGSHOT:
                result.currentCapacity = CUR_CAPACITY(UPG_BULLET_BAG);
                result.maxCapacity = 50;
                result.currentAmmo = AMMO(ITEM_SLINGSHOT);
                break;
            case ITEM_WALLET_ADULT:
            case ITEM_WALLET_GIANT:
                result.currentCapacity =
                    IS_RANDO && !Flags_GetRandomizerInf(RAND_INF_HAS_WALLET) ? 0 : CUR_CAPACITY(UPG_WALLET);
                result.maxCapacity =
                    IS_RANDO && OTRGlobals::Instance->gRandomizer->GetRandoSettingValue(RSK_INCLUDE_TYCOON_WALLET)
                        ? 999
                        : 500;
                result.currentAmmo = gSaveContext.rupees;
                break;
            case ITEM_BOMBCHU: {
                auto bombchuBag = RAND_GET_OPTION(RSK_BOMBCHU_BAG);

                uint8_t capacity = 0;

                if (INV_CONTENT(ITEM_BOMBCHU) == ITEM_BOMBCHU) {
                    if (bombchuBag.Is(RO_BOMBCHU_BAG_PROGRESSIVE)) {
                        capacity = OTRGlobals::Instance->gRandoContext->GetBombchuCapacity();
                    } else {
                        capacity = 50;
                    }
                }

                result.currentCapacity = capacity;
                result.maxCapacity = 50;
                result.currentAmmo = AMMO(ITEM_BOMBCHU);
                break;
            }
            case ITEM_BEAN:
                result.currentCapacity = INV_CONTENT(ITEM_BEAN) == ITEM_BEAN ? 10 : 0;
                result.maxCapacity = 10;
                result.currentAmmo = AMMO(ITEM_BEAN);
                break;
            case ITEM_HEART_CONTAINER:
                result.maxCapacity = result.currentCapacity = 8;
                result.currentAmmo = gSaveContext.ship.stats.heartContainers;
                break;
            case ITEM_HEART_PIECE:
                result.maxCapacity = result.currentCapacity = 36;
                result.currentAmmo = gSaveContext.ship.stats.heartPieces;
                break;
            case ITEM_KEY_SMALL:
                // Though the ammo/capacity naming doesn't really make sense for keys, we are
                // hijacking the same system to display key counts as there are enough similarities
                // The original grid remains the normal-world inventory after a swap.
                if (Archipelago_InDarkWorld()) {
                    const auto keys = ArchipelagoClient::GetWorldKeys(item.data, false);
                    if (keys.maximum) {
                        result.currentAmmo = keys.current;
                        result.currentCapacity = keys.collected;
                        result.maxCapacity = keys.maximum;
                        break;
                    }
                }
                result.currentAmmo = MAX(gSaveContext.inventory.dungeonKeys[item.data], 0);
                result.currentCapacity = Rando::GetSceneTotalSmallKeys(&gSaveContext, (SceneID)item.data);
                result.maxCapacity = Rando::GetSceneSmallKeyMax((SceneID)item.data);
                if (item.data == SCENE_FIRE_TEMPLE && IS_RANDO &&
                    !(OTRGlobals::Instance->gRandoContext->GetOption(RSK_KEYSANITY).Is(RO_DUNGEON_ITEM_LOC_ANYWHERE) ||
                      OTRGlobals::Instance->gRandoContext->GetOption(RSK_KEYSANITY).Is(RO_DUNGEON_ITEM_LOC_OVERWORLD) ||
                      OTRGlobals::Instance->gRandoContext->GetOption(RSK_KEYSANITY)
                          .Is(RO_DUNGEON_ITEM_LOC_ANY_DUNGEON)) &&
                    OTRGlobals::Instance->gRandoContext->GetDungeon(Rando::FIRE_TEMPLE)->IsVanilla()) {
                    result.currentCapacity--;
                }
                break;
        }
    } else if (item.kind == ITEM_KIND_QUEST && item.id == QUEST_SKULL_TOKEN) {
        result.maxCapacity = result.currentCapacity = 100;
        result.currentAmmo = gSaveContext.inventory.gsTokens;
    } else if (item.kind == ITEM_KIND_RG) {
        switch (item.id) {
            case RG_SHADOW_SILVER_BLADES:
            case RG_SHADOW_SILVER_PIT:
            case RG_SHADOW_SILVER_SPIKES:
            case RG_SPIRIT_SILVER_CHILD:
            case RG_SPIRIT_SILVER_SUN:
            case RG_SPIRIT_SILVER_BOULDERS:
            case RG_BOTW_SILVER:
            case RG_ICE_CAVERN_SILVER_BLADES:
            case RG_ICE_CAVERN_SILVER_BLOCK:
            case RG_GTG_SILVER_SLOPE:
            case RG_GTG_SILVER_LAVA:
            case RG_GTG_SILVER_WATER:
            case RG_GANONS_CASTLE_SILVER_LIGHT:
            case RG_GANONS_CASTLE_SILVER_FOREST:
            case RG_GANONS_CASTLE_SILVER_FIRE:
            case RG_GANONS_CASTLE_SILVER_SPIRIT:
            case RG_DODONGOS_CAVERN_MQ_SILVER:
            case RG_SHADOW_MQ_SILVER_INVISIBLE_BLADES:
            case RG_SPIRIT_MQ_SILVER_LOBBY:
            case RG_SPIRIT_MQ_SILVER_BIG_WALL:
            case RG_GANONS_CASTLE_MQ_SILVER_WATER:
            case RG_GANONS_CASTLE_MQ_SILVER_SHADOW:
                // don't show max and current when we have wallets
                if (OTRGlobals::Instance->gRandomizer->GetRandoSettingValue(RSK_SHUFFLE_SILVER) ==
                    RO_SHUFFLE_SILVER_ON) {
                    result.maxCapacity = Randomizer::SilverTotal(static_cast<RandomizerGet>(item.id));
                    result.currentAmmo =
                        *Randomizer::SilverFieldFromSaveContext(&gSaveContext, static_cast<RandomizerGet>(item.id));
                }
                break;
            default:
                break;
        }
    }

    return result;
}

void DrawItemCount(ItemTrackerItem item, bool hideMax) {
    if (!GameInteractor::IsSaveLoaded()) {
        return;
    }
    int iconSize = CVarGetInteger(CVAR_TRACKER_ITEM("IconSize"), 36);
    int textSize = CVarGetInteger(CVAR_TRACKER_ITEM("TextSize"), 13);
    ItemTrackerNumbers currentAndMax = GetItemCurrentAndMax(item);
    ImVec2 p = ImGui::GetCursorScreenPos();
    int32_t trackerNumberDisplayMode =
        CVarGetInteger(CVAR_TRACKER_ITEM("ItemCountType"), ITEM_TRACKER_NUMBER_CURRENT_CAPACITY_ONLY);
    int32_t trackerKeyNumberDisplayMode = CVarGetInteger(CVAR_TRACKER_ITEM("KeyCounts"), KEYS_COLLECTED_MAX);
    float textScalingFactor = static_cast<float>(iconSize) / 36.0f;
    uint32_t actualItemId = item.kind == ITEM_KIND_ITEM ? static_cast<ItemID>(INV_CONTENT(item.id)) : ITEM_NONE;

    if (CVarGetInteger(CVAR_TRACKER_ITEM("HookshotIdentifier"), 0) &&
        (actualItemId == ITEM_HOOKSHOT || actualItemId == ITEM_LONGSHOT)) {
        // Calculate the scaled position for the text
        ImVec2 textPos =
            ImVec2(p.x + (iconSize >> 1) -
                       (ImGui::CalcTextSize(item.id == ITEM_HOOKSHOT ? "H" : "L").x * textScalingFactor / 2) +
                       8 * textScalingFactor,
                   p.y - 22 * textScalingFactor);

        ImGui::SetCursorScreenPos(textPos);
        ImGui::SetWindowFontScale(textScalingFactor);

        ImGui::Text(item.id == ITEM_HOOKSHOT ? "H" : "L");
        ImGui::SetWindowFontScale(1.0f); // Reset font scale to the original state
    }

    // progressive open chest: 'S' for small chests only, 'B' once big chests can be opened too
    if (item.id == RG_OPEN_CHEST && CVarGetInteger(CVAR_TRACKER_ITEM("OpenChestIdentifier"), 0) && IS_RANDO &&
        RAND_GET_OPTION(RSK_SHUFFLE_OPEN_CHEST).Is(RO_OPEN_CHEST_PROGRESSIVE) &&
        Flags_GetRandomizerInf(RAND_INF_CAN_OPEN_CHEST)) {
        const char* ident = Flags_GetRandomizerInf(RAND_INF_CAN_OPEN_LARGE_CHEST) ? "B" : "S";

        ImVec2 textPos = ImVec2(p.x + (iconSize / 2) - (ImGui::CalcTextSize(ident).x * textScalingFactor / 2) +
                                    8 * textScalingFactor,
                                p.y - 22 * textScalingFactor);

        ImGui::SetCursorScreenPos(textPos);
        ImGui::SetWindowFontScale(textScalingFactor);

        ImGui::Text("%s", ident);
        ImGui::SetWindowFontScale(1.0f);
    }

    ImGui::SetWindowFontScale(textSize / 13.0f);

    if (item.kind == ITEM_KIND_ITEM && item.id == ITEM_KEY_SMALL && IsValidSaveFile()) {
        std::string currentString = "";
        std::string maxString = hideMax ? "???" : std::to_string(currentAndMax.maxCapacity);
        ImU32 currentColor = IM_COL_WHITE;
        ImU32 maxColor = IM_COL_GREEN;
        // "Collected / Max", "Current / Collected / Max", "Current / Max"
        if (trackerKeyNumberDisplayMode == KEYS_CURRENT_COLLECTED_MAX ||
            trackerKeyNumberDisplayMode == KEYS_CURRENT_MAX) {
            currentString += std::to_string(currentAndMax.currentAmmo);
            currentString += "/";
        }
        if (trackerKeyNumberDisplayMode == KEYS_COLLECTED_MAX ||
            trackerKeyNumberDisplayMode == KEYS_CURRENT_COLLECTED_MAX) {
            currentString += std::to_string(currentAndMax.currentCapacity);
            currentString += "/";
        }

        ImGui::SetCursorScreenPos(
            ImVec2(p.x + (iconSize >> 1) - (ImGui::CalcTextSize((currentString + maxString).c_str()).x / 2), p.y - 14));
        ImGui::PushStyleColor(ImGuiCol_Text, currentColor);
        ImGui::Text("%s", currentString.c_str());
        ImGui::PopStyleColor();
        ImGui::SameLine(0, 0.0f);
        ImGui::PushStyleColor(ImGuiCol_Text, maxColor);
        ImGui::Text("%s", maxString.c_str());
        ImGui::PopStyleColor();
    } else if (item.kind == ITEM_KIND_RG && IsSilver(static_cast<RandomizerGet>(item.id)) && IsValidSaveFile() &&
               IS_RANDO &&
               OTRGlobals::Instance->gRandomizer->GetRandoSettingValue(RSK_SHUFFLE_SILVER) == RO_SHUFFLE_SILVER_ON) {
        std::string maxString = hideMax ? "???" : std::to_string(currentAndMax.maxCapacity);
        std::string str = std::to_string(currentAndMax.currentAmmo) + "/" + maxString;

        ImU32 color = IM_COL_WHITE;
        if (!hideMax && currentAndMax.maxCapacity == currentAndMax.currentAmmo) {
            color = IM_COL_GREEN;
        }

        ImGui::SetCursorScreenPos(ImVec2(p.x + (iconSize >> 1) - (ImGui::CalcTextSize((str).c_str()).x / 2), p.y - 14));
        ImGui::PushStyleColor(ImGuiCol_Text, color);
        ImGui::Text("%s", str.c_str());
        ImGui::PopStyleColor();
    } else if (currentAndMax.currentCapacity > 0 && trackerNumberDisplayMode != ITEM_TRACKER_NUMBER_NONE &&
               IsValidSaveFile()) {
        std::string currentString = "";
        std::string maxString = "";
        ImU32 currentColor = IM_COL_WHITE;
        ImU32 maxColor = item.kind == ITEM_KIND_QUEST && item.id == QUEST_SKULL_TOKEN ? IM_COL_RED : IM_COL_GREEN;

        bool shouldAlignToLeft = CVarGetInteger(CVAR_TRACKER_ITEM("ItemCountAlignLeft"), 0) &&
                                 trackerNumberDisplayMode != ITEM_TRACKER_NUMBER_CAPACITY &&
                                 trackerNumberDisplayMode != ITEM_TRACKER_NUMBER_AMMO;

        bool shouldDisplayAmmo =
            trackerNumberDisplayMode == ITEM_TRACKER_NUMBER_AMMO ||
            trackerNumberDisplayMode == ITEM_TRACKER_NUMBER_CURRENT_AMMO_ONLY ||
            // These items have a static capacity, so display ammo instead
            (item.kind == ITEM_KIND_QUEST && item.id == QUEST_SKULL_TOKEN) ||
            (item.kind == ITEM_KIND_ITEM &&
             (item.id == ITEM_BEAN || item.id == ITEM_HEART_CONTAINER || item.id == ITEM_HEART_PIECE));

        bool shouldDisplayMax = !(trackerNumberDisplayMode == ITEM_TRACKER_NUMBER_CURRENT_CAPACITY_ONLY ||
                                  trackerNumberDisplayMode == ITEM_TRACKER_NUMBER_CURRENT_AMMO_ONLY);

        if (shouldDisplayAmmo) {
            currentString = std::to_string(currentAndMax.currentAmmo);
            if (currentAndMax.currentAmmo >= currentAndMax.currentCapacity) {
                if (item.kind == ITEM_KIND_QUEST && item.id == QUEST_SKULL_TOKEN) {
                    currentColor = IM_COL_RED;
                } else {
                    currentColor = IM_COL_GREEN;
                }
            }
            if (shouldDisplayMax) {
                currentString += "/";
                maxString = std::to_string(currentAndMax.currentCapacity);
            }
            if (currentAndMax.currentAmmo <= 0) {
                currentColor = IM_COL_GRAY;
            }
        } else {
            currentString = std::to_string(currentAndMax.currentCapacity);
            if (currentAndMax.currentCapacity >= currentAndMax.maxCapacity) {
                currentColor = IM_COL_GREEN;
            } else if (shouldDisplayMax) {
                currentString += "/";
                maxString = std::to_string(currentAndMax.maxCapacity);
            }
        }

        float x = shouldAlignToLeft
                      ? p.x
                      : p.x + (iconSize >> 1) - (ImGui::CalcTextSize((currentString + maxString).c_str()).x / 2);

        ImGui::SetCursorScreenPos(ImVec2(x, p.y - 14));
        ImGui::PushStyleColor(ImGuiCol_Text, currentColor);
        ImGui::Text("%s", currentString.c_str());
        ImGui::PopStyleColor();
        ImGui::SameLine(0, 0.0f);
        ImGui::PushStyleColor(ImGuiCol_Text, maxColor);
        ImGui::Text("%s", maxString.c_str());
        ImGui::PopStyleColor();
    } else if (item.kind == ITEM_KIND_RG && item.id == RG_TRIFORCE_PIECE && IS_RANDO &&
               (OTRGlobals::Instance->gRandomizer->GetRandoSettingValue(RSK_TRIFORCE_HUNT_PIECES_TOTAL) > 0) &&
               IsValidSaveFile()) {
        std::string currentString = "";
        std::string maxString = "";
        uint8_t piecesTotal = OTRGlobals::Instance->gRandomizer->GetRandoSettingValue(RSK_TRIFORCE_HUNT_PIECES_TOTAL);
        uint8_t piecesRequired = OTRGlobals::Instance->gRandomizer->GetTriforcePiecesRequired();
        // If no trigger uses Triforce Pieces they're just filler; gauge progress against the whole pool.
        if (piecesRequired == 0) {
            piecesRequired = piecesTotal;
        }
        ImU32 currentColor = gSaveContext.ship.quest.data.randomizer.triforcePiecesCollected >= piecesRequired
                                 ? IM_COL_GREEN
                                 : IM_COL_WHITE;
        ImU32 maxColor = IM_COL_GREEN;
        int32_t trackerTriforcePieceNumberDisplayMode =
            CVarGetInteger(CVAR_TRACKER_ITEM("TriforcePieceCounts"), TRIFORCE_PIECE_COLLECTED_REQUIRED_MAX);

        currentString += std::to_string(gSaveContext.ship.quest.data.randomizer.triforcePiecesCollected);
        currentString += "/";
        if (trackerTriforcePieceNumberDisplayMode == TRIFORCE_PIECE_COLLECTED_REQUIRED_MAX) {
            currentString += std::to_string(piecesRequired);
            currentString += "/";
            maxString += std::to_string(piecesTotal);
        } else if (trackerTriforcePieceNumberDisplayMode == TRIFORCE_PIECE_COLLECTED_REQUIRED) {
            maxString += std::to_string(piecesRequired);
        }

        // A multi-digit count can be wider than its icon. Keep it inside this
        // cell instead of centering its first digits outside the window.
        const float countWidth = ImGui::CalcTextSize(currentString.c_str()).x + ImGui::CalcTextSize(maxString.c_str()).x;
        ImGui::SetCursorScreenPos(ImVec2(p.x + std::max(0.0f, (iconSize - countWidth) / 2.0f), p.y - 14));
        ImGui::PushStyleColor(ImGuiCol_Text, currentColor);
        ImGui::Text("%s", currentString.c_str());
        ImGui::PopStyleColor();
        ImGui::SameLine(0, 0.0f);
        ImGui::PushStyleColor(ImGuiCol_Text, maxColor);
        ImGui::Text("%s", maxString.c_str());
        ImGui::PopStyleColor();
    } else {
        ImGui::SetCursorScreenPos(ImVec2(p.x, p.y - 14));
        ImGui::TextUnformatted("");
    }
}

void DrawEquip(ItemTrackerItem item) {
    auto gui = std::dynamic_pointer_cast<Fast::Fast3dGui>(Ship::Context::GetRawInstance()->GetWindow()->GetGui());
    assert(item.kind == ITEM_KIND_ITEM);
    bool hasEquip = HasEquipment(item) && IsValidSaveFile();
    bool giantsKnife = item.id == ITEM_SWORD_BGS && hasEquip && !gSaveContext.bgsFlag;
    std::string iconName = giantsKnife ? "ITEM_SWORD_KNIFE" : hasEquip ? item.iconName : item.fadedIconName;
    float iconSize = static_cast<float>(CVarGetInteger(CVAR_TRACKER_ITEM("IconSize"), 36));
    ImGui::Image(gui->GetTextureByName(iconName), ImVec2(iconSize, iconSize), ImVec2(0.0f, 0.0f), ImVec2(1, 1));

    Tooltip(giantsKnife ? "Giant's Knife" : SohUtils::GetItemName(item.id).c_str());
}

void DrawQuest(ItemTrackerItem item) {
    auto gui = std::dynamic_pointer_cast<Fast::Fast3dGui>(Ship::Context::GetRawInstance()->GetWindow()->GetGui());
    assert(item.kind == ITEM_KIND_QUEST);
    bool hasQuestItem = HasQuestItem(item);
    float iconSize = static_cast<float>(CVarGetInteger(CVAR_TRACKER_ITEM("IconSize"), 36));
    ImGui::BeginGroup();
    ImGui::ImageWithBg(gui->GetTextureByName(hasQuestItem && IsValidSaveFile() ? item.iconName : item.fadedIconName),
                       ImVec2(iconSize, iconSize), ImVec2(0, 0), ImVec2(1, 1));

    if (item.id == QUEST_SKULL_TOKEN) {
        DrawItemCount(item, false);
    }

    ImGui::EndGroup();

    Tooltip(SohUtils::GetQuestItemName(item.id).c_str());
};

bool HasBossSoul(RandomizerInf bossSoul) {
    if (!IS_RANDO) {
        return false;
    } else if (bossSoul == RAND_INF_GANON_SOUL) {
        return OTRGlobals::Instance->gRandomizer->GetRandoSettingValue(RSK_GANONS_SOUL) == RO_GANONS_SOUL_STARTWITH ||
               Flags_GetRandomizerInf(RAND_INF_GANON_SOUL);
    } else {
        return OTRGlobals::Instance->gRandomizer->GetRandoSettingValue(RSK_SHUFFLE_BOSS_SOULS) &&
               Flags_GetRandomizerInf(bossSoul);
    }
}

namespace APArt = SohExtreme::ItemArt;

// Register each tile once in the active GUI's texture cache. Do not allocate
// a texture per location or per frame. Use tint for ownership and world.
static ImTextureID ReceiptTexture(APArt::Icon icon) {
    const auto gui = std::dynamic_pointer_cast<Fast::Fast3dGui>(Ship::Context::GetRawInstance()->GetWindow()->GetGui());
    const std::string key = "APReceipt" + std::to_string(static_cast<unsigned>(icon));
    if (!gui->HasTextureByName(key)) {
        const auto& pixels = APArt::Pixels(icon).pixels;
        Fast::Texture tex;
        tex.Type = Fast::TextureType::RGBA32bpp;
        tex.Width = tex.Height = 32;
        tex.ImageDataSize = static_cast<uint32_t>(pixels.size());
        tex.ImageData = new uint8_t[pixels.size()];
        std::memcpy(tex.ImageData, pixels.data(), pixels.size());
        gui->LoadGuiTexture(key, tex, "", ImVec4(1, 1, 1, 1));
    }
    return gui->GetTextureByName(key);
}

static void ReceiptIcon(APArt::Icon icon, float size, bool owned, bool dark = false) {
    ImVec4 tint = dark ? ImVec4(.74f,.62f,.93f,1.f) : ImVec4(1,1,1,1);
    if (!owned) tint.w = .32f;
    ImGui::Image(ReceiptTexture(icon), {size,size}, {0,0}, {1,1}, tint, {0,0,0,0});
}

extern "C" int Archipelago_TrackerSoulArt(int index);
static void SoulTableIcon(int index, bool owned, bool dark) {
    const int item = Archipelago_TrackerSoulArt(index);
    const char* texture = SohExtreme_GetSoulGuiIcon(item);
    const float size = ImGui::GetFontSize() * 1.6f;
    if (!texture) {
        ReceiptIcon(APArt::Icon::Bush, size, owned, dark);
        return;
    }
    const auto gui = std::dynamic_pointer_cast<Fast::Fast3dGui>(Ship::Context::GetRawInstance()->GetWindow()->GetGui());
    if (!gui->HasTextureByName(texture))
        gui->LoadGuiTexture(texture, texture, "", ImVec4(1,1,1,1));
    ImVec4 tint = dark ? ImVec4(.74f,.62f,.93f,1.f) : ImVec4(1,1,1,1);
    if (!owned) tint.w = .28f;
    ImGui::Image(gui->GetTextureByName(texture), {size,size}, {0,0}, {1,1}, tint, {0,0,0,0});
}

void DrawItem(ItemTrackerItem item) {
    auto gui = std::dynamic_pointer_cast<Fast::Fast3dGui>(Ship::Context::GetRawInstance()->GetWindow()->GetGui());
    uint32_t actualItemId =
        GameInteractor::IsSaveLoaded() && item.kind == ITEM_KIND_ITEM && item.id < ARRAY_COUNT(gItemSlots)
            ? INV_CONTENT(item.id)
            : (uint8_t)ITEM_NONE;
    float iconSize = static_cast<float>(CVarGetInteger(CVAR_TRACKER_ITEM("IconSize"), 36));
    bool hasItem = actualItemId != ITEM_NONE;
    bool hideMax = false;
    std::string itemName = "";
    bool drawItem = true;

    if (item.kind == ITEM_KIND_ITEM) {
        switch (item.id) {
            case ITEM_HEART_CONTAINER:
                actualItemId = item.id;
                hasItem = gSaveContext.ship.stats.heartContainers > 0;
                break;
            case ITEM_HEART_PIECE:
                actualItemId = item.id;
                hasItem = gSaveContext.ship.stats.heartPieces > 0;
                break;
            case ITEM_MAGIC_SMALL:
            case ITEM_MAGIC_LARGE:
                actualItemId = gSaveContext.magicLevel == 2 ? ITEM_MAGIC_LARGE : ITEM_MAGIC_SMALL;
                hasItem = gSaveContext.magicLevel > 0;
                break;
            case ITEM_WALLET_ADULT:
            case ITEM_WALLET_GIANT:
                actualItemId = CUR_UPG_VALUE(UPG_WALLET) == 2 ? ITEM_WALLET_GIANT : ITEM_WALLET_ADULT;
                hasItem = !IS_RANDO || Flags_GetRandomizerInf(RAND_INF_HAS_WALLET);
                break;
            case ITEM_BRACELET:
            case ITEM_GAUNTLETS_SILVER:
            case ITEM_GAUNTLETS_GOLD:
                actualItemId = CUR_UPG_VALUE(UPG_STRENGTH) >= 3   ? ITEM_GAUNTLETS_GOLD
                               : CUR_UPG_VALUE(UPG_STRENGTH) == 2 ? ITEM_GAUNTLETS_SILVER
                                                                  : ITEM_BRACELET;
                hasItem = CUR_UPG_VALUE(UPG_STRENGTH) > 0;
                break;
            case ITEM_SCALE_SILVER:
            case ITEM_SCALE_GOLDEN:
                actualItemId = CUR_UPG_VALUE(UPG_SCALE) == 2 ? ITEM_SCALE_GOLDEN : ITEM_SCALE_SILVER;
                hasItem = CUR_UPG_VALUE(UPG_SCALE) > 0;
                break;
            case ITEM_RUPEE_GREEN:
                actualItemId = item.id;
                hasItem = Flags_GetRandomizerInf(RAND_INF_GREG_FOUND);
                break;
            case ITEM_NAYRUS_LOVE:
                // Roc's Feather shares this slot, so the slot being filled isn't enough
                hasItem = IS_RANDO && OTRGlobals::Instance->gRandomizer->GetRandoSettingValue(RSK_ROCS_FEATHER)
                              ? Flags_GetRandomizerInf(RAND_INF_OBTAINED_NAYRUS_LOVE)
                              : actualItemId == ITEM_NAYRUS_LOVE;
                break;
            case ITEM_FISHING_POLE:
                actualItemId = item.id;
                hasItem = IS_RANDO && Flags_GetRandomizerInf(RAND_INF_FISHING_POLE_FOUND);
                itemName = "Fishing Pole";
                break;
            case ITEM_NONE: // spacer, don't render
                return;
        }
    } else if (item.kind == ITEM_KIND_RG) {
        actualItemId = item.id;
        if (Rando::StaticData::RandoGetToRandInf.contains(static_cast<RandomizerGet>(item.id))) {
            hasItem = Flags_GetRandomizerInf(static_cast<RandomizerInf>(
                Rando::StaticData::RandoGetToRandInf.at(static_cast<RandomizerGet>(item.id))));
        }
        auto test = OTRGlobals::Instance->gRandomizer->GetRandoSettingValue(RSK_SHUFFLE_SILVER);
        switch (item.id) {
            case RG_TRIFORCE_PIECE:
                hasItem = IS_RANDO &&
                          (OTRGlobals::Instance->gRandomizer->GetRandoSettingValue(RSK_TRIFORCE_HUNT_PIECES_TOTAL) > 0);
                itemName = "Triforce Piece";
                break;
            case RG_ROCS_FEATHER:
                itemName = "Roc's Feather";
                break;
            case RG_DEATH_MOUNTAIN_CRATER_BEAN_SOUL:
                itemName = "Death Mountain Crater Bean Soul";
                break;
            case RG_DEATH_MOUNTAIN_TRAIL_BEAN_SOUL:
                itemName = "Death Mountain Trail Bean Soul";
                break;
            case RG_DESERT_COLOSSUS_BEAN_SOUL:
                itemName = "Desert Colossus Bean Soul";
                break;
            case RG_GERUDO_VALLEY_BEAN_SOUL:
                itemName = "Gerudo Valley Bean Soul";
                break;
            case RG_GRAVEYARD_BEAN_SOUL:
                itemName = "Graveyard Bean Soul";
                break;
            case RG_KOKIRI_FOREST_BEAN_SOUL:
                itemName = "Kokiri Forest Bean Soul";
                break;
            case RG_LAKE_HYLIA_BEAN_SOUL:
                itemName = "Lake Hylia Bean Soul";
                break;
            case RG_LOST_WOODS_BRIDGE_BEAN_SOUL:
                itemName = "Lost Woods Bridge Bean Soul";
                break;
            case RG_LOST_WOODS_BEAN_SOUL:
                itemName = "Lost Woods Theatre Bean Soul";
                break;
            case RG_ZORAS_RIVER_BEAN_SOUL:
                itemName = "Zora's River Bean Soul";
                break;
            case RG_GOHMA_SOUL:
                hasItem = HasBossSoul(RAND_INF_GOHMA_SOUL);
                itemName = "Gohma's Soul";
                break;
            case RG_KING_DODONGO_SOUL:
                hasItem = HasBossSoul(RAND_INF_KING_DODONGO_SOUL);
                itemName = "King Dodongo's Soul";
                break;
            case RG_BARINADE_SOUL:
                hasItem = HasBossSoul(RAND_INF_BARINADE_SOUL);
                itemName = "Barinade's Soul";
                break;
            case RG_PHANTOM_GANON_SOUL:
                hasItem = HasBossSoul(RAND_INF_PHANTOM_GANON_SOUL);
                itemName = "Phantom Ganon's Soul";
                break;
            case RG_VOLVAGIA_SOUL:
                hasItem = HasBossSoul(RAND_INF_VOLVAGIA_SOUL);
                itemName = "Volvagia's Soul";
                break;
            case RG_MORPHA_SOUL:
                hasItem = HasBossSoul(RAND_INF_MORPHA_SOUL);
                itemName = "Morpha's Soul";
                break;
            case RG_BONGO_BONGO_SOUL:
                hasItem = HasBossSoul(RAND_INF_BONGO_BONGO_SOUL);
                itemName = "Bongo Bongo's Soul";
                break;
            case RG_TWINROVA_SOUL:
                hasItem = HasBossSoul(RAND_INF_TWINROVA_SOUL);
                itemName = "Twinrova's Soul";
                break;
            case RG_GANON_SOUL:
                hasItem = HasBossSoul(RAND_INF_GANON_SOUL);
                itemName = "Ganon's Soul";
                break;

            case RG_PROGRESSIVE_CROSS_AGE_EQUIPMENT:
                hasItem = IS_RANDO && Flags_GetRandomizerInf(RAND_INF_CHILD_CAN_USE_ADULT_ITEMS);
                if (Flags_GetRandomizerInf(RAND_INF_ADULT_CAN_USE_CHILD_ITEMS)) {
                    hasItem = true;
                    itemName = "Progressive Cross-Age Equipment (2/2)\nAdult can use Child gear";
                    item.displayName = "AGE 2";
                } else if (hasItem) {
                    itemName = "Progressive Cross-Age Equipment (1/2)\nChild can use Adult gear";
                    item.displayName = "AGE 1";
                } else {
                    itemName = "Progressive Cross-Age Equipment (0/2)";
                    item.displayName = "AGE 0";
                }
                break;
            case RG_ROLL:
                itemName = "Roll";
                break;
            case RG_FLOW_OF_TIME:
                itemName = "Flow of Time";
                break;
            case RG_ANIMAL_SOUL_COW: itemName = "Cow Soul"; break;
            case RG_ANIMAL_SOUL_CUCCO: itemName = "Cucco Soul"; break;
            case RG_ANIMAL_SOUL_DOG: itemName = "Dog Soul"; break;
            case RG_ANIMAL_SOUL_FISH: itemName = "Fish Soul"; break;
            case RG_ANIMAL_SOUL_BUG: itemName = "Bug Soul"; break;
            case RG_ANIMAL_SOUL_BUTTERFLY: itemName = "Butterfly Soul"; break;
            case RG_ANIMAL_SOUL_FROG: itemName = "Frog Soul"; break;
            case RG_ANIMAL_SOUL_HORSE: itemName = "Horse Soul"; break;
            case RG_ENEMY_SOUL_STALFOS: itemName = "Stalfos Soul"; break;
            case RG_ENEMY_SOUL_OCTOROK: itemName = "Octorok Soul"; break;
            case RG_ENEMY_SOUL_WALLMASTER: itemName = "Wallmaster Soul"; break;
            case RG_ENEMY_SOUL_DODONGO: itemName = "Dodongo Soul"; break;
            case RG_ENEMY_SOUL_KEESE: itemName = "Keese Soul"; break;
            case RG_ENEMY_SOUL_TEKTITE: itemName = "Tektite Soul"; break;
            case RG_ENEMY_SOUL_PEAHAT: itemName = "Peahat Soul"; break;
            case RG_ENEMY_SOUL_LIZALFOS_DINOLFOS: itemName = "Lizalfos and Dinolfos Soul"; break;
            case RG_ENEMY_SOUL_GOHMA_LARVA: itemName = "Gohma Larva Soul"; break;
            case RG_ENEMY_SOUL_SHABOM: itemName = "Shabom Soul"; break;
            case RG_ENEMY_SOUL_BABY_DODONGO: itemName = "Baby Dodongo Soul"; break;
            case RG_ENEMY_SOUL_BIRI_BARI: itemName = "Biri and Bari Soul"; break;
            case RG_ENEMY_SOUL_TAILPASARAN: itemName = "Tailpasaran Soul"; break;
            case RG_ENEMY_SOUL_TORCH_SLUG: itemName = "Torch Slug Soul"; break;
            case RG_ENEMY_SOUL_MOBLIN: itemName = "Moblin Soul"; break;
            case RG_ENEMY_SOUL_ARMOS: itemName = "Armos Soul"; break;
            case RG_ENEMY_SOUL_DEKU_BABA: itemName = "Deku Baba Soul"; break;
            case RG_ENEMY_SOUL_DEKU_SCRUB: itemName = "Deku Scrub Soul"; break;
            case RG_ENEMY_SOUL_BUBBLE: itemName = "Bubble Soul"; break;
            case RG_ENEMY_SOUL_BEAMOS: itemName = "Beamos Soul"; break;
            case RG_ENEMY_SOUL_FLOORMASTER: itemName = "Floormaster Soul"; break;
            case RG_ENEMY_SOUL_REDEAD_GIBDO: itemName = "Redead and Gibdo Soul"; break;
            case RG_ENEMY_SOUL_FLARE_DANCER: itemName = "Flare Dancer Soul"; break;
            case RG_ENEMY_SOUL_DEAD_HAND: itemName = "Dead Hand Soul"; break;
            case RG_ENEMY_SOUL_SHELL_BLADE: itemName = "Shell Blade Soul"; break;
            case RG_ENEMY_SOUL_LIKE_LIKE: itemName = "Like Like Soul"; break;
            case RG_ENEMY_SOUL_SPIKE: itemName = "Spike Soul"; break;
            case RG_ENEMY_SOUL_ANUBIS: itemName = "Anubis Soul"; break;
            case RG_ENEMY_SOUL_IRON_KNUCKLE: itemName = "Iron Knuckle Soul"; break;
            case RG_ENEMY_SOUL_SKULL_KID: itemName = "Skull Kid Soul"; break;
            case RG_ENEMY_SOUL_FLYING_POT: itemName = "Flying Pot Soul"; break;
            case RG_ENEMY_SOUL_FREEZARD: itemName = "Freezard Soul"; break;
            case RG_ENEMY_SOUL_STINGER: itemName = "Stinger Soul"; break;
            case RG_ENEMY_SOUL_WOLFOS: itemName = "Wolfos Soul"; break;
            case RG_ENEMY_SOUL_GUAY: itemName = "Guay Soul"; break;
            case RG_ENEMY_SOUL_JABU_TENTACLE: itemName = "Jabu Jabu Tentacle Soul"; break;
            case RG_ENEMY_SOUL_DARK_LINK: itemName = "Dark Link Soul"; break;
            case RG_ENEMY_SOUL_DOOR_TRAP: itemName = "Door Trap Soul"; break;
            case RG_ENEMY_SOUL_FLYING_FLOOR_TILE: itemName = "Flying Floor Tile Soul"; break;
            case RG_ENEMY_SOUL_GERUDO_THIEF: itemName = "Gerudo Thief Soul"; break;
            case RG_ENEMY_SOUL_POE_SISTER: itemName = "Poe Sister Soul"; break;
            case RG_ENEMY_SOUL_POE: itemName = "Poe Soul"; break;
            case RG_ENEMY_SOUL_LEEVER: itemName = "Leever Soul"; break;
            case RG_ENEMY_SOUL_STALCHILD: itemName = "Stalchild Soul"; break;
            case RG_ENEMY_SOUL_BIG_OCTO: itemName = "Big Octo Soul"; break;


            case RG_ENEMY_SOUL:
                itemName = "Enemy Soul";
                break;
            case RG_NPC_SOUL:
                itemName = "NPC Soul";
                break;
            case RG_ANIMAL_SOUL:
                itemName = "Animal Soul";
                break;
            case RG_POT_SOUL:
                itemName = "Pot Soul";
                break;
            case RG_CRATE_SOUL:
                itemName = "Crate Soul";
                break;
            case RG_GRASS_SOUL:
                itemName = "Grass Soul";
                break;
            case RG_NORMAL_BOULDER_SOUL: itemName = "Normal Boulder Soul"; break;
            case RG_SILVER_BOULDER_SOUL: itemName = "Silver Boulder Soul"; break;
            case RG_RED_BOULDER_SOUL: itemName = "Red Boulder Soul"; break;
            case RG_GOLDEN_BOULDER_SOUL: itemName = "Golden Boulder Soul"; break;
            case RG_ROCK_SOUL:
                itemName = "Rock Soul";
                break;
            case RG_TREE_SOUL:
                itemName = "Tree Soul";
                break;
            case RG_BEEHIVE_SOUL:
                itemName = "Beehive Soul";
                break;
            case RG_SIGN_SOUL:
                itemName = "Sign Soul";
                break;
            case RG_SKULLTULA_SOUL:
                itemName = "Skulltula Soul";
                break;
            case RG_BUSINESS_SCRUB_SOUL:
                itemName = "Scrub Soul";
                break;
            case RG_SHOVEL:
                itemName = "Shovel";
                break;

            case RG_SPEAK_DEKU:
                itemName = "Deku Jabber Nut";
                break;
            case RG_SPEAK_GERUDO:
                itemName = "Gerudo Jabber Nut";
                break;
            case RG_SPEAK_GORON:
                itemName = "Goron Jabber Nut";
                break;
            case RG_SPEAK_HYLIAN:
                itemName = "Hylian Jabber Nut";
                break;
            case RG_SPEAK_KOKIRI:
                itemName = "Kokiri Jabber Nut";
                break;
            case RG_SPEAK_ZORA:
                itemName = "Zora Jabber Nut";
                break;

            case RG_OCARINA_A_BUTTON:
                itemName = "Ocarina A Button";
                break;
            case RG_OCARINA_C_UP_BUTTON:
                itemName = "Ocarina C Up Button";
                break;
            case RG_OCARINA_C_DOWN_BUTTON:
                itemName = "Ocarina C Down Button";
                break;
            case RG_OCARINA_C_LEFT_BUTTON:
                itemName = "Ocarina C Left Button";
                break;
            case RG_OCARINA_C_RIGHT_BUTTON:
                itemName = "Ocarina C Right Button";
                break;

            case RG_GUARD_HOUSE_KEY:
                itemName = "Guard House Key";
                break;
            case RG_MARKET_BAZAAR_KEY:
                itemName = "Market Bazaar Key";
                break;
            case RG_MARKET_POTION_SHOP_KEY:
                itemName = "Market Potion Shop Key";
                break;
            case RG_MASK_SHOP_KEY:
                itemName = "Mask Shop Key";
                break;
            case RG_MARKET_SHOOTING_GALLERY_KEY:
                itemName = "Market Shooting Gallery Key";
                break;
            case RG_BOMBCHU_BOWLING_KEY:
                itemName = "Bombchu Bowling Key";
                break;
            case RG_TREASURE_CHEST_GAME_BUILDING_KEY:
                itemName = "Treasure Chest Game Building Key";
                break;
            case RG_BOMBCHU_SHOP_KEY:
                itemName = "Bombchu Shop Key";
                break;
            case RG_RICHARDS_HOUSE_KEY:
                itemName = "Richards House Key";
                break;
            case RG_ALLEY_HOUSE_KEY:
                itemName = "Alley House Key";
                break;
            case RG_KAK_BAZAAR_KEY:
                itemName = "Kak Bazaar Key";
                break;
            case RG_KAK_POTION_SHOP_KEY:
                itemName = "Kak Potion Shop Key";
                break;
            case RG_BOSS_HOUSE_KEY:
                itemName = "Boss House Key";
                break;
            case RG_GRANNYS_POTION_SHOP_KEY:
                itemName = "Granny's Potion Shop Key";
                break;
            case RG_SKULLTULA_HOUSE_KEY:
                itemName = "Skulltula House Key";
                break;
            case RG_IMPAS_HOUSE_KEY:
                itemName = "Impa's House Key";
                break;
            case RG_WINDMILL_KEY:
                itemName = "Windmill Key";
                break;
            case RG_KAK_SHOOTING_GALLERY_KEY:
                itemName = "Kak Shooting Gallery Key";
                break;
            case RG_DAMPES_HUT_KEY:
                itemName = "Dampé's Hut Key";
                break;
            case RG_TALONS_HOUSE_KEY:
                itemName = "Talon's House Key";
                break;
            case RG_STABLES_KEY:
                itemName = "Stables Key";
                break;
            case RG_BACK_TOWER_KEY:
                itemName = "Back Tower Key";
                break;
            case RG_HYLIA_LAB_KEY:
                itemName = "Hylia Lab Key";
                break;
            case RG_FISHING_HOLE_KEY:
                itemName = "Fishing Hole Key";
                break;
            case RG_SHADOW_SILVER_BLADES:
            case RG_SHADOW_SILVER_PIT:
            case RG_SHADOW_SILVER_SPIKES:
            case RG_SPIRIT_SILVER_CHILD:
            case RG_SPIRIT_SILVER_SUN:
            case RG_SPIRIT_SILVER_BOULDERS:
            case RG_BOTW_SILVER:
            case RG_ICE_CAVERN_SILVER_BLADES:
            case RG_ICE_CAVERN_SILVER_BLOCK:
            case RG_GTG_SILVER_SLOPE:
            case RG_GTG_SILVER_LAVA:
            case RG_GTG_SILVER_WATER:
            case RG_GANONS_CASTLE_SILVER_LIGHT:
            case RG_GANONS_CASTLE_SILVER_FOREST:
            case RG_GANONS_CASTLE_SILVER_FIRE:
            case RG_GANONS_CASTLE_SILVER_SPIRIT:
            case RG_DODONGOS_CAVERN_MQ_SILVER:
            case RG_SHADOW_MQ_SILVER_INVISIBLE_BLADES:
            case RG_SPIRIT_MQ_SILVER_LOBBY:
            case RG_SPIRIT_MQ_SILVER_BIG_WALL:
            case RG_GANONS_CASTLE_MQ_SILVER_WATER:
            case RG_GANONS_CASTLE_MQ_SILVER_SHADOW:
                hideMax =
                    !CheckTracker::IsAreaSpoiled(Rando::StaticData::silverToArea[static_cast<RandomizerGet>(item.id)]);
                hasItem = IsSilverCleared(static_cast<RandomizerGet>(item.id)) &&
                          (!hideMax || OTRGlobals::Instance->gRandomizer->GetRandoSettingValue(RSK_SHUFFLE_SILVER) !=
                                           RO_SHUFFLE_SILVER_ON);
                itemName = Rando::StaticData::RetrieveItem(static_cast<RandomizerGet>(actualItemId))
                               .GetName()
                               .GetForLanguage(CVarGetInteger(CVAR_SETTING("Languages"), LANGUAGE_ENG));
                break;
            case RG_BRONZE_SCALE:
                itemName = "Swim";
                break;
            case RG_CRAWL:
                itemName = "Crawl";
                break;
            case RG_CLIMB:
                itemName = "Climb";
                break;
            case RG_POWER_BRACELET:
                itemName = "Grab";
                break;
            case RG_OPEN_CHEST:
                itemName = "Open";
                break;
        }
    } else if (item.kind == ITEM_KIND_SPECIAL) {
        // AP-only flags reuse existing inventory textures, with independent ownership.
        hasItem = IS_RANDO && Flags_GetRandomizerInf(static_cast<RandomizerInf>(item.id));
        itemName = item.id == RAND_INF_CAN_ADULT_CRAWL ? "Adult Link Crawl" : "Bush Soul";
    } else if (item.kind == ITEM_KIND_DUMMY) {
        if (item.id == ITEMTYPE_SILVER) {
            hasItem = false;
            itemName = "More Silver Rupees may or may not exist based on unknown dungeons.";
        }
    }

    if (GameInteractor::IsSaveLoaded() &&
        (hasItem && item.kind == ITEM_KIND_ITEM && item.id != actualItemId &&
         actualItemTrackerItemMap.find(actualItemId) != actualItemTrackerItemMap.end())) {
        item = actualItemTrackerItemMap[actualItemId];
    }

    ImGui::BeginGroup();

    const auto layout = item.kind == ITEM_KIND_RG && IS_RANDO
        ? GetSoulLayout(static_cast<RandomizerGet>(item.id)) : SoulLayout{};
    DescribeSoulProgress(layout, itemName, hasItem);
    const auto* soul = item.kind == ITEM_KIND_RG ? SohExtreme_GetSoulVisual(item.id) : nullptr;
    const auto art = item.kind == ITEM_KIND_RG ? APArt::ForNative(item.id) : APArt::Icon::Count;
    if (art != APArt::Icon::Count) {
        ReceiptIcon(art, iconSize, hasItem && IsValidSaveFile());
    } else if (soul != nullptr) {
        const bool owned = hasItem && IsValidSaveFile();
        const auto pos = ImGui::GetCursorScreenPos();
        const ImVec2 center(pos.x + iconSize * .5f, pos.y + iconSize * .5f);
        auto* dl = ImGui::GetWindowDrawList();
        const bool emblem = SohExtreme_GetSoulEmblem(soul->item) != nullptr;
        const ImU32 accent = owned ? IM_COL32(soul->flameR, soul->flameG, soul->flameB, 255)
                                   : IM_COL32(91, 107, 124, 195);
        // The larger portrait sits on a dark enamel inset. The vector
        // emblems already have their own octagonal rim, so keep just one.
        if (!emblem) {
            dl->AddCircleFilled(center, iconSize * .49f, IM_COL32(3, 10, 20, 230), 32);
            dl->AddCircleFilled(center, iconSize * .46f, accent, 32);
            dl->AddCircleFilled(center, iconSize * .425f, IM_COL32(14, 24, 40, 255), 32);
            if (owned) {
                for (int layer = 0; layer < 4; ++layer) {
                    dl->AddCircleFilled(center, iconSize * (.41f - .065f * layer),
                        IM_COL32(soul->flameR, soul->flameG, soul->flameB, 34), 28);
                }
            }
        }
        const float pad = iconSize * (emblem ? 0.0f : .035f);
        dl->AddImage(gui->GetTextureByName(item.iconName), ImVec2(pos.x + pad, pos.y + pad),
                     ImVec2(pos.x + iconSize - pad, pos.y + iconSize - pad), ImVec2(0, 0), ImVec2(1, 1),
                     owned ? IM_COL32_WHITE : IM_COL32(166, 184, 208, 149));
        if (layout.Combined()) {
            const auto size = ImGui::CalcTextSize("G");
            dl->AddRectFilled(pos, {pos.x + size.x + 4, pos.y + size.y}, IM_COL32(14, 24, 40, 245), 3);
            dl->AddText({pos.x + 2, pos.y}, owned ? IM_COL32(114, 241, 196, 255) : IM_COL32(186, 197, 218, 255), "G");
        }
        // Keep ownership legible even without color and at the smallest scale.
        if (owned) {
            const ImVec2 c(pos.x + .835f * iconSize, pos.y + .825f * iconSize);
            const float r = iconSize * .15f;
            dl->AddCircleFilled(c, r, IM_COL32(5, 19, 30, 255), 16);
            dl->AddCircle(c, r * .93f, accent, 16, iconSize * .032f);
            const float w = std::max(1.0f, iconSize * .045f);
            const ImVec2 joint(c.x - r * .15f, c.y + r * .39f);
            dl->AddLine(ImVec2(c.x - r * .53f, c.y), joint, IM_COL32_WHITE, w);
            dl->AddLine(joint, ImVec2(c.x + r * .55f, c.y - r * .44f), IM_COL32_WHITE, w);
        }
        ImGui::Dummy(ImVec2(iconSize, iconSize));
    } else {
        ImGui::Image(gui->GetTextureByName(hasItem && IsValidSaveFile() ? item.iconName : item.fadedIconName),
                     ImVec2(iconSize, iconSize), ImVec2(0, 0), ImVec2(1, 1));
    }

    if (item.kind != ITEM_KIND_SPECIAL) DrawItemCount(item, hideMax);

    if (item.displayName != "") {
        DrawName(item.displayName, item.kind == ITEM_KIND_DUMMY ? IM_COL_GREEN : IM_COL_WHITE);
    }

    ImGui::EndGroup();

    if (itemName == "" && item.kind == ITEM_KIND_ITEM) {
        itemName = SohUtils::GetItemName(item.id);
    }

    Tooltip(itemName.c_str());
}

void DrawBottle(ItemTrackerItem item) {
    auto gui = std::dynamic_pointer_cast<Fast::Fast3dGui>(Ship::Context::GetRawInstance()->GetWindow()->GetGui());
    assert(item.kind == ITEM_KIND_ITEM);
    uint32_t actualItemId =
        GameInteractor::IsSaveLoaded() ? (gSaveContext.inventory.items[SLOT(item.id) + item.data]) : false;
    bool hasItem = actualItemId != ITEM_NONE;

    if (GameInteractor::IsSaveLoaded() &&
        (hasItem && item.id != actualItemId &&
         actualItemTrackerItemMap.find(actualItemId) != actualItemTrackerItemMap.end())) {
        item = actualItemTrackerItemMap[actualItemId];
    }

    float iconSize = static_cast<float>(CVarGetInteger(CVAR_TRACKER_ITEM("IconSize"), 36));
    ImGui::Image(gui->GetTextureByName(hasItem && IsValidSaveFile() ? item.iconName : item.fadedIconName),
                 ImVec2(iconSize, iconSize), ImVec2(0, 0), ImVec2(1, 1));

    Tooltip(SohUtils::GetItemName(item.id).c_str());
};

void DrawDungeonItem(ItemTrackerItem item) {
    auto gui = std::dynamic_pointer_cast<Fast::Fast3dGui>(Ship::Context::GetRawInstance()->GetWindow()->GetGui());
    assert(item.kind == ITEM_KIND_ITEM);
    uint32_t itemId = item.id;
    ImU32 dungeonColor = IM_COL_WHITE;
    uint32_t bitMask = 1 << (item.id - ITEM_KEY_BOSS); // Bitset starts at ITEM_KEY_BOSS == 0. the rest are sequential
    float iconSize = static_cast<float>(CVarGetInteger(CVAR_TRACKER_ITEM("IconSize"), 36));
    bool hasItem = GameInteractor::IsSaveLoaded() ? (bitMask & gSaveContext.inventory.dungeonItems[item.data]) : false;
    bool hasSmallKey = GameInteractor::IsSaveLoaded() ? ((gSaveContext.inventory.dungeonKeys[item.data]) >= 0) : false;
    if (itemId == ITEM_DUNGEON_MAP || itemId == ITEM_COMPASS) {
        const int bits = Archipelago_WorldCharts(item.data, false);
        if (bits >= 0) hasItem = (bits & bitMask) != 0;
    }
    const auto normalKeys = ArchipelagoClient::GetWorldKeys(item.data, false);
    if (normalKeys.maximum && Archipelago_InDarkWorld()) {
        if (itemId == ITEM_KEY_BOSS) hasItem = normalKeys.boss;
        if (itemId == ITEM_KEY_SMALL) hasSmallKey = normalKeys.collected > 0;
    }
    ImGui::BeginGroup();
    if (itemId == ITEM_KEY_SMALL) {
        ImGui::Image(gui->GetTextureByName(hasSmallKey && IsValidSaveFile() ? item.iconName : item.fadedIconName),
                     ImVec2(iconSize, iconSize), ImVec2(0, 0), ImVec2(1, 1));
    } else {
        ImGui::Image(gui->GetTextureByName(hasItem && IsValidSaveFile() ? item.iconName : item.fadedIconName),
                     ImVec2(iconSize, iconSize), ImVec2(0, 0), ImVec2(1, 1));
    }

    if (CheckTracker::IsAreaSpoiled(RandomizerCheckObjects::GetRCAreaBySceneID(static_cast<SceneID>(item.data))) &&
        GameInteractor::IsSaveLoaded()) {
        dungeonColor = (ResourceMgr_IsSceneMasterQuest(item.data) ? IM_COL_PURPLE : IM_COL_LIGHT_YELLOW);
    }

    if (normalKeys.maximum && itemId == ITEM_KEY_SMALL) dungeonColor = IM_COL_LIGHT_YELLOW;
    if (itemId == ITEM_KEY_SMALL) {
        DrawItemCount(item, !CheckTracker::IsAreaSpoiled(
                                RandomizerCheckObjects::GetRCAreaBySceneID(static_cast<SceneID>(item.data))));

        ImVec2 p = ImGui::GetCursorScreenPos();
        // offset puts the text at the correct level. for some reason, if the save is loaded, the margin is 3 pixels
        // higher only for small keys, so we use 16 then. Otherwise, 13 is where everything else is
        int offset = GameInteractor::IsSaveLoaded() ? 16 : 13;
        std::string dungeonName = itemTrackerDungeonShortNames[item.data];
        ImGui::SetCursorScreenPos(
            ImVec2(p.x + (iconSize / 2) - (ImGui::CalcTextSize(dungeonName.c_str()).x / 2), p.y - (iconSize + offset)));
        ImGui::PushStyleColor(ImGuiCol_Text, dungeonColor);
        ImGui::Text("%s", dungeonName.c_str());
        ImGui::PopStyleColor();
    }

    if (itemId == ITEM_DUNGEON_MAP && (item.data == SCENE_DEKU_TREE || item.data == SCENE_DODONGOS_CAVERN ||
                                       item.data == SCENE_JABU_JABU || item.data == SCENE_ICE_CAVERN)) {
        ImVec2 p = ImGui::GetCursorScreenPos();
        std::string dungeonName = itemTrackerDungeonShortNames[item.data];
        ImGui::SetCursorScreenPos(
            ImVec2(p.x + (iconSize / 2) - (ImGui::CalcTextSize(dungeonName.c_str()).x / 2), p.y - (iconSize + 13)));
        ImGui::PushStyleColor(ImGuiCol_Text, dungeonColor);
        ImGui::Text("%s", dungeonName.c_str());
        ImGui::PopStyleColor();
    }
    ImGui::EndGroup();

    if (normalKeys.maximum && (itemId == ITEM_KEY_SMALL || itemId == ITEM_KEY_BOSS)) {
        if (ImGui::IsItemHovered()) ImGui::SetTooltip("Normal World - %s\n%s", normalKeys.dungeon,
                                                     SohUtils::GetItemName(item.id).c_str());
    } else Tooltip(SohUtils::GetItemName(item.id).c_str());
}

static const char* SongPortrait(int quest) {
    switch (quest) {
        case QUEST_SONG_LULLABY: return SohExtreme_GetSoulGuiIcon(RG_AP_NOTE_ZELDA);
        case QUEST_SONG_EPONA: return SohExtreme_GetSoulGuiIcon(RG_AP_NOTE_EPONA);
        case QUEST_SONG_SARIA: return SohExtreme_GetSoulGuiIcon(RG_AP_NOTE_SARIA);
        case QUEST_SONG_SUN: return SohExtreme_GetSoulGuiIcon(RG_AP_NOTE_SUN);
        case QUEST_SONG_TIME: return SohExtreme_GetSoulGuiIcon(RG_AP_NOTE_TIME);
        case QUEST_SONG_STORMS: return SohExtreme_GetSoulGuiIcon(RG_AP_NOTE_STORMS);
        case QUEST_SONG_MINUET: return SohExtreme_GetSoulGuiIcon(RG_AP_NOTE_MINUET);
        case QUEST_SONG_BOLERO: return SohExtreme_GetSoulGuiIcon(RG_AP_NOTE_BOLERO);
        case QUEST_SONG_SERENADE: return SohExtreme_GetSoulGuiIcon(RG_AP_NOTE_SERENADE);
        case QUEST_SONG_REQUIEM: return SohExtreme_GetSoulGuiIcon(RG_AP_NOTE_REQUIEM);
        case QUEST_SONG_NOCTURNE: return SohExtreme_GetSoulGuiIcon(RG_AP_NOTE_NOCTURNE);
        case QUEST_SONG_PRELUDE: return SohExtreme_GetSoulGuiIcon(RG_AP_NOTE_PRELUDE);
        default: return nullptr;
    }
}

static void DrawSongPortrait(const char* icon, float size, bool complete) {
    auto gui = std::dynamic_pointer_cast<Fast::Fast3dGui>(Ship::Context::GetRawInstance()->GetWindow()->GetGui());
    auto* dl = ImGui::GetWindowDrawList();
    const auto p = ImGui::GetCursorScreenPos();
    const auto texture = gui->GetTextureByName(icon);
    const ImVec2 end(p.x + size, p.y + size);
    dl->AddImage(texture, ImVec2(p.x, p.y + 1.5f), ImVec2(end.x, end.y + 1.5f),
                 ImVec2(0, 0), ImVec2(1, 1), IM_COL32(0, 0, 0, 170));
    dl->AddImage(texture, p, end, ImVec2(0, 0), ImVec2(1, 1),
                 complete ? IM_COL32_WHITE : IM_COL32(181, 194, 220, 150));
    ImGui::Dummy(ImVec2(size, size));
}

static void BeginSongProgressRow(int index, bool complete) {
    const float font = ImGui::GetFontSize();
    if (ImGui::GetContentRegionAvail().x > font * 13.0f) {
        DrawSongPortrait(SongPortrait(songItems[index].id), font * 2.45f, complete);
        ImGui::SameLine();
    }
    ImGui::BeginGroup();
}

static void DrawNoteButton(const char* button, bool owned, int index, int count) {
    const float gap = 2.0f;
    if (index) ImGui::SameLine(0.0f, gap);
    const float size = std::clamp((ImGui::GetContentRegionAvail().x - gap * (count - index - 1)) /
                                 (count - index), 9.0f, ImGui::GetFontSize() * 1.32f);
    const auto p = ImGui::GetCursorScreenPos();
    const ImVec2 c(p.x + size / 2, p.y + size / 2);
    const bool a = button[0] == 'A';
    auto* dl = ImGui::GetWindowDrawList();
    const ImU32 fill = a ? IM_COL32(77, 164, 254, 255) : IM_COL32(255, 206, 71, 255);
    const ImU32 ink = owned ? IM_COL32(12, 29, 50, 255) : IM_COL32(165, 179, 195, 255);
    dl->AddCircleFilled(c, size * .49f, IM_COL32(4, 10, 20, 240), 24);
    dl->AddCircleFilled(c, size * .435f, owned ? fill : IM_COL32(41, 53, 69, 255), 24);
    dl->AddCircle(c, size * .43f, owned ? IM_COL32(255, 255, 230, 200) : IM_COL32(105, 126, 145, 225), 24);
    const float r = size * .235f;
    if (a) {
        const float stroke = std::max(1.0f, size * .097f);
        const ImVec2 top(c.x, c.y - r);
        dl->AddLine(ImVec2(c.x - .8f * r, c.y + r), top, ink, stroke);
        dl->AddLine(top, ImVec2(c.x + .8f * r, c.y + r), ink, stroke);
        dl->AddLine(ImVec2(c.x - .55f * r, c.y + .35f * r), ImVec2(c.x + .55f * r, c.y + .35f * r), ink, stroke);
    } else {
        const float dx = button[1] == '<' ? -r : button[1] == '>' ? r : 0;
        const float dy = button[1] == '^' ? -r : button[1] == 'v' ? r : 0;
        dl->AddTriangleFilled(ImVec2(c.x + dx, c.y + dy),
            ImVec2(c.x - .7f * dx - dy, c.y - .7f * dy + dx),
            ImVec2(c.x - .7f * dx + dy, c.y - .7f * dy - dx), ink);
    }
    ImGui::Dummy(ImVec2(size, size));
    if (ImGui::IsItemHovered())
        ImGui::SetTooltip("Note %d of %d   %s   %s", index + 1, count, button, owned ? "Collected" : "Missing");
}

void DrawSong(ItemTrackerItem item) {
    auto gui = std::dynamic_pointer_cast<Fast::Fast3dGui>(Ship::Context::GetRawInstance()->GetWindow()->GetGui());
    assert(item.kind == ITEM_KIND_QUEST);
    float iconSize = static_cast<float>(CVarGetInteger(CVAR_TRACKER_ITEM("IconSize"), 36));
    ImVec2 p = ImGui::GetCursorScreenPos();
    bool hasSong = HasSong(item);
    if (Archipelago_IsCurrentSaveActive()) {
        if (const auto* icon = SongPortrait(item.id)) {
            DrawSongPortrait(icon, iconSize, hasSong && IsValidSaveFile());
            Tooltip(SohUtils::GetQuestItemName(item.id).c_str());
            return;
        }
    }
    ImGui::SetCursorScreenPos(ImVec2(p.x + 6, p.y));
    ImGui::Image(gui->GetTextureByName(hasSong && IsValidSaveFile() ? item.iconName : item.fadedIconName),
                 ImVec2(iconSize / 1.5f, iconSize), ImVec2(0, 0), ImVec2(1, 1));
    Tooltip(SohUtils::GetQuestItemName(item.id).c_str());
}

void DrawNotes(bool resizeable = false) {
    ImGui::BeginGroup();
    float iconSize = static_cast<float>(CVarGetInteger(CVAR_TRACKER_ITEM("IconSize"), 36));
    int iconSpacing = CVarGetInteger(CVAR_TRACKER_ITEM("IconSpacing"), 12);

    struct ItemTrackerNotes {
        static int TrackerNotesResizeCallback(ImGuiInputTextCallbackData* data) {
            if (data->EventFlag == ImGuiInputTextFlags_CallbackResize) {
                ImVector<char>* itemTrackerNotes = (ImVector<char>*)data->UserData;
                IM_ASSERT(itemTrackerNotes->begin() == data->Buf);
                itemTrackerNotes->resize(
                    data->BufSize); // NB: On resizing calls, generally data->BufSize == data->BufTextLen + 1
                data->Buf = itemTrackerNotes->begin();
            }
            return 0;
        }
        static bool TrackerNotesInputTextMultiline(const char* label, ImVector<char>* itemTrackerNotes,
                                                   const ImVec2& size = ImVec2(0, 0), ImGuiInputTextFlags flags = 0) {
            IM_ASSERT((flags & ImGuiInputTextFlags_CallbackResize) == 0);
            return ImGui::InputTextMultiline(label, itemTrackerNotes->begin(), (size_t)itemTrackerNotes->size(), size,
                                             flags | ImGuiInputTextFlags_CallbackResize,
                                             ItemTrackerNotes::TrackerNotesResizeCallback, (void*)itemTrackerNotes);
        }
    };
    ImVec2 size = resizeable ? ImVec2(-FLT_MIN, ImGui::GetContentRegionAvail().y)
                             : ImVec2(((iconSize + iconSpacing) * 6) - 8.0f, 200.0f);
    if (GameInteractor::IsSaveLoaded()) {
        if (ItemTrackerNotes::TrackerNotesInputTextMultiline("##ItemTrackerNotes", &itemTrackerNotes, size,
                                                             ImGuiInputTextFlags_AllowTabInput)) {
            notesNeedSave = true;
            notesIdleFrames = 0;
        }
        if ((ImGui::IsItemDeactivatedAfterEdit() || (notesNeedSave && notesIdleFrames > notesMaxIdleFrames)) &&
            IsValidSaveFile()) {
            notesNeedSave = false;
            SaveManager::Instance->SaveSection(gSaveContext.fileNum, itemTrackerSectionId, true);
        }
    }
    ImGui::EndGroup();
}

void DrawTotalChecks() {
    uint16_t totalChecks = CheckTracker::GetTotalChecks();
    uint16_t totalChecksGotten = CheckTracker::GetTotalChecksGotten();

    ImGui::BeginGroup();
    if (CVarGetInteger(CVAR_TRACKER_ITEM("WindowType"), TRACKER_WINDOW_FLOATING) == TRACKER_WINDOW_FLOATING) {
        ImGui::SetWindowFontScale(2.5);
    } else {
        ImGui::SetWindowFontScale(1);
    }
    ImGui::Text("Checks: %d/%d", totalChecksGotten, totalChecks);
    ImGui::EndGroup();
}

// Windowing stuff
static void BeginFloatingWindows(const std::string& UniqueName, ImGuiWindowFlags flags = 0) {
    if (flags == 0) {
        flags = ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoFocusOnAppearing | ImGuiWindowFlags_NoResize;
    }
    if (presetLoaded && presetPos.contains(UniqueName)) {
        ImGui::SetNextWindowSize(presetSize[UniqueName]);
        ImGui::SetNextWindowPos(presetPos[UniqueName]);
        presetSize.erase(UniqueName);
        presetPos.erase(UniqueName);
    }
    Trackers::BeginFloatWindows(
        UniqueName, nullptr, CVarGetColor(CVAR_TRACKER_ITEM("BgColor.Value"), { 0, 0, 0, 0 }),
        static_cast<TrackerWindowType>(CVarGetInteger(CVAR_TRACKER_ITEM("WindowType"), TRACKER_WINDOW_FLOATING)),
        CVarGetInteger(CVAR_TRACKER_ITEM("Draggable"), 0), flags);
}

/**
 * DrawItemsInRows
 * Takes in a vector of ItemTrackerItem and draws them in rows of N items
 */
void DrawItemsInRows(std::vector<ItemTrackerItem> items, int columns = 6) {
    float iconSize = static_cast<float>(CVarGetInteger(CVAR_TRACKER_ITEM("IconSize"), 36));
    int iconSpacing = CVarGetInteger(CVAR_TRACKER_ITEM("IconSpacing"), 12);
    int topPadding =
        (CVarGetInteger(CVAR_TRACKER_ITEM("WindowType"), TRACKER_WINDOW_FLOATING) == TRACKER_WINDOW_WINDOW) ? 20 : 0;

    float rowExtraWidth = 0.0f;
    for (size_t i = 0; i < items.size(); i++) {
        size_t row = i / columns;
        size_t column = i % columns;
        if (column == 0) {
            rowExtraWidth = 0.0f;
        }
        ImGui::SetCursorPos(
            ImVec2(column * (iconSize + iconSpacing) + 8.0f + rowExtraWidth,
                   (row * (iconSize + iconSpacing)) + 8.0f + topPadding));
        items[i].drawFunc(items[i]);
        if (items[i].kind == ITEM_KIND_RG && items[i].id == RG_TRIFORCE_PIECE) {
            // Reserve the full count width for auto-sizing and for any icons
            // following the Triforce on this row (such as the fishing pole).
            rowExtraWidth += std::max(0.0f, ImGui::GetItemRectSize().x - iconSize - std::min(0, iconSpacing));
        }
    }
}

/**
 * DrawItemsInACircle
 * Takes in a vector of ItemTrackerItem and draws them evenly spread across a circle
 */
void DrawItemsInACircle(std::vector<ItemTrackerItem> items) {
    int iconSize = CVarGetInteger(CVAR_TRACKER_ITEM("IconSize"), 36);
    int iconSpacing = CVarGetInteger(CVAR_TRACKER_ITEM("IconSpacing"), 12);

    ImVec2 max = ImGui::GetWindowContentRegionMax();
    float radius = (iconSize + iconSpacing) * 2.0f;

    for (size_t i = 0; i < items.size(); i++) {
        float angle = static_cast<float>(i) / items.size() * 2.0f * M_PIf;
        float x = (radius / 2.0f) * cos(angle) + max.x / 2.0f;
        float y = (radius / 2.0f) * sin(angle) + max.y / 2.0f;
        ImGui::SetCursorPos(ImVec2(x - (CVarGetInteger(CVAR_TRACKER_ITEM("IconSize"), 36) - 8) / 2.0f, y + 4));
        items[i].drawFunc(items[i]);
    }
}

/**
 * GetDungeonItemsVector
 * Loops over dungeons and creates vectors of items in the correct order
 * to then call DrawItemsInRows
 */
std::vector<ItemTrackerItem> GetDungeonItemsVector(std::vector<ItemTrackerDungeon> dungeons, size_t columns = 6) {
    std::vector<ItemTrackerItem> dungeonItems = {};

    size_t rowCount = 0;
    for (size_t i = 0; i < dungeons.size(); i++) {
        if (dungeons[i].items.size() > rowCount)
            rowCount = static_cast<int32_t>(dungeons[i].items.size());
    }

    for (size_t i = 0; i < rowCount; i++) {
        for (size_t j = 0; j < MIN(dungeons.size(), columns); j++) {
            if (dungeons[j].items.size() > i) {
                switch (dungeons[j].items[i]) {
                    case ITEM_KEY_SMALL:
                        dungeonItems.push_back(ITEM_TRACKER_ITEM(ITEM_KEY_SMALL, "", dungeons[j].id, DrawDungeonItem));
                        break;
                    case ITEM_KEY_BOSS:
                        // Swap Ganon's Castle boss key to the right scene ID manually
                        if (dungeons[j].id == SCENE_INSIDE_GANONS_CASTLE) {
                            dungeonItems.push_back(
                                ITEM_TRACKER_ITEM(ITEM_KEY_BOSS, "", SCENE_GANONS_TOWER, DrawDungeonItem));
                        } else {
                            dungeonItems.push_back(
                                ITEM_TRACKER_ITEM(ITEM_KEY_BOSS, "", dungeons[j].id, DrawDungeonItem));
                        }
                        break;
                    case ITEM_DUNGEON_MAP:
                        dungeonItems.push_back(
                            ITEM_TRACKER_ITEM(ITEM_DUNGEON_MAP, "", dungeons[j].id, DrawDungeonItem));
                        break;
                    case ITEM_COMPASS:
                        dungeonItems.push_back(ITEM_TRACKER_ITEM(ITEM_COMPASS, "", dungeons[j].id, DrawDungeonItem));
                        break;
                }
            } else {
                dungeonItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
            }
        }
    }

    if (dungeons.size() > columns) {
        std::vector<ItemTrackerItem> nextDungeonItems =
            GetDungeonItemsVector(std::vector<ItemTrackerDungeon>(dungeons.begin() + columns, dungeons.end()), columns);
        dungeonItems.insert(dungeonItems.end(), nextDungeonItems.begin(), nextDungeonItems.end());
    }

    return dungeonItems;
}
/* ****************************************************** */

// Don't render when setting disabled
static int32_t GetGatedSectionDisplay(const char* cvar, bool inPool) {
    return inPool ? CVarGetInteger(cvar, SECTION_DISPLAY_HIDDEN) : SECTION_DISPLAY_HIDDEN;
}

static int32_t GregDisplay() {
    return GetGatedSectionDisplay(CVAR_TRACKER_ITEM("DisplayType.Greg"), IS_RANDO);
}

static int32_t TriforcePiecesDisplay() {
    return GetGatedSectionDisplay(CVAR_TRACKER_ITEM("DisplayType.TriforcePieces"),
                                  IS_RANDO && RAND_GET_OPTION(RSK_TRIFORCE_HUNT_PIECES_TOTAL));
}

static int32_t BeanSoulsDisplay() {
    return GetGatedSectionDisplay(CVAR_TRACKER_ITEM("DisplayType.BeanSouls"),
                                  IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_BEAN_SOULS));
}

static int32_t BossSoulsDisplay() {
    return GetGatedSectionDisplay(CVAR_TRACKER_ITEM("DisplayType.BossSouls"),
                                  IS_RANDO && (RAND_GET_OPTION(RSK_SHUFFLE_BOSS_SOULS) ||
                                               RAND_GET_OPTION(RSK_GANONS_SOUL).IsNot(RO_GANONS_SOUL_STARTWITH)));
}

static int32_t MegaSoulsDisplay() {
    const bool anyMegaSoul =
        IS_RANDO && (RAND_GET_OPTION(RSK_SHUFFLE_ENEMY_SOUL).Is(1) || RAND_GET_OPTION(RSK_SHUFFLE_NPC_SOUL) ||
                     RAND_GET_OPTION(RSK_SHUFFLE_ANIMAL_SOUL).Is(1) || RAND_GET_OPTION(RSK_SHUFFLE_POT_SOUL) ||
                     RAND_GET_OPTION(RSK_SHUFFLE_CRATE_SOUL) || RAND_GET_OPTION(RSK_SHUFFLE_GRASS_SOUL) || RAND_GET_OPTION(RSK_SHUFFLE_BUSH_SOUL) ||
                     RAND_GET_OPTION(RSK_SHUFFLE_ROCK_SOUL) || RAND_GET_OPTION(RSK_SHUFFLE_BOULDER_SOUL) || RAND_GET_OPTION(RSK_SHUFFLE_TREE_SOUL) ||
                     RAND_GET_OPTION(RSK_SHUFFLE_BEEHIVE_SOUL) || RAND_GET_OPTION(RSK_SHUFFLE_SIGN_SOUL) ||
                     RAND_GET_OPTION(RSK_SHUFFLE_SKULLTULA_SOUL) || RAND_GET_OPTION(RSK_SHUFFLE_BUSINESS_SCRUB_SOUL) ||
                     RAND_GET_OPTION(RSK_SHUFFLE_SHOVEL));
    return GetGatedSectionDisplay(CVAR_TRACKER_ITEM("DisplayType.MegaSouls"), anyMegaSoul);
}

static int32_t AnimalSoulsDisplay() {
    return GetGatedSectionDisplay(CVAR_TRACKER_ITEM("DisplayType.AnimalSouls"),
                                  IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_ANIMAL_SOUL).Is(2));
}

static int32_t EnemySoulsDisplay() {
    return GetGatedSectionDisplay(CVAR_TRACKER_ITEM("DisplayType.EnemySouls"),
                                  IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_ENEMY_SOUL).Is(2));
}

static int32_t JabberNutsDisplay() {
    return GetGatedSectionDisplay(CVAR_TRACKER_ITEM("DisplayType.JabberNuts"),
                                  IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_SPEAK));
}

static int32_t OcarinaButtonsDisplay() {
    return GetGatedSectionDisplay(CVAR_TRACKER_ITEM("DisplayType.OcarinaButtons"),
                                  IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_OCARINA_BUTTONS));
}

static int32_t OverworldKeysDisplay() {
    return GetGatedSectionDisplay(CVAR_TRACKER_ITEM("DisplayType.OverworldKeys"),
                                  IS_RANDO && RAND_GET_OPTION(RSK_LOCK_OVERWORLD_DOORS));
}

static int32_t SilverRupeesDisplay() {
    return GetGatedSectionDisplay(CVAR_TRACKER_ITEM("DisplayType.SilverRupees"),
                                  IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_SILVER).IsNot(RO_SHUFFLE_SILVER_OFF));
}

static int32_t FishingPoleDisplay() {
    return GetGatedSectionDisplay(CVAR_TRACKER_ITEM("DisplayType.FishingPole"),
                                  IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_FISHING_POLE));
}

void RefreshItemTrackerMainWindow() {
    shouldUpdateVectors = true;
}

static int32_t AbilitiesDisplay() {
    return IS_RANDO ? CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Abilities"), SECTION_DISPLAY_MAIN_WINDOW)
                    : SECTION_DISPLAY_HIDDEN;
}

static std::vector<ItemTrackerItem> abilityItems;

static void UpdateAbilityItems() {
    abilityItems.clear();
    if (AbilitiesDisplay() == SECTION_DISPLAY_HIDDEN) return;
    const auto append = [](const std::vector<ItemTrackerItem>& items) {
        abilityItems.insert(abilityItems.end(), items.begin(), items.end());
    };
    if (RAND_GET_OPTION(RSK_ROCS_FEATHER)) append(rocsFeather);
    if (RAND_GET_OPTION(RSK_SHUFFLE_SWIM)) append(swimItems);
    if (RAND_GET_OPTION(RSK_SHUFFLE_GRAB)) append(grabItems);
    if (RAND_GET_OPTION(RSK_SHUFFLE_CLIMB)) append(climbItems);
    if (RAND_GET_OPTION(RSK_SHUFFLE_CRAWL)) append(crawlItems);
    const bool ap = Archipelago_IsCurrentSaveFile();
    if (ap && CVarGetInteger(CVAR_RANDOMIZER_SETTING("ShuffleAdultLinkAbilityToCrawl"), 0)) {
        abilityItems.push_back({ RAND_INF_CAN_ADULT_CRAWL, ITEM_KIND_SPECIAL, "ADULT", "RG_CRAWL",
                                 "RG_CRAWL_Faded", 0, DrawItem });
    }
    if (RAND_GET_OPTION(RSK_SHUFFLE_OPEN_CHEST)) append(openChestItems);
    if (RAND_GET_OPTION(RSK_SHUFFLE_ROLL)) append(rollItems);
    // Reserve the icon before the first receipt, so the grid stays in place.
    if ((ap && CVarGetInteger(CVAR_RANDOMIZER_SETTING("ShuffleCrossAgeEquipment"), 0)) ||
        Flags_GetRandomizerInf(RAND_INF_CHILD_CAN_USE_ADULT_ITEMS) ||
        Flags_GetRandomizerInf(RAND_INF_ADULT_CAN_USE_CHILD_ITEMS)) {
        abilityItems.insert(abilityItems.end(), crossAgeItems.begin(), crossAgeItems.end());
    }
    if (RAND_GET_OPTION(RSK_SHUFFLE_FLOW_OF_TIME)) append(flowOfTimeItems);
}

void UpdateVectors() {
    if (!shouldUpdateVectors) {
        return;
    }

    dungeonRewards.clear();
    dungeonRewards.insert(dungeonRewards.end(), dungeonRewardStones.begin(), dungeonRewardStones.end());
    dungeonRewards.insert(dungeonRewards.end(), dungeonRewardMedallions.begin(), dungeonRewardMedallions.end());

    dungeonItems.clear();
    if (CVarGetInteger(CVAR_TRACKER_ITEM("DungeonItems.Layout"), 1) &&
        CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.DungeonItems"), SECTION_DISPLAY_HIDDEN) ==
            SECTION_DISPLAY_SEPARATE) {
        if (CVarGetInteger(CVAR_TRACKER_ITEM("DungeonItems.DisplayMaps"), 1)) {
            dungeonItems = GetDungeonItemsVector(itemTrackerDungeonsWithMapsHorizontal, 12);
            // Manually adding Thieves Hideout to an open spot so we don't get an additional row for one item
            dungeonItems[23] = ITEM_TRACKER_ITEM(ITEM_KEY_SMALL, "", SCENE_THIEVES_HIDEOUT, DrawDungeonItem);
        } else {
            // Manually adding Thieves Hideout to an open spot so we don't get an additional row for one item
            dungeonItems = GetDungeonItemsVector(itemTrackerDungeonsHorizontal, 8);
            dungeonItems[15] = ITEM_TRACKER_ITEM(ITEM_KEY_SMALL, "", SCENE_THIEVES_HIDEOUT, DrawDungeonItem);
        }
    } else {
        if (CVarGetInteger(CVAR_TRACKER_ITEM("DungeonItems.DisplayMaps"), 1)) {
            dungeonItems = GetDungeonItemsVector(itemTrackerDungeonsWithMapsCompact);
            // Manually adding Thieves Hideout to an open spot so we don't get an additional row for one item
            dungeonItems[35] = ITEM_TRACKER_ITEM(ITEM_KEY_SMALL, "", SCENE_THIEVES_HIDEOUT, DrawDungeonItem);
        } else {
            dungeonItems = GetDungeonItemsVector(itemTrackerDungeonsCompact);
        }
    }

    mainWindowItems.clear();
    if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Inventory"), SECTION_DISPLAY_MAIN_WINDOW) ==
        SECTION_DISPLAY_MAIN_WINDOW) {
        mainWindowItems.insert(mainWindowItems.end(), inventoryItems.begin(), inventoryItems.end());
    }
    if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Equipment"), SECTION_DISPLAY_MAIN_WINDOW) ==
        SECTION_DISPLAY_MAIN_WINDOW) {
        mainWindowItems.insert(mainWindowItems.end(), equipmentItems.begin(), equipmentItems.end());
    }
    if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Misc"), SECTION_DISPLAY_MAIN_WINDOW) ==
        SECTION_DISPLAY_MAIN_WINDOW) {
        mainWindowItems.insert(mainWindowItems.end(), miscItems.begin(), miscItems.end());
    }
    if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.DungeonRewards"), SECTION_DISPLAY_MAIN_WINDOW) ==
        SECTION_DISPLAY_MAIN_WINDOW) {
        mainWindowItems.insert(mainWindowItems.end(), dungeonRewardStones.begin(), dungeonRewardStones.end());
        mainWindowItems.insert(mainWindowItems.end(), dungeonRewardMedallions.begin(), dungeonRewardMedallions.end());
    }
    if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Songs"), SECTION_DISPLAY_MAIN_WINDOW) ==
        SECTION_DISPLAY_MAIN_WINDOW) {
        if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Misc"), SECTION_DISPLAY_MAIN_WINDOW) ==
                SECTION_DISPLAY_MAIN_WINDOW &&
            CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.DungeonRewards"), SECTION_DISPLAY_MAIN_WINDOW) !=
                SECTION_DISPLAY_MAIN_WINDOW) {
            mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
            mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
            mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
        }
        mainWindowItems.insert(mainWindowItems.end(), songItems.begin(), songItems.end());
    }
    if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.DungeonItems"), SECTION_DISPLAY_HIDDEN) ==
        SECTION_DISPLAY_MAIN_WINDOW) {
        mainWindowItems.insert(mainWindowItems.end(), dungeonItems.begin(), dungeonItems.end());
    }
    UpdateAbilityItems();
    if (AbilitiesDisplay() == SECTION_DISPLAY_MAIN_WINDOW)
        mainWindowItems.insert(mainWindowItems.end(), abilityItems.begin(), abilityItems.end());

    // if we're adding greg to the misc window,
    // and misc isn't on the main window,
    // and it doesn't already have greg, add him
    if (GregDisplay() == SECTION_DISPLAY_EXTENDED_MISC_WINDOW &&
        CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Misc"), SECTION_DISPLAY_MAIN_WINDOW) !=
            SECTION_DISPLAY_MAIN_WINDOW) {
        if (std::none_of(miscItems.begin(), miscItems.end(), [](ItemTrackerItem item) {
                return item.kind == ITEM_KIND_ITEM && item.id == ITEM_RUPEE_GREEN;
            }))
            miscItems.insert(miscItems.end(), gregItems.begin(), gregItems.end());
    } else {
        miscItems.erase(std::remove_if(miscItems.begin(), miscItems.end(),
                                       [](ItemTrackerItem i) { return i.id == ITEM_RUPEE_GREEN; }),
                        miscItems.end());
    }

    bool newRowAdded = false;
    // if we're adding greg to the main window
    if (GregDisplay() == SECTION_DISPLAY_EXTENDED_MAIN_WINDOW) {
        if (!newRowAdded) {
            // insert empty items until we're on a new row for greg
            while (mainWindowItems.size() % 6) {
                mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
            }
            newRowAdded = true;
        }

        // add greg
        mainWindowItems.insert(mainWindowItems.end(), gregItems.begin(), gregItems.end());
    }

    // If we're adding triforce pieces to the main window
    if (TriforcePiecesDisplay() == SECTION_DISPLAY_MAIN_WINDOW) {
        // If Greg isn't on the main window, add empty items to place the triforce pieces on a new row.
        if (!newRowAdded) {
            while (mainWindowItems.size() % 6) {
                mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
            }
            newRowAdded = true;
        }

        // Add triforce pieces
        mainWindowItems.insert(mainWindowItems.end(), triforcePieces.begin(), triforcePieces.end());
    }

    // if misc is separate and fishing pole isn't added, add fishing pole to misc
    if (FishingPoleDisplay() == SECTION_DISPLAY_EXTENDED_MISC_WINDOW &&
        CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Misc"), SECTION_DISPLAY_MAIN_WINDOW) !=
            SECTION_DISPLAY_MAIN_WINDOW) {
        if (std::none_of(miscItems.begin(), miscItems.end(), [](ItemTrackerItem item) {
                return item.kind == ITEM_KIND_ITEM && item.id == ITEM_FISHING_POLE;
            }))
            miscItems.insert(miscItems.end(), fishingPoleItems.begin(), fishingPoleItems.end());
    } else {
        miscItems.erase(std::remove_if(miscItems.begin(), miscItems.end(),
                                       [](ItemTrackerItem i) { return i.id == ITEM_FISHING_POLE; }),
                        miscItems.end());
    }
    // add fishing pole to main window
    if (FishingPoleDisplay() == SECTION_DISPLAY_EXTENDED_MAIN_WINDOW) {
        if (!newRowAdded) {
            while (mainWindowItems.size() % 6) {
                mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
            }
            newRowAdded = true;
        }

        mainWindowItems.insert(mainWindowItems.end(), fishingPoleItems.begin(), fishingPoleItems.end());
    }

    // If we're adding bean souls to the main window...
    if (BeanSoulsDisplay() == SECTION_DISPLAY_MAIN_WINDOW) {
        //...add empty items on the main window to get the souls on their own row. (Too many to sit with Greg/Triforce
        // pieces)
        while (mainWindowItems.size() % 6) {
            mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
        }

        // Add bean souls
        mainWindowItems.insert(mainWindowItems.end(), beanSoulItems.begin(), beanSoulItems.end());
    }

    // If we're adding boss souls to the main window...
    if (BossSoulsDisplay() == SECTION_DISPLAY_MAIN_WINDOW) {
        //...add empty items on the main window to get the souls on their own row
        // (Too many to sit with Greg/Triforce pieces)
        while (mainWindowItems.size() % 6) {
            mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
        }

        // Add boss souls
        TrackBossSouls(&mainWindowItems);
    }

    // If we're adding Mega category souls to the main window...
    if (MegaSoulsDisplay() == SECTION_DISPLAY_MAIN_WINDOW) {
        while (mainWindowItems.size() % 6) {
            mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
        }
        TrackMegaSouls(&mainWindowItems);
    }

    if (AnimalSoulsDisplay() == SECTION_DISPLAY_MAIN_WINDOW) {
        while (mainWindowItems.size() % 6) {
            mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
        }
        TrackAnimalSouls(&mainWindowItems);
    }

    if (EnemySoulsDisplay() == SECTION_DISPLAY_MAIN_WINDOW) {
        while (mainWindowItems.size() % 6) {
            mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
        }
        TrackEnemySouls(&mainWindowItems);
    }

    // If we're adding jabbernuts to the main window...
    if (JabberNutsDisplay() == SECTION_DISPLAY_MAIN_WINDOW) {
        // there are 6 jabbernuts, perfect for a row
        while (mainWindowItems.size() % 6) {
            mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
        }

        // Add jabbernuts
        mainWindowItems.insert(mainWindowItems.end(), jabbernutItems.begin(), jabbernutItems.end());
    }

    // If we're adding ocarina buttons to the main window...
    if (OcarinaButtonsDisplay() == SECTION_DISPLAY_MAIN_WINDOW) {
        //...add empty items on the main window to get the buttons on their own row.
        // (Too many to sit with Greg/Triforce pieces/boss souls)
        while (mainWindowItems.size() % 6) {
            mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
        }

        // Add ocarina buttons
        mainWindowItems.insert(mainWindowItems.end(), ocarinaButtonItems.begin(), ocarinaButtonItems.end());
    }

    // If we're adding overworld keys to the main window...
    if (OverworldKeysDisplay() == SECTION_DISPLAY_MAIN_WINDOW) {
        //...add empty items on the main window to get the keys on their own row.
        // (Too many to sit with Greg/Triforce pieces/boss souls/ocarina buttons)
        while (mainWindowItems.size() % 6) {
            mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
        }

        // Add overworld keys
        mainWindowItems.insert(mainWindowItems.end(), overworldKeyItems.begin(), overworldKeyItems.end());
    }

    // If we're adding silver rupees to the main window...
    if (SilverRupeesDisplay() == SECTION_DISPLAY_MAIN_WINDOW) {
        while (mainWindowItems.size() % 6) {
            mainWindowItems.push_back(ITEM_TRACKER_ITEM(ITEM_NONE, "", 0, DrawItem));
        }
        TrackSilverRupees(&mainWindowItems);
    }

    shouldUpdateVectors = false;
}

void ItemTrackerInitFile(bool isDebug) {
    itemTrackerNotes.clear();
    itemTrackerNotes.push_back(0);
}

void ItemTrackerSaveFile(SaveContext* saveContext, int sectionID, bool fullSave) {
    SaveManager::Instance->SaveData("personalNotes",
                                    std::string(std::begin(itemTrackerNotes), std::end(itemTrackerNotes)).c_str());
}

void ItemTrackerLoadFile() {
    std::string initialTrackerNotes = "";
    SaveManager::Instance->LoadData("personalNotes", initialTrackerNotes);
    itemTrackerNotes.resize(static_cast<int>(initialTrackerNotes.length() + 1));
    if (initialTrackerNotes != "") {
        SohUtils::CopyStringToCharArray(itemTrackerNotes.Data, initialTrackerNotes.c_str(), itemTrackerNotes.size());
    } else {
        itemTrackerNotes.push_back(0);
    }
}

void ItemTrackerWindow::Draw() {
    if (!IsVisible()) {
        return;
    }
    ImGui::PushFont(OTRGlobals::Instance->fontMono);
    DrawElement();
    // Sync up the IsVisible flag if it was changed by ImGui
    SyncVisibilityConsoleVariable();
    ImGui::PopFont();
}

static uint16_t SongNoteTrackingMask() {
    if (!IS_RANDO) {
        return 0;
    }

    const bool notesEnabled = RAND_GET_OPTION(RSK_SONG_NOTE_SHUFFLE).Get() != 0;
    if (Archipelago_IsCurrentSaveFile()) {
        // The slot owns its selected songs, including an explicitly empty set.
        // Old AP slots without this key used every song when notes were enabled.
        return static_cast<uint16_t>(CVarGetInteger(CVAR_RANDOMIZER_SETTING("SongNoteSongMask"),
                                                   notesEnabled ? 0x0FFF : 0)) & 0x0FFF;
    }

    if (notesEnabled) {
        return 0x0FFF;
    }

    // Preserve native/legacy save behavior independently of AP-only CVars.
    for (int i = 0; i < 74; ++i) {
        if (Flags_GetRandomizerInf(static_cast<RandomizerInf>(
                static_cast<int>(RAND_INF_SONG_NOTE_0) + i))) {
            return 0x0FFF;
        }
    }

    return 0;
}

static bool SongNoteTrackingActive() {
    return SongNoteTrackingMask() != 0;
}

static void DrawSongNoteProgress() {
    const uint16_t songMask = SongNoteTrackingMask();
    if (songMask == 0) {
        return;
    }

    struct SongNoteRow {
        const char* name;
        int count;
        const char* sequence[8];
    };

    static constexpr SongNoteRow songs[] = {
        { "Zelda's Lullaby", 6, { "C<", "C^", "C>", "C<", "C^", "C>" } },
        { "Epona's Song", 6, { "C^", "C<", "C>", "C^", "C<", "C>" } },
        { "Saria's Song", 6, { "Cv", "C>", "C<", "Cv", "C>", "C<" } },
        { "Sun's Song", 6, { "C>", "Cv", "C^", "C>", "Cv", "C^" } },
        { "Song of Time", 6, { "C>", "A", "Cv", "C>", "A", "Cv" } },
        { "Song of Storms", 6, { "A", "Cv", "C^", "A", "Cv", "C^" } },
        { "Minuet of Forest", 6, { "A", "C^", "C<", "C>", "C<", "C>" } },
        { "Bolero of Fire", 8, { "Cv", "A", "Cv", "A", "C>", "Cv", "C>", "Cv" } },
        { "Serenade of Water", 5, { "A", "Cv", "C>", "C>", "C<" } },
        { "Requiem of Spirit", 6, { "A", "Cv", "A", "C>", "Cv", "A" } },
        { "Nocturne of Shadow", 7, { "C<", "C>", "C>", "A", "C<", "C>", "Cv" } },
        { "Prelude of Light", 6, { "C^", "C>", "C^", "C>", "C<", "C^" } },
    };

    const bool reversed = Archipelago_InDarkWorld() && CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkWorldInventory"), 0);
    ImGui::SeparatorText(reversed ? "Dark World Song Notes" : "Song Notes");

    int offset = 0;
    int songIndex = 0;
    int totalHave = 0;
    int totalRequired = 0;

    for (const auto& song : songs) {
        const bool selected = (songMask & (1u << songIndex)) != 0;
        ++songIndex;
        if (!selected) {
            // Receipt/save IDs stay in their original 74-note layout. A hidden
            // row must still advance past its flags before the next song.
            offset += song.count;
            continue;
        }
        totalRequired += song.count;
        int haveCount = 0;
        for (int i = 0; i < song.count; ++i) {
            if (Flags_GetRandomizerInf(static_cast<RandomizerInf>(
                    static_cast<int>(RAND_INF_SONG_NOTE_0) + offset + i))) {
                ++haveCount;
            }
        }
        totalHave += haveCount;

        BeginSongProgressRow(songIndex - 1, haveCount == song.count);
        ImGui::Text("%s  %d/%d", song.name, haveCount, song.count);

        for (int i = 0; i < song.count; ++i) {
            const bool have = Flags_GetRandomizerInf(static_cast<RandomizerInf>(
                static_cast<int>(RAND_INF_SONG_NOTE_0) + offset + i));

            DrawNoteButton(song.sequence[reversed ? song.count - 1 - i : i], have, i, song.count);
        }
        ImGui::EndGroup();

        offset += song.count;
    }

    ImGui::Separator();
    ImGui::Text("Total Song Notes: %d / %d", totalHave, totalRequired);
}

static void DrawEffectHeader(const char* title, int received, int total) {
    ImGui::SeparatorText(title);
    ImGui::Text("%d / %d received", received, total);
    const float width = ImGui::GetFontSize() * 16.0f;
    const auto p = ImGui::GetCursorScreenPos();
    const float h = std::max(3.0f, ImGui::GetFontSize() * .22f);
    auto* dl = ImGui::GetWindowDrawList();
    dl->AddRectFilled(p, { p.x + width, p.y + h }, IM_COL32(52, 69, 89, 230), h * .5f);
    if (received > 0)
        dl->AddRectFilled(p, { p.x + width * received / total, p.y + h }, IM_COL32(91, 219, 178, 255), h * .5f);
    ImGui::Dummy({ width, h });
}

static void DrawSwitchGroup(const char* title, const std::vector<ArchipelagoClient::TrackerEffect>& flags) {
    if (flags.empty()) return;
    const auto& client = ArchipelagoClient::GetInstance();
    const auto owned = [&](const auto& item) { return client.HasReceivedEffect(item.id); };
    DrawEffectHeader(title, static_cast<int>(std::count_if(flags.begin(), flags.end(), owned)),
                     static_cast<int>(flags.size()));
    const float font = ImGui::GetFontSize();
    const float gap = font * .18f;
    const float width = std::max(font * 1.75f, ImGui::CalcTextSize("00").x + font * .55f);
    const float height = font * 1.3f;
    auto* dl = ImGui::GetWindowDrawList();
    for (auto first = flags.begin(); first != flags.end();) {
        const auto end = std::find_if(first, flags.end(), [&](const auto& next) {
            return std::strcmp(next.area, first->area) != 0;
        });
        ReceiptIcon(APArt::Icon::Switch, font * 1.25f, std::any_of(first, end, owned),
                    std::strncmp(title, "Dark World", 10) == 0);
        ImGui::SameLine();
        ImGui::Text("%s  %d/%d", first->area, static_cast<int>(std::count_if(first, end, owned)),
                    static_cast<int>(end - first));
        for (auto it = first; it != end; ++it) {
            if ((it - first) % 9 != 0) ImGui::SameLine(0.0f, gap);
            const bool have = owned(*it);
            const ImVec2 p = ImGui::GetCursorScreenPos();
            const ImVec2 corner(p.x + width, p.y + height);
            char number[12];
            std::snprintf(number, sizeof(number), "%02d", it->flag);
            const auto size = ImGui::CalcTextSize(number);
            const float rounding = font * .22f;
            dl->AddRectFilled(p, corner, have ? IM_COL32(105, 234, 190, 255) : IM_COL32(12, 23, 39, 220), rounding);
            if (!have) dl->AddRect(p, corner, IM_COL32(116, 140, 164, 200), rounding);
            dl->AddText({ p.x + (width - size.x) * .5f, p.y + (height - size.y) * .5f },
                        have ? IM_COL32(5, 33, 42, 255) : IM_COL32(191, 205, 218, 255), number);
            ImGui::Dummy({ width, height });
            if (ImGui::IsItemHovered()) {
                ImGui::SetTooltip("%s\n%s", it->label, have ? "Received" : "Missing");
            }
        }
        first = end;
    }
}

static bool HasRegionalSouls() {
    if (!Archipelago_IsCurrentSaveFile() || !IS_RANDO) return false;
    return RAND_GET_OPTION(RSK_SHUFFLE_NPC_SOUL).Get() >= 2 ||
           RAND_GET_OPTION(RSK_SHUFFLE_POT_SOUL).Get() >= 2 ||
           RAND_GET_OPTION(RSK_SHUFFLE_ROCK_SOUL).Get() >= 2 ||
           RAND_GET_OPTION(RSK_SHUFFLE_BOULDER_SOUL).Get() >= 2 ||
           RAND_GET_OPTION(RSK_SHUFFLE_GRASS_SOUL).Is(2) || RAND_GET_OPTION(RSK_SHUFFLE_GRASS_SOUL).Is(4);
}

static void DrawRegionalSouls() {
    static const char* const codes[] = {
        "KF","LW","SFM","HF","LH","GV","GF","HW","DC","MK","HC","KAK","GY","DMT","GC","DMC",
        "ZR","ZD","ZF","LLR","DT","DCV","JJ","FRS","FIR","WTR","SPT","SHD","BOT","ICE","GTG","GNC"
    };
    static const char* const grassCodes[] = {
        "BOT","DMC","DMT","DT","DCV","GY","HC","HF","JJ","KAK","KF","LH","LW","MK","ZR"
    };
    static const std::pair<RandomizerGet, const char*> families[] = {
        {RG_NPC_SOUL,"NPC"}, {RG_POT_SOUL,"Pot"}, {RG_ROCK_SOUL,"Rock"}, {RG_GRASS_SOUL,"Grass"},
        {RG_NORMAL_BOULDER_SOUL,"Normal Boulder"}, {RG_RED_BOULDER_SOUL,"Red Boulder"},
        {RG_SILVER_BOULDER_SOUL,"Silver Boulder"}, {RG_GOLDEN_BOULDER_SOUL,"Golden Boulder"}
    };
    ImGui::SeparatorText("Regional Souls");
    const float gap = ImGui::GetFontSize() * .15f;
    const float width = ImGui::CalcTextSize("WWW").x + 2 * gap;
    const float height = ImGui::GetFontSize() + 2 * gap;
    auto* dl = ImGui::GetWindowDrawList();
    for (const auto& [rg, name] : families) {
        const auto layout = GetSoulLayout(rg);
        if (layout.mode < 2 || layout.Sections() || !layout.areas) continue;
        int total = 0, count = 0;
        uint32_t owned = 0;
        for (int i = 0; i < (layout.grass ? 15 : 32); ++i) {
            const uint32_t bit = 1u << i;
            if (!(layout.areas & bit)) continue;
            ++total;
            if (Flags_GetRandomizerInf(static_cast<RandomizerInf>(layout.first + i))) {
                owned |= bit;
                ++count;
            }
        }
        const bool global = layout.Combined() && Flags_GetRandomizerInf(static_cast<RandomizerInf>(
            Rando::StaticData::RandoGetToRandInf.at(rg)));
        if (const char* texture = SohExtreme_GetSoulGuiIcon(rg)) {
            auto gui = std::dynamic_pointer_cast<Fast::Fast3dGui>(Ship::Context::GetRawInstance()->GetWindow()->GetGui());
            if (!gui->HasTextureByName(texture)) gui->LoadGuiTexture(texture, texture, "", ImVec4(1,1,1,1));
            DrawSongPortrait(texture, ImGui::GetFontSize() * 1.6f, global || count);
            ImGui::SameLine();
        }
        ImGui::Text("%s  %d/%d", name, count, total);
        if (layout.Combined()) {
            ImGui::SameLine();
            ImGui::TextColored(global ? ImVec4(.45f,.95f,.77f,1.f) : ImVec4(.69f,.74f,.82f,1.f),
                               "%s", global ? "Global owned" : "Global missing");
        }
        int col = 0;
        for (int i = 0; i < (layout.grass ? 15 : 32); ++i) {
            const uint32_t bit = 1u << i;
            if (!(layout.areas & bit)) continue;
            if (col++ % 7) ImGui::SameLine(0.f, gap);
            const bool have = (owned & bit) != 0;
            const auto p = ImGui::GetCursorScreenPos();
            const auto code = layout.grass ? grassCodes[i] : codes[i];
            const float offset = (width - ImGui::CalcTextSize(code).x) * .5f;
            dl->AddRectFilled(p, {p.x + width, p.y + height},
                              have ? IM_COL32(105,234,190,255) : IM_COL32(21,36,57,235), 3.f);
            dl->AddText({p.x + offset, p.y + gap},
                        have ? IM_COL32(5,33,42,255) : IM_COL32(183,196,218,255), code);
            ImGui::Dummy({width, height});
            if (ImGui::IsItemHovered()) {
                ImGui::SetTooltip("%s Soul - %s\n%s", name,
                    layout.grass ? kGrassSoulAreaNames[i] : kObjectSoulAreaNames[i],
                    have ? "Received" : global ? "Missing - access granted by Global Soul" : "Missing");
            }
        }
    }
}

static void DrawDarkSouls() {
    if (ImGui::CollapsingHeader("Dark World Medallions and Songs")) {
        const unsigned have = Archipelago_WorldQuest(true);
        static constexpr const char* names[] = {
            "Forest Medallion", "Fire Medallion", "Water Medallion", "Spirit Medallion",
            "Shadow Medallion", "Light Medallion", "Minuet of Forest", "Bolero of Fire",
            "Serenade of Water", "Requiem of Spirit", "Nocturne of Shadow", "Prelude of Light",
            "Zelda's Lullaby", "Epona's Song", "Saria's Song", "Sun's Song", "Song of Time", "Song of Storms"
        };
        for (int i = 0; i < 18; ++i) {
            const bool owned = have & (1U << i);
            ImGui::TextColored(owned ? ImVec4(.73f,.64f,.96f,1.f) : ImVec4(.48f,.47f,.53f,1.f),
                               "%s Dark World: %s", owned ? "+" : "-", names[i]);
        }
    }
    if (!ImGui::CollapsingHeader("Dark World Souls")) return;
    static ImGuiTextFilter filter;
    filter.Draw("Filter souls", 160);
    if (!ImGui::BeginTable("##WorldSoulTable", 3, ImGuiTableFlags_SizingFixedFit |
                           ImGuiTableFlags_RowBg | ImGuiTableFlags_ScrollY, ImVec2(0, 230))) return;
    ImGui::TableSetupScrollFreeze(0, 1);
    ImGui::TableSetupColumn("Light");
    ImGui::TableSetupColumn("Dark");
    ImGui::TableSetupColumn("Soul", ImGuiTableColumnFlags_WidthStretch);
    ImGui::TableHeadersRow();
    for (int word = 0; word < 23; ++word) {
        const std::string key = std::string(CVAR_RANDOMIZER_SETTING("DarkSoulMask")) + std::to_string(word);
        const unsigned mask = CVarGetInteger(key.c_str(), 0);
        for (int bit = 0; bit < 30; ++bit) {
            if (!(mask & (1U << bit))) continue;
            bool normal = false, dark = false;
            const char* name = Archipelago_WorldSoul(word * 30 + bit, &normal, &dark);
            if (!name || !filter.PassFilter(name)) continue;
            ImGui::TableNextColumn();
            SoulTableIcon(word * 30 + bit, normal, false);
            if (ImGui::IsItemHovered()) ImGui::SetTooltip("Light World: %s (%s)", name, normal ? "Received" : "Missing");
            ImGui::TableNextColumn();
            SoulTableIcon(word * 30 + bit, dark, true);
            if (ImGui::IsItemHovered()) ImGui::SetTooltip("Dark World: %s (%s)", name, dark ? "Received" : "Missing");
            ImGui::TableNextColumn();
            ImGui::TextUnformatted(name);
            if (ImGui::IsItemHovered()) ImGui::SetTooltip("Dark World: %s", name);
        }
    }
    ImGui::EndTable();
}

static void DrawDarkKeys() {
    const bool mq = CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkWorldMasterQuest"), 0) != 0;
    ImGui::SeparatorText(mq ? "Dark World Keys - MQ" : "Dark World Keys");
    const int mode = CVarGetInteger(CVAR_TRACKER_ITEM("KeyCounts"), KEYS_COLLECTED_MAX);
    const float icon = std::max(ImGui::GetFontSize(), CVarGetInteger(CVAR_TRACKER_ITEM("IconSize"), 36) * .68f);
    if (!ImGui::BeginTable("##DarkWorldKeys", 4, ImGuiTableFlags_SizingFixedFit | ImGuiTableFlags_RowBg)) return;
    for (const int scene : {3, 4, 5, 6, 7, 8, 11, static_cast<int>(SCENE_INSIDE_GANONS_CASTLE)}) {
        const auto keys = ArchipelagoClient::GetWorldKeys(scene, true);
        if (!keys.maximum) continue;
        ImGui::TableNextColumn();
        ImGui::TextColored(ImVec4(.80f, .72f, 1.f, 1.f), "%s", itemTrackerDungeonShortNames.at(scene).c_str());
        if (ImGui::IsItemHovered()) ImGui::SetTooltip("Dark World - %s%s", keys.dungeon, mq && scene != SCENE_INSIDE_GANONS_CASTLE ? " MQ" : "");
        ImGui::TableNextColumn();
        ReceiptIcon(APArt::Icon::Key, icon, keys.collected != 0, true);
        if (ImGui::IsItemHovered()) ImGui::SetTooltip("Dark World: %s Small Key\n%d held, %d collected, %d total",
                                                     keys.dungeon, keys.current, keys.collected, keys.maximum);
        ImGui::TableNextColumn();
        if (mode == KEYS_CURRENT_COLLECTED_MAX) ImGui::Text("%d/%d/%d", keys.current, keys.collected, keys.maximum);
        else ImGui::Text("%d/%d", mode == KEYS_CURRENT_MAX ? keys.current : keys.collected, keys.maximum);
        ImGui::TableNextColumn();
        if (scene <= 7) {
            ReceiptIcon(APArt::Icon::BossKey, icon, keys.boss, true);
            if (ImGui::IsItemHovered()) ImGui::SetTooltip("Dark World: %s Boss Key\n%s", keys.dungeon,
                                                         keys.boss ? "Received" : "Missing");
        }
    }
    ImGui::EndTable();
    if (Archipelago_WorldCharts(0, true) < 0 ||
        !ImGui::CollapsingHeader("Dark World Maps and Compasses")) return;
    for (int scene = 0; scene < 10; ++scene) {
        const int bits = Archipelago_WorldCharts(scene, true);
        const auto& label = itemTrackerDungeonShortNames.at(scene);
        for (int bit : {4, 2}) {
            ReceiptIcon(bit == 4 ? APArt::Icon::Map : APArt::Icon::Compass, icon, (bits & bit) != 0, true);
            if (ImGui::IsItemHovered())
                ImGui::SetTooltip("Dark World: %s %s", label.c_str(), bit == 4 ? "Map" : "Compass");
            ImGui::SameLine();
        }
        ImGui::TextUnformatted(label.c_str());
    }
}

static void DrawDarkSwitchFlags() {
    const bool mq = CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkWorldMasterQuest"), 0) != 0;
    const auto& flags = ArchipelagoClient::GetDarkSwitches(mq);
    if (!CVarGetInteger(CVAR_RANDOMIZER_SETTING("AgeDependentSwitchFlags"), 0)) {
        DrawSwitchGroup(mq ? "Dark World MQ Switch Flags" : "Dark World Switch Flags", flags);
        return;
    }
    // New seeds export the exact age masks for both dungeon layouts.
    const bool masked = mq || CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkCastleProgress"), 0);
    const int child = masked ? CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkChildSwitchScenes"), 0) : -1;
    const int adult = masked ? CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkAdultSwitchScenes"), 0) : -1;
    static const void* previous = nullptr;
    static int lastChild = 0, lastAdult = 0;
    static std::vector<ArchipelagoClient::TrackerEffect> children, adults;
    if (previous != &flags || lastChild != child || lastAdult != adult) {
        children.clear();
        adults.clear();
        for (auto flag : flags) {
            const auto base = flag.id;
            if (flag.scene < 0 || flag.scene >= 31) continue;
            if (child & (1 << flag.scene)) {
                flag.id = ArchipelagoClient::TrackerSwitchId(base, true);
                children.push_back(flag);
            }
            if (adult & (1 << flag.scene)) {
                flag.id = ArchipelagoClient::TrackerSwitchId(base, false);
                adults.push_back(flag);
            }
        }
        previous = &flags;
        lastChild = child;
        lastAdult = adult;
    }
    DrawSwitchGroup(mq ? "Dark World MQ Flags - Child" : "Dark World Flags - Child", children);
    DrawSwitchGroup(mq ? "Dark World MQ Flags - Adult" : "Dark World Flags - Adult", adults);
}

static void DrawSwitchFlags() {
    const auto& flags = ArchipelagoClient::GetTrackerEffectCatalog().switches;
    if (!CVarGetInteger(CVAR_RANDOMIZER_SETTING("AgeDependentSwitchFlags"), 0)) {
        DrawSwitchGroup("Switch Flags", flags);
        return;
    }
    // Build once per slot mask. The badge inventory remains live on every draw.
    const int child = CVarGetInteger(CVAR_RANDOMIZER_SETTING("ChildSwitchScenes"), 0);
    const int adult = CVarGetInteger(CVAR_RANDOMIZER_SETTING("AdultSwitchScenes"), 0);
    static int lastChild = -1, lastAdult = -1;
    static std::vector<ArchipelagoClient::TrackerEffect> children, adults;
    if (lastChild != child || lastAdult != adult) {
        children.clear();
        adults.clear();
        for (auto flag : flags) {
            if (flag.scene < 0 || flag.scene >= 31) continue;
            const auto base = flag.id;
            if (child & (1 << flag.scene)) {
                flag.id = ArchipelagoClient::TrackerSwitchId(base, true);
                children.push_back(flag);
            }
            if (adult & (1 << flag.scene)) {
                flag.id = ArchipelagoClient::TrackerSwitchId(base, false);
                adults.push_back(flag);
            }
        }
        lastChild = child;
        lastAdult = adult;
    }
    DrawSwitchGroup("Switch Flags - Child", children);
    DrawSwitchGroup("Switch Flags - Adult", adults);
}

static void DrawSongEffects() {
    const auto& client = ArchipelagoClient::GetInstance();
    const auto& effects = client.GetTrackerEffectCatalog().songs;
    const auto owned = [&](const auto& item) { return client.HasReceivedEffect(item.id); };
    DrawEffectHeader("Song Effects", static_cast<int>(std::count_if(effects.begin(), effects.end(), owned)),
                     static_cast<int>(effects.size()));
    for (const auto& effect : effects) {
        const bool have = owned(effect);
        ReceiptIcon(APArt::Icon::Song, ImGui::GetFontSize() * 1.25f, have);
        ImGui::SameLine();
        const char* label = effect.label;
        constexpr char prefix[] = "Song Effect: ";
        if (std::strncmp(label, prefix, sizeof(prefix) - 1) == 0) label += sizeof(prefix) - 1;
        ImGui::TextColored(have ? ImVec4(.49f, .98f, .78f, 1.f) : ImVec4(.72f, .78f, .86f, 1.f),
                           "%s  %s", have ? "[+]" : "[ ]", label);
        if (ImGui::IsItemHovered())
            ImGui::SetTooltip("%s\n%s", effect.label, have ? "Received" : "Missing");
    }
    int total = 0, received = 0;
    for (const auto& effect : effects) {
        const auto id = Archipelago_DarkSongEffect(effect.id, effect.scene);
        if (!id) continue;
        ++total;
        if (client.HasReceivedEffect(id)) ++received;
    }
    if (!total) return;
    DrawEffectHeader("Dark World Song Effects", received, total);
    for (const auto& effect : effects) {
        const auto id = Archipelago_DarkSongEffect(effect.id, effect.scene);
        if (!id) continue;
        const bool have = client.HasReceivedEffect(id);
        ReceiptIcon(APArt::Icon::Song, ImGui::GetFontSize() * 1.25f, have, true);
        ImGui::SameLine();
        ImGui::TextColored(have ? ImVec4(.73f,.63f,.96f,1.f) : ImVec4(.49f,.48f,.58f,1.f),
                           "%s Dark World: %s", have ? "[+]" : "[ ]", effect.label);
    }
}

void ItemTrackerWindow::DrawElement() {
    UpdateVectors();

    int iconSize = CVarGetInteger(CVAR_TRACKER_ITEM("IconSize"), 36);
    int iconSpacing = CVarGetInteger(CVAR_TRACKER_ITEM("IconSpacing"), 12);
    int comboButton1Mask = buttonMap[CVarGetInteger(CVAR_TRACKER_ITEM("ComboButton1"), TRACKER_COMBO_BUTTON_L)];
    int comboButton2Mask = buttonMap[CVarGetInteger(CVAR_TRACKER_ITEM("ComboButton2"), TRACKER_COMBO_BUTTON_R)];
    OSContPad* buttonsPressed =
        std::dynamic_pointer_cast<LUS::ControlDeck>(Ship::Context::GetRawInstance()->GetControlDeck())->GetPads();
    bool comboButtonsHeld = buttonsPressed != nullptr && buttonsPressed[0].button & comboButton1Mask &&
                            buttonsPressed[0].button & comboButton2Mask;
    bool isPaused = CVarGetInteger(CVAR_TRACKER_ITEM("ShowOnlyPaused"), 0) == 0 ||
                    gPlayState != nullptr && gPlayState->pauseCtx.state > 0;

    if (CVarGetInteger(CVAR_TRACKER_ITEM("WindowType"), TRACKER_WINDOW_FLOATING) == TRACKER_WINDOW_WINDOW ||
        isPaused &&
            (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Main"), TRACKER_DISPLAY_ALWAYS) == TRACKER_DISPLAY_ALWAYS
                 ? CVarGetInteger(CVAR_WINDOW("ItemTracker"), 0)
                 : comboButtonsHeld)) {
        const int SongNotesMode = SongNoteTrackingActive()
            ? CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.SongNotes"), SECTION_DISPLAY_MAIN_WINDOW)
            : SECTION_DISPLAY_HIDDEN;
        const int SwitchFlagsMode = GetGatedSectionDisplay(CVAR_TRACKER_ITEM("DisplayType.SwitchFlags"),
            Archipelago_IsCurrentSaveFile() && CVarGetInteger(CVAR_RANDOMIZER_SETTING("SwitchFlagItem"), 0));
        const int regionalMode = HasRegionalSouls()
            ? CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.RegionalSouls"), MegaSoulsDisplay()) : SECTION_DISPLAY_HIDDEN;
        const bool dual = Archipelago_IsCurrentSaveFile() && CVarGetInteger(CVAR_RANDOMIZER_SETTING("AddDarkWorld"), 0);
        const int darkSouls = dual && CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkWorldInventory"), 0)
            ? CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.DarkSouls"), SECTION_DISPLAY_MAIN_WINDOW)
            : SECTION_DISPLAY_HIDDEN;
        const int darkKeys = dual ? CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.DarkKeys"), SECTION_DISPLAY_MAIN_WINDOW)
                                  : SECTION_DISPLAY_HIDDEN;
        const int darkFlags = dual && CVarGetInteger(CVAR_RANDOMIZER_SETTING("SwitchFlagItem"), 0)
            ? CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.DarkSwitchFlags"), SwitchFlagsMode)
            : SECTION_DISPLAY_HIDDEN;
        const int SongEffectsMode = GetGatedSectionDisplay(CVAR_TRACKER_ITEM("DisplayType.SongEffects"),
            Archipelago_IsCurrentSaveFile() && CVarGetInteger(CVAR_RANDOMIZER_SETTING("SongCheckLocations"), 0));

        // The actual grid includes every enabled icon section, even with Misc hidden.
        if (!mainWindowItems.empty() || SongNotesMode == SECTION_DISPLAY_MAIN_WINDOW ||
            regionalMode == SECTION_DISPLAY_MAIN_WINDOW ||
            darkSouls == SECTION_DISPLAY_MAIN_WINDOW || darkKeys == SECTION_DISPLAY_MAIN_WINDOW || darkFlags == SECTION_DISPLAY_MAIN_WINDOW ||
            SwitchFlagsMode == SECTION_DISPLAY_MAIN_WINDOW ||
            SongEffectsMode == SECTION_DISPLAY_MAIN_WINDOW ||
            CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Notes"), SECTION_DISPLAY_HIDDEN) == SECTION_DISPLAY_MAIN_WINDOW) {
            BeginFloatingWindows("Item Tracker");
            DrawItemsInRows(mainWindowItems, 6);
            if (SongNotesMode == SECTION_DISPLAY_MAIN_WINDOW) DrawSongNoteProgress();
            if (regionalMode == SECTION_DISPLAY_MAIN_WINDOW) DrawRegionalSouls();
            if (darkKeys == SECTION_DISPLAY_MAIN_WINDOW) DrawDarkKeys();
            if (darkSouls == SECTION_DISPLAY_MAIN_WINDOW) DrawDarkSouls();
            if (SwitchFlagsMode == SECTION_DISPLAY_MAIN_WINDOW) DrawSwitchFlags();
            if (darkFlags == SECTION_DISPLAY_MAIN_WINDOW) DrawDarkSwitchFlags();
            if (SongEffectsMode == SECTION_DISPLAY_MAIN_WINDOW) DrawSongEffects();

            if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Notes"), SECTION_DISPLAY_HIDDEN) ==
                SECTION_DISPLAY_MAIN_WINDOW) {
                DrawNotes();
            }
            Trackers::EndFloatWindows();
        }

        if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Inventory"), SECTION_DISPLAY_MAIN_WINDOW) ==
            SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Inventory Items Tracker");
            DrawItemsInRows(inventoryItems);
            Trackers::EndFloatWindows();
        }

        if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Equipment"), SECTION_DISPLAY_MAIN_WINDOW) ==
            SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Equipment Items Tracker");
            DrawItemsInRows(equipmentItems, 3);
            Trackers::EndFloatWindows();
        }

        if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Misc"), SECTION_DISPLAY_MAIN_WINDOW) ==
            SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Misc Items Tracker");
            DrawItemsInRows(miscItems, 4);
            Trackers::EndFloatWindows();
        }

        if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.DungeonRewards"), SECTION_DISPLAY_MAIN_WINDOW) ==
            SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Dungeon Rewards Tracker");
            if (CVarGetInteger(CVAR_TRACKER_ITEM("DungeonRewardsLayout"), 0)) {
                ImGui::BeginGroup();
                DrawItemsInACircle(dungeonRewardMedallions);
                ImGui::EndGroup();
                ImGui::BeginGroup();
                DrawItemsInRows(dungeonRewardStones);
                ImGui::EndGroup();
            } else {
                DrawItemsInRows(dungeonRewards, 3);
            }
            Trackers::EndFloatWindows();
        }

        if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Songs"), SECTION_DISPLAY_MAIN_WINDOW) ==
            SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Songs Tracker");
            DrawItemsInRows(songItems);
            Trackers::EndFloatWindows();
        }

        if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.DungeonItems"), SECTION_DISPLAY_HIDDEN) ==
            SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Dungeon Items Tracker");
            if (CVarGetInteger(CVAR_TRACKER_ITEM("DungeonItems.Layout"), 1)) {
                if (CVarGetInteger(CVAR_TRACKER_ITEM("DungeonItems.DisplayMaps"), 1)) {
                    DrawItemsInRows(dungeonItems, 12);
                } else {
                    DrawItemsInRows(dungeonItems, 8);
                }
            } else {
                DrawItemsInRows(dungeonItems);
            }
            Trackers::EndFloatWindows();
        }

        if (SongNotesMode == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Song Notes Tracker");
            DrawSongNoteProgress();
            Trackers::EndFloatWindows();
        }

        if (regionalMode == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Regional Souls Tracker");
            DrawRegionalSouls();
            Trackers::EndFloatWindows();
        }
        if (darkSouls == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Dark World Souls Tracker");
            DrawDarkSouls();
            Trackers::EndFloatWindows();
        }
        if (darkKeys == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Dark World Keys Tracker");
            DrawDarkKeys();
            Trackers::EndFloatWindows();
        }
        if (darkFlags == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Dark World Switch Flags Tracker");
            DrawDarkSwitchFlags();
            Trackers::EndFloatWindows();
        }
        if (SwitchFlagsMode == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Switch Flags Tracker");
            DrawSwitchFlags();
            Trackers::EndFloatWindows();
        }

        if (SongEffectsMode == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Song Effects Tracker");
            DrawSongEffects();
            Trackers::EndFloatWindows();
        }

        if (AbilitiesDisplay() == SECTION_DISPLAY_SEPARATE && !abilityItems.empty()) {
            BeginFloatingWindows("Abilities Tracker");
            DrawItemsInRows(abilityItems, 5);
            Trackers::EndFloatWindows();
        }

        if (GregDisplay() == SECTION_DISPLAY_EXTENDED_SEPARATE) {
            BeginFloatingWindows("Greg Tracker");
            DrawItemsInRows(gregItems);
            Trackers::EndFloatWindows();
        }

        if (TriforcePiecesDisplay() == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Triforce Piece Tracker");
            DrawItemsInRows(triforcePieces);
            Trackers::EndFloatWindows();
        }

        if (BeanSoulsDisplay() == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Bean Soul Tracker");
            DrawItemsInRows(beanSoulItems);
            Trackers::EndFloatWindows();
        }

        if (BossSoulsDisplay() == SECTION_DISPLAY_SEPARATE) {
            std::vector<ItemTrackerItem> shuffledBossSoulItems;
            TrackBossSouls(&shuffledBossSoulItems);
            BeginFloatingWindows("Boss Soul Tracker");
            DrawItemsInRows(shuffledBossSoulItems);
            Trackers::EndFloatWindows();
        }

        if (MegaSoulsDisplay() == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Mega Soul Tracker");
            std::vector<ItemTrackerItem> shuffledMegaSoulItems;
            TrackMegaSouls(&shuffledMegaSoulItems);
            DrawItemsInRows(shuffledMegaSoulItems);
            Trackers::EndFloatWindows();
        }

        if (AnimalSoulsDisplay() == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Animal Soul Tracker");
            DrawItemsInRows(animalSoulItems, 4);
            Trackers::EndFloatWindows();
        }

        if (EnemySoulsDisplay() == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Enemy Soul Tracker");
            DrawItemsInRows(enemySoulItems, 8);
            Trackers::EndFloatWindows();
        }

        if (JabberNutsDisplay() == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Jabber Nut Tracker");
            DrawItemsInRows(jabbernutItems);
            Trackers::EndFloatWindows();
        }

        if (OcarinaButtonsDisplay() == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Ocarina Button Tracker");
            DrawItemsInRows(ocarinaButtonItems);
            Trackers::EndFloatWindows();
        }

        if (OverworldKeysDisplay() == SECTION_DISPLAY_SEPARATE) {
            BeginFloatingWindows("Overworld Key Tracker");
            DrawItemsInRows(overworldKeyItems);
            Trackers::EndFloatWindows();
        }

        if (SilverRupeesDisplay() == SECTION_DISPLAY_SEPARATE) {
            std::vector<ItemTrackerItem> questMatchingSilverRupeeItems;
            TrackSilverRupees(&questMatchingSilverRupeeItems);
            BeginFloatingWindows("Silver Rupee Tracker");
            DrawItemsInRows(questMatchingSilverRupeeItems);
            Trackers::EndFloatWindows();
        }

        if (FishingPoleDisplay() == SECTION_DISPLAY_EXTENDED_SEPARATE) {
            BeginFloatingWindows("Fishing Pole Tracker");
            DrawItemsInRows(fishingPoleItems);
            Trackers::EndFloatWindows();
        }

        if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Notes"), SECTION_DISPLAY_HIDDEN) ==
                SECTION_DISPLAY_SEPARATE &&
            (CVarGetInteger(CVAR_TRACKER_ITEM("WindowType"), TRACKER_WINDOW_FLOATING) == TRACKER_WINDOW_WINDOW ||
             (CVarGetInteger(CVAR_TRACKER_ITEM("WindowType"), TRACKER_WINDOW_FLOATING) == TRACKER_WINDOW_FLOATING &&
              CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Main"), TRACKER_DISPLAY_ALWAYS) !=
                  TRACKER_DISPLAY_COMBO_BUTTON))) {
            ImGui::SetNextWindowSize(ImVec2(400, 300), ImGuiCond_FirstUseEver);
            BeginFloatingWindows("Personal Notes", ImGuiWindowFlags_NoFocusOnAppearing);
            DrawNotes(true);
            Trackers::EndFloatWindows();
        }

        if (CVarGetInteger("gTrackers.ItemTracker.TotalChecks.DisplayType", SECTION_DISPLAY_MINIMAL_HIDDEN) ==
            SECTION_DISPLAY_MINIMAL_SEPARATE) {
            ImGui::SetNextWindowSize(ImVec2(450, 300), ImGuiCond_FirstUseEver);
            BeginFloatingWindows("Total Checks");
            DrawTotalChecks();
            Trackers::EndFloatWindows();
        }
    }
    if (presetLoaded) {
        RefreshItemTrackerMainWindow();
        presetLoaded = false;
    }
}

static std::map<int32_t, const char*> itemTrackerCapacityTrackOptions = {
    { ITEM_TRACKER_NUMBER_NONE, "No Numbers" },
    { ITEM_TRACKER_NUMBER_CURRENT_CAPACITY_ONLY, "Current Capacity" },
    { ITEM_TRACKER_NUMBER_CURRENT_AMMO_ONLY, "Current Ammo" },
    { ITEM_TRACKER_NUMBER_CAPACITY, "Current Capacity / Max Capacity" },
    { ITEM_TRACKER_NUMBER_AMMO, "Current Ammo / Current Capacity" },
};
static std::map<int32_t, const char*> itemTrackerKeyTrackOptions = {
    { KEYS_COLLECTED_MAX, "Collected / Max" },
    { KEYS_CURRENT_COLLECTED_MAX, "Current / Collected / Max" },
    { KEYS_CURRENT_MAX, "Current / Max" },
};
static std::map<int32_t, const char*> itemTrackerTriforcePieceTrackOptions = {
    { TRIFORCE_PIECE_COLLECTED_REQUIRED, "Collected / Required" },
    { TRIFORCE_PIECE_COLLECTED_REQUIRED_MAX, "Collected / Required / Max" },
};
static std::map<int32_t, const char*> displayTypes = {
    { SECTION_DISPLAY_HIDDEN, "Hidden" },
    { SECTION_DISPLAY_MAIN_WINDOW, "Main Window" },
    { SECTION_DISPLAY_SEPARATE, "Separate" },
};
static std::map<int32_t, const char*> extendedDisplayTypes = {
    { SECTION_DISPLAY_EXTENDED_HIDDEN, "Hidden" },
    { SECTION_DISPLAY_EXTENDED_MAIN_WINDOW, "Main Window" },
    { SECTION_DISPLAY_EXTENDED_MISC_WINDOW, "Misc Window" },
    { SECTION_DISPLAY_EXTENDED_SEPARATE, "Separate" },
};
static std::map<int32_t, const char*> minimalDisplayTypes = { { SECTION_DISPLAY_MINIMAL_HIDDEN, "Hidden" },
                                                              { SECTION_DISPLAY_MINIMAL_SEPARATE, "Separate" } };

void ItemTrackerSettingsWindow::DrawElement() {
    ImGui::PushStyleVar(ImGuiStyleVar_CellPadding, { 8.0f, 8.0f });
    if (ImGui::BeginTable("itemTrackerSettingsTable", 2, ImGuiTableFlags_BordersH | ImGuiTableFlags_BordersV)) {
        ImGui::TableSetupColumn("General settings", ImGuiTableColumnFlags_WidthStretch, 200.0f);
        ImGui::TableSetupColumn("Section settings", ImGuiTableColumnFlags_WidthStretch, 200.0f);
        ImGui::TableHeadersRow();
        ImGui::TableNextRow();
        ImGui::TableNextColumn();
        ImGui::PushItemWidth(ImGui::GetContentRegionAvail().x);
        SohGui::mSohMenu->MenuDrawItem(backgroundColor, 250, THEME_COLOR);
        ImGui::PopItemWidth();
        SohGui::mSohMenu->MenuDrawItem(windowTypeWidget, 250, THEME_COLOR);

        if (CVarGetInteger(CVAR_TRACKER_ITEM("WindowType"), TRACKER_WINDOW_FLOATING) == TRACKER_WINDOW_FLOATING) {
            if (CVarCheckbox("Enable Dragging", CVAR_TRACKER_ITEM("Draggable"), CheckboxOptions().Color(THEME_COLOR))) {
                RefreshItemTrackerMainWindow();
            }
            if (CVarCheckbox("Only Enable While Paused", CVAR_TRACKER_ITEM("ShowOnlyPaused"),
                             CheckboxOptions().Color(THEME_COLOR))) {
                RefreshItemTrackerMainWindow();
            }
            if (CVarCombobox("Display Mode", CVAR_TRACKER_ITEM("DisplayType.Main"), showMode,
                             ComboboxOptions()
                                 .DefaultIndex(TRACKER_DISPLAY_ALWAYS)
                                 .ComponentAlignment(ComponentAlignments::Right)
                                 .LabelPosition(LabelPositions::Far)
                                 .Color(THEME_COLOR))) {
                RefreshItemTrackerMainWindow();
            }
            if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.Main"), TRACKER_DISPLAY_ALWAYS) ==
                TRACKER_DISPLAY_COMBO_BUTTON) {
                if (CVarCombobox("Combo Button 1", CVAR_TRACKER_ITEM("ComboButton1"), buttonStrings,
                                 ComboboxOptions()
                                     .DefaultIndex(TRACKER_COMBO_BUTTON_L)
                                     .ComponentAlignment(ComponentAlignments::Right)
                                     .LabelPosition(LabelPositions::Far)
                                     .Color(THEME_COLOR))) {
                    RefreshItemTrackerMainWindow();
                }
                if (CVarCombobox("Combo Button 2", CVAR_TRACKER_ITEM("ComboButton2"), buttonStrings,
                                 ComboboxOptions()
                                     .DefaultIndex(TRACKER_COMBO_BUTTON_R)
                                     .ComponentAlignment(ComponentAlignments::Right)
                                     .LabelPosition(LabelPositions::Far)
                                     .Color(THEME_COLOR))) {
                    RefreshItemTrackerMainWindow();
                }
            }
        }
        ImGui::Separator();
        CVarSliderInt("Icon size : %dpx", CVAR_TRACKER_ITEM("IconSize"),
                      IntSliderOptions().Min(25).Max(128).DefaultValue(36).Color(THEME_COLOR));
        CVarSliderInt("Icon margins : %dpx", CVAR_TRACKER_ITEM("IconSpacing"),
                      IntSliderOptions().Min(-5).Max(50).DefaultValue(12).Color(THEME_COLOR));
        CVarSliderInt("Text size : %dpx", CVAR_TRACKER_ITEM("TextSize"),
                      IntSliderOptions().Min(1).Max(30).DefaultValue(13).Color(THEME_COLOR));

        ImGui::NewLine();
        SohGui::mSohMenu->MenuDrawItem(ammoTracking, 250, THEME_COLOR);
        if (CVarGetInteger(CVAR_TRACKER_ITEM("ItemCountType"), ITEM_TRACKER_NUMBER_CURRENT_CAPACITY_ONLY) ==
                ITEM_TRACKER_NUMBER_CURRENT_CAPACITY_ONLY ||
            CVarGetInteger(CVAR_TRACKER_ITEM("ItemCountType"), ITEM_TRACKER_NUMBER_CURRENT_CAPACITY_ONLY) ==
                ITEM_TRACKER_NUMBER_CURRENT_AMMO_ONLY) {
            if (CVarCheckbox("Align count to left side", CVAR_TRACKER_ITEM("ItemCountAlignLeft"),
                             CheckboxOptions().Color(THEME_COLOR))) {
                RefreshItemTrackerMainWindow();
            }
        }

        SohGui::mSohMenu->MenuDrawItem(keyTracking, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(triforcePieceCount, 250, THEME_COLOR);

        ImGui::TableNextColumn();

        if (CVarCombobox("Inventory", CVAR_TRACKER_ITEM("DisplayType.Inventory"), displayTypes,
                         ComboboxOptions()
                             .DefaultIndex(SECTION_DISPLAY_MAIN_WINDOW)
                             .ComponentAlignment(ComponentAlignments::Right)
                             .LabelPosition(LabelPositions::Far)
                             .Color(THEME_COLOR))) {
            RefreshItemTrackerMainWindow();
        }
        if (CVarCombobox("Equipment", CVAR_TRACKER_ITEM("DisplayType.Equipment"), displayTypes,
                         ComboboxOptions()
                             .DefaultIndex(SECTION_DISPLAY_MAIN_WINDOW)
                             .ComponentAlignment(ComponentAlignments::Right)
                             .LabelPosition(LabelPositions::Far)
                             .Color(THEME_COLOR))) {
            RefreshItemTrackerMainWindow();
        }
        if (CVarCombobox("Misc", CVAR_TRACKER_ITEM("DisplayType.Misc"), displayTypes,
                         ComboboxOptions()
                             .DefaultIndex(SECTION_DISPLAY_MAIN_WINDOW)
                             .ComponentAlignment(ComponentAlignments::Right)
                             .LabelPosition(LabelPositions::Far)
                             .Color(THEME_COLOR))) {
            RefreshItemTrackerMainWindow();
        }
        if (CVarCombobox("Dungeon Rewards", CVAR_TRACKER_ITEM("DisplayType.DungeonRewards"), displayTypes,
                         ComboboxOptions()
                             .DefaultIndex(SECTION_DISPLAY_MAIN_WINDOW)
                             .ComponentAlignment(ComponentAlignments::Right)
                             .LabelPosition(LabelPositions::Far)
                             .Color(THEME_COLOR))) {
            RefreshItemTrackerMainWindow();
        }
        if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.DungeonRewards"), SECTION_DISPLAY_MAIN_WINDOW) ==
            SECTION_DISPLAY_SEPARATE) {
            if (CVarCheckbox("Circle display", CVAR_TRACKER_ITEM("DungeonRewardsLayout"),
                             CheckboxOptions().DefaultValue(false).Color(THEME_COLOR))) {
                RefreshItemTrackerMainWindow();
            }
        }
        if (CVarCombobox("Songs", CVAR_TRACKER_ITEM("DisplayType.Songs"), displayTypes,
                         ComboboxOptions()
                             .DefaultIndex(SECTION_DISPLAY_MAIN_WINDOW)
                             .ComponentAlignment(ComponentAlignments::Right)
                             .LabelPosition(LabelPositions::Far)
                             .Color(THEME_COLOR))) {
            RefreshItemTrackerMainWindow();
        }
        SohGui::mSohMenu->MenuDrawItem(trackerSongNotes, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(trackerSwitchFlags, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(trackerDarkKeys, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(trackerDarkSouls, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(trackerDarkSwitchFlags, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(trackerSongEffects, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(trackerAbilities, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(dungeonItemTracking, 250, THEME_COLOR);
        if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.DungeonItems"), SECTION_DISPLAY_HIDDEN) !=
            SECTION_DISPLAY_HIDDEN) {
            if (CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.DungeonItems"), SECTION_DISPLAY_HIDDEN) ==
                SECTION_DISPLAY_SEPARATE) {
                if (CVarCheckbox("Horizontal display", CVAR_TRACKER_ITEM("DungeonItems.Layout"),
                                 CheckboxOptions().DefaultValue(true).Color(THEME_COLOR))) {
                    RefreshItemTrackerMainWindow();
                }
            }
            if (CVarCheckbox("Maps and compasses", CVAR_TRACKER_ITEM("DungeonItems.DisplayMaps"),
                             CheckboxOptions().DefaultValue(true).Color(THEME_COLOR))) {
                RefreshItemTrackerMainWindow();
            }
        }
        SohGui::mSohMenu->MenuDrawItem(gregTracking, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(triforcePieceTracking, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(beanSoulsTracking, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(bossSoulsTracking, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(megaSoulsTracking, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(trackerRegionalSouls, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(animalSoulsTracking, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(enemySoulsTracking, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(jabberNutsTracking, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(ocarinaButtonTracking, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(overworldKeysTracking, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(silverRupeeTracking, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(fishingPoleTracking, 250, THEME_COLOR);

        if (CVarCombobox("Total Checks", CVAR_TRACKER_ITEM("TotalChecks.DisplayType"), minimalDisplayTypes,
                         ComboboxOptions()
                             .DefaultIndex(SECTION_DISPLAY_MINIMAL_HIDDEN)
                             .ComponentAlignment(ComponentAlignments::Right)
                             .LabelPosition(LabelPositions::Far)
                             .Color(THEME_COLOR))) {
            RefreshItemTrackerMainWindow();
        }

        SohGui::mSohMenu->MenuDrawItem(personalNotesWiget, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(hookshotIdentWidget, 250, THEME_COLOR);
        SohGui::mSohMenu->MenuDrawItem(openChestIdentWidget, 250, THEME_COLOR);

        ImGui::PopStyleVar(1);
        ImGui::EndTable();
    }
}

void ItemTrackerWindow::InitElement() {
    // Crashes when the itemTrackerNotes is empty, so add an empty character to it
    if (itemTrackerNotes.empty()) {
        itemTrackerNotes.push_back(0);
    }

    SaveManager::Instance->AddInitFunction(ItemTrackerInitFile);
    itemTrackerSectionId = SaveManager::Instance->AddSaveFunction("itemTrackerData", 1, ItemTrackerSaveFile, true, -1);
    SaveManager::Instance->AddLoadFunction("itemTrackerData", 1, ItemTrackerLoadFile);

    GameInteractor::Instance->RegisterGameHook<GameInteractor::OnGameFrameUpdate>(ItemTrackerOnFrame);
}

void RegisterItemTrackerWidgets() {
    backgroundColor = { .name = "Background Color##ItemTracker", .type = WidgetType::WIDGET_CVAR_COLOR_PICKER };
    backgroundColor.CVar(CVAR_TRACKER_ITEM("BgColor"))
        .Options(
            ColorPickerOptions().Color(THEME_COLOR).DefaultValue({ 0, 0, 0, 0 }).UseAlpha().ShowReset().ShowRandom());
    SohGui::mSohMenu->AddSearchWidget({ backgroundColor, "Randomizer", "Item Tracker", "General Settings" });

    windowTypeWidget = { .name = "Window Type##ItemTracker", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    windowTypeWidget.CVar(CVAR_TRACKER_ITEM("WindowType"))
        .Options(ComboboxOptions()
                     .DefaultIndex(TRACKER_WINDOW_FLOATING)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(windowType))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    SohGui::mSohMenu->AddSearchWidget({ windowTypeWidget, "Randomizer", "Item Tracker", "General Settings" });

    ammoTracking = { .name = "Ammo/Capacity Tracking", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    ammoTracking.CVar(CVAR_TRACKER_ITEM("ItemCountType"))
        .Options(ComboboxOptions()
                     .DefaultIndex(ITEM_TRACKER_NUMBER_CURRENT_CAPACITY_ONLY)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(itemTrackerCapacityTrackOptions)
                     .Tooltip("Customize what the numbers under each item are tracking."
                              "\n\nNote: items without capacity upgrades will track ammo even in capacity mode"));
    SohGui::mSohMenu->AddSearchWidget({ ammoTracking, "Randomizer", "Item Tracker", "General Settings" });

    keyTracking = { .name = "Key Count Tracking", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    keyTracking.CVar(CVAR_TRACKER_ITEM("KeyCounts"))
        .Options(ComboboxOptions()
                     .DefaultIndex(KEYS_COLLECTED_MAX)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(itemTrackerKeyTrackOptions)
                     .Tooltip("Customize what numbers are shown for key tracking."));
    SohGui::mSohMenu->AddSearchWidget({ keyTracking, "Randomizer", "Item Tracker", "General Settings" });

    triforcePieceTracking = { .name = "Triforce Pieces", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    triforcePieceTracking.CVar(CVAR_TRACKER_ITEM("DisplayType.TriforcePieces"))
        .Options(ComboboxOptions()
                     .DefaultIndex(SECTION_DISPLAY_HIDDEN)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(displayTypes))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    SohGui::mSohMenu->AddSearchWidget({ triforcePieceTracking, "Randomizer", "Item Tracker", "General Settings" });

    dungeonItemTracking = { .name = "Dungeon Items", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    dungeonItemTracking.CVar(CVAR_TRACKER_ITEM("DisplayType.DungeonItems"))
        .Options(ComboboxOptions()
                     .DefaultIndex(SECTION_DISPLAY_HIDDEN)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(displayTypes))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    ;
    SohGui::mSohMenu->AddSearchWidget(
        { dungeonItemTracking, "Randomizer", "Item Tracker", "General Settings", "keys maps compasses icon" });

    gregTracking = { .name = "Greg", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    gregTracking.CVar(CVAR_TRACKER_ITEM("DisplayType.Greg"))
        .Options(ComboboxOptions()
                     .DefaultIndex(SECTION_DISPLAY_EXTENDED_HIDDEN)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(extendedDisplayTypes))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    ;
    SohGui::mSohMenu->AddSearchWidget({ gregTracking, "Randomizer", "Item Tracker", "General Settings", "icon" });

    beanSoulsTracking = { .name = "Bean Souls", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    beanSoulsTracking.CVar(CVAR_TRACKER_ITEM("DisplayType.BeanSouls"))
        .Options(ComboboxOptions()
                     .DefaultIndex(SECTION_DISPLAY_HIDDEN)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(displayTypes))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    ;
    SohGui::mSohMenu->AddSearchWidget({ beanSoulsTracking, "Randomizer", "Item Tracker", "General Settings", "icon" });

    bossSoulsTracking = { .name = "Boss Souls", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    bossSoulsTracking.CVar(CVAR_TRACKER_ITEM("DisplayType.BossSouls"))
        .Options(ComboboxOptions()
                     .DefaultIndex(SECTION_DISPLAY_HIDDEN)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(displayTypes))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    ;
    SohGui::mSohMenu->AddSearchWidget({ bossSoulsTracking, "Randomizer", "Item Tracker", "General Settings", "icon" });

    megaSoulsTracking = { .name = "Mega Progression", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    megaSoulsTracking.CVar(CVAR_TRACKER_ITEM("DisplayType.MegaSouls"))
        .Options(ComboboxOptions()
                     .DefaultIndex(SECTION_DISPLAY_MAIN_WINDOW)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(displayTypes))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    SohGui::mSohMenu->AddSearchWidget({ megaSoulsTracking, "Randomizer", "Item Tracker", "General Settings", "icon" });

    animalSoulsTracking = { .name = "Individual Animal Souls", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    animalSoulsTracking.CVar(CVAR_TRACKER_ITEM("DisplayType.AnimalSouls"))
        .Options(ComboboxOptions()
                     .DefaultIndex(SECTION_DISPLAY_MAIN_WINDOW)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(displayTypes))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    SohGui::mSohMenu->AddSearchWidget(
        { animalSoulsTracking, "Randomizer", "Item Tracker", "General Settings", "animal soul cucco cow dog fish" });

    enemySoulsTracking = { .name = "Individual Enemy Souls", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    enemySoulsTracking.CVar(CVAR_TRACKER_ITEM("DisplayType.EnemySouls"))
        .Options(ComboboxOptions()
                     .DefaultIndex(SECTION_DISPLAY_MAIN_WINDOW)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(displayTypes))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    SohGui::mSohMenu->AddSearchWidget(
        { enemySoulsTracking, "Randomizer", "Item Tracker", "General Settings", "enemy soul stalfos keese" });

    jabberNutsTracking = { .name = "Jabber Nuts", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    jabberNutsTracking.CVar(CVAR_TRACKER_ITEM("DisplayType.JabberNuts"))
        .Options(ComboboxOptions()
                     .DefaultIndex(SECTION_DISPLAY_HIDDEN)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(displayTypes))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    ;
    SohGui::mSohMenu->AddSearchWidget({ jabberNutsTracking, "Randomizer", "Item Tracker", "General Settings", "icon" });

    triforcePieceCount = { .name = "Triforce Piece Count Tracking", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    triforcePieceCount.CVar(CVAR_TRACKER_ITEM("TriforcePieceCounts"))
        .Options(ComboboxOptions()
                     .DefaultIndex(TRIFORCE_PIECE_COLLECTED_REQUIRED_MAX)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(itemTrackerTriforcePieceTrackOptions)
                     .Tooltip("Customize what numbers are shown for triforce piece tracking."));
    SohGui::mSohMenu->AddSearchWidget({ triforcePieceCount, "Randomizer", "Item Tracker", "General Settings" });

    ocarinaButtonTracking = { .name = "Ocarina Buttons", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    ocarinaButtonTracking.CVar(CVAR_TRACKER_ITEM("DisplayType.OcarinaButtons"))
        .Options(ComboboxOptions()
                     .DefaultIndex(SECTION_DISPLAY_HIDDEN)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(displayTypes))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    ;
    SohGui::mSohMenu->AddSearchWidget(
        { ocarinaButtonTracking, "Randomizer", "Item Tracker", "General Settings", "icon" });

    overworldKeysTracking = { .name = "Overworld Keys", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    overworldKeysTracking.CVar(CVAR_TRACKER_ITEM("DisplayType.OverworldKeys"))
        .Options(ComboboxOptions()
                     .DefaultIndex(SECTION_DISPLAY_HIDDEN)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(displayTypes))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    ;
    SohGui::mSohMenu->AddSearchWidget(
        { overworldKeysTracking, "Randomizer", "Item Tracker", "General Settings", "icon" });

    fishingPoleTracking = { .name = "Fishing Pole", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    fishingPoleTracking.CVar(CVAR_TRACKER_ITEM("DisplayType.FishingPole"))
        .Options(ComboboxOptions()
                     .DefaultIndex(SECTION_DISPLAY_EXTENDED_HIDDEN)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(extendedDisplayTypes))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    ;
    SohGui::mSohMenu->AddSearchWidget(
        { fishingPoleTracking, "Randomizer", "Item Tracker", "General Settings", "icon" });

    silverRupeeTracking = { .name = "Silver Rupees", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    silverRupeeTracking.CVar(CVAR_TRACKER_ITEM("DisplayType.SilverRupees"))
        .Options(ComboboxOptions()
                     .DefaultIndex(SECTION_DISPLAY_HIDDEN)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(displayTypes))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    ;
    SohGui::mSohMenu->AddSearchWidget(
        { silverRupeeTracking, "Randomizer", "Item Tracker", "General Settings", "icon" });

    const auto addSection = [](WidgetInfo& info, const char* name, const char* cvar,
                               int defaultMode, const char* tooltip) {
        info = { .name = name, .type = WidgetType::WIDGET_CVAR_COMBOBOX };
        info.CVar(cvar)
            .Options(ComboboxOptions().DefaultIndex(defaultMode)
                         .ComponentAlignment(ComponentAlignments::Right)
                         .LabelPosition(LabelPositions::Far)
                         .Color(THEME_COLOR).ComboMap(displayTypes).Tooltip(tooltip))
            .Callback([](WidgetInfo&) { RefreshItemTrackerMainWindow(); });
        SohGui::mSohMenu->AddSearchWidget({ info, "Randomizer", "Item Tracker", "General Settings", "icon" });
    };
    addSection(trackerSongNotes, "Song Notes", CVAR_TRACKER_ITEM("DisplayType.SongNotes"),
               SECTION_DISPLAY_MAIN_WINDOW,
               "Track individual notes for each song selected by the seed.");
    addSection(trackerSwitchFlags, "Switch Flags", CVAR_TRACKER_ITEM("DisplayType.SwitchFlags"),
               SECTION_DISPLAY_HIDDEN,
               "Track received Archipelago switch flags by area. Hover a flag for its room.");
    addSection(trackerRegionalSouls, "Regional Souls", CVAR_TRACKER_ITEM("DisplayType.RegionalSouls"),
               CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.MegaSouls"), SECTION_DISPLAY_HIDDEN),
               "Track each regional Soul separately. G marks the global item in Mega Progression.");
    addSection(trackerDarkSouls, "Dark World Souls", CVAR_TRACKER_ITEM("DisplayType.DarkSouls"),
               SECTION_DISPLAY_MAIN_WINDOW, "Compare Light World and Dark World soul receipts by name.");
    addSection(trackerDarkKeys, "Dark World Keys", CVAR_TRACKER_ITEM("DisplayType.DarkKeys"),
               SECTION_DISPLAY_MAIN_WINDOW, "Track Dark World small keys and boss keys in either world.");
    addSection(trackerDarkSwitchFlags, "Dark World Switch Flags", CVAR_TRACKER_ITEM("DisplayType.DarkSwitchFlags"),
               CVarGetInteger(CVAR_TRACKER_ITEM("DisplayType.SwitchFlags"), SECTION_DISPLAY_HIDDEN),
               "Track Dark World switch receipts separately, including age-specific MQ flags.");
    addSection(trackerSongEffects, "Song Effects", CVAR_TRACKER_ITEM("DisplayType.SongEffects"),
               SECTION_DISPLAY_HIDDEN,
               "Track received Archipelago song effects independently of playable songs and notes.");
    addSection(trackerAbilities, "Abilities", CVAR_TRACKER_ITEM("DisplayType.Abilities"),
               SECTION_DISPLAY_MAIN_WINDOW,
               "Track shuffled abilities, including Adult Crawl and both cross-age equipment upgrades.");

    personalNotesWiget = { .name = "Personal notes", .type = WidgetType::WIDGET_CVAR_COMBOBOX };
    static const char* notesDisabledTooltip =
        "Disabled because tracker is set to floating and display combo is enabled.";
    personalNotesWiget.CVar(CVAR_TRACKER_ITEM("DisplayType.Notes"))
        .Options(ComboboxOptions()
                     .DefaultIndex(SECTION_DISPLAY_HIDDEN)
                     .ComponentAlignment(ComponentAlignments::Right)
                     .LabelPosition(LabelPositions::Far)
                     .Color(THEME_COLOR)
                     .ComboMap(displayTypes))
        .Callback([](WidgetInfo& info) { RefreshItemTrackerMainWindow(); });
    ;
    SohGui::mSohMenu->AddSearchWidget({ personalNotesWiget, "Randomizer", "Item Tracker", "General Settings" });

    hookshotIdentWidget = { .name = "Show Hookshot Identifiers", .type = WidgetType::WIDGET_CVAR_CHECKBOX };
    hookshotIdentWidget.CVar(CVAR_TRACKER_ITEM("HookshotIdentifier"))
        .Options(CheckboxOptions()
                     .Color(THEME_COLOR)
                     .Tooltip("Shows an 'H' or an 'L' to more easily distinguish between Hookshot and Longshot."));
    SohGui::mSohMenu->AddSearchWidget({ hookshotIdentWidget, "Randomizer", "Item Tracker", "General Settings" });

    openChestIdentWidget = { .name = "Show Open Chest Identifiers", .type = WidgetType::WIDGET_CVAR_CHECKBOX };
    openChestIdentWidget.CVar(CVAR_TRACKER_ITEM("OpenChestIdentifier"))
        .Options(CheckboxOptions()
                     .Color(THEME_COLOR)
                     .Tooltip("With progressive Shuffle Open Chest, shows an 'S' when only small chests can be "
                              "opened and a 'B' once big chests can be opened too."));
    SohGui::mSohMenu->AddSearchWidget({ openChestIdentWidget, "Randomizer", "Item Tracker", "General Settings" });
}

void RegisterItemTracker() {
    COND_HOOK(OnLoadFile, true, [](int32_t fileNum) { RefreshItemTrackerMainWindow(); });
}

static RegisterShipInitFunc registerItemTracker(RegisterItemTracker);
static RegisterMenuInitFunc menuInitFunc(RegisterItemTrackerWidgets);
