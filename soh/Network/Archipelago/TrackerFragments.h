#pragma once
#include <cstddef>
#include <string>
#include <utility>

namespace SohExtreme {
// A single, bounded in-flight message. WebSocket preserves order. Never
// publish a partial or mixed reply. The normal decoder still validates its
// binary header, manifest, session, inventory and revision before use.
class TrackerFragments {
  public:
    static constexpr size_t PartSize = 448000;
    static constexpr size_t MaxEncoded = ((3000000 + 2) / 3) * 4;
    static constexpr size_t MaxParts = (MaxEncoded + PartSize - 1) / PartSize;

    std::string Push(const std::string& nonce, const std::string& token,
                     const std::string& index, const std::string& count, const std::string& payload) {
        if (nonce.size() != 32 || token.size() != 32 || index.size() != 1 || count.size() != 1 ||
            index[0] < '0' || count[0] < '2' || index[0] >= count[0] ||
            count[0] > '0' + static_cast<int>(MaxParts) || payload.empty() ||
            payload.size() > PartSize || payload.size() % 4 != 0) return {};
        const size_t part = index[0] - '0';
        const size_t parts = count[0] - '0';
        if (part + 1 < parts && payload.size() != PartSize) return {};
        if (part == 0) {
            nonce_ = nonce;
            token_ = token;
            count_ = parts;
            next_ = 0;
            encoded_.clear();
        }
        if (nonce != nonce_ || token != token_ || parts != count_ || part != next_ ||
            payload.size() > MaxEncoded - encoded_.size()) return {};
        encoded_ += payload;
        if (++next_ < count_) return {};
        count_ = 0;
        return std::exchange(encoded_, {});
    }

  private:
    std::string nonce_, token_, encoded_;
    size_t next_ = 0, count_ = 0;
};
} // namespace SohExtreme
