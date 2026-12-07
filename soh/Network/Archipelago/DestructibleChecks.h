#pragma once
#include <cstdint>
namespace SohExtreme {
struct DestructibleCheck { int scene, room, actor, x, y, z; int64_t check; };
inline constexpr DestructibleCheck kDestructibleChecks[] = {
    {1,0,89,-820,0,-920,9820000LL}, // Destructible: Dodongo's Cavern Room 0 Floor 1
    {1,0,89,-708,531,-1540,9820001LL}, // Destructible: Dodongo's Cavern Room 0 Floor 2
    {1,0,89,0,0,20,9820002LL}, // Destructible: Dodongo's Cavern Room 0 Wall 3
    {1,0,89,820,0,-1520,9820003LL}, // Destructible: Dodongo's Cavern Room 0 Floor 4
    {1,0,89,820,0,-320,9820004LL}, // Destructible: Dodongo's Cavern Room 0 Floor 5
    {1,1,89,2560,0,-107,9820005LL}, // Destructible: Dodongo's Cavern Room 1 Floor 6
    {1,2,89,-1960,0,-1040,9820006LL}, // Destructible: Dodongo's Cavern Room 2 Floor 7
    {1,4,89,2433,100,-2683,9820007LL}, // Destructible: Dodongo's Cavern Room 4 Floor 8
    {1,8,89,1473,76,-4004,9820008LL}, // Destructible: Dodongo's Cavern Room 8 Floor 9
    {1,9,89,1840,411,-1300,9820009LL}, // Destructible: Dodongo's Cavern Room 9 Floor 10
    {1,9,89,2020,531,-320,9820010LL}, // Destructible: Dodongo's Cavern Room 9 Floor 11
    {4,1,207,1560,200,1500,9820011LL}, // Destructible: Fire Temple Room 1 Wall 12
    {4,5,207,2080,2940,-640,9820012LL}, // Destructible: Fire Temple Room 5 Floor 13
    {4,5,207,2200,2800,-1040,9820013LL}, // Destructible: Fire Temple Room 5 Wall 14
    {4,10,207,-2576,2840,-245,9820014LL}, // Destructible: Fire Temple Room 10 Wall 15
    {5,3,442,-540,0,860,9820015LL}, // Destructible: Water Temple Room 3 Wall 16
    {5,14,442,-360,-160,-3430,9820016LL}, // Destructible: Water Temple Room 14 Wall 17
    {5,14,442,0,-160,-3430,9820017LL}, // Destructible: Water Temple Room 14 Wall 18
    {6,26,347,-300,1743,-310,9820018LL}, // Destructible: Spirit Temple Room 26 Wall 20
    {0,0,15,0,0,0,9821000LL}, // Web Destruction: Deku Tree Room 0 Web 1
    {0,2,15,-1047,613,1077,9821001LL}, // Web Destruction: Deku Tree Room 2 Web 2
    {0,3,15,-635,-820,0,9821002LL}, // Web Destruction: Deku Tree Room 3 Web 3
    {0,3,15,-82,-880,517,9821003LL}, // Web Destruction: Deku Tree Room 3 Web 4
    {0,3,15,21,-850,-277,9821004LL}, // Web Destruction: Deku Tree Room 3 Web 5
    {0,7,15,-2229,-760,-262,9821005LL}, // Web Destruction: Deku Tree Room 7 Web 6
    {0,7,15,-1355,-820,3,9821006LL}, // Web Destruction: Deku Tree Room 7 Web 7
    {0,7,89,-2345,-760,-381,9820021LL}, // Destructible: Deku Tree Basement Back Lobby Bombable Wall
    {97,1,425,1310,1476,1566,9820019LL}, // Destructible: Death Mountain Crater Cracked Wall
    {92,0,415,0,0,0,9820020LL}, // Destructible: Desert Colossus Great Fairy Wall
    {98,2,89,-609,398,1351,9820022LL}, // GC Upper Northwest, physical setup alias
    {98,2,89,-609,400,1351,9820022LL}, // GC Upper Northwest, physical setup alias
    {98,2,89,-508,398,1366,9820023LL}, // GC Upper West, physical setup alias
    {98,2,89,-508,400,1366,9820023LL}, // GC Upper West, physical setup alias
    {98,2,89,-404,400,1319,9820024LL}, // GC Upper Central, physical setup alias
    {98,3,89,-404,400,1319,9820024LL}, // GC Upper Central, physical setup alias
    {98,2,89,-363,400,1207,9820025LL}, // GC Upper Southeast, physical setup alias
    {98,3,89,-363,400,1207,9820025LL}, // GC Upper Southeast, physical setup alias
    {98,3,89,-325,398,860,9820024LL}, // GC switch 4 lower setup, same persistent switch flag
    {98,3,89,-315,398,780,9820025LL}, // GC switch 2 lower setup, same persistent switch flag
    {98,3,89,-248,-3,-3,9820028LL}, // GC Goron Shop Entrance, physical setup alias
    {96,0,463,-1610,677,-735,9820029LL}, // Dodongo's Cavern entrance bombstone
};
inline int64_t FindDestructibleCheck(int scene,int room,int actor,int x,int y,int z) {
    int64_t uniqueRoomless = -1;
    for (const auto& row:kDestructibleChecks) {
        if (row.scene!=scene || row.actor!=actor || row.x!=x || row.y!=y || row.z!=z)
            continue;
        if (room>=0 && row.room==room) return row.check;
        if (room<0) {
            // Multiple room/setup aliases of the SAME real wall share one AP
            // check. Only reject conflicting physical identities.
            if (uniqueRoomless!=-1 && uniqueRoomless!=row.check) return -1;
            uniqueRoomless=row.check;
        }
    }
    return room<0 ? uniqueRoomless : -1;
}
} // namespace SohExtreme
