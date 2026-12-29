#include "soh/Enhancements/game-interactor/GameInteractor.h"
#include "soh/Enhancements/randomizer/SeedContext.h"
#include "soh/Enhancements/randomizer/item_location.h"
#include "soh/Enhancements/randomizer/randomizer_check_tracker.h"
#include "soh/Enhancements/randomizer/randomizer.h"
#include "soh/Enhancements/randomizer/randomizer_grotto.h"
#include "soh/Enhancements/randomizer/randomizerEnums.h"
#include "soh/Enhancements/randomizer/AgeChestLookup.h"
#include "soh/Network/Archipelago/ArchipelagoC.h"
#include "soh/OTRGlobals.h"
#include <spdlog/spdlog.h>


extern "C" {
#include "src/overlays/actors/ovl_Door_Shutter/z_door_shutter.h"
#include "src/overlays/actors/ovl_En_Changer/z_en_changer.h"
#include "src/overlays/actors/ovl_En_Takara_Man/z_en_takara_man.h"
extern PlayState* gPlayState;
}

// Physical SFM Wolfos grotto: one chest, with independent AP check 37.
static bool IsSfmWolfosChest(Actor* chest) {
    return chest != nullptr && chest->id == ACTOR_EN_BOX && gPlayState != nullptr &&
           gPlayState->sceneNum == SCENE_GROTTOS &&
           Grotto_CurrentGrotto() == GROTTO_SFM_WOLFOS_OFFSET &&
           Archipelago_IsCurrentSaveActive();
}

extern "C" int64_t Archipelago_DarkAgeChest(int rc);
static bool GetActiveAgeChest(Actor* actor, int64_t* id) {
    if (!actor || actor->id != ACTOR_EN_BOX || !gPlayState || !Archipelago_IsCurrentSaveActive()) return false;
    const int mode = CVarGetInteger(CVAR_RANDOMIZER_SETTING("AgeDependentChests"), 0);
    if (mode == 0 || gPlayState->sceneNum == SCENE_TREASURE_BOX_SHOP) return false;
    // The physical Wolfos grotto is unambiguous, but the actor-to-check
    // lookup can collide with other chests sharing the generic grotto scene.
    // Never let a different chest's age slot mark this chest open.
    const RandomizerCheck rc = gPlayState->sceneNum == SCENE_GROTTOS &&
        Grotto_CurrentGrotto() == GROTTO_SFM_WOLFOS_OFFSET
        ? RC_SFM_WOLFOS_GROTTO_CHEST
        : OTRGlobals::Instance->gRandomizer->GetCheckFromActor(
              actor->id, gPlayState->sceneNum, actor->params);
    if ((mode == 2 || mode == 3) && (*id = Archipelago_DarkAgeChest(rc)) != 0) return true;
    *id = SohExtreme::AgeChestLocation(rc, mode, LINK_IS_CHILD);
    return *id != 0;
}

static bool GetChestGameRandInf(Actor* chest, RandomizerInf* randInf) {
    if (gPlayState->sceneNum != SCENE_TREASURE_BOX_SHOP) {
        return false;
    }

    s32 treasureFlag = chest->params & 0x1F;
    if (treasureFlag > 9) {
        return false;
    }

    *randInf = static_cast<RandomizerInf>(
        (treasureFlag & 1 ? RAND_INF_MARKET_TREASURE_CHEST_GAME_KEY_1 : RAND_INF_MARKET_TREASURE_CHEST_GAME_ITEM_1) +
        treasureFlag / 2);
    return true;
}

void DoorShutter_RandomizerInit(void* actorRef) {
    DoorShutter* door = static_cast<DoorShutter*>(actorRef);

    if (gPlayState->sceneNum != SCENE_TREASURE_BOX_SHOP || door->doorType != SHUTTER_KEY_LOCKED) {
        return;
    }

    door->dyna.actor.params &= ~0x20;

    if (Flags_GetSwitch(gPlayState, door->dyna.actor.params & 0x3F)) {
        door->unlockTimer = 0;
    }
}

void ItemEtcetera_RandomizerInit(void* actorRef) {
    Actor* actor = static_cast<Actor*>(actorRef);

    if (gPlayState->sceneNum != SCENE_TREASURE_BOX_SHOP || ((actor->params >> 8) & 0x1F) > 9) {
        return;
    }

    // these only ever show the vanilla contents through the lens, so drop them
    Actor_Kill(actor);
}

extern "C" void EnChanger_RandomizerWait(EnChanger* thisx, PlayState* play) {
}

void EnChanger_RandomizerInit(void* actorRef) {
    if (gPlayState->sceneNum != SCENE_TREASURE_BOX_SHOP || gPlayState->roomCtx.curRoom.num >= 6) {
        return;
    }

    EnChanger* changer = static_cast<EnChanger*>(actorRef);

    // stop opening one chest from sealing the other and playing the reveal
    changer->actionFunc = EnChanger_RandomizerWait;
}

void EnTakaraMan_RandomizerInit(void* actorRef) {
    if (Flags_GetRandomizerInf(RAND_INF_MARKET_TREASURE_CHEST_GAME_SHOPKEEPER)) {
        EnTakaraMan* takaraMan = static_cast<EnTakaraMan*>(actorRef);
        // acting as if the game was already paid for stops him offering it again
        takaraMan->unk_214 = 1;
    }
}

void EnBox_RandomizerInit(void* actorRef) {
    Actor* chest = static_cast<Actor*>(actorRef);
    if (chest == nullptr || gPlayState == nullptr) return;
    // A confirmed absent age variant is not a collected chest. Do not show
    // an opened chest, and do not allow an excluded AP location to grant a
    // non-network item by accidentally following the ordinary En_Box path.
    // Only act AFTER the server's active-location manifest is resident.
    int64_t ageId = 0;
    if (GetActiveAgeChest(chest, &ageId) && Archipelago_GetActiveLocationCount() > 0 &&
        !Archipelago_IsLocationActive(ageId)) {
        SPDLOG_WARN("[SOH-EXTREME] Age chest in scene {} (params={}) has no active AP slot {} "
                    "for age {}; hiding inactive physical chest rather than treating it as collected",
                    gPlayState->sceneNum, chest->params, ageId, LINK_IS_CHILD ? "Child" : "Adult");
        Actor_Kill(chest);
        return;
    }
    RandomizerInf randInf;

    if (IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_CHEST_MINIGAME) &&
        GetChestGameRandInf(chest, &randInf)) {
        // Keep the Treasure Chest Shop enhancement conditional on its own
        // setting even though the age-chest safety hook is registered globally.
        chest->flags &= ~ACTOR_FLAG_REACT_TO_LENS;
    }
}

void RegisterShuffleTreasureChestGame() {
    bool shouldRegister = IS_RANDO && RAND_GET_OPTION(RSK_SHUFFLE_CHEST_MINIGAME);

    // These callbacks must remain REGISTERED even when the local menu currently
    // shows the option Off: AP seed settings are applied when loading the save,
    // after game-init registration. They are dynamically guarded per chest.
    // Vanilla treasure bits cannot represent independent age-owned rewards.
    COND_VB_SHOULD(VB_CHEST_CONSIDER_CHEST_OPEN, true, {
        Actor* chest = va_arg(args, Actor*);
        if (IsSfmWolfosChest(chest)) {
            int64_t id = SohExtreme::AgeChestLocation(RC_SFM_WOLFOS_GROTTO_CHEST,
                CVarGetInteger(CVAR_RANDOMIZER_SETTING("AgeDependentChests"), 0), LINK_IS_CHILD);
            if (id == 0) id = 37LL;
            // A missing AP variant is NOT evidence of opening this physical
            // chest.  Only the correct server receipt may open it on load.
            *should = Archipelago_IsLocationSubmitted(id);
        } else {
            int64_t ageId = 0;
            if (GetActiveAgeChest(chest, &ageId)) {
                // A location excluded from the seed is not an opened chest.
                // In particular, do not turn a server manifest mismatch into
                // an already-open animation on a fresh save. A real submitted
                // AP receipt is the only authority for the opened state.
                *should = Archipelago_IsLocationSubmitted(ageId);
            }
        }
    });
    COND_VB_SHOULD(VB_CHEST_SET_TREASURE_FLAG, true, {
        Actor* chest = va_arg(args, Actor*);
        if (IsSfmWolfosChest(chest)) {
            int64_t id = SohExtreme::AgeChestLocation(RC_SFM_WOLFOS_GROTTO_CHEST,
                CVarGetInteger(CVAR_RANDOMIZER_SETTING("AgeDependentChests"), 0), LINK_IS_CHILD);
            if (id == 0) id = 37LL;
            if (Archipelago_IsLocationActive(id) && !Archipelago_IsLocationSubmitted(id))
                Archipelago_ReportLocation(id);
            *should = false; // preserve other shared grotto treasure bits
        } else {
            int64_t ageId = 0;
            if (GetActiveAgeChest(chest, &ageId)) {
                if (Archipelago_IsLocationActive(ageId) &&
                    !Archipelago_IsLocationSubmitted(ageId)) {
                    // The AP client's persisted outbox survives disconnects and
                    // keeps this age-specific check from being awarded twice.
                    Archipelago_ReportLocation(ageId);
                }
                *should = false; // NEVER consume the other age's vanilla flag.
            }
        }
    });

    // prevent wiping chest flags and key count on every visit
    COND_VB_SHOULD(VB_TAKARA_MAN_RESET_CHESTS_AND_KEYS, shouldRegister, { *should = false; });

    COND_VB_SHOULD(VB_TAKARA_MAN_OFFER_GET_ITEM, shouldRegister, {
        Actor* takaraMan = va_arg(args, Actor*);
        GetItemEntry getItemEntry =
            Rando::Context::GetInstance()->GetFinalGIEntry(RC_MARKET_TREASURE_CHEST_GAME_SHOPKEEPER, true, GI_DOOR_KEY);
        if (!Flags_GetRandomizerInf(RAND_INF_MARKET_TREASURE_CHEST_GAME_SHOPKEEPER)) {
            Rando::Context::GetInstance()
                ->GetItemLocation(RC_MARKET_TREASURE_CHEST_GAME_SHOPKEEPER)
                ->SetCheckStatus(RCSHOW_COLLECTED);
            CheckTracker::RecalculateAllAreaTotals();
            Flags_SetRandomizerInf(RAND_INF_MARKET_TREASURE_CHEST_GAME_SHOPKEEPER);
        }
        GiveItemEntryFromActor(takaraMan, gPlayState, getItemEntry, 2000.0f, 1000.0f);
        *should = false;
    });

    COND_VB_SHOULD(VB_EN_CHANGER_SWAP_CHESTS, shouldRegister, { *should = false; });

    COND_VB_SHOULD(VB_CHEST_SET_TREASURE_FLAG, shouldRegister, {
        Actor* chest = va_arg(args, Actor*);
        RandomizerInf randInf;
        if (GetChestGameRandInf(chest, &randInf)) {
            Flags_SetRandomizerInf(randInf);
            *should = false;
        }
    });

    COND_VB_SHOULD(VB_CHEST_CONSIDER_CHEST_OPEN, shouldRegister, {
        Actor* chest = va_arg(args, Actor*);
        RandomizerInf randInf;
        if (GetChestGameRandInf(chest, &randInf)) {
            *should = Flags_GetRandomizerInf(randInf);
        }
    });

    COND_ID_HOOK(OnActorInit, ACTOR_DOOR_SHUTTER, shouldRegister, DoorShutter_RandomizerInit);
    COND_ID_HOOK(OnActorInit, ACTOR_ITEM_ETCETERA, shouldRegister, ItemEtcetera_RandomizerInit);
    COND_ID_HOOK(OnActorInit, ACTOR_EN_CHANGER, shouldRegister, EnChanger_RandomizerInit);
    // Age-dependent chests are independent of the Treasure Chest Shop option.
    // The original conditional registration silently skipped their actor hook
    // whenever the minigame was not shuffled.
    COND_ID_HOOK(OnActorInit, ACTOR_EN_BOX, true, EnBox_RandomizerInit);
    COND_ID_HOOK(OnActorInit, ACTOR_EN_TAKARA_MAN, shouldRegister, EnTakaraMan_RandomizerInit);
}

static RegisterShipInitFunc registerShuffleTreasureChestGame(RegisterShuffleTreasureChestGame, { "IS_RANDO" });
