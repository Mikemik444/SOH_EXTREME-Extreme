#pragma once

#include "ArchipelagoC.h"
#include "z64.h"

// Fire uses the primitive color for its hot center and the environment
// color for the outer flame. Keep the original intensity, alpha and timing.
typedef struct {
    Color_RGB8 core;
    Color_RGB8 edge;
} DarkWorldFireColors;

static inline Color_RGB8 DarkWorldFire_Light(u8 red, u8 green, u8 blue) {
    Color_RGB8 light = { red, green, blue };
    if (Archipelago_InDarkWorld()) {
        light.r = red * 3 / 4;
        light.g = red / 4;
        light.b = red;
    }
    return light;
}

static inline DarkWorldFireColors DarkWorldFire_Palette(u8 r, u8 g, u8 b, u8 er, u8 eg, u8 eb) {
    DarkWorldFireColors colors = { { r, g, b }, { er, eg, eb } };
    // Shared renderers also draw ice, green magic and other color-coded flames.
    if (er > eg && er > eb && Archipelago_InDarkWorld()) {
        colors.core.r = r * 7 / 8;
        colors.core.g = r / 2;
        colors.core.b = r;
        colors.edge.r = er / 2;
        colors.edge.g = er / 32;
        colors.edge.b = er * 7 / 8;
    }
    return colors;
}
