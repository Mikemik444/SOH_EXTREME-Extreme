"""Exercise the actual per-frame AP receipt loop with a controlled engine."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class DeliveryQueue(unittest.TestCase):
    @unittest.skipUnless(shutil.which("g++"), "needs g++")
    def test_receipt_order_waits_and_retry_batches(self):
        src = Path(__file__).resolve().parents[3] / "soh/Network/Archipelago/ArchipelagoClient.cpp"
        if not src.exists():
            self.skipTest("needs native client source")
        text = src.read_text(encoding="utf8")
        loop = text[text.index("    if (ProcessRemotePresentation()) {"):]
        loop = loop[:loop.index("    for (auto& scout : scouts)")]
        retry = text[text.index("            if (activeLocationsLoaded && !pendingLocationReports.empty()) {"):]
        retry = retry[:retry.index("            const auto started")]
        budget = re.search(r"constexpr int AP_RECEIVE_ITEMS_PER_FRAME = \d+;", text)[0]
        program = r"""
#include <cassert>
#include <cstdint>
#include <deque>
#include <mutex>
#include <set>
#include <vector>
#define SPDLOG_INFO(...) ++logs
#define SPDLOG_DEBUG(...)
#define GET_PLAYER(p) nullptr
struct Player {};
struct PendingItem {int id; bool notify; uint64_t sequence; double queuedAt=1; bool waitLogged=false;};
struct Save {struct {int pendingIceTrapCount=0;} ship;} gSaveContext;
std::mutex queueMutex;
std::deque<PendingItem> pendingItems;
bool awaitingMajorItemReceipt=false, busy=false, blocked=false;
uint64_t awaitingMajorSequence=0, appliedItemCount=0, gNewSaveReplayTargetCount=0;
int gNewSaveReplayGraceFrames=0, logs=0;
double FinderMirrorClock(){return 3.0;}
bool ProcessRemotePresentation(){return busy;}
bool ProcessItem(int id,bool,uint64_t seq){
    assert(seq==appliedItemCount && !awaitingMajorItemReceipt);
    if(blocked)return false;
    if(id==2){awaitingMajorItemReceipt=true; awaitingMajorSequence=seq;}
    if(id==3)++gSaveContext.ship.pendingIceTrapCount;
    return true;
}
void MarkItemApplied(uint64_t seq){
    assert(!awaitingMajorItemReceipt && appliedItemCount==seq && pendingItems.front().sequence==seq);
    ++appliedItemCount; pendingItems.pop_front();
}
std::set<int64_t> activeLocations, pendingLocationReports, reportedLocations, sent;
bool activeLocationsLoaded=true;
int packets=0;
void AP_SendItem(const std::set<int64_t>& ids){
    assert(!ids.empty() && ids.size()<=64);++packets;
    for(auto id:ids)assert(sent.insert(id).second);
}
""" + budget + "\nvoid tick(){\n" + loop + "\n}\nvoid retry(){\n" + retry + r"""
}
int main(){
    pendingItems={{1,true,0},{1,true,1},{2,true,2},{3,true,3},{1,true,4}};
    busy=true;tick();assert(!appliedItemCount);
    busy=false;blocked=true;tick();tick();assert(!appliedItemCount && logs==1);
    blocked=false;tick();
    assert(appliedItemCount==2 && awaitingMajorItemReceipt && pendingItems.front().sequence==2);
    for(int i=0;i<100;++i)tick();
    assert(appliedItemCount==2 && pendingItems.size()==3);
    awaitingMajorItemReceipt=false;MarkItemApplied(2);
    tick();assert(appliedItemCount==4 && gSaveContext.ship.pendingIceTrapCount==1);
    tick();assert(appliedItemCount==5 && pendingItems.empty());
    for(int i=0;i<30;++i)pendingItems.push_back({1,false,uint64_t(i)});
    tick();assert(appliedItemCount==5+AP_RECEIVE_ITEMS_PER_FRAME);
    gNewSaveReplayTargetCount=appliedItemCount+1;
    tick();assert(!gNewSaveReplayTargetCount && appliedItemCount==6+AP_RECEIVE_ITEMS_PER_FRAME);
    for(int id=1;id<=132;++id)pendingLocationReports.insert(id);
    activeLocations=pendingLocationReports;activeLocations.erase(2);reportedLocations.insert(3);
    retry();assert(packets==3 && sent.size()==130 && !sent.contains(2) && !sent.contains(3));
    assert(pendingLocationReports.size()==132);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "queue"
            subprocess.run(["g++", "-std=c++20", "-x", "c++", "-", "-o", str(binary)],
                           input=program, text=True, check=True)
            subprocess.run([str(binary)], check=True)
