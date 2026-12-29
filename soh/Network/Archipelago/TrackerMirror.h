#pragma once
#include "../../SohExtremeVersion.h"
// Read-only Universal Tracker snapshots. No game types, items, or receipt writes.
// Bounds and session checks apply before a snapshot can replace displayed data.
#include <algorithm>
#include <cstdint>
#include <cstddef>
#include <iterator>
#include <limits>
#include <set>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace SohExtreme {
constexpr size_t kTrackerMaxEntries = 30000;
constexpr size_t kTrackerMaxBytes = 3000000;
constexpr const char* kTrackerProtocol = "SOHExtremeFinder1";
// Release metadata only. Display compatibility is defined by the wire format,
// not by matching client/APWorld release labels (including future releases).
constexpr const char* kTrackerVersion = SOH_EXTREME_VERSION;
struct TrackerRow {
    int64_t id = 0;
    uint8_t state = 0; // 1 reachable; 2 glitched; 3 not evaluated; 4 confirmed inaccessible
    // An inaccessible check is *not* unverified: the generated APWorld's
    // actual access rule was evaluated with the current received inventory.
    std::string name;
    std::string region;
};
struct TrackerSnapshot {
    std::string nonce, producer, version;
    uint32_t slot = 0, manualCount = 0, ignoredCount = 0;
    uint32_t liveShields = 0xffffffffu; // 1 Deku, 2 Hylian; sentinel for standalone UT
    uint32_t liveTime = 0xffffffffu; // optional TIME extension: 0 day, 1 night
    uint32_t liveClock = 0xffffffffu, liveTimeFlags = 0; // CLCK: raw clock, bit 0 DampeAllNight, bit 1 DayGravePull
    uint32_t liveAmmo = 0xffffffffu, liveAmmoOwned = 0, liveRupees = 0, liveAmmoFlags = 0;
    uint64_t liveAmmoState = 0;
    uint32_t ammoRefills = 0; // proven renewable sources; absent extension keeps the last unit
    uint64_t request = 0, revision = 0, received = 0;
    std::set<int64_t> active, checked;
    std::vector<TrackerRow> rows;
    // Local presentation key only. Never read from the wire or used as proof.
    uint64_t viewRevision = 0;
    // A refresh can reuse only the exact previously accepted row set.
    uint64_t baseRevision = 0;
};
inline std::vector<uint8_t> DecodeTrackerBase64(const std::string& encoded) {
    if (encoded.empty() || encoded.size() % 4 || encoded.size() > ((kTrackerMaxBytes + 2) / 3) * 4)
        throw std::invalid_argument("Invalid tracker payload size");
    auto digit = [](char c) -> int {
        if (c >= 'A' && c <= 'Z') return c - 'A';
        if (c >= 'a' && c <= 'z') return c - 'a' + 26;
        if (c >= '0' && c <= '9') return c - '0' + 52;
        if (c == '+') return 62;
        if (c == '/') return 63;
        return -1;
    };
    std::vector<uint8_t> out;
    out.reserve((encoded.size() / 4) * 3);
    for (size_t i = 0; i < encoded.size(); i += 4) {
        const int a = digit(encoded[i]), b = digit(encoded[i + 1]);
        const int c = encoded[i + 2] == '=' ? 0 : digit(encoded[i + 2]);
        const int d = encoded[i + 3] == '=' ? 0 : digit(encoded[i + 3]);
        const bool pad2 = encoded[i + 2] == '=', pad1 = encoded[i + 3] == '=';
        if (a < 0 || b < 0 || c < 0 || d < 0 || (pad2 && !pad1) ||
            ((pad1 || pad2) && i + 4 != encoded.size()) || (pad2 && (b & 15)) || (pad1 && !pad2 && (c & 3)))
            throw std::invalid_argument("Invalid tracker base64");
        const uint32_t bits = static_cast<uint32_t>((a << 18) | (b << 12) | (c << 6) | d);
        out.push_back(static_cast<uint8_t>(bits >> 16));
        if (!pad2) out.push_back(static_cast<uint8_t>(bits >> 8));
        if (!pad1) out.push_back(static_cast<uint8_t>(bits));
    }
    if (out.size() > kTrackerMaxBytes) throw std::invalid_argument("Tracker payload too large");
    return out;
}
inline TrackerSnapshot DecodeTrackerSnapshot(const std::string& encoded) {
    const auto data = DecodeTrackerBase64(encoded);
    size_t pos = 0;
    auto integer = [&](size_t bytes) -> uint64_t {
        if (bytes > data.size() - pos) throw std::invalid_argument("Truncated tracker payload");
        uint64_t result = 0;
        for (size_t i = 0; i < bytes; ++i) result |= uint64_t(data[pos++]) << (8 * i);
        return result;
    };
    auto text = [&]() -> std::string {
        const size_t len = static_cast<size_t>(integer(2));
        if (len > 2048 || len > data.size() - pos) throw std::invalid_argument("Invalid tracker text size");
        std::string result(data.begin() + pos, data.begin() + pos + len);
        pos += len;
        // UTF-8 can remain UTF-8 for ImGui; C control characters and NUL cannot
        // become labels or format strings (rendering always uses TextUnformatted).
        for (unsigned char c : result) if (c < 32 || c == 127) throw std::invalid_argument("Invalid tracker label");
        return result;
    };
    const uint8_t magic[] = {'S','E','F','T','1',0};
    const uint8_t refresh[] = {'S','E','F','H','1',0};
    const bool reuse = data.size() >= sizeof(refresh) &&
                       std::equal(std::begin(refresh), std::end(refresh), data.begin());
    if (!reuse && (data.size() < sizeof(magic) || !std::equal(std::begin(magic), std::end(magic), data.begin())))
        throw std::invalid_argument("Unknown tracker protocol");
    pos = sizeof(magic);
    TrackerSnapshot result;
    if (reuse) {
        result.baseRevision = integer(8);
        if (!result.baseRevision) throw std::invalid_argument("Missing tracker base revision");
    }
    result.nonce = text(); result.producer = text(); result.version = text();
    if (result.nonce.size() != 32 || result.producer.empty() || result.producer.size() > 64)
        throw std::invalid_argument("Invalid tracker session");
    result.slot = static_cast<uint32_t>(integer(4));
    result.request = integer(8); result.revision = integer(8); result.received = integer(8);
    result.manualCount = static_cast<uint32_t>(integer(4)); result.ignoredCount = static_cast<uint32_t>(integer(4));
    result.liveShields = static_cast<uint32_t>(integer(4));
    if (result.liveShields > 3 && result.liveShields != 0xffffffffu)
        throw std::invalid_argument("Invalid tracker shield inventory");
    auto locations = [&](std::set<int64_t>& out) {
        const auto count = integer(4);
        if (count > kTrackerMaxEntries) throw std::invalid_argument("Too many tracker locations");
        for (uint64_t i = 0; i < count; ++i) {
            const uint64_t id = integer(8);
            if (!id || id > uint64_t(std::numeric_limits<int64_t>::max()) || !out.insert(static_cast<int64_t>(id)).second)
                throw std::invalid_argument("Invalid or duplicate tracker location");
        }
    };
    locations(result.active); locations(result.checked);
    if (!std::includes(result.active.begin(), result.active.end(), result.checked.begin(), result.checked.end()))
        throw std::invalid_argument("Checked location outside active set");
    const auto count = integer(4);
    if (count > kTrackerMaxEntries) throw std::invalid_argument("Too many tracker rows");
    if (reuse && (count || !result.active.empty() || !result.checked.empty()))
        throw std::invalid_argument("Unexpected rows in tracker refresh");
    result.rows.reserve(count);
    std::set<int64_t> seen;
    for (uint64_t i = 0; i < count; ++i) {
        TrackerRow row;
        const uint64_t id = integer(8);
        if (!id || id > uint64_t(std::numeric_limits<int64_t>::max())) throw std::invalid_argument("Invalid row ID");
        row.id = static_cast<int64_t>(id); row.state = static_cast<uint8_t>(integer(1));
        row.name = text(); row.region = text();
        if ((row.state != 1 && row.state != 2 && row.state != 3 && row.state != 4) || !result.active.count(row.id) || result.checked.count(row.id) ||
            !seen.insert(row.id).second || row.name.empty()) throw std::invalid_argument("Invalid tracker row");
        result.rows.push_back(std::move(row));
    }
    if (pos != data.size()) {
        if (integer(4) != 0x454d4954u) throw std::invalid_argument("Unknown tracker extension");
        result.liveTime = static_cast<uint32_t>(integer(4));
        if (result.liveTime > 1) throw std::invalid_argument("Invalid tracker time phase");
    }
    if (pos != data.size()) {
        if (integer(4) != 0x4b434c43u) throw std::invalid_argument("Unknown tracker clock extension");
        result.liveClock = static_cast<uint32_t>(integer(4));
        result.liveTimeFlags = static_cast<uint32_t>(integer(4));
        if (result.liveClock > 0xffffu || result.liveTimeFlags > 3)
            throw std::invalid_argument("Invalid tracker clock state");
    }
    if (pos != data.size()) {
        if (integer(4) != 0x4f4d4d41u) throw std::invalid_argument("Unknown tracker ammo extension");
        result.liveAmmo = static_cast<uint32_t>(integer(4));
        result.liveAmmoOwned = static_cast<uint32_t>(integer(4));
        result.liveRupees = static_cast<uint32_t>(integer(4));
        result.liveAmmoFlags = static_cast<uint32_t>(integer(4));
        result.liveAmmoState = integer(8);
        result.ammoRefills = static_cast<uint32_t>(integer(4));
        if (result.liveAmmo > 31 || result.liveAmmoOwned > 31 ||
            (result.liveAmmo & ~result.liveAmmoOwned) || result.liveRupees > 65535 ||
            result.liveAmmoFlags > 3 || result.liveAmmoState == 0 || result.ammoRefills > 31)
            throw std::invalid_argument("Invalid tracker ammo state");
    }
    if (pos != data.size()) throw std::invalid_argument("Trailing tracker data");
    return result;
}

inline uint32_t TrackerClockWindow(uint32_t clock) {
    // Accept ordinary clock motion within a window; invalidate on a rule boundary.
    return (clock >= 0x4555 && clock < 0x5000 ? 1u : 0u) |
           (clock > 0xC000 && clock < 0xE000 ? 2u : 0u) |
           (clock <= 0x3555 || clock > 0xD556 ? 4u : 0u) |
           (clock >= 0x4555 && clock < 0xB889 ? 8u : 0u);
}
// Event-driven requests are coalesced; unchanged inventory uses the heartbeat.
// The minimum interval matches the worker's 100 ms receive throttle with margin.
class TrackerRequestPacer {
  public:
    void Reset() { sent_ = false; signature_ = 0; lastSent_ = 0.0; }
    bool Due(double now, uint64_t signature, double heartbeatDeadline) const {
        if (sent_ && now - lastSent_ < 0.15) return false;
        return !sent_ || signature != signature_ || now >= heartbeatDeadline;
    }
    void Sent(double now, uint64_t signature) {
        sent_ = true; lastSent_ = now; signature_ = signature;
    }
  private:
    bool sent_ = false;
    uint64_t signature_ = 0;
    double lastSent_ = 0.0;
};
class TrackerMirrorState {
  public:
    // Only a previously accepted, complete snapshot may be acknowledged.
    uint64_t AcknowledgedRevision() const { return hasSnapshot_ ? snapshot_.revision : 0; }
    const std::string& Producer() const { return producer_; }
    void Reset(const std::string& nonce) {
        manifestRevision_ = 0; partiallyVerified_ = false;
        nonce_ = nonce; snapshot_ = {}; producer_.clear(); hasSnapshot_ = false;
        request_ = 0; lastReceive_ = 0;
        displaySnapshot_ = {}; displayChecked_.clear(); displayDirty_ = true;
    }
    bool HasReply() const { return hasSnapshot_; }
    uint64_t NextRequest() { return ++request_; }
    const std::string& Nonce() const { return nonce_; }
    bool Accept(TrackerSnapshot candidate, uint32_t slot, double now, std::string& error) {
        // DecodeTrackerSnapshot has already validated the supported wire format.
        // Never gate display on candidate.version; it is diagnostic metadata.
        if (nonce_.empty() || candidate.nonce != nonce_ || candidate.slot != slot ||
            candidate.request == 0 || candidate.request > request_) { error = "Wrong tracker session."; return false; }
        // The managed worker may restart without changing the connected seed.
        // Same nonce + strictly newer request permits the replacement worker;
        // older replies must never replace a newer snapshot.
        if (!producer_.empty() && producer_ != candidate.producer && hasSnapshot_ &&
            candidate.request <= snapshot_.request) {
            error = "Out-of-order replacement tracker worker."; return false;
        }
        if (producer_ == candidate.producer && hasSnapshot_ &&
            (candidate.request < snapshot_.request || candidate.revision <= snapshot_.revision)) {
            error = "Out-of-order tracker snapshot."; return false;
        }
        // Unknown AP-only checks may coexist with perfectly valid evaluated
        // rows. Keep their display, but never let an incomplete inventory
        // evaluation authorize gameplay ammunition refills.
        const bool reuse = candidate.baseRevision != 0;
        if (reuse) {
            if (!hasSnapshot_ || candidate.producer != producer_ || candidate.version != snapshot_.version ||
                candidate.baseRevision != snapshot_.revision || !candidate.active.empty() ||
                !candidate.checked.empty() || !candidate.rows.empty()) {
                error = "Tracker refresh has no matching base.";
                return false;
            }
            candidate.active.swap(snapshot_.active);
            candidate.checked.swap(snapshot_.checked);
            candidate.rows.swap(snapshot_.rows);
            candidate.baseRevision = 0;
        } else {
            manifestRevision_ = 0;
            partiallyVerified_ = std::any_of(candidate.rows.begin(), candidate.rows.end(),
                [](const TrackerRow& row) { return row.state == 3; });
            displayDirty_ = true;
        }
        if (candidate.version.find("manifest-only") != std::string::npos || partiallyVerified_)
            candidate.ammoRefills = 0;
        producer_ = candidate.producer;
        snapshot_ = std::move(candidate);
        if (reuse && !displayDirty_) {
            // Refresh the display metadata without copying thousands of rows.
            displaySnapshot_.request = snapshot_.request;
            displaySnapshot_.revision = snapshot_.revision;
            displaySnapshot_.received = snapshot_.received;
            displaySnapshot_.manualCount = snapshot_.manualCount;
            displaySnapshot_.ignoredCount = snapshot_.ignoredCount;
            displaySnapshot_.liveShields = snapshot_.liveShields;
            displaySnapshot_.liveTime = snapshot_.liveTime;
            displaySnapshot_.liveClock = snapshot_.liveClock;
            displaySnapshot_.liveTimeFlags = snapshot_.liveTimeFlags;
            displaySnapshot_.liveAmmo = snapshot_.liveAmmo;
            displaySnapshot_.liveAmmoOwned = snapshot_.liveAmmoOwned;
            displaySnapshot_.liveRupees = snapshot_.liveRupees;
            displaySnapshot_.liveAmmoFlags = snapshot_.liveAmmoFlags;
            displaySnapshot_.liveAmmoState = snapshot_.liveAmmoState;
        }
        hasSnapshot_ = true; lastReceive_ = now; error.clear(); return true;
    }
    const TrackerSnapshot* Current(uint32_t slot, uint64_t received, const std::set<int64_t>& active,
                                   const std::set<int64_t>& checked, double now, std::string& status,
                                   uint32_t liveShields = 0xffffffffu, uint32_t liveTime = 0xffffffffu,
                                   uint32_t liveClock = 0xffffffffu, uint32_t liveTimeFlags = 0,
                                   uint32_t liveAmmo = 0xffffffffu, uint64_t liveAmmoState = 0,
                                   uint64_t manifestRevision = 0) const {
        if (!hasSnapshot_) { status = "Starting the automatic AP tracker..."; return nullptr; }
        if (now - lastReceive_ > 10.0) { status = "Tracker snapshot expired; waiting for a live update."; return nullptr; }
        if (snapshot_.slot != slot || !MatchesManifest(active, manifestRevision)) { status = "Tracker location manifest differs from this slot."; return nullptr; }
        if (snapshot_.version.find("manifest-only") != std::string::npos) {
            status = "The AP tracker has only the seed manifest; access rules could not be evaluated.";
            return nullptr;
        }
        // Rows marked unverified must not invalidate OTHER checks proven by
        // Universal Tracker.  Accept() has already revoked ammo permissions
        // from this snapshot, preserving the stricter gameplay safety rule.
        if (snapshot_.received != received || snapshot_.checked != checked) {
            status = "Synchronizing AP items and checked locations with the selected evaluator..."; return nullptr;
        }
        if (snapshot_.liveShields != liveShields) {
            status = "Synchronizing Link's shield inventory with the AP tracker..."; return nullptr;
        }
        if (snapshot_.liveTime != 0xffffffffu && snapshot_.liveTime != liveTime) {
            status = "Synchronizing the current day/night phase with the AP tracker..."; return nullptr;
        }
        if (snapshot_.liveClock != 0xffffffffu &&
            (liveClock == 0xffffffffu || TrackerClockWindow(snapshot_.liveClock) != TrackerClockWindow(liveClock) ||
             snapshot_.liveTimeFlags != liveTimeFlags)) {
            status = "Synchronizing time-sensitive checks with the AP tracker..."; return nullptr;
        }
        if (snapshot_.liveAmmo != 0xffffffffu &&
            (snapshot_.liveAmmo != liveAmmo || snapshot_.liveAmmoState != liveAmmoState)) {
            status = "Synchronizing Link's carried ammunition with the AP tracker..."; return nullptr;
        }
        status = partiallyVerified_
            ? "Universal Tracker is running: verified checks are usable; entries marked [Unverified] have no proven access rule."
            : "Automatic AP tracker - all active checks evaluated with Universal Tracker rules.";
        return &snapshot_;
    }
    // A receipt or locally checked location may arrive before the worker
    // catches up. Never hold results across inventory rollback, lost gear,
    // time-window changes, a missing evaluation or an expired connection.
    bool CanHoldView(const TrackerSnapshot& view, uint64_t received, double now,
                     uint32_t shields, uint32_t phase, uint32_t clock, uint32_t flags,
                     uint32_t ammo) const {
        return hasSnapshot_ && view.nonce == nonce_ && view.slot == snapshot_.slot &&
            view.version.find("manifest-only") == std::string::npos &&
            now - lastReceive_ <= 10.0 && view.received <= received &&
            (view.liveShields & shields) == view.liveShields &&
            (view.liveAmmo == 0xffffffffu || (view.liveAmmo & ammo) == view.liveAmmo) &&
            (view.liveTime == 0xffffffffu || view.liveTime == phase) &&
            (view.liveClock == 0xffffffffu ||
             (TrackerClockWindow(view.liveClock) == TrackerClockWindow(clock) &&
              view.liveTimeFlags == flags));
    }

    // Rendering only: keep the last complete result during a same-session
    // recalculation. Current() above remains strict for gameplay/refill proofs.
    // Never retain a display across Reset, slot changes or a changed manifest.
    const TrackerSnapshot* Display(uint32_t slot, uint64_t received, const std::set<int64_t>& active,
                                   const std::set<int64_t>& checked, double now, std::string& status,
                                   uint32_t liveShields = 0xffffffffu, uint32_t liveTime = 0xffffffffu,
                                   uint32_t liveClock = 0xffffffffu, uint32_t liveTimeFlags = 0,
                                   uint32_t liveAmmo = 0xffffffffu, uint64_t liveAmmoState = 0,
                                   uint64_t manifestRevision = 0) const {
        const auto* fresh = Current(slot, received, active, checked, now, status, liveShields,
                                    liveTime, liveClock, liveTimeFlags, liveAmmo, liveAmmoState, manifestRevision);
        if (!hasSnapshot_ || snapshot_.slot != slot || !MatchesManifest(active, manifestRevision)) return nullptr;
        if (fresh == nullptr) {
            const bool unverified = snapshot_.version.find("manifest-only") != std::string::npos ||
                                    partiallyVerified_;
            status = unverified
                ? "Tracker evaluation unavailable: checks marked [Unverified] are NOT confirmed reachable."
                : (now - lastReceive_ > 10.0
                    ? "Tracker offline; showing STALE previously evaluated results (not current logic)."
                    : "Updating AP checks; showing STALE previously evaluated results.");
        }
        // Rebuild only on a complete reply or an actual local check change,
        // not on every ImGui frame. Immediate check removal is not a new
        // reachability decision; newly available rows await the complete reply.
        if (displayDirty_ || displayChecked_ != checked) {
            TrackerSnapshot candidate = snapshot_;
            for (const auto id : checked) if (active.count(id)) candidate.checked.insert(id);
            candidate.rows.erase(std::remove_if(candidate.rows.begin(), candidate.rows.end(),
                [&](const TrackerRow& row) { return candidate.checked.count(row.id) != 0; }), candidate.rows.end());
            candidate.ammoRefills = 0; // A rendering cache never grants gameplay authority.
            // Heartbeats and many inventory changes do not change the list.
            // Compare the actual labels, regions and states, including same-size
            // replacements. Request/receipt counters still advance normally.
            const bool sameRows = displaySnapshot_.viewRevision != 0 &&
                candidate.active == displaySnapshot_.active &&
                candidate.checked == displaySnapshot_.checked &&
                candidate.producer == displaySnapshot_.producer &&
                candidate.version == displaySnapshot_.version &&
                std::equal(candidate.rows.begin(), candidate.rows.end(),
                           displaySnapshot_.rows.begin(), displaySnapshot_.rows.end(),
                           [](const TrackerRow& a, const TrackerRow& b) {
                               return a.id == b.id && a.state == b.state &&
                                      a.name == b.name && a.region == b.region;
                           });
            candidate.viewRevision = displaySnapshot_.viewRevision + (sameRows ? 0 : 1);
            displaySnapshot_ = std::move(candidate);
            displayChecked_ = checked;
            displayDirty_ = false;
        }
        return &displaySnapshot_;
    }
  private:
    // The client increments this revision whenever it replaces its active ID set.
    // Callers without a revision still compare every ID on every call.
    bool MatchesManifest(const std::set<int64_t>& active, uint64_t revision) const {
        if (revision && revision == manifestRevision_) return true;
        if (snapshot_.active != active) return false;
        manifestRevision_ = revision;
        return true;
    }
    mutable uint64_t manifestRevision_ = 0;
    bool partiallyVerified_ = false;
    mutable TrackerSnapshot displaySnapshot_;
    mutable std::set<int64_t> displayChecked_;
    mutable bool displayDirty_ = true;
    std::string nonce_, producer_;
    uint64_t request_ = 0;
    double lastReceive_ = 0;
    bool hasSnapshot_ = false;
    TrackerSnapshot snapshot_;
};
} // namespace SohExtreme
