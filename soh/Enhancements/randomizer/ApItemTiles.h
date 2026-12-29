#pragma once
#include <array>
#include <cmath>
#include <cstdint>

// The same RGBA artwork feeds the tracker and the get-item display list.
// Every texture has a permanent address and fits in a single 4 KiB tile.
namespace SohExtreme::ItemArt {
enum class Icon {
    Switch, Song, Key, BossKey, Map, Compass, Forest, Fire, Water, Spirit, Shadow, Light,
    Deku, Gerudo, Goron, Hylian, Kokiri, Zora, A, Up, Down, Left, Right, Bush, Count
};
struct alignas(8) Tile { std::array<uint8_t, 4096> pixels{}; };
constexpr unsigned Colors[] = {
    0x52ddbc,0xaa82ff,0xb8e4f6,0xffae32,0xffbf60,0xe75c6e,
    0x6ce992,0xff6852,0x36c4ff,0xff933c,0xc088ff,0xffdb42,
    0xe5984c,0xee5275,0xffb446,0x849fff,0x76df69,0x4de5ef,
    0x519cff,0xffce34,0xffce34,0xffce34,0xffce34,0x69df76
};
constexpr unsigned Count = static_cast<unsigned>(Icon::Count);
static_assert(sizeof(Colors) / sizeof(*Colors) == Count);
inline unsigned Color(Icon i) { return Colors[static_cast<unsigned>(i)]; }

inline float Abs(float x) { return std::fabs(x); }
inline float Square(float x) { return x*x; }
inline bool Dot(float x, float y, float r) { return x*x+y*y < r*r; }
inline bool Line(float x,float y,float a,float b,float c,float d,float r) {
    const float dx=c-a, dy=d-b;
    const float t=((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy);
    const float f=t<0?0:t>1?1:t;
    return Dot(x-a-f*dx,y-b-f*dy,r);
}

// Coordinates are in texels relative to the centre of the badge.
inline bool Mark(Icon i, float x, float y) {
    const float u=Abs(x), v=Abs(y);
    switch (i) {
        case Icon::Switch:
            return (Abs(x+y*.40f)<7 && y>2 && y<5) ||
                   (y>=5 && y<8 && u<8.5f) || Dot(x-3,y+6,3.6f) ||
                   Line(x,y,-1,2,3,-6,1.35f);
        case Icon::Song:
            return Dot(x+5,y-5,3.6f) || Dot(x-5,y-2,3.6f) ||
                   (Abs(x-2)>3.6f && Abs(x-2)<6.3f && y> -6-.27f*x && y<4-.27f*x) ||
                   (Abs(x-2)<6.3f && Abs(y+5+.27f*x)<1.9f);
        case Icon::Key: case Icon::BossKey: {
            const float r=Square(x-4)+Square(y+4);
            return (r<24 && r>4) || Line(x,y,1,-1,-7,7,1.5f) ||
                   Line(x,y,-5,5,-8,2,1.4f) || Line(x,y,-2,2,-5,-1,1.3f) ||
                   (i==Icon::BossKey && (Dot(x,y+8,2) || Dot(x-8,y,2) || Dot(x-8,y+8,1.7f)));
        }
        case Icon::Map:
            return u<9 && Abs(y+1.8f*std::sin(x*.52f))<6.6f && Abs(u-3)>.75f;
        case Icon::Compass:
            return (u*u+v*v<76 && u*u+v*v>47 && Abs(x+y)>4) ||
                   (Abs(x+y)*2.9f+Abs(x-y)<17 && !Dot(x,y,1.6f));
        case Icon::Forest: case Icon::Bush:
            return ((Dot(x+5,y,4)||Dot(x,y+4,5.5f)||Dot(x-5,y,4)||
                    (i==Icon::Bush && Dot(x,y-3,5))) && !(u<1 && y<0 && y>-6)) ||
                   (u<1.55f && y>=0 && y<9);
        case Icon::Fire:
            return (Dot(x,y-2,7.5f) || (y<1 && y>-10 && Abs(x+2*std::sin(.45f*y))<6+.56f*y))
                   && !(y>0 && u<.41f*y);
        case Icon::Water:
            return (Dot(x,y-2,7)|| (y<1 && y>-10 && u<6.2f+.61f*y)) && !Dot(x+3,y-3,1.65f);
        case Icon::Spirit:
            return (u+v<10 && u+v>6) || Dot(x,y,2.7f);
        case Icon::Shadow:
            return (Dot(x,y,9) && !Dot(x-4,y+3,7.8f)) || (Abs(x-4)+Abs(y+3)<3);
        case Icon::Light:
            return u+v<6 || u+v*3<11 || v+u*3<11 || Dot(u-5,v-5,1.45f);
        case Icon::Deku: case Icon::Gerudo: case Icon::Goron:
        case Icon::Hylian: case Icon::Kokiri: case Icon::Zora: {
            const unsigned n=static_cast<unsigned>(i)-static_cast<unsigned>(Icon::Deku);
            if (y>3 && y<9 && x>-6 && x<3-y) return true;
            if (u>9 || Abs(y+1)>7 || Square(u>6?u-6:0)+Square(Abs(y+1)>4?Abs(y+1)-4:0)>9) return false;
            y+=1;
            switch(n) {
                case 0: return !(Dot(u-2.8f,y+1,1.5f)||Dot(x,y-2.4f,1.4f));
                case 1: return !(Dot(x,y,4)&&!Dot(x-2,y-1,3.4f));
                case 2: return !(Abs(x)+Abs(y)<5 && Abs(x)+Abs(y)>1.5f);
                case 3: return !(u<2 || (v<2 && u<5));
                case 4: return !(Dot(u-2,y,2.4f)||Dot(x,y+2.6f,2));
                default: return !(Abs(y-1.6f*std::sin(.6f*x))<1.6f && u<6);
            }
        }
        case Icon::A:
            return Line(u,y,0,-8,6,7,1.9f) || (u<5 && Abs(y-2)<1.6f);
        case Icon::Left: case Icon::Right: case Icon::Up: case Icon::Down: {
            const bool vertical=i==Icon::Up || i==Icon::Down;
            const float along=(vertical?y:x)*((i==Icon::Up||i==Icon::Left)?-1.f:1.f);
            return along<9 && along>-6 && (vertical?u:v)<(9-along)*.62f;
        }
        default: return false;
    }
}

inline Tile MakeTile(Icon icon) {
    Tile tile;
    const auto color=Color(icon);
    for (int y=0;y<32;++y) for (int x=0;x<32;++x) {
        unsigned sum[3]={}, alpha=0;
        for (int sy=0;sy<3;++sy) for (int sx=0;sx<3;++sx) {
            const float a=x-15.5f+(sx-1)/3.f, b=y-15.5f+(sy-1)/3.f;
            const float d=std::sqrt(a*a+b*b);
            if (d>15.7f) continue;
            ++alpha;
            const bool mark=Mark(icon,a,b);
            const bool shadow=!mark && Mark(icon,a-.55f,b-1.f);
            for (int k=0;k<3;++k) {
                const unsigned c=(color>>(16-8*k))&255;
                float value;
                if (d>14.7f) value=10+k*6;
                else if (d>12.7f) value=c*(.83f-.013f*(a+b))+(d>14?18.f:0.f);
                else if (d>11.8f) value=4+k*4;
                else if (mark) value=b<0?220+k*10:170+c*.28f;
                else if (shadow) value=3+k*3;
                else value=9+4*k+c*(.20f-.009f*b)+((b<-4 && a<6)?11:0);
                sum[k]+=static_cast<unsigned>(value>255?255:value);
            }
        }
        auto* p=&tile.pixels[(y*32+x)*4];
        if (alpha) for (int k=0;k<3;++k) p[k]=static_cast<uint8_t>(sum[k]/alpha);
        p[3]=static_cast<uint8_t>(alpha*255/9);
    }
    return tile;
}
inline const Tile& Pixels(Icon icon) {
    static const auto tiles=[] {
        std::array<Tile,Count> out{};
        for (unsigned i=0;i<Count;++i) out[i]=MakeTile(static_cast<Icon>(i));
        return out;
    }();
    return tiles[static_cast<unsigned>(icon)];
}
} // namespace SohExtreme::ItemArt
