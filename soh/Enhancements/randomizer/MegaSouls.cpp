#include "EnemyDropSlots.h"
#include "soh/Enhancements/game-interactor/GameInteractor.h"
#include "soh/Enhancements/randomizer/SeedContext.h"
#include "soh/Enhancements/randomizer/static_data.h"
#include "soh/Enhancements/randomizer/location.h"
#include "soh/Network/Archipelago/ArchipelagoC.h"
#include "soh/Network/Archipelago/UnderwaterPickup.h"
#include "soh/ShipInit.hpp"
#include "soh/cvar_prefixes.h"
#include "soh/SaveManager.h"
#include "soh/ObjectExtension/ActorListIndex.h"
#include "soh/ObjectExtension/ObjectExtension.h"
#include "soh/Enhancements/randomizer/randomizer_grotto.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <unordered_map>
#include <vector>
#include <mutex>
#include "soh/Enhancements/randomizer/EnemyDropPolicy.h"
#include "soh/Enhancements/randomizer/EnemyDropBridge.h"
#include "soh/Enhancements/randomizer/EnemySpawnCatalog.h"
#include "soh/Enhancements/randomizer/FishingSoulAccess.h"
#include "soh/Enhancements/randomizer/SoulActorAccess.h"
#include "soh/Enhancements/randomizer/bean_patches.h"
#include "soh/Enhancements/randomizer/randomizerTypes.h"

extern "C" bool Archipelago_IsCurrentSaveActive(void);

extern "C" {
#include "z64.h"
#include "macros.h"
#include "functions.h"
#include "variables.h"
#include "overlays/actors/ovl_En_Wood02/z_en_wood02.h"
#include "overlays/actors/ovl_Fishing/z_fishing.h"
extern PlayState* gPlayState;
}

// Mega Randomizer category-soul runtime enforcement.
// Enemy Soul "Gone Until Found" deliberately lets the actor initialize so
// scene scripts and puzzle setup still run.  After init, the locked enemy is
// hidden and frozen until its Soul is obtained.
static bool MegaHas(RandomizerInf inf) {
    return Flags_GetRandomizerInf(inf);
}

extern "C" bool MegaSoul_IsFishingOwnerPresent(void) {
    if (!IS_RANDO) return true;
    const int mode = RAND_GET_OPTION(RSK_SHUFFLE_NPC_SOUL).Get();
    if (mode == 0) return true;
    if ((mode == 1 || mode == 3) && MegaHas(RAND_INF_NPC_SOUL)) return true;
    return mode >= 2 && MegaHas(static_cast<RandomizerInf>(
        RAND_INF_NPC_SOUL_REGION_0 + RCAREA_LAKE_HYLIA - RCAREA_KOKIRI_FOREST));
}

extern "C" bool MegaSoul_ArePondFishPresent(void) {
    if (!IS_RANDO) return true;
    const int mode = RAND_GET_OPTION(RSK_SHUFFLE_ANIMAL_SOUL).Get();
    if (mode == 0) return true;
    return MegaHas(mode == 1 ? RAND_INF_ANIMAL_SOUL : RAND_INF_ANIMAL_SOUL_FISH);
}

extern "C" bool MegaSoul_CanTalkToFishingOwner(void) {
    return MegaSoul_IsFishingOwnerPresent() &&
           (!IS_RANDO || !RAND_GET_OPTION(RSK_SHUFFLE_SPEAK) || MegaHas(RAND_INF_CAN_SPEAK_HYLIAN));
}

// The native RCAREA values are stable and correspond to Archipelago's
// RegionalObjectSouls.AREA_NAMES (32 geographic regions). Shared grotto scenes
// use the physical randomized actor's check identity to recover their parent area.
static RandomizerCheckArea MegaSoulArea(const Actor* actor = nullptr) {
    if (actor != nullptr) {
        const auto* identity = ObjectExtension::GetInstance().Get<CheckIdentity>(const_cast<Actor*>(actor));
        if (identity != nullptr && identity->randomizerCheck != RC_UNKNOWN_CHECK &&
            identity->randomizerCheck != RC_MAX) {
            const auto* location = Rando::StaticData::GetLocation(identity->randomizerCheck);
            if (location != nullptr && location->GetArea() < RCAREA_INVALID) return location->GetArea();
        }
    }
    return gPlayState != nullptr
        ? Rando::TryGetAreaFromScene(static_cast<uint8_t>(gPlayState->sceneNum)) : RCAREA_INVALID;
}

static bool MegaHasAreaSoul(int mode, RandomizerInf global, RandomizerInf firstRegional,
                            const Actor* actor = nullptr) {
    if (!IS_RANDO || mode == 0) return true;
    if (mode == 1) return MegaHas(global);
    if (mode == 3 && MegaHas(global)) return true;
    if (mode != 2 && mode != 3) return false;
    const auto area = MegaSoulArea(actor);
    if (area < RCAREA_KOKIRI_FOREST || area >= RCAREA_INVALID) {
        // Shared grotto scenes without a native check identity cannot be mapped
        // to a distinct overworld region. Never deadlock an unmapped actor.
        return true;
    }
    // An incidental story actor in an area without a shuffled NPC receipt
    // must never wait for an item that the slot cannot supply.
    if (firstRegional == RAND_INF_NPC_SOUL_REGION_0 && Archipelago_IsCurrentSaveFile()) {
        const auto freeAreas = static_cast<uint32_t>(CVarGetInteger(CVAR_RANDOMIZER_SETTING("NpcSoulFreeAreas"), 0));
        const auto index = static_cast<uint32_t>(area - RCAREA_KOKIRI_FOREST);
        if (index < 32 && (freeAreas & (1u << index))) return true;
    }
    return MegaHas(static_cast<RandomizerInf>(firstRegional +
                   (static_cast<int>(area) - static_cast<int>(RCAREA_KOKIRI_FOREST))));
}

extern "C" bool MegaSoul_CanUseNpc(void) {
    return MegaHasAreaSoul(RAND_GET_OPTION(RSK_SHUFFLE_NPC_SOUL).Get(),
                           RAND_INF_NPC_SOUL, RAND_INF_NPC_SOUL_REGION_0);
}

extern "C" bool MegaSoul_CanUseNpcForActor(const Actor* actor) {
    return MegaHasAreaSoul(RAND_GET_OPTION(RSK_SHUFFLE_NPC_SOUL).Get(),
                           RAND_INF_NPC_SOUL, RAND_INF_NPC_SOUL_REGION_0, actor);
}

static bool MegaRockSoulHasPhysicalArea(RandomizerCheckArea area) {
    switch (area) {
        case RCAREA_DEATH_MOUNTAIN_CRATER: return true;
        case RCAREA_DEATH_MOUNTAIN_TRAIL: return true;
        case RCAREA_DESERT_COLOSSUS: return true;
        case RCAREA_GERUDO_VALLEY: return true;
        case RCAREA_GORON_CITY: return true;
        case RCAREA_GRAVEYARD: return true;
        case RCAREA_HYRULE_CASTLE: return true;
        case RCAREA_HYRULE_FIELD: return true;
        case RCAREA_KAKARIKO_VILLAGE: return true;
        case RCAREA_KOKIRI_FOREST: return true;
        case RCAREA_LAKE_HYLIA: return true;
        case RCAREA_ZORAS_DOMAIN: return true;
        case RCAREA_ZORAS_RIVER: return true;
        default: return false;
    }
}

extern "C" bool MegaSoul_CanUseRock(void) {
    const int mode = RAND_GET_OPTION(RSK_SHUFFLE_ROCK_SOUL).Get();
    if (mode >= 2 && !MegaRockSoulHasPhysicalArea(MegaSoulArea())) return true;
    return MegaHasAreaSoul(mode, RAND_INF_ROCK_SOUL, RAND_INF_ROCK_SOUL_REGION_0);
}

extern "C" bool MegaSoul_CanUseRockAtActor(const Actor* actor) {
    const int mode = RAND_GET_OPTION(RSK_SHUFFLE_ROCK_SOUL).Get();
    if (mode >= 2 && !MegaRockSoulHasPhysicalArea(MegaSoulArea(actor))) return true;
    return MegaHasAreaSoul(mode, RAND_INF_ROCK_SOUL, RAND_INF_ROCK_SOUL_REGION_0, actor);
}

extern "C" bool MegaSoul_CanUsePot(void) {
    return MegaHasAreaSoul(RAND_GET_OPTION(RSK_SHUFFLE_POT_SOUL).Get(),
                           RAND_INF_POT_SOUL, RAND_INF_POT_SOUL_REGION_0);
}

static bool MegaSoul_CanUsePotActor(const Actor* actor) {
    return MegaHasAreaSoul(RAND_GET_OPTION(RSK_SHUFFLE_POT_SOUL).Get(),
                           RAND_INF_POT_SOUL, RAND_INF_POT_SOUL_REGION_0, actor);
}

extern "C" bool MegaSoul_CanUseBoulder(void) {
    return MegaHasAreaSoul(RAND_GET_OPTION(RSK_SHUFFLE_BOULDER_SOUL).Get(),
                           RAND_INF_BOULDER_SOUL, RAND_INF_NORMAL_BOULDER_SOUL_REGION_0);
}

static bool MegaSoul_CanUseBoulderActor(const Actor* actor) {
    return MegaHasAreaSoul(RAND_GET_OPTION(RSK_SHUFFLE_BOULDER_SOUL).Get(),
                           RAND_INF_BOULDER_SOUL, RAND_INF_NORMAL_BOULDER_SOUL_REGION_0, actor);
}

extern "C" bool MegaSoul_CanUseBoulderAtActor(const Actor* actor) {
    return MegaSoul_CanUseBoulderActor(actor);
}

// Match the normal boulder actor gate and the Spirit Temple sunlight route.
// Existing slots and standalone saves retain their original small-rock check.
extern "C" bool MegaSoul_CanUseSpiritCeiling(const Actor* actor) {
    if (Archipelago_IsCurrentSaveFile() &&
        CVarGetInteger(CVAR_RANDOMIZER_SETTING("RegionalSoulCatalogRevision"), 0) >= 1) {
        return MegaSoul_CanUseBoulderActor(actor);
    }
    return MegaSoul_CanUseRock();
}

extern "C" bool MegaSoul_CanUseRedBoulder(void) {
    return MegaHasAreaSoul(RAND_GET_OPTION(RSK_SHUFFLE_BOULDER_SOUL).Get(),
                           RAND_INF_RED_BOULDER_SOUL, RAND_INF_RED_BOULDER_SOUL_REGION_0);
}

static bool MegaSoul_CanUseRedBoulderActor(const Actor* actor) {
    return MegaHasAreaSoul(RAND_GET_OPTION(RSK_SHUFFLE_BOULDER_SOUL).Get(),
                           RAND_INF_RED_BOULDER_SOUL, RAND_INF_RED_BOULDER_SOUL_REGION_0, actor);
}

extern "C" bool MegaSoul_CanUseRedBoulderAtActor(const Actor* actor) {
    return MegaSoul_CanUseRedBoulderActor(actor);
}

extern "C" bool MegaSoul_CanUseSilverBoulder(void) {
    return MegaHasAreaSoul(RAND_GET_OPTION(RSK_SHUFFLE_BOULDER_SOUL).Get(),
                           RAND_INF_SILVER_BOULDER_SOUL, RAND_INF_SILVER_BOULDER_SOUL_REGION_0);
}

static bool MegaSoul_CanUseSilverBoulderActor(const Actor* actor) {
    return MegaHasAreaSoul(RAND_GET_OPTION(RSK_SHUFFLE_BOULDER_SOUL).Get(),
                           RAND_INF_SILVER_BOULDER_SOUL, RAND_INF_SILVER_BOULDER_SOUL_REGION_0, actor);
}

extern "C" bool MegaSoul_CanUseGoldenBoulder(void) {
    return MegaHasAreaSoul(RAND_GET_OPTION(RSK_SHUFFLE_BOULDER_SOUL).Get(),
                           RAND_INF_GOLDEN_BOULDER_SOUL, RAND_INF_GOLDEN_BOULDER_SOUL_REGION_0);
}

extern "C" bool MegaSoul_CanUseBush(void) {
    return !IS_RANDO || !RAND_GET_OPTION(RSK_SHUFFLE_BUSH_SOUL) || MegaHas(RAND_INF_BUSH_SOUL);
}

#include "soh/Enhancements/randomizer/GrassSoulCatalog.inc"

extern "C" bool MegaSoul_CanUseGrassCheck(int rc) {
    if (!IS_RANDO) return true;
    const int mode = RAND_GET_OPTION(RSK_SHUFFLE_GRASS_SOUL).Get();
    if (mode == 0) return true;
    if (mode == 1) return MegaHas(RAND_INF_GRASS_SOUL);
    const int size = std::max(1, static_cast<int>(RAND_GET_OPTION(RSK_GRASS_SOUL_SECTION_COUNT).Get()));
    for (int i = 0; i < kGrassSoulRowCount; ++i) {
        if (kGrassSoulRows[i].check != rc) continue;
        if (mode == 2 || mode == 4) {
            return (mode == 4 && MegaHas(RAND_INF_GRASS_SOUL)) ||
                   MegaHas(static_cast<RandomizerInf>(RAND_INF_GRASS_SOUL_REGION_0 + kGrassSoulRows[i].area));
        }
        return MegaHas(static_cast<RandomizerInf>(RAND_INF_GRASS_SOUL_SECTION_0 + i / size));
    }
    // Uncatalogued transient grass has no AP placement identity and therefore
    // no obtainable section receipt. Keep it operational rather than locking
    // it forever. All sanity-registered En_Kusa actors match the catalog.
    return true;
}

static bool HasGrassSoulForActor(const Actor* actor) {
    if (!IS_RANDO || RAND_GET_OPTION(RSK_SHUFFLE_GRASS_SOUL).Get() == 0) return true;
    if (RAND_GET_OPTION(RSK_SHUFFLE_GRASS_SOUL).Get() == 1) return MegaHas(RAND_INF_GRASS_SOUL);
    const auto identity = ObjectExtension::GetInstance().Get<CheckIdentity>(const_cast<Actor*>(actor));
    return MegaSoul_CanUseGrassCheck(identity ? identity->randomizerCheck : RC_UNKNOWN_CHECK);
}

extern "C" bool MegaSoul_CanUseCrate(void) {
    return !IS_RANDO || !RAND_GET_OPTION(RSK_SHUFFLE_CRATE_SOUL) || MegaHas(RAND_INF_CRATE_SOUL);
}

static bool IsMegaAnimalActor(s16 id) {
    switch (id) {
        case ACTOR_EN_COW:
        case ACTOR_EN_NIW:
        case ACTOR_EN_DOG:
        case ACTOR_EN_FISH:
        case ACTOR_EN_INSECT:
        case ACTOR_EN_BUTTE:
        case ACTOR_EN_FR:
        case ACTOR_EN_HORSE:
        case ACTOR_EN_HORSE_NORMAL:
            return true;
        default:
            return false;
    }
}

static bool IsMegaPotActor(s16 id) {
    // EN_TUBO_TRAP starts as a prop, but is an enemy with its own soul.
    // EN_WALL_TUBO is a bowling target. Only ordinary pots use Pot Soul.
    return id == ACTOR_OBJ_TSUBO;
}

static bool IsMegaCrateActor(s16 id) {
    return id == ACTOR_OBJ_KIBAKO || id == ACTOR_OBJ_KIBAKO2;
}

// Some freestanding rupees are placed *inside* physical boulders in the
// original scene. Their randomized item actors spawn independently of the
// boulder actor, so merely disabling boulder interactions is insufficient:
// Link can otherwise touch the visible pickup through the locked obstacle.
//
// Match a real freestanding check by its identity when shuffled, or by its
// original scene/spawn position for vanilla freestanding pickups. Do not lock
// other nearby drops, including the Kokiri Forest boulder-maze rupees.
static bool IsFreestandingItemCoveredByNormalBoulder(const Actor* actor) {
    if (actor == nullptr || actor->id != ACTOR_EN_ITEM00 || gPlayState == nullptr) return false;

    const auto* item = reinterpret_cast<const EnItem00*>(actor);
    switch (item->randoCheck) {
        case RC_LW_BOULDER_RUPEE:
        case RC_DMT_BLUE_RUPEE:
        case RC_DMT_RED_RUPEE:
            return true;
        case RC_UNKNOWN_CHECK:
            break; // Non-shuffled freestanding items retain their vanilla form.
        default:
            return false; // Known other check: do not match by proximity.
    }

    // These positions are the exact item spawn coordinates in
    // ShuffleFreestanding.cpp (not the boulder's dynamic coordinates).
    const int x = static_cast<int>(actor->home.pos.x);
    const int z = static_cast<int>(actor->home.pos.z);
    if (gPlayState->sceneNum == SCENE_LOST_WOODS) {
        return x == 1720 && z == -2510;
    }
    if (gPlayState->sceneNum == SCENE_DEATH_MOUNTAIN_TRAIL) {
        return (x == -625 && z == -55) || (x == -1060 && z == -51);
    }
    return false;
}

static bool IsMegaRockActor(s16 id) {
    return id == ACTOR_EN_ISHI || id == ACTOR_OBJ_BOMBIWA || id == ACTOR_OBJ_HAMISHI ||
           id == ACTOR_BG_JYA_BOMBCHUIWA || id == ACTOR_EN_GOROIWA ||
           id == ACTOR_BG_JYA_GOROIWA || id == ACTOR_BG_SPOT16_BOMBSTONE;
}

// Death Mountain's timed falling rocks use an enemy-category spawn controller
// and enemy-category projectiles, but their physical category is Boulder Soul.
// Do not reclassify the same actors in Ganon's Tower or other scenes.
static bool IsDeathMountainFallingRock(const Actor* actor) {
    return actor != nullptr && gPlayState != nullptr &&
           gPlayState->sceneNum == SCENE_DEATH_MOUNTAIN_TRAIL &&
           (actor->id == ACTOR_EN_ENCOUNT2 || actor->id == ACTOR_EN_FIRE_ROCK);
}

static bool IsMegaGrassActor(s16 id) {
    return id == ACTOR_EN_KUSA;
}

static bool IsMegaScrubActor(s16 id) {
    // ACTOR_EN_DNS is the business/sanity Deku Scrub used by the randomized
    // scrub checks. ACTOR_EN_SHOPNUTS is its above-ground sales form.
    return id == ACTOR_EN_DNS || id == ACTOR_EN_SHOPNUTS;
}

static bool IsMegaBushActor(const Actor* actor) {
    if (actor == nullptr || actor->id != ACTOR_EN_WOOD02) {
        return false;
    }
    const s16 type = actor->params & 0xFF;
    return type >= WOOD_BUSH_GREEN_SMALL && type <= WOOD_BUSH_BLACK_LARGE_SPAWNED;
}

static bool IsMegaTreeActor(const Actor* actor) {
    if (actor == nullptr || actor->id != ACTOR_EN_WOOD02) {
        return false;
    }
    const s16 type = actor->params & 0xFF;
    return type >= WOOD_TREE_CONICAL_LARGE && type <= WOOD_TREE_KAKARIKO_ADULT;
}

static bool IsMegaBeehiveActor(s16 id) {
    return id == ACTOR_OBJ_COMB;
}

static bool IsMegaSignActor(const Actor* actor) {
    if (actor == nullptr) return false;
    if (actor->id == ACTOR_EN_KANBAN) return true;

    // Wonder Talk actors are shared with ordinary hidden checks. Only freeze
    // ones identified by ShuffleSigns as actual sign/gravestone checks.
    if (actor->id != ACTOR_EN_A_OBJ && actor->id != ACTOR_EN_WONDER_TALK &&
        actor->id != ACTOR_EN_WONDER_TALK2) return false;
    const auto* identity = ObjectExtension::GetInstance().Get<CheckIdentity>(const_cast<Actor*>(actor));
    if (identity == nullptr || identity->randomizerCheck == RC_UNKNOWN_CHECK ||
        identity->randomizerCheck == RC_MAX) return false;
    const auto* location = Rando::StaticData::GetLocation(identity->randomizerCheck);
    return location != nullptr && location->GetRCType() == RCTYPE_SIGN;
}

// En_Sw is shared by ordinary Skulltulas/Skullwalltulas and Gold Skulltulas.
// Only the nonzero high type bits are Gold Skulltulas; ordinary Skulltulas are
// normal Enemy Drop checks and must not be filtered out with the GS system.
static bool IsGoldSkulltulaActor(const Actor* actor) {
    if (actor == nullptr) {
        return false;
    }
    if (actor->id == ACTOR_EN_SI) {
        return true;
    }
    return actor->id == ACTOR_EN_SW && (((actor->params & 0xE000) >> 13) != 0);
}

static bool IsOrdinarySkulltulaActor(const Actor* actor) {
    if (actor == nullptr) {
        return false;
    }

    // En_St is the normal/big/invisible Skulltula actor. En_Sw type 0 is the
    // wall-crawling Skullwalltula; nonzero En_Sw type bits are Gold Skulltulas.
    // Both ordinary families belong to Skulltula Soul and to Enemy Defeat sanity.
    return actor->id == ACTOR_EN_ST ||
           (actor->id == ACTOR_EN_SW && !IsGoldSkulltulaActor(actor));
}

static bool IsMegaNpcSoulActor(const Actor* actor) {
    if (actor == nullptr) {
        return false;
    }

    // Fishing_Init changes only the owner to params=EN_FISH_OWNER. Fish keep
    // params 100..116 (and aquarium=200); they must never inherit NPC Soul.
    if (actor->id == ACTOR_FISHING) {
        return actor->params < EN_FISH_PARAM;
    }

    // Animals, business scrubs and Gold Skulltulas have their own Soul systems.
    if (IsMegaAnimalActor(actor->id) || IsMegaScrubActor(actor->id) ||
        actor->id == ACTOR_EN_SW || actor->id == ACTOR_EN_SI) {
        return false;
    }

    if (actor->category == ACTORCAT_NPC) {
        return true;
    }

    // Some talk/merchant/story actors are not categorized as ACTORCAT_NPC.
    // Mirror the broader native location-side NPC list so "NPC Soul" really
    // means every NPC disappears, not merely actors in one category.
    switch (actor->id) {
        case ACTOR_BG_ZG:
        case ACTOR_DEMO_DU:
        case ACTOR_DEMO_EC:
        case ACTOR_DEMO_EXT:
        case ACTOR_DEMO_GO:
        case ACTOR_DEMO_IK:
        case ACTOR_DEMO_IM:
        case ACTOR_DEMO_SA:
        case ACTOR_EN_ANI:
        case ACTOR_EN_BOM_BOWL_MAN:
        case ACTOR_EN_CS:
        case ACTOR_EN_DAIKU:
        case ACTOR_EN_DAIKU_KAKARIKO:
        case ACTOR_EN_DIVING_GAME:
        case ACTOR_EN_DNT_JIJI:
        case ACTOR_EN_DS:
        case ACTOR_EN_DU:
        case ACTOR_EN_FU:
        case ACTOR_EN_GB:
        case ACTOR_EN_GE1:
        case ACTOR_EN_GE2:
        case ACTOR_EN_GE3:
        case ACTOR_EN_GM:
        case ACTOR_EN_GO:
        case ACTOR_EN_GO2:
        case ACTOR_EN_GUEST:
        case ACTOR_EN_HEISHI1:
        case ACTOR_EN_HEISHI2:
        case ACTOR_EN_HEISHI3:
        case ACTOR_EN_HEISHI4:
        case ACTOR_EN_HS:
        case ACTOR_EN_HS2:
        case ACTOR_EN_HY:
        case ACTOR_EN_IN:
        case ACTOR_EN_JS:
        case ACTOR_EN_JSJUTAN:
        case ACTOR_EN_KAKASI:
        case ACTOR_EN_KAKASI3:
        case ACTOR_EN_KO:
        case ACTOR_EN_KZ:
        case ACTOR_EN_MA1:
        case ACTOR_EN_MA2:
        case ACTOR_EN_MA3:
        case ACTOR_EN_MD:
        case ACTOR_EN_MK:
        case ACTOR_EN_MM:
        case ACTOR_EN_MM2:
        case ACTOR_EN_MS:
        case ACTOR_EN_MU:
        case ACTOR_EN_NB:
        case ACTOR_EN_NIW_GIRL:
        case ACTOR_EN_NIW_LADY:
        case ACTOR_EN_OE2:
        case ACTOR_EN_OSSAN:
        case ACTOR_EN_OWL:
        case ACTOR_EN_PO_RELAY:
        case ACTOR_EN_RL:
        case ACTOR_EN_RU1:
        case ACTOR_EN_RU2:
        case ACTOR_EN_SA:
        case ACTOR_EN_SSH:
        case ACTOR_EN_STH:
        case ACTOR_EN_SYATEKI_MAN:
        case ACTOR_EN_TA:
        case ACTOR_EN_TAKARA_MAN:
        case ACTOR_EN_TG:
        case ACTOR_EN_TK:
        case ACTOR_EN_TORYO:
        case ACTOR_EN_TR:
        case ACTOR_EN_XC:
        case ACTOR_EN_ZL1:
        case ACTOR_EN_ZL2:
        case ACTOR_EN_ZL3:
        case ACTOR_EN_ZL4:
        case ACTOR_EN_ZO:
        case ACTOR_FISHING:
        case ACTOR_ITEM_INBOX:
        case ACTOR_OBJ_DEKUJR:
            return true;
        default:
            return false;
    }
}

extern "C" bool MegaSoul_IsPathBlockingNpcPlacement(int16_t actorId, int16_t params, int16_t scene) {
    // These placements must still move to prevent walking around their paths.
    // Mido in Kokiri Forest and the other NPC placements do not stay solid.
    return (actorId == ACTOR_EN_KO && (params & 0xFF) == 3 && scene == SCENE_KOKIRI_FOREST) ||
           (actorId == ACTOR_EN_MD && scene == SCENE_LOST_WOODS);
}

extern "C" bool MegaSoul_IsPathBlockingNpc(const Actor* actor) {
    return actor != nullptr && MegaSoul_IsPathBlockingNpcPlacement(
        actor->id, actor->params, gPlayState != nullptr ? gPlayState->sceneNum : -1) &&
        (actor->id != ACTOR_EN_MD || LINK_IS_ADULT);
}

extern "C" bool MegaSoul_IsNpcSoulLocked(const Actor* actor) {
    return IS_RANDO && actor != nullptr && RAND_GET_OPTION(RSK_SHUFFLE_NPC_SOUL) &&
           !MegaSoul_CanUseNpcForActor(actor) && IsMegaNpcSoulActor(actor);
}

// All soul classes share one runtime lock, independent of collision and AP logic.
// This is declared here because enemy/boss identifiers are defined below.
static bool IsMegaSoulLockedActor(const Actor* actor);

extern "C" bool MegaSoul_CanInteractWithActor(const Actor* actor) {
    return !IsMegaSoulLockedActor(actor);
}

extern "C" bool MegaSoul_ShouldDisableActorCollision(const Actor* actor) {
    return IsMegaSoulLockedActor(actor);
}

extern "C" bool MegaSoul_ShouldHideActor(const Actor* actor) {
    if (actor != nullptr && actor->id == ACTOR_FISHING) return false;
    // Do not change Actor::draw. Render-time culling preserves its native
    // callback across scene transitions, even if a Soul arrives mid-scene.
    return IsMegaSoulLockedActor(actor);
}

// Retain all flags originally present before suppression so receiving a Soul
// restores interaction without requiring a save reload or actor respawn.
static std::unordered_map<Actor*, uint32_t> gSoulInteractionFlags;
static void UpdateSoulActorState(Actor* actor) {
    if (actor == nullptr) return;
    constexpr uint32_t kInteractive = ACTOR_FLAG_ATTENTION_ENABLED |
                                      ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED | ACTOR_FLAG_TALK;
    if (!IsMegaSoulLockedActor(actor)) {
        auto it = gSoulInteractionFlags.find(actor);
        if (it != gSoulInteractionFlags.end()) {
            actor->flags = (actor->flags & ~kInteractive) | it->second;
            gSoulInteractionFlags.erase(it);
        }
        return;
    }

    gSoulInteractionFlags.try_emplace(actor, actor->flags & kInteractive);
    actor->flags &= ~kInteractive;
    actor->isTargeted = false;
    actor->sfx = 0;
    actor->colChkInfo.damage = 0;
    actor->colChkInfo.displacement.x = 0.0f;
    actor->colChkInfo.displacement.y = 0.0f;
    actor->colChkInfo.displacement.z = 0.0f;

    Player* player = gPlayState != nullptr ? GET_PLAYER(gPlayState) : nullptr;
    if (player == nullptr) return;
    if (player->focusActor == actor) Player_ReleaseLockOn(player);
    if (player->talkActor == actor) {
        player->talkActor = nullptr;
        player->talkActorDistance = 10000.0f;
        player->exchangeItemId = EXCH_ITEM_NONE;
    }
    if (player->interactRangeActor == actor) {
        player->interactRangeActor = nullptr;
        player->getItemId = GI_NONE;
    }
}

static int GetEnemySoulMode() {
    // 0 = Off, 1 = All Enemies as 1, 2 = Individual Enemies.
    return RAND_GET_OPTION(RSK_SHUFFLE_ENEMY_SOUL).Get();
}

static RandomizerInf EnemySoulInfForActorId(int16_t actorId) {
    // Do not treat the generic Enemy Soul as a wildcard here. Mode 1 checks
    // RAND_INF_ENEMY_SOUL explicitly in HasRequiredEnemySoul(); mode 2 must only
    // honor the exact species flag. This also repairs saves where an older AP
    // client accidentally set the generic flag after receiving one individual Soul.
    switch (actorId) {
        case ACTOR_EN_TEST: return RAND_INF_ENEMY_SOUL_STALFOS;
        case ACTOR_EN_OKUTA: return RAND_INF_ENEMY_SOUL_OCTOROK;
        case ACTOR_EN_WALLMAS: return RAND_INF_ENEMY_SOUL_WALLMASTER;
        case ACTOR_EN_DODONGO: return RAND_INF_ENEMY_SOUL_DODONGO;
        case ACTOR_EN_FIREFLY: return RAND_INF_ENEMY_SOUL_KEESE;
        case ACTOR_EN_TITE: return RAND_INF_ENEMY_SOUL_TEKTITE;
        case ACTOR_EN_PEEHAT: return RAND_INF_ENEMY_SOUL_PEAHAT;
        case ACTOR_EN_ZF: return RAND_INF_ENEMY_SOUL_LIZALFOS_DINOLFOS;
        case ACTOR_EN_GOMA: return RAND_INF_ENEMY_SOUL_GOHMA_LARVA;
        case ACTOR_EN_BUBBLE: return RAND_INF_ENEMY_SOUL_SHABOM;
        case ACTOR_EN_DODOJR: return RAND_INF_ENEMY_SOUL_BABY_DODONGO;
        case ACTOR_EN_BILI:
        case ACTOR_EN_VALI: return RAND_INF_ENEMY_SOUL_BIRI_BARI;
        case ACTOR_EN_TP: return RAND_INF_ENEMY_SOUL_TAILPASARAN;
        case ACTOR_EN_BW: return RAND_INF_ENEMY_SOUL_TORCH_SLUG;
        case ACTOR_EN_MB: return RAND_INF_ENEMY_SOUL_MOBLIN;
        case ACTOR_EN_AM: return RAND_INF_ENEMY_SOUL_ARMOS;
        case ACTOR_EN_DEKUBABA:
        case ACTOR_EN_KAREBABA: return RAND_INF_ENEMY_SOUL_DEKU_BABA;
        case ACTOR_EN_DEKUNUTS:
        case ACTOR_EN_HINTNUTS: return RAND_INF_ENEMY_SOUL_DEKU_SCRUB;
        case ACTOR_EN_BB: return RAND_INF_ENEMY_SOUL_BUBBLE;
        case ACTOR_EN_VM: return RAND_INF_ENEMY_SOUL_BEAMOS;
        case ACTOR_EN_FLOORMAS: return RAND_INF_ENEMY_SOUL_FLOORMASTER;
        case ACTOR_EN_RD: return RAND_INF_ENEMY_SOUL_REDEAD_GIBDO;
        case ACTOR_EN_FD: return RAND_INF_ENEMY_SOUL_FLARE_DANCER;
        case ACTOR_EN_DH: return RAND_INF_ENEMY_SOUL_DEAD_HAND;
        case ACTOR_EN_SB: return RAND_INF_ENEMY_SOUL_SHELL_BLADE;
        case ACTOR_EN_RR: return RAND_INF_ENEMY_SOUL_LIKE_LIKE;
        case ACTOR_EN_NY: return RAND_INF_ENEMY_SOUL_SPIKE;
        case ACTOR_EN_ANUBICE: return RAND_INF_ENEMY_SOUL_ANUBIS;
        case ACTOR_EN_IK: return RAND_INF_ENEMY_SOUL_IRON_KNUCKLE;
        case ACTOR_EN_SKJ: return RAND_INF_ENEMY_SOUL_SKULL_KID;
        case ACTOR_EN_TUBO_TRAP: return RAND_INF_ENEMY_SOUL_FLYING_POT;
        case ACTOR_EN_FZ: return RAND_INF_ENEMY_SOUL_FREEZARD;
        case ACTOR_EN_EIYER:
        case ACTOR_EN_WEIYER: return RAND_INF_ENEMY_SOUL_STINGER;
        case ACTOR_EN_WF: return RAND_INF_ENEMY_SOUL_WOLFOS;
        case ACTOR_EN_CROW: return RAND_INF_ENEMY_SOUL_GUAY;
        case ACTOR_EN_BA: return RAND_INF_ENEMY_SOUL_JABU_TENTACLE;
        case ACTOR_EN_TORCH2: return RAND_INF_ENEMY_SOUL_DARK_LINK;
        case ACTOR_DOOR_KILLER: return RAND_INF_ENEMY_SOUL_DOOR_TRAP;
        case ACTOR_EN_YUKABYUN: return RAND_INF_ENEMY_SOUL_FLYING_FLOOR_TILE;
        case ACTOR_EN_GELDB: return RAND_INF_ENEMY_SOUL_GERUDO_THIEF;
        case ACTOR_EN_PO_SISTERS: return RAND_INF_ENEMY_SOUL_POE_SISTER;
        case ACTOR_EN_POH:
        case ACTOR_EN_PO_FIELD: return RAND_INF_ENEMY_SOUL_POE;
        case ACTOR_EN_REEBA: return RAND_INF_ENEMY_SOUL_LEEVER;
        case ACTOR_EN_SKB: return RAND_INF_ENEMY_SOUL_STALCHILD;
        case ACTOR_EN_BIGOKUTA: return RAND_INF_ENEMY_SOUL_BIG_OCTO;
        case ACTOR_EN_DHA: return RAND_INF_ENEMY_SOUL_DEAD_HAND;
        default: return RAND_INF_MAX;
    }
}

static bool IsStructuralArmosStatue(const Actor* actor) {
    // En_Am params 0 is ARMOS_STATUE: a pushable structural puzzle statue.
    // It is not an enemy and must never be hidden or gated by Armos Soul.
    return actor != nullptr && actor->id == ACTOR_EN_AM && actor->params == 0;
}

static RandomizerInf EnemySoulInfForActor(const Actor* actor) {
    if (actor == nullptr || IsStructuralArmosStatue(actor)) {
        return RAND_INF_MAX;
    }
    return EnemySoulInfForActorId(actor->id);
}

extern "C" bool MegaSoul_HasEnemyDefeatSoul(int16_t actorId) {
    // Ordinary Skulltulas use the dedicated Skulltula Soul, matching the runtime
    // spawn/damage gate and the AP per-placement rule.
    if (actorId == ACTOR_EN_ST || actorId == ACTOR_EN_SW) {
        return !RAND_GET_OPTION(RSK_SHUFFLE_SKULLTULA_SOUL) || MegaHas(RAND_INF_SKULLTULA_SOUL);
    }

    const int mode = GetEnemySoulMode();
    if (mode == 0) return true;
    if (mode == 1) return MegaHas(RAND_INF_ENEMY_SOUL);
    const RandomizerInf inf = EnemySoulInfForActorId(actorId);
    return inf == RAND_INF_MAX || MegaHas(inf);
}

static RandomizerCheck EnemyDropCheckForActor(const Actor* actor) {
    if (actor == nullptr || IsStructuralArmosStatue(actor)) {
        return RC_UNKNOWN_CHECK;
    }

    // Keep this taxonomy identical to the individual Enemy Soul mapping. Bosses,
    // Business Scrubs, Gold Skulltulas and flying pots are intentionally not
    // ordinary Enemy Drop checks.
    switch (actor->id) {
        case ACTOR_EN_TEST: return RC_ENEMY_DROP_STALFOS;
        case ACTOR_EN_OKUTA: return RC_ENEMY_DROP_OCTOROK;
        case ACTOR_EN_WALLMAS: return RC_ENEMY_DROP_WALLMASTER;
        case ACTOR_EN_DODONGO: return RC_ENEMY_DROP_DODONGO;
        case ACTOR_EN_FIREFLY: return RC_ENEMY_DROP_KEESE;
        case ACTOR_EN_TITE: return RC_ENEMY_DROP_TEKTITE;
        case ACTOR_EN_PEEHAT: return RC_ENEMY_DROP_PEAHAT;
        case ACTOR_EN_ZF: return RC_ENEMY_DROP_LIZALFOS_DINOLFOS;
        case ACTOR_EN_GOMA: return RC_ENEMY_DROP_GOHMA_LARVA;
        case ACTOR_EN_BUBBLE: return RC_ENEMY_DROP_SHABOM;
        case ACTOR_EN_DODOJR: return RC_ENEMY_DROP_BABY_DODONGO;
        case ACTOR_EN_BILI: return RC_ENEMY_DROP_BIRI_BARI;
        case ACTOR_EN_VALI: return RC_ENEMY_DROP_BIRI_BARI;
        case ACTOR_EN_TP: return RC_ENEMY_DROP_TAILPASARAN;
        case ACTOR_EN_BW: return RC_ENEMY_DROP_TORCH_SLUG;
        case ACTOR_EN_MB: return RC_ENEMY_DROP_MOBLIN;
        case ACTOR_EN_AM: return RC_ENEMY_DROP_ARMOS;
        case ACTOR_EN_DEKUBABA: return RC_ENEMY_DROP_DEKU_BABA;
        case ACTOR_EN_KAREBABA: return RC_ENEMY_DROP_DEKU_BABA;
        case ACTOR_EN_DEKUNUTS: return RC_ENEMY_DROP_DEKU_SCRUB;
        case ACTOR_EN_HINTNUTS: return RC_ENEMY_DROP_DEKU_SCRUB;
        case ACTOR_EN_BB: return RC_ENEMY_DROP_BUBBLE;
        case ACTOR_EN_VM: return RC_ENEMY_DROP_BEAMOS;
        case ACTOR_EN_FLOORMAS: return RC_ENEMY_DROP_FLOORMASTER;
        case ACTOR_EN_RD: return RC_ENEMY_DROP_REDEAD_GIBDO;
        case ACTOR_EN_FD: return RC_ENEMY_DROP_FLARE_DANCER;
        case ACTOR_EN_DH: return RC_ENEMY_DROP_DEAD_HAND;
        case ACTOR_EN_SB: return RC_ENEMY_DROP_SHELL_BLADE;
        case ACTOR_EN_RR: return RC_ENEMY_DROP_LIKE_LIKE;
        case ACTOR_EN_NY: return RC_ENEMY_DROP_SPIKE;
        case ACTOR_EN_ANUBICE: return RC_ENEMY_DROP_ANUBIS;
        case ACTOR_EN_IK: return RC_ENEMY_DROP_IRON_KNUCKLE;
        case ACTOR_EN_SKJ: return RC_ENEMY_DROP_SKULL_KID;
        case ACTOR_EN_FZ: return RC_ENEMY_DROP_FREEZARD;
        case ACTOR_EN_EIYER: return RC_ENEMY_DROP_STINGER;
        case ACTOR_EN_WEIYER: return RC_ENEMY_DROP_STINGER;
        case ACTOR_EN_WF: return RC_ENEMY_DROP_WOLFOS;
        case ACTOR_EN_CROW: return RC_ENEMY_DROP_GUAY;
        case ACTOR_EN_BA: return RC_ENEMY_DROP_JABU_JABU_TENTACLE;
        case ACTOR_EN_TORCH2: return RC_ENEMY_DROP_DARK_LINK;
        default: return RC_UNKNOWN_CHECK;
    }
}

static RandomizerInf AnimalSoulInfForActor(const Actor* actor) {
    if (actor == nullptr) return RAND_INF_MAX;
    // Same rule as enemies: generic Animal Soul is only valid in mode 1.
    switch (actor->id) {
        case ACTOR_EN_COW: return RAND_INF_ANIMAL_SOUL_COW;
        case ACTOR_EN_NIW: return RAND_INF_ANIMAL_SOUL_CUCCO;
        case ACTOR_EN_DOG: return RAND_INF_ANIMAL_SOUL_DOG;
        case ACTOR_EN_FISH: return RAND_INF_ANIMAL_SOUL_FISH;
        case ACTOR_EN_INSECT: return RAND_INF_ANIMAL_SOUL_BUG;
        case ACTOR_EN_BUTTE: return RAND_INF_ANIMAL_SOUL_BUTTERFLY;
        case ACTOR_EN_FR: return RAND_INF_ANIMAL_SOUL_FROG;
        case ACTOR_EN_HORSE:
        case ACTOR_EN_HORSE_NORMAL: return RAND_INF_ANIMAL_SOUL_HORSE;
        default: return RAND_INF_MAX;
    }
}

// Zelda spawns these Stalfos herself in the post-Ganondorf collapse. They
// must remain fightable even when a random seed has not granted Stalfos Soul:
// freezing them prevents Zelda from opening the scripted escape doors.
// This exemption does NOT affect ordinary Stalfos in Ganon's Tower.
static bool IsScriptedFinalEscapeStalfos(const Actor* actor) {
    return actor != nullptr && gPlayState != nullptr &&
           gPlayState->sceneNum == SCENE_GANONS_TOWER_COLLAPSE_INTERIOR &&
           actor->id == ACTOR_EN_TEST && actor->params == 5;
}

static bool HasRequiredEnemySoul(const Actor* actor) {
    if (actor == nullptr || IsScriptedFinalEscapeStalfos(actor)) {
        return true;
    }

    // En_Sw ordinary Skulltulas use the dedicated Skulltula Soul rather than
    // silently bypassing Soul gating in individual-enemy mode.
    if (IsOrdinarySkulltulaActor(actor)) {
        return !RAND_GET_OPTION(RSK_SHUFFLE_SKULLTULA_SOUL) || MegaHas(RAND_INF_SKULLTULA_SOUL);
    }

    const int mode = GetEnemySoulMode();
    if (mode == 0) return true;
    if (mode == 1) return MegaHas(RAND_INF_ENEMY_SOUL);
    const RandomizerInf inf = EnemySoulInfForActor(actor);
    // Unknown/special enemy actors remain usable until an explicit Soul mapping
    // exists; every finite Enemy Defeat placement in the current table is audited
    // against the explicit mappings/category systems.
    return inf == RAND_INF_MAX || MegaHas(inf);
}

static bool HasRequiredAnimalSoul(const Actor* actor) {
    const int mode = RAND_GET_OPTION(RSK_SHUFFLE_ANIMAL_SOUL).Get();
    if (mode == 0) return true;
    if (mode == 1) return MegaHas(RAND_INF_ANIMAL_SOUL);
    const RandomizerInf inf = AnimalSoulInfForActor(actor);
    return inf == RAND_INF_MAX || MegaHas(inf);
}

static bool IsMegaEnemySoulActor(const Actor* actor) {
    if (actor == nullptr || IsStructuralArmosStatue(actor) || IsDeathMountainFallingRock(actor)) {
        return false;
    }

    if (IsMegaScrubActor(actor->id) || IsGoldSkulltulaActor(actor) || IsMegaPotActor(actor->id)) {
        return false;
    }

    // Most enemies are ACTORCAT_ENEMY. A few hostile actors, such as Door_Killer,
    // use another actor category; an explicit Enemy Soul mapping still makes
    // them full members of the Enemy Soul/Enemy Defeat system.
    return IsOrdinarySkulltulaActor(actor) || actor->category == ACTORCAT_ENEMY ||
           EnemySoulInfForActorId(actor->id) != RAND_INF_MAX;
}

static bool IsSkulltulaSoulLocked(const Actor* actor) {
    if (actor == nullptr || !RAND_GET_OPTION(RSK_SHUFFLE_SKULLTULA_SOUL)) {
        return false;
    }

    // Skulltula Soul owns every Skulltula-family actor, including Gold
    // Skulltulas.  Keep this separate from Enemy Soul so Gold Skulltulas do
    // not accidentally bypass the runtime lock merely because they are not
    // Enemy Drop locations.
    return (actor->id == ACTOR_EN_ST || actor->id == ACTOR_EN_SW || actor->id == ACTOR_EN_SI) &&
           !MegaHas(RAND_INF_SKULLTULA_SOUL);
}

static bool IsMegaEnemySoulLocked(const Actor* actor) {
    return (GetEnemySoulMode() != 0 &&
            IsMegaEnemySoulActor(actor) &&
            !HasRequiredEnemySoul(actor)) ||
           IsSkulltulaSoulLocked(actor);
}

static bool IsMegaEnemySoulGone(const Actor* actor) {
    return IsMegaEnemySoulLocked(actor);
}

// Boss Souls are scene-bound. Do not suppress structural boss-category actors
// such as Dark Link in an unrelated room, or Nabooru in Twinrova's room.
static RandomizerInf GetBossSoulForScene() {
    if (gPlayState == nullptr) return RAND_INF_MAX;
    if (RAND_GET_OPTION(RSK_GANONS_SOUL).IsNot(RO_GANONS_SOUL_STARTWITH)) {
        if (gPlayState->sceneNum == SCENE_GANONDORF_BOSS ||
            gPlayState->sceneNum == SCENE_GANON_BOSS) return RAND_INF_GANON_SOUL;
    }
    if (!RAND_GET_OPTION(RSK_SHUFFLE_BOSS_SOULS)) return RAND_INF_MAX;
    switch (gPlayState->sceneNum) {
        case SCENE_DEKU_TREE_BOSS: return RAND_INF_GOHMA_SOUL;
        case SCENE_DODONGOS_CAVERN_BOSS: return RAND_INF_KING_DODONGO_SOUL;
        case SCENE_JABU_JABU_BOSS: return RAND_INF_BARINADE_SOUL;
        case SCENE_FOREST_TEMPLE_BOSS: return RAND_INF_PHANTOM_GANON_SOUL;
        case SCENE_FIRE_TEMPLE_BOSS: return RAND_INF_VOLVAGIA_SOUL;
        case SCENE_WATER_TEMPLE_BOSS: return RAND_INF_MORPHA_SOUL;
        case SCENE_SHADOW_TEMPLE_BOSS: return RAND_INF_BONGO_BONGO_SOUL;
        case SCENE_SPIRIT_TEMPLE_BOSS: return RAND_INF_TWINROVA_SOUL;
        default: return RAND_INF_MAX;
    }
}

static bool IsMegaSoulLockedActor(const Actor* actor) {
    if (!IS_RANDO || actor == nullptr) return false;
    // Obj_Mure owns dynamically spawned animals and grass children. It must
    // finish group bookkeeping even while those individual children are inert.
    if (actor->id == ACTOR_OBJ_MURE) return false;

    if (IsDeathMountainFallingRock(actor)) return !MegaSoul_CanUseBoulder();
    // A locked boulder must also lock its independently spawned freestanding
    // item. The normal Soul unlocks both rendering and pickup at once; the
    // existing ShouldActorUpdate and Actor_Draw hooks enforce those separately.
    if (!MegaSoul_CanUseBoulderActor(actor) && IsFreestandingItemCoveredByNormalBoulder(actor)) return true;
    if (IsMegaRockActor(actor->id)) {
        // En_Ishi small carryable rocks use Rock Soul; their large variants
        // and every heavy/bombable boulder belong to Boulder Soul.
        const bool boulder = actor->id != ACTOR_EN_ISHI || (actor->params & 1);
        // En_Ishi size=large is Silver Gauntlets; bombable/bronze use Normal.
        if (actor->id == ACTOR_OBJ_HAMISHI) {
            if (!MegaSoul_CanUseRedBoulderActor(actor)) return true;
        } else if (actor->id == ACTOR_EN_ISHI && boulder) {
            if (!MegaSoul_CanUseSilverBoulderActor(actor)) return true;
        } else if (boulder ? !MegaSoul_CanUseBoulderActor(actor) : !MegaSoul_CanUseRockAtActor(actor)) {
            return true;
        }
    }
    if (IsMegaCrateActor(actor->id) && !MegaSoul_CanUseCrate()) return true;

    if (RAND_GET_OPTION(RSK_SHUFFLE_BEAN_SOULS) && gPlayState != nullptr &&
        (actor->id == ACTOR_OBJ_BEAN || actor->id == ACTOR_OBJ_MAKEKINSUTA)) {
        const BeanPatch* patch = actor->id == ACTOR_OBJ_BEAN
            ? FindBeanPatch(gPlayState->sceneNum, actor->params & 0x3F)
            : FindBeanPatch(gPlayState->sceneNum, actor->params == 0x4e01 ? 4 : 18);
        if (patch != nullptr && !MegaHas(patch->soulRandInf)) return true;
    }

    const RandomizerInf bossSoul = GetBossSoulForScene();
    if (bossSoul != RAND_INF_MAX && !MegaHas(bossSoul) &&
        ((actor->category == ACTORCAT_BOSS && actor->id != ACTOR_EN_IK) ||
         (actor->id == ACTOR_EN_FHG && bossSoul == RAND_INF_PHANTOM_GANON_SOUL))) return true;

    if (RAND_GET_OPTION(RSK_SHUFFLE_NPC_SOUL) && MegaSoul_IsNpcSoulLocked(actor)) return true;
    if (RAND_GET_OPTION(RSK_SHUFFLE_ANIMAL_SOUL) && IsMegaAnimalActor(actor->id) &&
        !HasRequiredAnimalSoul(actor)) return true;
    if (IsMegaPotActor(actor->id) && !MegaSoul_CanUsePotActor(actor)) return true;
    if (IsMegaGrassActor(actor->id) && !HasGrassSoulForActor(actor)) return true;
    if (IsMegaBushActor(actor) && !MegaSoul_CanUseBush()) return true;
    if (RAND_GET_OPTION(RSK_SHUFFLE_TREE_SOUL) && !MegaHas(RAND_INF_TREE_SOUL) &&
        IsMegaTreeActor(actor)) return true;
    if (RAND_GET_OPTION(RSK_SHUFFLE_BEEHIVE_SOUL) && !MegaHas(RAND_INF_BEEHIVE_SOUL) &&
        IsMegaBeehiveActor(actor->id)) return true;
    if (RAND_GET_OPTION(RSK_SHUFFLE_BUSINESS_SCRUB_SOUL) && !MegaHas(RAND_INF_BUSINESS_SCRUB_SOUL) &&
        IsMegaScrubActor(actor->id)) return true;
    if (RAND_GET_OPTION(RSK_SHUFFLE_SIGN_SOUL) && !MegaHas(RAND_INF_SIGN_SOUL) &&
        IsMegaSignActor(actor)) return true;

    return IsMegaEnemySoulLocked(actor);
}

extern "C" bool MegaSoul_CanDamageEnemy(Actor* actor) {
    // Both locked behaviors reject damage from Link.  "Invincible" continues
    // running AI/collision; "Gone" is additionally hidden/frozen below.
    return !IsMegaEnemySoulLocked(actor);
}

static bool IsMegaHiddenGrottoActor(const Actor* actor) {
    // Door_Ana params 0x100/0x200 mark grottos that begin hidden and must
    // normally be revealed by Song of Storms or bombs/hammer. Open holes have neither bit.
    return actor != nullptr && actor->id == ACTOR_DOOR_ANA && (actor->params & 0x0300) != 0;
}

// Includes reserved inactive noncombat and retired offspring slots. Preserve
// ordering/capacity: old saves store receipts by this legacy array index.
// Capacity is derived from the append-only placement table below.

struct EnemyDefeatPlacement {
    int16_t scene;
    int8_t room;
    int8_t grottoId;
    int16_t actorListIndex;
    int16_t actorId;
    uint16_t params;
    int64_t locationId;
};

static constexpr EnemyDefeatPlacement kEnemyDefeatPlacements[] = {
#include "soh/Enhancements/randomizer/EnemyDefeatPlacements.inc"
};
static constexpr size_t kEnemyPlacementCount = sizeof(kEnemyDefeatPlacements) / sizeof(kEnemyDefeatPlacements[0]);
static constexpr size_t AP_ENEMY_DEFEAT_COUNT = kEnemyPlacementCount;
static constexpr size_t kDropReceipts = 4 * AP_ENEMY_DEFEAT_COUNT;
static int64_t CurrentDrop(int64_t base) {
    if (base < 0) return base;
    const auto mode = CVarGetInteger(CVAR_RANDOMIZER_SETTING("EnemyDropMode"), 0);
    const bool night = gSaveContext.nightFlag &&
        !(SohExtreme::SharesDefeatTime(base) && CVarGetInteger(CVAR_RANDOMIZER_SETTING("EnemyDropRevision"), 0));
    return base + SohExtreme::DropOffsets[SohExtreme::DropVariant(mode, LINK_IS_CHILD, night)];
}
static size_t ReceiptIndex(size_t index, int64_t id) {
    const int slot = SohExtreme::DropSlot(id);
    return index + (slot > 0 ? slot * AP_ENEMY_DEFEAT_COUNT : 0);
}

static_assert(kEnemyPlacementCount >= 570, "Do not remove legacy receipt slots");

static std::array<uint8_t, kDropReceipts> gEnemyDefeatCompleted{};
static std::mutex gEnemyDefeatSaveMutex;
static int gEnemyDefeatSaveSection = -1;
static std::array<Actor*, kDropReceipts> gLiveEnemyPickups{};
static std::array<Actor*, AP_ENEMY_DEFEAT_COUNT> gLiveEnemyPlacements{};
static std::array<uint8_t, kDropReceipts> gInactiveEnemyDefeats{};
// Use a separate journal per run. A dropped pickup can still be waiting
// in a different world when this enemy is defeated again.
extern "C" void MegaSoul_SwapRunReceipts(std::string* journal) {
    std::lock_guard<std::mutex> lock(gEnemyDefeatSaveMutex);
    journal->resize(kDropReceipts, '0');
    for (size_t i = 0; i < kDropReceipts; ++i) {
        const char next = (*journal)[i];
        (*journal)[i] = '0' + gEnemyDefeatCompleted[i];
        gEnemyDefeatCompleted[i] = next == '1' || next == '2' ? next - '0' : 0;
    }
    gLiveEnemyPickups.fill(nullptr);
    gLiveEnemyPlacements.fill(nullptr);
}
extern "C" void MegaSoul_SwapWorldReceipts(void) {
    std::lock_guard<std::mutex> lock(gEnemyDefeatSaveMutex);
    gEnemyDefeatCompleted.swap(gInactiveEnemyDefeats);
    gLiveEnemyPickups.fill(nullptr);
    gLiveEnemyPlacements.fill(nullptr);
}

static void PersistEnemyDefeatJournal() {
    if (gEnemyDefeatSaveSection >= 0 && Archipelago_IsCurrentSaveActive() && gSaveContext.fileNum < 3)
        SaveManager::Instance->SaveSection(gSaveContext.fileNum, gEnemyDefeatSaveSection, true);
}
// 0 = not defeated; 1 = collected/outbox; 2 = defeated, physical pickup still owed.
// Version-2 saves contain only 0/1 and retain their original 570 receipt indices.
static void MarkEnemyDefeatEarned(size_t index) {
    bool changed = false;
    {
        std::lock_guard<std::mutex> lock(gEnemyDefeatSaveMutex);
        if (index < gEnemyDefeatCompleted.size() && gEnemyDefeatCompleted[index] == 0) {
            gEnemyDefeatCompleted[index] = 2;
            changed = true;
        }
    }
    if (changed) PersistEnemyDefeatJournal();
}

static bool EnemyDefeatWasCollected(size_t index) {
    std::lock_guard<std::mutex> lock(gEnemyDefeatSaveMutex);
    return index < gEnemyDefeatCompleted.size() && gEnemyDefeatCompleted[index] == 1;
}
static void MarkEnemyDefeatCollected(size_t index) {
    std::lock_guard<std::mutex> lock(gEnemyDefeatSaveMutex);
    if (index < gEnemyDefeatCompleted.size()) gEnemyDefeatCompleted[index] = 1;
}

// Persist the exact finite spawn identity on the actor itself.  This is deliberately
// captured before actor initialization, before params can be masked or enemies change
// rooms, transform, or spawn replacement/child actors.  Using ObjectExtension also
// means Actor* reuse can never inherit an old enemy's placement identity.
struct EnemyDefeatIdentity : SohExtreme::EnemyLifeDropState {
    int32_t placementIndex = -1;
    int16_t scene = -1;
    int8_t room = -1;
    int8_t grottoId = -1;
    int16_t actorListIndex = -1;
    int16_t actorId = -1;
    uint16_t params = 0;
    Vec3f spawnPos{};
    int64_t locationId = -1;
    // One physical AP pickup / normal drop per actor life, regardless of which
    // damage source reaches the death state first.
};

static ObjectExtension::Register<EnemyDefeatIdentity> gEnemyDefeatIdentityRegister;
struct EnemySourceIdentity {
    SohExtreme::EnemySpawnKey key;
    bool enemyCreated = false;
    bool hostileAtSpawn = false;
};
static ObjectExtension::Register<EnemySourceIdentity> gEnemySourceIdentityRegister;
extern "C" bool MegaSoul_IsEnemySpawnSource(const Actor* source) {
    if (source == nullptr) return false;
    const auto* origin = ObjectExtension::GetInstance().Get<EnemySourceIdentity>(source);
    // Follow immutable provenance, NOT parent pointers (Floormasters have a
    // circular parent/child ring). An enemy-created helper cannot spawn checks.
    // Likewise a monster remains a hostile source after init changes its params
    // or a death/transform animation changes its current actor category.
    return (origin != nullptr && (origin->enemyCreated || origin->hostileAtSpawn)) ||
           source->category == ACTORCAT_BOSS || IsMegaEnemySoulActor(source);
}

static bool IsPoeSisterIntroActor(const Actor* actor) {
    if (actor == nullptr || actor->id != ACTOR_EN_PO_SISTERS) return false;
    const auto* source = ObjectExtension::GetInstance().Get<EnemySourceIdentity>(actor);
    const uint16_t params = source != nullptr ? source->key.params : static_cast<uint16_t>(actor->params);
    return (params & 0x1000) != 0;
}

static SohExtreme::EnemySpawnKey EnemySpawnKeyFor(const Actor* actor) {
    const int16_t scene = gPlayState != nullptr ? static_cast<int16_t>(gPlayState->sceneNum) : -1;
    return { scene, actor->room,
        scene == SCENE_GROTTOS ? static_cast<int16_t>(Grotto_CurrentGrotto()) : static_cast<int16_t>(-1),
        GetActorListIndex(actor), actor->id, static_cast<uint16_t>(actor->params),
        static_cast<int32_t>(actor->home.pos.x), static_cast<int32_t>(actor->home.pos.y),
        static_cast<int32_t>(actor->home.pos.z) };
}


struct EnemyDefeatDropIdentity {
    int32_t placementIndex = -1;
    int64_t locationId = -1;

    // If the physical AP reward has not been collected after about five
    // seconds, it becomes a pickup magnet and flies to Link.
    uint16_t ageFrames = 0;
    bool magnetizedToPlayer = false;
};

static ObjectExtension::Register<EnemyDefeatDropIdentity> gEnemyDefeatDropIdentityRegister;

extern void EnItem00_DrawRandomizedItem(EnItem00* enItem00, PlayState* play);

extern "C" bool Archipelago_CurrentWorldPending(int64_t id);

static bool EnemyDefeatLocationStillPending(int32_t placementIndex, int64_t locationId) {
    if (SohExtreme::IsRetiredEnemyPlacement(placementIndex)) return false;
    if (placementIndex < 0 || placementIndex >= static_cast<int32_t>(kEnemyPlacementCount) ||
        locationId < 0) {
        return false;
    }

    // MQ can reuse a vanilla enemy's exact spawn key without having a drop
    // check for it. Resolve the world before spawning or journaling a pickup.
    return Archipelago_IsCurrentSaveActive() && Archipelago_CurrentWorldPending(locationId) &&
           !EnemyDefeatWasCollected(ReceiptIndex(placementIndex, locationId));
}

static void DrawEnemyDefeatPickup(EnItem00* item00, PlayState* play) {
    const auto* identity = ObjectExtension::GetInstance().Get<EnemyDefeatDropIdentity>(&item00->actor);
    if (identity != nullptr) {
        // Scouts may arrive after the enemy dies. Resolve on draw so the same
        // pickup updates, including the normal native progressive-item model.
        const auto display = static_cast<RandomizerGet>(Archipelago_GetLocationDisplayItem(identity->locationId));
        item00->itemEntry = Rando::StaticData::RetrieveItem(display).GetGIEntry_Copy();
    }
    EnItem00_DrawRandomizedItem(item00, play);
}

static EnItem00* SpawnEnemyDefeatPickup(Actor* enemy, int32_t placementIndex, int64_t locationId) {
    if (enemy == nullptr || gPlayState == nullptr ||
        !EnemyDefeatLocationStillPending(placementIndex, locationId)) {
        return nullptr;
    }

    if (gLiveEnemyPickups[ReceiptIndex(placementIndex, locationId)] != nullptr)
        return reinterpret_cast<EnItem00*>(gLiveEnemyPickups[ReceiptIndex(placementIndex, locationId)]);
    Vec3f pos = enemy->world.pos;
    EnItem00* item00 =
        reinterpret_cast<EnItem00*>(Item_DropCollectible2(gPlayState, &pos, ITEM00_SOH_DUMMY));
    if (item00 == nullptr) {
        return nullptr;
    }

    EnemyDefeatDropIdentity dropIdentity;
    dropIdentity.placementIndex = placementIndex;
    dropIdentity.locationId = locationId;
    ObjectExtension::GetInstance().Set<EnemyDefeatDropIdentity>(&item00->actor, std::move(dropIdentity));

    // The entry is display-only. EnemyDefeatDropIdentity owns collection and
    // reports the AP location; only ReceivedItems grants the actual reward.
    item00->randoInf = RAND_INF_MAX;
    item00->randoCheck = RC_UNKNOWN_CHECK;
    const auto display = static_cast<RandomizerGet>(Archipelago_GetLocationDisplayItem(locationId));
    item00->itemEntry = Rando::StaticData::RetrieveItem(display).GetGIEntry_Copy();
    item00->actor.draw = reinterpret_cast<ActorFunc>(DrawEnemyDefeatPickup);
    item00->actor.velocity.y = 8.0f;
    item00->actor.speedXZ = 2.0f;
    item00->actor.world.rot.y = static_cast<int16_t>(Rand_CenteredFloat(65536.0f));
    gLiveEnemyPickups[ReceiptIndex(placementIndex, locationId)] = &item00->actor;
    return item00;
}

extern "C" int64_t MegaSoul_EnemyPickupLocation(const Actor* actor) {
    const auto* drop = ObjectExtension::GetInstance().Get<EnemyDefeatDropIdentity>(actor);
    return drop ? drop->locationId : 0;
}

extern "C" bool MegaSoul_IsEnemyDefeatPickup(const Actor* itemActor) {
    return itemActor != nullptr &&
        ObjectExtension::GetInstance().Get<EnemyDefeatDropIdentity>(itemActor) != nullptr;
}

extern "C" bool MegaSoul_TryCollectEnemyDefeatPickup(Actor* itemActor) {
    if (itemActor == nullptr) return false;
    const auto* identity = ObjectExtension::GetInstance().Get<EnemyDefeatDropIdentity>(itemActor);
    if (identity == nullptr || identity->placementIndex < 0 ||
        static_cast<size_t>(identity->placementIndex) >= kEnemyPlacementCount) return false;
    const int32_t index = identity->placementIndex;
    const int64_t locationId = identity->locationId;
    if (SohExtreme::IsRetiredEnemyPlacement(index)) return false;
    if (!Archipelago_IsCurrentSaveActive() || !Archipelago_IsLocationActive(locationId)) return false;
    if (!Archipelago_IsLocationReported(locationId)) Archipelago_ReportLocation(locationId);
    // Consume once accepted into the save's outbox; a slow acknowledgment must
    // not leave a collected reward hovering over Link or lose the local journal.
    // Server-confirmed checks remain separate for the Check Finder.
    if (!SohExtreme::CanConsumeEnemyPickup(Archipelago_IsCurrentSaveActive(),
            Archipelago_IsLocationActive(locationId), Archipelago_IsLocationSubmitted(locationId))) return false;
    MarkEnemyDefeatCollected(ReceiptIndex(index, locationId));
    gLiveEnemyPickups[ReceiptIndex(index, locationId)] = nullptr;
    PersistEnemyDefeatJournal();
    ObjectExtension::GetInstance().Remove<EnemyDefeatDropIdentity>(itemActor);
    return true;
}

// Stun and defeat share a spawn identity but have independent completion bits.
static int64_t PendingStun(int64_t location) {
    if (!IS_RANDO || location < 9'800'000 || location >= 9'801'000) return -1;
    const int mode = CVarGetInteger(CVAR_RANDOMIZER_SETTING("StunEnemyCheck"), 0);
    if (!mode || !Archipelago_IsCurrentSaveActive()) return -1;
    const auto id = location + 100'000 + ((mode == 2 && !LINK_IS_CHILD) ? 70'000'000 : 0);
    return Archipelago_CurrentWorldPending(id) ? id : -1;
}

static int64_t PendingActorStun(const Actor* actor) {
    if (!actor || !IS_RANDO || !HasRequiredEnemySoul(actor) || IsSkulltulaSoulLocked(actor)) return -1;
    const auto* identity = ObjectExtension::GetInstance().Get<EnemyDefeatIdentity>(actor);
    return identity && identity->placementIndex >= 0 ? PendingStun(identity->locationId) : -1;
}

extern "C" bool MegaSoul_HasPendingStun(const Actor* actor) {
    return PendingActorStun(actor) > 0;
}

// Called only from the actor's accepted stun transition, not an AC_HIT probe.
extern "C" void MegaSoul_ReportStun(const Actor* actor) {
    const auto id = PendingActorStun(actor);
    if (id > 0) Archipelago_ReportLocation(id);
}

extern "C" bool MegaSoul_IsEnemyDefeatLocationPending(const Actor* actor) {
    if (actor == nullptr) return false;
    const auto* identity = ObjectExtension::GetInstance().Get<EnemyDefeatIdentity>(actor);
    return identity != nullptr && EnemyDefeatLocationStillPending(identity->placementIndex, CurrentDrop(identity->locationId));
}

extern "C" EnemyCheckGlow MegaSoul_GetEnemyCheckGlow(const Actor* actor) {
    if (actor == nullptr || !IS_RANDO || actor->draw == nullptr || actor->update == nullptr)
        return ENEMY_CHECK_GLOW_NONE;
    const auto* identity = ObjectExtension::GetInstance().Get<EnemyDefeatIdentity>(actor);
    if (identity == nullptr || !HasRequiredEnemySoul(actor) || IsSkulltulaSoulLocked(actor))
        return ENEMY_CHECK_GLOW_NONE;

    // The drop has priority until pickup. A separate stun check can remain
    // available for the same spawn, even after this age/time drop is done.
    if (RAND_GET_OPTION(RSK_SHUFFLE_ENEMY_DROPS) &&
        EnemyDefeatLocationStillPending(identity->placementIndex, CurrentDrop(identity->locationId))) {
        return ENEMY_CHECK_GLOW_DROP;
    }
    return PendingStun(identity->locationId) > 0 ? ENEMY_CHECK_GLOW_STUN : ENEMY_CHECK_GLOW_NONE;
}

extern "C" bool MegaSoul_HandlesEnemyLoot(const Actor* actor) {
    return actor != nullptr && IS_RANDO && IsMegaEnemySoulActor(actor) &&
        (RAND_GET_OPTION(RSK_SHUFFLE_ENEMY_DROPS).Get() != 0 || MegaSoul_IsEnemyDefeatLocationPending(actor));
}

extern "C" int MegaSoul_ConsumeNormalEnemyDrop(Actor* actor) {
    if (actor == nullptr || !IS_RANDO) return 0;
    const bool eligible = IsMegaEnemySoulActor(actor) && !IsMegaScrubActor(actor->id) &&
        !IsGoldSkulltulaActor(actor) && !IsMegaPotActor(actor->id) && !IsStructuralArmosStatue(actor);
    if (!eligible) return 0;
    auto* identity = ObjectExtension::GetInstance().Get<EnemyDefeatIdentity>(actor);
    if (identity == nullptr) return 0; // not initialized by the supported engine path
    return SohExtreme::ConsumeNormalEnemyDrop(*identity, eligible,
        RAND_GET_OPTION(RSK_SHUFFLE_ENEMY_DROPS).Get() != 0, HasRequiredEnemySoul(actor),
        MegaSoul_IsEnemyDefeatLocationPending(actor));
}

static void ReplayCollectedEnemyChecks() {
    if (!Archipelago_IsCurrentSaveActive()) return;
    std::array<uint8_t, kDropReceipts> receipts;
    {
        std::lock_guard<std::mutex> lock(gEnemyDefeatSaveMutex);
        receipts = gEnemyDefeatCompleted;
    }
    for (size_t receipt = 0; receipt < kDropReceipts; ++receipt) {
        if (receipts[receipt] != 1) continue;
        const size_t i = receipt % kEnemyPlacementCount;
        const int64_t id = kEnemyDefeatPlacements[i].locationId + SohExtreme::DropOffsets[receipt / kEnemyPlacementCount];
        if (!SohExtreme::IsRetiredEnemyPlacement(static_cast<int32_t>(i)) &&
            Archipelago_IsLocationActive(id) &&
            !Archipelago_IsLocationReported(id)) Archipelago_ReconcileLocation(id);
    }
}

static void RecoverEarnedEnemyPickups() {
    if (gPlayState == nullptr || !Archipelago_IsCurrentSaveActive()) return;
    Player* player = GET_PLAYER(gPlayState);
    if (player == nullptr || Player_InCsMode(gPlayState) ||
        !(player->actor.bgCheckFlags & BGCHECKFLAG_GROUND) || player->actor.yDistToWater > 0.0f) return;
    // Snapshot once per recovery pass, never hold the save lock during an AP call.
    std::array<uint8_t, kDropReceipts> receipts;
    {
        std::lock_guard<std::mutex> lock(gEnemyDefeatSaveMutex);
        receipts = gEnemyDefeatCompleted;
    }
    for (size_t receipt = 0; receipt < kDropReceipts; ++receipt) {
        const size_t i = receipt % kEnemyPlacementCount;
        if (receipts[receipt] != 2 || gLiveEnemyPickups[receipt] != nullptr ||
            kEnemyDefeatPlacements[i].scene != gPlayState->sceneNum) continue;
        if (kEnemyDefeatPlacements[i].grottoId >= 0 &&
            kEnemyDefeatPlacements[i].grottoId != Grotto_CurrentGrotto()) continue;
        const auto earnedId = kEnemyDefeatPlacements[i].locationId + SohExtreme::DropOffsets[receipt / kEnemyPlacementCount];
        if (EnemyDefeatLocationStillPending(static_cast<int32_t>(i), earnedId)) {
            // The original enemy may have permanently cleared a room/switch or the
            // pickup may have fallen into a pit. Respawn only its earned pickup,
            // beside a grounded Link; do not reset dungeon flags or award it remotely.
            SpawnEnemyDefeatPickup(&player->actor, static_cast<int32_t>(i), earnedId);
            break; // bounded one recovery attempt per second
        }
    }
}

static void LoadDropReceipts(size_t count, bool dual = false) {
    std::array<uint8_t, kDropReceipts> loaded{};
    SaveManager::Instance->LoadArray("completed", count, [&loaded](size_t i) {
        SaveManager::Instance->LoadData("", loaded[i]);
    });
    std::array<uint8_t, kDropReceipts> inactive{};
    if (dual) SaveManager::Instance->LoadArray("inactiveWorld", kDropReceipts, [&inactive](size_t i) {
        SaveManager::Instance->LoadData("", inactive[i]);
    });
    std::lock_guard<std::mutex> lock(gEnemyDefeatSaveMutex);
    gEnemyDefeatCompleted = loaded;
    gInactiveEnemyDefeats = inactive;
    gLiveEnemyPickups.fill(nullptr);
    gLiveEnemyPlacements.fill(nullptr);
}

static void LoadEnemyDefeatData() { LoadDropReceipts(AP_ENEMY_DEFEAT_COUNT); }
static void LoadSplitEnemyDefeatData() { LoadDropReceipts(kDropReceipts); }
static void LoadDualEnemyDefeatData() { LoadDropReceipts(kDropReceipts, true); }

static void SaveEnemyDefeatData(SaveContext*, int, bool) {
    std::array<uint8_t, kDropReceipts> snapshot{};
    std::array<uint8_t, kDropReceipts> inactive{};
    {
        std::lock_guard<std::mutex> lock(gEnemyDefeatSaveMutex);
        snapshot = gEnemyDefeatCompleted;
        inactive = gInactiveEnemyDefeats;
    }
    SaveManager::Instance->SaveArray("completed", kDropReceipts, [&snapshot](size_t i) {
        SaveManager::Instance->SaveData("", snapshot[i]);
    });
    SaveManager::Instance->SaveArray("inactiveWorld", kDropReceipts, [&inactive](size_t i) {
        SaveManager::Instance->SaveData("", inactive[i]);
    });
}

static void InitEnemyDefeatData(bool) {
    std::lock_guard<std::mutex> lock(gEnemyDefeatSaveMutex);
    gEnemyDefeatCompleted.fill(0);
    gInactiveEnemyDefeats.fill(0);
    gLiveEnemyPickups.fill(nullptr);
    gLiveEnemyPlacements.fill(nullptr);
}

static void RegisterEnemyDefeatSaveData() {
    SaveManager::Instance->AddInitFunction(InitEnemyDefeatData);
    SaveManager::Instance->AddLoadFunction("sohExtremeEnemyDefeats", 2, LoadEnemyDefeatData);
    SaveManager::Instance->AddLoadFunction("sohExtremeEnemyDefeats", 3, LoadEnemyDefeatData);
    SaveManager::Instance->AddLoadFunction("sohExtremeEnemyDefeats", 4, LoadSplitEnemyDefeatData);
    SaveManager::Instance->AddLoadFunction("sohExtremeEnemyDefeats", 5, LoadDualEnemyDefeatData);
    gEnemyDefeatSaveSection = SaveManager::Instance->AddSaveFunction("sohExtremeEnemyDefeats", 5, SaveEnemyDefeatData, true, -1);
}

static void AttachEnemyDefeatIdentity(Actor* actor) {
    if (actor == nullptr || !IS_RANDO || !IsMegaEnemySoulActor(actor) || IsStructuralArmosStatue(actor)) return;
    if (ObjectExtension::GetInstance().Get<EnemyDefeatIdentity>(actor) != nullptr) return;
    // An unmapped spawn is deliberately unmapped. Do not re-run a looser
    // index/param/nearest-position lookup and accidentally claim another enemy.
    const int32_t index = -1;
    EnemyDefeatIdentity identity;
    identity.placementIndex = index;
    identity.scene = gPlayState != nullptr ? static_cast<int16_t>(gPlayState->sceneNum) : -1;
    identity.room = actor->room;
    identity.grottoId = identity.scene == SCENE_GROTTOS ? static_cast<int8_t>(Grotto_CurrentGrotto()) : -1;
    identity.actorListIndex = GetActorListIndex(actor);
    identity.actorId = actor->id;
    identity.params = static_cast<uint16_t>(actor->params);
    identity.spawnPos = actor->home.pos;
    identity.locationId = index >= 0 ? kEnemyDefeatPlacements[index].locationId : -1;
    ObjectExtension::GetInstance().Set<EnemyDefeatIdentity>(actor, std::move(identity));
}

extern "C" void MegaSoul_CaptureEnemyDefeatIdentity(Actor* actor) {
    AttachEnemyDefeatIdentity(actor);
}

extern "C" int32_t MegaSoul_FindEnemyDefeatSpawn(int16_t scene, int8_t room, int16_t actorIndex,
                                                 int16_t actorId, uint16_t params,
                                                 float x, float y, float z) {
    // Scripted/room-created Wolfos may have no original actor-list index.
    // Keep their provenance strict by matching only this exact physical grotto.
    if (!IS_RANDO || !Archipelago_IsCurrentSaveActive()) return -1;
    // The entrance tracker's cached ID is only set by shuffled entrances.
    // The native resolver also identifies normal entrances from return data.
    const int16_t grotto = scene == SCENE_GROTTOS ? static_cast<int16_t>(Grotto_CurrentGrotto()) : -1;
    const SohExtreme::EnemySpawnKey key{scene, room, grotto, actorIndex, actorId, params,
        static_cast<int32_t>(x), static_cast<int32_t>(y), static_cast<int32_t>(z)};
    const int32_t exact = actorIndex >= 0 ? SohExtreme::FindExactEnemySpawn(key) : -1;
    if (exact >= 0) return exact;
    if (scene == SCENE_FOREST_TEMPLE && actorId == ACTOR_EN_PO_SISTERS && !(params & 0x1C00))
        return 566 + ((params >> 8) & 3); // existing, append-only legacy IDs

    // SFM Wolfos Grotto's two authored Wolfos can be born without the
    // actor-list index exported by the room catalogue (e.g. a controller
    // spawning them).  Pair each live Wolfos with one of its TWO existing
    // locations.  Never create an AP check, reuse an occupied placement,
    // match another grotto, or award a location absent from the server seed.
    if (scene == SCENE_GROTTOS && room == 7 && grotto == GROTTO_SFM_WOLFOS_OFFSET &&
        actorId == ACTOR_EN_WF && params == 0xFF00) {
        for (size_t i = 0; i < kEnemyPlacementCount; ++i) {
            const auto& entry = kEnemyDefeatPlacements[i];
            if ((entry.locationId != 9800505LL && entry.locationId != 9800506LL) ||
                gLiveEnemyPlacements[i] != nullptr ||
                !MegaSoul_IsEnemyDefeatPlacementPending(static_cast<int32_t>(i))) continue;
            return static_cast<int32_t>(i);
        }
    }
    if (actorIndex < 0) return -1;

    // Grotto templates have a distinct saved identity for each physical grotto.
    if (grotto >= 0 && actorIndex >= 0) {
        for (size_t i = 0; i < kEnemyPlacementCount; ++i) {
            const auto& e = kEnemyDefeatPlacements[i];
            if (!SohExtreme::IsRetiredEnemyPlacement(static_cast<int32_t>(i)) &&
                e.scene == scene && e.room == room && e.grottoId == grotto &&
                e.actorListIndex == actorIndex && e.actorId == actorId && e.params == params)
                return static_cast<int32_t>(i);
        }
    }
    return -1;
}
extern "C" bool MegaSoul_IsEnemyDefeatPlacementPending(int32_t index) {
    return index >= 0 && static_cast<size_t>(index) < kEnemyPlacementCount &&
        (EnemyDefeatLocationStillPending(index, CurrentDrop(kEnemyDefeatPlacements[index].locationId)) ||
         PendingStun(kEnemyDefeatPlacements[index].locationId) > 0);
}
// Script controllers sometimes bypass Actor_Spawn completely after clearing
// a room. Only reopen their spawn path for a real pending check in this age
// and world. Never unset the earned switch, chest, room or story progress.
extern "C" bool MegaSoul_RepeatEncounterPending(int32_t index) {
    return IS_RANDO && Archipelago_IsCurrentSaveActive() &&
           CVarGetInteger(CVAR_RANDOMIZER_SETTING("EnemyDropRevision"), 0) > 0 &&
           MegaSoul_IsEnemyDefeatPlacementPending(index);
}

extern "C" bool MegaSoul_RepeatPoePending(int16_t sister) {
    return gPlayState && gPlayState->sceneNum == SCENE_FOREST_TEMPLE && sister >= 0 && sister < 4 &&
           MegaSoul_RepeatEncounterPending(566 + sister);
}

extern "C" bool MegaSoul_RepeatChildPending(const Actor* source, int16_t actorId, int16_t slot) {
    return MegaSoul_RepeatEncounterPending(MegaSoul_FindEnemyDefeatChild(source, actorId, 0, slot));
}

extern "C" bool MegaSoul_IsLegacyUnusedEnemyPending(int32_t index) {
    return SohExtreme::IsUnusedObjectEnemyPlacement(index) && MegaSoul_IsEnemyDefeatPlacementPending(index);
}
extern "C" int32_t MegaSoul_FindEnemyDefeatChild(const Actor* source, int16_t actorId,
                                                uint16_t params, int16_t slot) {
    if (source == nullptr || !IS_RANDO || !Archipelago_IsCurrentSaveActive() ||
        MegaSoul_IsEnemySpawnSource(source)) return -1;
    const auto* identity = ObjectExtension::GetInstance().Get<EnemySourceIdentity>(source);
    if (identity == nullptr) return -1;
    // Paintings/cubes are puzzle controllers, not enemies. Their authored
    // children can be the last remaining painting, so use the original scene
    // and immutable child params rather than the painting's current position.
    if (identity->key.scene == SCENE_FOREST_TEMPLE && source->id == ACTOR_BG_PO_EVENT &&
        actorId == ACTOR_EN_PO_SISTERS && (params & 0x1C00) == 0) {
        const int sister = (params >> 8) & 3;
        const int32_t index = 566 + sister;
        if (sister > 0 && gLiveEnemyPlacements[index] == nullptr) return index;
        return -1;
    }
    return SohExtreme::FindExactEnemyChild(identity->key, actorId, params, slot,
        [](int32_t index) {
            return index < 0 || static_cast<size_t>(index) >= kEnemyPlacementCount ||
                gLiveEnemyPlacements[index] != nullptr;
        });
}
extern "C" void MegaSoul_CaptureEnemyDefeatIdentityFrom(Actor* actor, int32_t index, const Actor* source) {
    if (actor == nullptr || !IS_RANDO) return;
    const bool enemyCreated = MegaSoul_IsEnemySpawnSource(source);
    ObjectExtension::GetInstance().Set<EnemySourceIdentity>(
        actor, EnemySourceIdentity{EnemySpawnKeyFor(actor), enemyCreated,
            actor->category == ACTORCAT_BOSS || IsMegaEnemySoulActor(actor)});
    AttachEnemyDefeatIdentity(actor);
    auto* identity = ObjectExtension::GetInstance().Get<EnemyDefeatIdentity>(actor);
    if (identity == nullptr) return;
    if (enemyCreated || index < 0 || static_cast<size_t>(index) >= kEnemyPlacementCount ||
        SohExtreme::IsRetiredEnemyPlacement(index) || kEnemyDefeatPlacements[index].actorId != actor->id) {
        index = -1;
    }
    const int32_t old = identity->placementIndex;
    if (old >= 0 && static_cast<size_t>(old) < kEnemyPlacementCount && gLiveEnemyPlacements[old] == actor)
        gLiveEnemyPlacements[old] = nullptr;
    identity->placementIndex = index;
    identity->locationId = index >= 0 ? kEnemyDefeatPlacements[index].locationId : -1;
    if (index >= 0) gLiveEnemyPlacements[index] = actor;
}

extern "C" void MegaSoul_CaptureEnemyDefeatIdentityAt(Actor* actor, int32_t index) {
    MegaSoul_CaptureEnemyDefeatIdentityFrom(actor, index, nullptr);
}

extern "C" void MegaSoul_ResetEnemyDefeatLife(Actor* actor) {
    if (actor == nullptr || !IS_RANDO) return;
    auto* identity = ObjectExtension::GetInstance().Get<EnemyDefeatIdentity>(actor);
    if (identity != nullptr) {
        // Preserve placement, saved collection, and immutable provenance.
        // Only a confirmed new life resets the normal-loot/death debounce.
        static_cast<SohExtreme::EnemyLifeDropState&>(*identity) = {};
    }
}

extern "C" int32_t MegaSoul_GetEnemyDefeatPlacement(const Actor* actor) {
    if (actor == nullptr) return -1;
    const auto* identity = ObjectExtension::GetInstance().Get<EnemyDefeatIdentity>(actor);
    return identity != nullptr ? identity->placementIndex : -1;
}

extern "C" void MegaSoul_BeginEnemyDefeatLife(Actor* actor, int32_t index) {
    if (actor == nullptr || !IS_RANDO || !Archipelago_IsCurrentSaveActive() || index < 0 ||
        static_cast<size_t>(index) >= kEnemyPlacementCount || kEnemyDefeatPlacements[index].actorId != actor->id ||
        SohExtreme::IsRetiredEnemyPlacement(index)) return;
    const auto* origin = ObjectExtension::GetInstance().Get<EnemySourceIdentity>(actor);
    if (origin != nullptr && origin->enemyCreated) return;
    auto* identity = ObjectExtension::GetInstance().Get<EnemyDefeatIdentity>(actor);
    if (identity == nullptr) return;
    const int32_t old = identity->placementIndex;
    if (old >= 0 && static_cast<size_t>(old) < kEnemyPlacementCount && gLiveEnemyPlacements[old] == actor)
        gLiveEnemyPlacements[old] = nullptr;
    // A pooled Field Poe represents whichever authored spawn point activated it.
    // Bind that saved spawn ID, never the moving apparition/death position.
    static_cast<SohExtreme::EnemyLifeDropState&>(*identity) = {};
    identity->placementIndex = index;
    const auto& placement = kEnemyDefeatPlacements[index];
    identity->locationId = placement.locationId;
    identity->scene = placement.scene;
    identity->room = placement.room;
    identity->grottoId = placement.grottoId;
    identity->actorListIndex = placement.actorListIndex;
    identity->actorId = placement.actorId;
    identity->params = placement.params;
    for (const auto& alias : SohExtreme::kEnemySpawnAliases) {
        if (alias.placement == index) {
            identity->spawnPos = { static_cast<float>(alias.key.x), static_cast<float>(alias.key.y),
                                   static_cast<float>(alias.key.z) };
            break;
        }
    }
    gLiveEnemyPlacements[index] = actor;
}

extern "C" bool MegaSoul_HasPendingEnemyInRoom(int16_t scene, int8_t room, int16_t actorId) {
    if (!IS_RANDO || !Archipelago_IsCurrentSaveActive()) return false;
    for (size_t i = 0; i < kEnemyPlacementCount; ++i) {
        const auto& entry = kEnemyDefeatPlacements[i];
        if (entry.scene == scene && entry.room == room && entry.actorId == actorId &&
            MegaSoul_IsEnemyDefeatPlacementPending(static_cast<int32_t>(i))) return true;
    }
    return false;
}

// Kept for source compatibility; Actor_Spawn uses the position-aware resolver above.
extern "C" bool MegaSoul_IsEnemyDefeatSpawnPending(int16_t scene, int8_t room, int16_t actorIndex,
                                                  int16_t actorId, uint16_t params) {
    if (actorIndex < 0) return false;
    if (scene == SCENE_FOREST_TEMPLE && actorId == ACTOR_EN_PO_SISTERS && !(params & 0x1C00))
        return MegaSoul_IsEnemyDefeatPlacementPending(566 + ((params >> 8) & 3));
    const int8_t grotto = scene == SCENE_GROTTOS ? static_cast<int8_t>(Grotto_CurrentGrotto()) : -1;
    for (size_t i = 0; i < kEnemyPlacementCount; ++i) {
        const auto& e = kEnemyDefeatPlacements[i];
        if (!SohExtreme::IsRetiredEnemyPlacement(static_cast<int32_t>(i)) &&
                e.scene == scene && e.room == room && e.grottoId == grotto && e.actorListIndex == actorIndex &&
            e.actorId == actorId && e.params == params) return MegaSoul_IsEnemyDefeatPlacementPending(static_cast<int32_t>(i));
    }
    return false;
}

static void RegisterMegaSouls() {
    bool shouldRegister = IS_RANDO;

    // Replay saved receipts after scene entry and periodically after reconnect.
    // Actor identity is captured by Actor_Spawn before initialization.
    COND_HOOK(OnSceneSpawnActors, shouldRegister, []() { ReplayCollectedEnemyChecks(); });
    COND_HOOK(OnPlayerUpdate, shouldRegister, []() {
        if (gPlayState != nullptr && gPlayState->gameplayFrames % 60 == 0) {
            ReplayCollectedEnemyChecks();
            RecoverEarnedEnemyPickups();
        }
    });

    COND_VB_SHOULD(VB_PLAYER_CAN_ROLL, shouldRegister, {
        if (RAND_GET_OPTION(RSK_SHUFFLE_ROLL) && !MegaHas(RAND_INF_HAS_ROLL)) {
            *should = false;
        }
    });

    // Runtime fallback for talk requests. Most sign/NPC actors are hidden by
    // ShouldActorInit below, but this also protects actors created dynamically.
    COND_VB_SHOULD(VB_SPEAK, shouldRegister, {
        Player* player = GET_PLAYER(gPlayState);
        Actor* talkActor = player != nullptr ? player->talkActor : nullptr;
        if (talkActor == nullptr) {
            return;
        }
        if (RAND_GET_OPTION(RSK_SHUFFLE_SIGN_SOUL) && !MegaHas(RAND_INF_SIGN_SOUL) &&
            IsMegaSignActor(talkActor)) {
            *should = false;
            return;
        }
        if (RAND_GET_OPTION(RSK_SHUFFLE_NPC_SOUL) && !MegaSoul_CanUseNpcForActor(talkActor) &&
            IsMegaNpcSoulActor(talkActor)) {
            *should = false;
        }
    });

    COND_VB_SHOULD(VB_TREE_DROP_ITEM, shouldRegister, {
        if (RAND_GET_OPTION(RSK_SHUFFLE_TREE_SOUL) && !MegaHas(RAND_INF_TREE_SOUL)) {
            *should = false;
        }
    });

    // Bushes share En_Wood02 with trees. They must still initialize so their
    // collider exists, but without Grass Soul they must not yield their check.
    COND_VB_SHOULD(VB_BUSH_DROP_ITEM, shouldRegister, {
        if (RAND_GET_OPTION(RSK_SHUFFLE_BUSH_SOUL) && !MegaHas(RAND_INF_BUSH_SOUL)) {
            *should = false;
        }
    });

    // Every missing Soul uses the same post-init runtime lock:
    // initialized actors keep their original draw callbacks, but no AI,
    // gameplay collision, hit registration, targetability or interactions.
    // Obj_Mure/Fishing managers and scripted Poe intro controllers retain
    // essential scene bookkeeping; render/collision gates still suppress them.
    COND_HOOK(ShouldActorUpdate, shouldRegister, [](void* actorRef, bool* should) {
        Actor* actor = static_cast<Actor*>(actorRef);
        if (actor == nullptr) return;
        UpdateSoulActorState(actor);
        if (!IsMegaSoulLockedActor(actor)) return;

        // Fishing_Draw owns the pond graphics. The fishing owner remains
        // separately hidden, and the whole pond must not disappear.
        // Forest Temple's Poe introduction controller must finish its scene
        // timer/camera sequence to avoid leaving Link in a stuck cutscene.
        if (actor->id == ACTOR_FISHING || IsPoeSisterIntroActor(actor)) return;
        *should = false;
    });

    // All actors run their original native init before they are locked. Do not
    // reject children of Obj_Mure: the parent retains child pointers and can
    // dereference freed actors if their initialization is cancelled. Enemy
    // placement identity is still captured before native initialization.
    COND_HOOK(ShouldActorInit, shouldRegister, [](void* actorRef, bool* result) {
        Actor* actor = static_cast<Actor*>(actorRef);
        if (actor != nullptr && actor->id == ACTOR_EN_PO_SISTERS) {
            AttachEnemyDefeatIdentity(actor);
        }
    });

    // A native terminal-defeat callback is required. A zero-health actor can
    // also be initializing, splitting or reviving and must not award a check.
    // The actor-update hook only retries a failed pickup allocation after death.
    auto handleEnemyDeath = [](Actor* actor) {
        if (actor == nullptr || IsScriptedFinalEscapeStalfos(actor)) {
            // Zelda's fixed combat encounter is not an AP enemy-drop check
            // and must not create a randomized drop after its death.
            return;
        }

        // Business Scrubs and Gold Skulltulas retain their existing checks.
        // Ordinary spiders and newly catalogued flying pots are included here.
        const bool ordinaryEnemy = IsMegaEnemySoulActor(actor) &&
                                   !IsMegaScrubActor(actor->id) &&
                                   !IsGoldSkulltulaActor(actor) &&
                                   !IsMegaPotActor(actor->id);
        if (!ordinaryEnemy || !HasRequiredEnemySoul(actor)) {
            return;
        }

        auto* identity = ObjectExtension::GetInstance().Get<EnemyDefeatIdentity>(actor);
        if (identity != nullptr && identity->defeatHandled) {
            return;
        }

        int32_t placementIndex = -1;
        int64_t locationId = -1;
        if (identity != nullptr) {
            placementIndex = identity->placementIndex;
            locationId = CurrentDrop(identity->locationId);
        }

        bool firstUncheckedDefeat = false;
        if (placementIndex >= 0 && locationId >= 0) {
            firstUncheckedDefeat = EnemyDefeatLocationStillPending(placementIndex, locationId);
            if (firstUncheckedDefeat) {
                // The location is completed only when Link collects this physical
                // pickup. The per-life rewardWasAp flag suppresses subsequent normal loot.
                if (identity != nullptr) identity->rewardWasAp = true;
                MarkEnemyDefeatEarned(ReceiptIndex(placementIndex, locationId));
                EnItem00* pickup = SpawnEnemyDefeatPickup(actor, placementIndex, locationId);
                if (pickup == nullptr) {
                    // Do not mark handled: the observed-death update hook may retry on a
                    // following death-animation frame instead of losing the check.
                    fprintf(stderr, "[SOH-EXTREME] Failed to spawn enemy AP pickup for location %lld\n",
                            static_cast<long long>(locationId));
                    return;
                }
            }
        }

        // Once the exact AP enemy location is already complete, repeat kills are
        // normal enemies again and may use the configured randomized enemy drop.
        if (RAND_GET_OPTION(RSK_SHUFFLE_ENEMY_DROPS) && !firstUncheckedDefeat) {
            Vec3f dropPos = actor->world.pos;
            Item_DropCollectibleRandom(gPlayState, actor, &dropPos, 0);
        }

        if (identity != nullptr) {
            identity->defeatHandled = true;
        }
    };

    COND_HOOK(OnEnemyDefeat, shouldRegister, [handleEnemyDeath](void* actorRef) {
        Actor* actor = static_cast<Actor*>(actorRef);
        if (actor != nullptr) {
            auto* identity = ObjectExtension::GetInstance().Get<EnemyDefeatIdentity>(actor);
            if (identity != nullptr) identity->deathObserved = true;
        }
        handleEnemyDeath(actor);
    });

    // Retry a failed allocation only after an actual native defeat callback.
    // health==0 alone is NOT a death signal (initialization, splitting/revival).
    COND_HOOK(OnActorUpdate, shouldRegister, [handleEnemyDeath](void* actorRef) {
        Actor* actor = static_cast<Actor*>(actorRef);
        if (actor == nullptr) return;

        // The moving exit boy can set attention flags during its update.
        // Suppress those again before the frame's targeting/interaction pass.
        UpdateSoulActorState(actor);

        // Physical Enemy Defeat AP rewards get five seconds to behave normally.
        // If Link has not collected one by then, magnetize it to the player.
        auto* enemyPickup =
            ObjectExtension::GetInstance().Get<EnemyDefeatDropIdentity>(actor);
        if (enemyPickup != nullptr) {
            if (enemyPickup->ageFrames < 0xFFFF) {
                ++enemyPickup->ageFrames;
            }

            Player* player = gPlayState != nullptr ? GET_PLAYER(gPlayState) : nullptr;
            if (enemyPickup->ageFrames >= 100 && player != nullptr &&
                !Player_InCsMode(gPlayState)) {
                enemyPickup->magnetizedToPlayer = true;
            }

            if (enemyPickup->magnetizedToPlayer && player != nullptr) {
                actor->gravity = 0.0f;
                actor->velocity.x = 0.0f;
                actor->velocity.y = 0.0f;
                actor->velocity.z = 0.0f;
                actor->speedXZ = 0.0f;

                const float targetX = player->actor.world.pos.x;
                const float targetY = player->actor.world.pos.y + 20.0f;
                const float targetZ = player->actor.world.pos.z;

                Math_ApproachF(&actor->world.pos.x, targetX, 1.0f, 55.0f);
                Math_ApproachF(&actor->world.pos.y, targetY, 1.0f, 55.0f);
                Math_ApproachF(&actor->world.pos.z, targetZ, 1.0f, 55.0f);

                const float dx = actor->world.pos.x - targetX;
                const float dy = actor->world.pos.y - targetY;
                const float dz = actor->world.pos.z - targetZ;
                if ((dx * dx + dy * dy + dz * dz) <= (55.0f * 55.0f)) {
                    actor->world.pos.x = targetX;
                    actor->world.pos.y = targetY;
                    actor->world.pos.z = targetZ;
                }

                actor->home.pos = actor->world.pos;
            }
        }
        // Poe introduction controllers already have their draw suppressed by the soul predicate.
        const auto* identity = ObjectExtension::GetInstance().Get<EnemyDefeatIdentity>(actor);
        if (identity != nullptr && identity->deathObserved && !identity->defeatHandled) handleEnemyDeath(actor);
    });

    // Preserve NPC initialization/bookkeeping and the original draw callback.
    // All locked NPCs lose player interactions, including the solid exit boy.
    // Fishing keeps the separate pond controller running.
    COND_HOOK(OnActorInit, shouldRegister, [](void* actorRef) {
        Actor* actor = static_cast<Actor*>(actorRef);
        if (actor == nullptr) {
            return;
        }
        UpdateSoulActorState(actor);

        // Identity was captured in Actor_Spawn before actor-specific init could
        // mutate params/home/room. Never reconstruct it from post-init fields.

        // Crucially this runs AFTER actor->init().  Any puzzle setup or child
        // actor spawning therefore happens before Gone Until Found makes the
        // enemy invisible/inert.
        // All actor types are already locked by UpdateSoulActorState above.
    });

    COND_HOOK(OnPlayDestroy, shouldRegister, []() { gSoulInteractionFlags.clear(); });

    // Prevent stale Actor* entries when leaving rooms/scenes.
    COND_HOOK(OnActorDestroy, shouldRegister, [](void* actorRef) {
        Actor* actor = static_cast<Actor*>(actorRef);
        gSoulInteractionFlags.erase(actor);
        const auto* enemy = ObjectExtension::GetInstance().Get<EnemyDefeatIdentity>(actor);
        if (enemy != nullptr && enemy->placementIndex >= 0 &&
            static_cast<size_t>(enemy->placementIndex) < kEnemyPlacementCount &&
            gLiveEnemyPlacements[enemy->placementIndex] == actor) gLiveEnemyPlacements[enemy->placementIndex] = nullptr;
        const auto* drop = ObjectExtension::GetInstance().Get<EnemyDefeatDropIdentity>(actor);
        if (drop != nullptr && drop->placementIndex >= 0 &&
            static_cast<size_t>(drop->placementIndex) < kEnemyPlacementCount &&
            gLiveEnemyPickups[ReceiptIndex(drop->placementIndex, drop->locationId)] == actor) gLiveEnemyPickups[ReceiptIndex(drop->placementIndex, drop->locationId)] = nullptr;
        ObjectExtension::GetInstance().Remove<EnemySourceIdentity>(actor);
        ObjectExtension::GetInstance().Remove<EnemyDefeatIdentity>(actor);
        ObjectExtension::GetInstance().Remove<EnemyDefeatDropIdentity>(actor);
    });
}

static RegisterShipInitFunc registerEnemyDefeatSaveData(RegisterEnemyDefeatSaveData);
static RegisterShipInitFunc registerMegaSouls(RegisterMegaSouls, { "IS_RANDO" });
