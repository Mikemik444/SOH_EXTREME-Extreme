#include "DarkPhysical.h"
#include <cassert>
#include <cstdio>
#include <set>
using namespace SohExtreme;
int main() {
    std::set<int64_t> ids;
    unsigned n = 0;
    for (const auto& d : kMQDoors) {
        const auto* hit = FindMQDoor(d.source,d.door,d.fromRoom,d.toRoom,d.side);
        assert(hit == &d);
        assert(FindMQDoor(d.source,d.door,d.fromRoom,255,d.side) == nullptr);
        assert(MQSlot(d.location,false,false)==d.location);
        assert(MQSlot(d.location,true,true)==d.location);
        assert(ids.insert(d.location).second && ids.insert(MQSlot(d.location,false,true)).second);
        CrossingJournal j;
        j.BeginDoor(hit,d.x,d.z+10,0,1);
        assert(!j.AdvanceDoor(d.source,d.fromRoom,d.x,d.z+1,true));
        assert(j.AdvanceDoor(d.source,d.toRoom,d.x,d.z-10,true)==d.location);
        assert(!j.AdvanceDoor(d.source,d.toRoom,d.x,d.z-10,true));
        j.BeginDoor(hit,d.x,d.z+10,0,1);
        assert(!j.AdvanceDoor(d.source,d.toRoom,d.x,d.z-10,false));
        ++n;
    }
    assert(FindMQStone(1,0x3e14)>0 && FindMQStone(0,0x3e14)<0 && FindMQStone(1,0)<0);
    for (const auto& a : kMQActors) {
        assert(FindMQActor(a.scene,a.room,a.actor,a.x,a.y,a.z)==a.id);
        assert(FindMQActor(a.scene,-1,a.actor,a.x,a.y,a.z)==a.id);
        assert(FindMQActor(a.scene,a.room,0x7fff,a.x,a.y,a.z)<0);
    }
    printf("PASS %u directed MQ doors, crossing and cancellation, %zu actor bindings\n",n, sizeof(kMQActors)/sizeof(*kMQActors));
}
