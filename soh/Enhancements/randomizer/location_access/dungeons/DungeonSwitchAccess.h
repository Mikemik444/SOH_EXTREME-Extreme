#pragma once

#include "soh/Network/Archipelago/ArchipelagoC.h"
#include "soh/cvar_prefixes.h"
#include <libultraship/bridge/consolevariablebridge.h>

// A permanent effect can already be set on entry. Its own physical hit
// still has a separate AP check. Temporary switches keep their action rule.
inline bool DungeonPermanentSwitch(int scene, int flag, bool vanillaAction) {
    if (Archipelago_IsCurrentSaveFile() && CVarGetInteger(CVAR_RANDOMIZER_SETTING("SwitchFlagItem"), 0)) {
        return Archipelago_ShouldAllowSwitchFlag(scene, flag);
    }
    return vanillaAction;
}
