#pragma once
#include <cstdint>

namespace SohExtreme {
// Keep the original ID/receipt slot for a shared drop or Child daytime.
// A physical pickup retains the ID chosen at defeat even across dusk.
constexpr int64_t DropOffsets[] = { 0, 20'000'000, 70'000'000, 90'000'000 };
// DropVariants.TIME_SHARED, grouped by consecutive base location numbers.
// test_torches_drops checks all live IDs against the APWorld. These are NOT
// the append-only receipt array indices, which include retired placements.
constexpr bool SharesDefeatTime(int64_t base) {
    struct Range { int first, last; };
    constexpr Range ranges[] = {
        { 6, 6 }, { 23, 25 }, { 44, 47 }, { 68, 68 }, { 92, 93 }, { 99, 118 },
        { 137, 138 }, { 145, 145 }, { 153, 153 }, { 158, 159 }, { 175, 175 }, { 186, 186 },
        { 194, 200 }, { 225, 225 }, { 232, 238 }, { 272, 278 }, { 282, 286 }, { 302, 302 },
        { 309, 309 }, { 314, 314 }, { 334, 336 }, { 338, 338 }, { 340, 341 }, { 350, 351 },
        { 354, 357 }, { 360, 364 }, { 366, 369 }, { 372, 378 }, { 386, 386 }, { 392, 395 },
        { 401, 401 }, { 412, 417 }, { 425, 430 }, { 432, 437 }, { 440, 442 }, { 447, 453 },
        { 456, 459 }, { 461, 465 }, { 485, 485 }, { 501, 502 }, { 505, 506 }, { 509, 512 },
        { 536, 536 }, { 566, 569 }, { 595, 600 }, { 603, 606 }, { 720, 735 },
    };
    const auto number = base - 9'800'000;
    for (const auto& range : ranges) {
        if (number < range.first) return false;
        if (number <= range.last) return true;
    }
    return false;
}

constexpr int DropVariant(int mode, bool child, bool night) {
    return ((mode == 2 || mode == 4) && !child ? 2 : 0) +
           ((mode == 3 || mode == 4) && night ? 1 : 0);
}
constexpr int DropSlot(int64_t id) {
    for (int slot = 0; slot < 4; ++slot) {
        const auto base = id - DropOffsets[slot];
        if (base >= 9'800'000 && base < 9'801'000) return slot;
    }
    return -1;
}
constexpr int64_t DropSource(int64_t id) {
    const int slot = DropSlot(id);
    return slot < 0 ? id : id - DropOffsets[slot];
}
}
