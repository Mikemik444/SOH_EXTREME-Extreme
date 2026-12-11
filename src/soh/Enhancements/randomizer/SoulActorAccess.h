#pragma once

#include <stdbool.h>
#include <stdint.h>

struct Actor;

#ifdef __cplusplus
extern "C" {
#endif

// The Kokiri Forest exit boy and adult Lost Woods Mido retain blocking movement
// and solid collision while hidden. Every locked NPC rejects player interactions.
// The placement helper matches scenes; the live actor helper also checks Mido's age.
bool MegaSoul_IsPathBlockingNpcPlacement(int16_t actorId, int16_t params, int16_t scene);
bool MegaSoul_IsPathBlockingNpc(const struct Actor* actor);

bool MegaSoul_IsNpcSoulLocked(const struct Actor* actor);

// SOH-EXTREME Regional NPC Souls. The no-actor query is for native logic and
// area-level interactions; the actor query uses its physical spawn area.
// Both are provided by MegaSouls.cpp and use the seed's ShuffleNpcSoul mode.
bool MegaSoul_CanUseNpc(void);
bool MegaSoul_CanUseNpcForActor(const struct Actor* actor);

bool MegaSoul_CanInteractWithActor(const struct Actor* actor);
bool MegaSoul_ShouldDisableActorCollision(const struct Actor* actor);

// Render suppression is separate from actor lifetime, AI, and collision.
bool MegaSoul_ShouldHideActor(const struct Actor* actor);
bool MegaSoul_CanUseRock(void);
bool MegaSoul_CanUseRockAtActor(const struct Actor* actor);
bool MegaSoul_CanUseBoulder(void);
bool MegaSoul_CanUseBoulderAtActor(const struct Actor* actor);
bool MegaSoul_CanUseRedBoulderAtActor(const struct Actor* actor);
bool MegaSoul_CanUseSilverBoulder(void);
bool MegaSoul_CanUseGoldenBoulder(void);
bool MegaSoul_CanUseBush(void);
bool MegaSoul_CanUseGrassCheck(int rc);
bool MegaSoul_CanUseCrate(void);

#ifdef __cplusplus
}

// C++ translation units, including location_access.cpp, may not include
// functions.h themselves. Keep the declaration identical to functions.h and
// to the C implementation in src/code/z_actor.c. All current C++ users of
// SoulActorAccess.h include SOH's randomizer types before this header.
// C actor sources do not need this duplicate declaration.
extern "C" s32 Flags_GetRandomizerInf(RandomizerInf flag);
#endif
