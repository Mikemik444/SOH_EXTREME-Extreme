#ifndef SOH_EXTREME_ACTOR_DRAW_RECOVERY_H
#define SOH_EXTREME_ACTOR_DRAW_RECOVERY_H

#include <stdint.h>

// An actual Market crash reached EnButte_Draw with a damaged function pointer.
// The call site in z_actor.c checks all of the following before calling here:
//   * the actor is the native En_Butte actor;
//   * initialization has finished;
//   * its update and destroy callbacks match the actor database.
//
// En_Butte has only one non-null draw callback in its implementation: its
// native EnButte_Draw. Its other legitimate draw state is nullptr (while
// transforming into a fairy), which must NEVER be restored. Therefore any
// OTHER non-null pointer is invalid for a stock butterfly, not just the
// previously observed low-32-bit truncation. This guards against alternate
// corruptions before the engine attempts an indirect call.
//
// This is crash containment. It does not identify the underlying memory write.
// Retain the historic helper name because z_actor.c already calls it.
static inline int SohExtreme_IsTruncatedNativeDraw(uintptr_t actual, uintptr_t expected) {
    return actual != 0 && expected != 0 && actual != expected;
}

#endif
