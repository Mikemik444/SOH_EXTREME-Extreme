#pragma once

#include "static_data.h"

// Native standalone counterpart of Regional Sanity. AP clients use the exact
// active-location manifest from the server instead of this fallback ordering.
inline bool RegionalSanity_IsRepresentative(RandomizerCheck rc) {
    if (rc == RC_UNKNOWN_CHECK || rc == RC_MAX) return false;
    const auto* loc = Rando::StaticData::GetLocation(rc);
    if (loc == nullptr || loc->GetQuest() == RCQUEST_MQ) return false;
    for (const auto& candidate : Rando::StaticData::GetLocationTable()) {
        if (candidate.GetRCType() != loc->GetRCType() ||
            candidate.GetArea() != loc->GetArea() ||
            candidate.GetQuest() == RCQUEST_MQ) continue;
        if (candidate.GetRandomizerCheck() < rc) return false;
    }
    return true;
}
