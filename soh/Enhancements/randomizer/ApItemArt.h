#pragma once
#include "ApItemTiles.h"
#include "randomizerEnums.h"

namespace SohExtreme::ItemArt {
inline Icon ForNative(int id) {
    switch (id) {
        case RG_SPEAK_DEKU: return Icon::Deku;
        case RG_SPEAK_GERUDO: return Icon::Gerudo;
        case RG_SPEAK_GORON: return Icon::Goron;
        case RG_SPEAK_HYLIAN: return Icon::Hylian;
        case RG_SPEAK_KOKIRI: return Icon::Kokiri;
        case RG_SPEAK_ZORA: return Icon::Zora;
        case RG_OCARINA_A_BUTTON: return Icon::A;
        case RG_OCARINA_C_UP_BUTTON: return Icon::Up;
        case RG_OCARINA_C_DOWN_BUTTON: return Icon::Down;
        case RG_OCARINA_C_LEFT_BUTTON: return Icon::Left;
        case RG_OCARINA_C_RIGHT_BUTTON: return Icon::Right;
        default: return Icon::Count;
    }
}
} // namespace SohExtreme::ItemArt
