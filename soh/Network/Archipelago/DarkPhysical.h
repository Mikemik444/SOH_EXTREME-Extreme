#pragma once
#include "SceneTransitionChecks.h"

namespace SohExtreme {
struct MQActor {
    int64_t id;
    int scene, room, actor, x, y, z, params;
};
#include "DarkPhysical.inc"

inline const Crossing* FindMQDoor(int scene, int door, int from, int to, int side) {
    for (const auto& row : kMQDoors) {
        if (row.source == scene && row.door == door && row.fromRoom == from && row.toRoom == to &&
            (from != to || row.side == side)) return &row;
    }
    return nullptr;
}

inline int64_t FindMQActor(int scene, int room, int actor, int x, int y, int z) {
    // Falling webs lose their room. Use only the authored home position.
    for (const auto& row : kMQActors) {
        if (row.scene == scene && (room < 0 || row.room == room) && row.actor == actor &&
            row.x == x && row.y == y && row.z == z) return row.id;
    }
    return -1;
}

inline int64_t FindMQStone(int scene, int params) {
    for (const auto& row : kMQActors) {
        if (row.scene == scene && row.actor == 0x1B9 && row.params == params) return row.id;
    }
    return -1;
}

inline int64_t MQSlot(int64_t id, bool child, bool split) {
    return id > 0 && !child && split ? id + 10000000LL : id;
}
} // namespace SohExtreme
