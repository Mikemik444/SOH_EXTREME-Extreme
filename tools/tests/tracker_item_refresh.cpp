#include "soh/Network/Archipelago/TrackerMirror.h"
#include <cassert>
#include <iostream>
using namespace SohExtreme;

int main() {
    TrackerMirrorState m;
    m.Reset("test-session");
    std::set<int64_t> active, checked;
    std::string error, status;
    TrackerSnapshot reply;
    reply.nonce = "test-session";
    reply.slot = 1;
    reply.producer = "native-worker";
    reply.version = kTrackerVersion;
    reply.liveShields = 1;
    reply.liveTime = 0;
    reply.liveClock = 0x6000;
    reply.liveAmmo = reply.liveAmmoOwned = reply.ammoRefills = 7;
    reply.liveAmmoState = 19;
    for (int id = 1; id <= 4723; ++id) {
        active.insert(id);
        reply.rows.push_back({id, 1, "Check " + std::to_string(id) + " [Child]", "Area"});
    }
    reply.active = active;
    auto submit = [&]() {
        reply.request = m.NextRequest();
        ++reply.revision;
        assert(m.Accept(reply, 1, 1.0, error));
    };
    auto display = [&](uint64_t received) {
        return m.Display(1, received, active, checked, 2, status, 1, 0, 0x6000, 0, 7, 19);
    };
    submit();
    const auto revision = display(0)->viewRevision;
    for (int i = 1; i <= 100; ++i) {
        assert(!m.Current(1, i, active, checked, 2, status, 1, 0, 0x6000, 0, 7, 19));
        const auto* d = display(i);
        assert(d && d->rows.size() == 4723 && d->viewRevision == revision && !d->ammoRefills);
        assert(m.CanHoldView(*d, i, 2, 1, 0, 0x6000, 0, 7));
        assert(!m.CanHoldView(*d, i, 2, 0, 0, 0x6000, 0, 7));
        assert(!m.CanHoldView(*d, i, 2, 1, 0, 0x6000, 0, 3));
        assert(!m.CanHoldView(*d, i, 2, 1, 1, 0x6000, 0, 7));
        assert(!m.CanHoldView(*d, i, 12, 1, 0, 0x6000, 0, 7));
        reply.received = i;
        submit();
        assert(display(i)->viewRevision == revision);
        assert(m.Current(1, i, active, checked, 2, status, 1, 0, 0x6000, 0, 7, 19));
    }
    checked.insert(1);
    assert(display(101)->rows.size() == 4722 && display(101)->rows.front().id == 2);
    const auto masked = display(101)->viewRevision;
    assert(masked > revision);
    reply.checked = checked;
    reply.received = 101;
    reply.rows.erase(reply.rows.begin());
    submit();
    assert(display(101)->viewRevision == masked);
    reply.rows[0].state = 4;
    submit();
    assert(display(101)->viewRevision > masked);
    const auto changed = display(101)->viewRevision;
    reply.rows[0].name = "Changed";
    submit();
    assert(display(101)->viewRevision > changed);
    assert(!m.Display(2, 101, active, checked, 2, status));
    active.erase(5);
    assert(!display(101));
    active.insert(5);
    m.Reset("new-session");
    assert(!display(101));
    std::cout << "PASS 4723 rows, 100 receipts, identical replies, check removal, labels, access, live losses and session boundaries\n";
}
