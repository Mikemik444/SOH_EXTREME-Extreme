#pragma once
#include <cstdint>
#include <cstdlib>

namespace SohExtreme {
struct DestructibleCheck { int scene, room, actor, x, y, z; int64_t check; };
inline constexpr DestructibleCheck kDestructibleChecks[] = {
    {1,0,89,-820,0,-920,9820000LL},
    {1,0,89,-708,531,-1540,9820001LL},
    {1,0,89,0,0,20,9820002LL},
    {1,0,89,820,0,-1520,9820003LL},
    {1,0,89,820,0,-320,9820004LL},
    {1,1,89,2560,0,-107,9820005LL},
    {1,2,89,-1960,0,-1040,9820006LL},
    {1,4,89,2433,100,-2683,9820007LL},
    {1,8,89,1473,76,-4004,9820008LL},
    {1,9,89,1840,411,-1300,9820009LL},
    {1,9,89,2020,531,-320,9820010LL},
    {4,1,207,1560,200,1500,9820011LL},
    {4,5,207,2080,2940,-640,9820012LL},
    {4,5,207,2200,2800,-1040,9820013LL},
    {4,10,207,-2576,2840,-245,9820014LL},
    {5,3,442,-540,0,860,9820015LL},
    {5,14,442,-360,-160,-3430,9820016LL},
    {5,14,442,0,-160,-3430,9820017LL},
    {6,26,347,-300,1743,-310,9820018LL},
    {0,0,15,0,0,0,9821000LL},
    {0,2,15,-1047,613,1077,9821001LL},
    {0,3,15,-635,-820,0,9821002LL},
    {0,3,15,-82,-880,517,9821003LL},
    {0,3,15,21,-850,-277,9821004LL},
    {0,7,15,-2229,-760,-262,9821005LL},
    {0,7,15,-1355,-820,3,9821006LL},
    {0,7,89,-2345,-760,-381,9820021LL},
    {97,1,425,1310,1476,1566,9820019LL},
    {92,0,415,2259,108,-1550,9820020LL},
    {96,0,208,-1825,340,1189,9820031LL},
    {96,0,208,-540,1448,-81,9820032LL},
    {96,0,208,-245,3305,-4480,9820033LL},
    {62,8,89,1826,-4,1142,9820034LL},
    {62,8,89,1648,0,1453,9820036LL},
    {62,8,89,1999,0,1451,9820037LL},
    {89,0,424,316,60,2634,9820035LL},
    {92,0,415,0,0,0,9820020LL},
    {98,2,89,-609,398,1351,9820022LL},
    {98,2,89,-609,400,1351,9820022LL},
    {98,2,89,-508,398,1366,9820023LL},
    {98,2,89,-508,400,1366,9820023LL},
    {98,2,89,-404,400,1319,9820024LL},
    {98,3,89,-404,400,1319,9820024LL},
    {98,2,89,-363,400,1207,9820025LL},
    {98,3,89,-363,400,1207,9820025LL},
    {98,3,89,-325,398,860,9820024LL},
    {98,3,89,-315,398,780,9820025LL},
    {98,3,89,-248,-3,-3,9820028LL},
    {96,0,463,-1610,677,-735,9820029LL},
    // Shield Grave (scene 64), the physically authored Bg_Breakwall.
    {64,0,89,-28,20,386,9820030LL},
};

// Actor home coordinates can differ by a tiny amount after conversion from
// scene data. Require a unique physical match; never guess between locations.
// Room -1 occurs for falling floor webs during their destruction animation.
inline int64_t FindDestructibleCheck(int scene, int room, int actor,
                                    int x, int y, int z) {
    int64_t found = -1;
    for (const auto& row : kDestructibleChecks) {
        if (row.scene != scene || row.actor != actor)
            continue;
        if (std::abs(row.x - x) > 2 ||
            std::abs(row.y - y) > 2 ||
            std::abs(row.z - z) > 2)
            continue;
        if (room >= 0 && row.room != room)
            continue;
        if (found != -1 && found != row.check)
            return -1;
        found = row.check;
    }
    return found;
}
} // namespace SohExtreme
