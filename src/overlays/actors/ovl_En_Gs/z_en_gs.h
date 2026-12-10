#ifndef Z_EN_GS_H
#define Z_EN_GS_H

#include <libultraship/libultra.h>
#include "global.h"

struct EnGs;

typedef void (*EnGsActionFunc)(struct EnGs*, PlayState*);

typedef struct EnGs {
    /* 0x0000 */ Actor actor;
    /* 0x014C */ ColliderCylinder collider;
    /* 0x0198 */ EnGsActionFunc actionFunc;
    /* 0x019C */ u8 unk_19C;
    /* 0x019D */ u8 unk_19D;
    /* 0x019E */ u8 unk_19E;
    /* 0x019F */ u8 unk_19F;
    /* 0x01A0 */ Vec3s unk_1A0[3];
    /* 0x01B4 */ Vec3f unk_1B4[2];
    /* 0x01CC */ char unk_1CC[0xC];
    /* 0x01D8 */ Vec3f unk_1D8;
    /* 0x01E4 */ Color_RGBA8 flashColor;
    /* 0x01E8 */ f32 unk_1E8;
    /* 0x01EC */ f32 unk_1EC;
    /* 0x01F0 */ f32 unk_1F0;
    /* 0x01F4 */ f32 unk_1F4;
    /* 0x01F8 */ f32 unk_1F8;
    /* 0x01FC */ f32 unk_1FC;
    /* 0x0200 */ u16 unk_200;
    /* 0x0202 */ char unk_202[0x6];
} EnGs; // size = 0x0208

/*
 * SOH-EXTREME: report first-time Gossip Stone reads at the actor's accepted
 * talk request, independently of the generic OnDialogMessage hook.
 *
 * Grotto conversations can begin without a usable msgCtx.talkActor, so the
 * generic hook can miss a real read. The actor calls Actor_ProcessTalkRequest
 * exactly when Link accepts the conversation. The guarded wrapper below is
 * scoped to this actor's C source (the sole C inclusion of this header).
 *
 * The mapping uses the original signed 16-bit actor params from
 * GossipReadChecks.h and GossipReadCatalog.json. It does not invent checks or
 * enable unused stones. Existing AP journaling prevents duplicate rewards.
 *
 * ShuffleFairies.cpp includes this header as C++, so no macro substitution
 * is exported to that unrelated compilation unit.
 */
#ifndef __cplusplus
#include "soh/Network/Archipelago/ArchipelagoC.h"

static inline int64_t SohExtreme_GrottoGossipLocation(int16_t params) {
    switch (params) {
        case 14355:  return 9780010LL; // Hyrule Castle Storms Grotto
        case -22988: return 9780014LL; // Kokiri Forest Storms Grotto
        case 14363:  return 9780025LL; // Hyrule Field Cow Grotto
        case -22944: return 9780026LL; // Hyrule Field Near Market Grotto
        case -22978: return 9780027LL; // Hyrule Field Southeast Grotto
        case -22947: return 9780028LL; // Hyrule Field Open Grotto
        case -22984: return 9780029LL; // Kakariko Village Open Grotto
        case -22985: return 9780030LL; // Zora's River Open Grotto
        case -22964: return 9780031LL; // Lost Woods Shortcut Grotto
        case -23255: return 9780032LL; // Death Mountain Trail Storms Grotto
        case -23802: return 9780033LL; // Death Mountain Crater Upper Grotto
        default: return -1;
    }
}

static inline s32 SohExtreme_GossipProcessTalkRequest(Actor* actor, PlayState* play) {
    // This call is deliberately before the macro definition below.
    const s32 accepted = Actor_ProcessTalkRequest(actor, play);
    if (!accepted || !actor || !play || actor->id != ACTOR_EN_GS ||
        play->sceneNum != SCENE_GROTTOS || !Archipelago_IsCurrentSaveActive()) {
        return accepted;
    }

    const int64_t location = SohExtreme_GrottoGossipLocation((int16_t)actor->params);
    if (location >= 0 && Archipelago_IsLocationActive(location) &&
        !Archipelago_IsLocationSubmitted(location)) {
        Archipelago_ReportLocation(location);
    }
    return accepted;
}

/* Only z_en_gs.c calls this macro; every other actor retains vanilla behavior. */
#define Actor_ProcessTalkRequest(actor, play) SohExtreme_GossipProcessTalkRequest((actor), (play))
#endif

#endif
