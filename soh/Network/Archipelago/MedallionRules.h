#pragma once
#include <algorithm>
#include <cstdint>

namespace Medal {
constexpr int Spirit = 1;
constexpr int Rush = 2;
constexpr int64_t SpiritBase = 500000000;
constexpr int64_t RushBase = 700000000;
constexpr int64_t End = 900000000;
constexpr int64_t Offset(int run) {
    return run == Spirit ? SpiritBase : run == Rush ? RushBase : 0;
}
constexpr int World(int64_t id) {
    return id >= RushBase && id < End ? Rush : id >= SpiritBase && id < RushBase ? Spirit : 0;
}
constexpr int64_t Source(int64_t id) { return id - Offset(World(id)); }
constexpr int Seconds = 60; // Gameplay ticks at the engine's 60 Hz clock.
constexpr int ShadowDuration = 10 * Seconds;
constexpr int ShadowCooldown = 90 * Seconds;
struct Ammo { int item, capacity, count; };
inline bool CanRefill(const Ammo* ammo, unsigned n, int rupees, int pending) {
    if (rupees + std::min(0, pending) < 50) return false;
    for (unsigned i=0; i<n; ++i)
        if (ammo[i].capacity > 0 && ammo[i].count == 0) return true;
    return false;
}
constexpr int BossIds[] = {5, 6, 7, 8, 9};
constexpr int64_t WarpIds[] = {11001544, 11001380, 11001548, 11001408, 11001552};
constexpr int DungeonIndex[] = {3, 4, 5, 7, 6};
constexpr int StageCount = 5;
constexpr int Step(int scene) {
    for (int i=0; i<StageCount; ++i)
        if (scene == DungeonIndex[i] || scene == DungeonIndex[i]+17) return i;
    return -1;
}
constexpr bool InCourse(int mode, int stage, int scene) {
    return (mode==Spirit || mode==Rush) && stage>=0 && stage<StageCount &&
           Step(scene)==stage && (mode==Spirit || scene>=20);
}
}
