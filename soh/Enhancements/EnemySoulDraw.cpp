// SOH_EXTREME: retained as a compatibility translation unit.
//
// The complete Enemy Soul drawing implementation is in:
//     soh/Enhancements/randomizer/EnemySoulDraw.cpp
//
// CMakeLists.txt recursively includes both files in the soh target.
// Keeping a second copy of the same implementation here introduces duplicate
// external definitions at link time. This file intentionally defines nothing;
// the canonical implementation remains compiled from the randomizer directory.
//
// Do not add draw.h or copy the renderer into this translation unit.
