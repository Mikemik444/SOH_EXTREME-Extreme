#include "ApItemTiles.h"
#include <cassert>
#include <cstdio>
#include <set>
using namespace SohExtreme::ItemArt;
int main() {
    std::set<std::array<uint8_t,4096>> seen;
    for (unsigned i=0;i<Count;++i) {
        auto key=static_cast<Icon>(i);
        const auto& tile=Pixels(key);
        assert(&tile==&Pixels(key));
        assert(seen.insert(tile.pixels).second);
        assert(tile.pixels[3]==0 && tile.pixels[16*32*4+16*4+3]==255);
        std::fwrite(tile.pixels.data(),1,4096,stdout);
    }
}
