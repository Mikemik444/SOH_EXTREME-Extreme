#pragma once

#include <stdbool.h>
#include <stdint.h>

struct Actor;
#ifdef __cplusplus
extern "C" {
#endif

// Read-only pickup queries. A zero location means there is no associated check.
int64_t EnExRuppy_GetDivingLocation(const struct Actor* actor);
int64_t MegaSoul_EnemyPickupLocation(const struct Actor* actor);
bool Archipelago_HasPendingUnderwaterPickup(const struct Actor* actor);

#ifdef __cplusplus
}
#endif
