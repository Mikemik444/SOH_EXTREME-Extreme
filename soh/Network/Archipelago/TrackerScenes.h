#pragma once
#include "TrackerMirror.h"
#include <algorithm>
#include <cstdint>
#include <map>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

namespace SohExtreme {

// Reserve this only for checks with no resolvable physical source.  An
// inaccessible or unevaluated check still belongs to its real source scene.
inline constexpr int kOutOfLogicScene = -200001;
inline constexpr int kOutOfLogicArea = -200001;

struct TrackerScene {
    int scene = -1;
    int instance = 0;
    std::string name = "Other checks";
    int area = -1;

    std::pair<int, int> Key() const { return {scene, instance}; }
    bool Matches(const TrackerScene& other) const {
        return scene >= 0 && instance >= 0 && Key() == other.Key();
    }
};

struct TrackerSceneGroup {
    TrackerScene scene;
    std::vector<const TrackerRow*> rows;
    size_t normal = 0;
    size_t glitched = 0;
    size_t unknown = 0;
    bool currentScene = false;
    bool currentRegion = false;
};

inline uint8_t TrackerRowAgeMask(const TrackerRow& row) {
    const auto endsWith = [&](const std::string& suffix) {
        return row.name.size() >= suffix.size() &&
               row.name.compare(row.name.size() - suffix.size(), suffix.size(), suffix) == 0;
    };
    if (endsWith(" [Child]") || endsWith(" [Child only]")) return 1;
    if (endsWith(" [Adult]") || endsWith(" [Adult only]")) return 2;
    if (endsWith(" [Any age]") || endsWith(" [Child / Adult]")) return 3;
    return 0;
}

inline bool TrackerRowMatchesAge(const TrackerRow& row, bool adult) {
    const uint8_t ages = TrackerRowAgeMask(row);
    return ages == 0 || (ages & (adult ? 2 : 1)) != 0;
}

inline int TrackerSceneRoutePriority(const TrackerScene& route, const TrackerScene& current,
                                    int routeAge, int routeTime, int age, int time) {
    return ((routeAge < 0 || routeAge == age) ? 4 : 0) +
           ((routeTime < 0 || routeTime == time) ? 2 : 0) +
           (route.Matches(current) ? 1 : 0);
}

// Physical location and logical accessibility are independent axes.  Keep
// *every* active check in its physical scene, whether it is reachable (1),
// glitched (2), unevaluated (3) or currently inaccessible (4). The old code
// forcibly moved state 3 to Out of Logic, hiding 4,000+ active seed checks
// including scene transitions inside an otherwise empty pseudo-region.
template <typename SceneResolver, typename Filter>
std::vector<TrackerSceneGroup> GroupTrackerRowsByScene(const TrackerSnapshot& snapshot,
    const TrackerScene& current, bool currentFirst, bool onlyCurrent,
    SceneResolver sceneForId, Filter filter) {

    std::vector<TrackerSceneGroup> result;
    std::unordered_map<uint64_t, size_t> index;
    index.reserve(std::min<size_t>(snapshot.rows.size(), 512));

    for (const auto& row : snapshot.rows) {
        TrackerScene physical = sceneForId(row.id);
        const bool physicallyHere = physical.Matches(current);
        if (onlyCurrent && !physicallyHere) continue;
        if (!filter(row, physical)) continue;

        // Only truly unmapped locations belong under Unknown source.  Never
        // confuse an unverified *rule* with an unknown *physical location*.
        if (physical.scene < 0) {
            physical.scene = kOutOfLogicScene;
            physical.instance = 0;
            physical.area = kOutOfLogicArea;
            physical.name = "Unknown physical source";
        }
        const uint64_t key = (static_cast<uint64_t>(static_cast<uint32_t>(physical.scene)) << 32) |
                             static_cast<uint32_t>(physical.instance);
        auto found = index.find(key);
        size_t groupIndex;
        if (found == index.end()) {
            groupIndex = result.size();
            index.emplace(key, groupIndex);
            TrackerSceneGroup group;
            group.scene = physical;
            result.push_back(std::move(group));
        } else {
            groupIndex = found->second;
        }

        auto& group = result[groupIndex];
        if (group.scene.area < 0 && physical.area >= 0) group.scene = physical;
        group.currentScene = group.currentScene || physicallyHere;
        group.currentRegion = group.currentRegion ||
            (physical.area >= 0 && physical.area == current.area);
        group.rows.push_back(&row);
        if (row.state == 1) ++group.normal;
        else if (row.state == 2) ++group.glitched;
        else ++group.unknown;
    }

    for (auto& group : result) {
        std::sort(group.rows.begin(), group.rows.end(),
                  [](const TrackerRow* a, const TrackerRow* b) {
            if (a->state != b->state) return a->state < b->state;
            if (a->name != b->name) return a->name < b->name;
            return a->id < b->id;
        });
    }
    std::sort(result.begin(), result.end(), [currentFirst](
        const TrackerSceneGroup& a, const TrackerSceneGroup& b) {
        if ((a.scene.scene == kOutOfLogicScene) != (b.scene.scene == kOutOfLogicScene))
            return b.scene.scene == kOutOfLogicScene;
        if (currentFirst && a.currentScene != b.currentScene) return a.currentScene;
        if (currentFirst && a.currentRegion != b.currentRegion) return a.currentRegion;
        if ((a.scene.scene < 0) != (b.scene.scene < 0)) return a.scene.scene >= 0;
        if (a.scene.name != b.scene.name) return a.scene.name < b.scene.name;
        return a.scene.Key() < b.scene.Key();
    });
    return result;
}

struct TrackerMapRegionGroup {
    int area = -1;
    std::string name;
    std::vector<const TrackerSceneGroup*> scenes;
    size_t normal = 0;
    size_t glitched = 0;
    size_t unknown = 0;
    bool currentRegion = false;
    bool containsCurrentScene = false;
};

template <typename RegionNameResolver>
std::vector<TrackerMapRegionGroup> GroupTrackerScenesByRegion(
    const std::vector<TrackerSceneGroup>& scenes, const TrackerScene& current,
    bool currentFirst, RegionNameResolver nameForArea) {

    std::map<int, TrackerMapRegionGroup> grouped;
    for (const auto& scene : scenes) {
        auto& region = grouped[scene.scene.area];
        region.area = scene.scene.area;
        region.name = region.area == kOutOfLogicArea
            ? "Unknown source (not a logic verdict)"
            : (region.area >= 0 ? nameForArea(region.area) : "Other regions");
        region.currentRegion = region.area >= 0 && region.area == current.area;
        region.containsCurrentScene = region.containsCurrentScene || scene.currentScene;
        region.scenes.push_back(&scene);
        region.normal += scene.normal;
        region.glitched += scene.glitched;
        region.unknown += scene.unknown;
    }

    std::vector<TrackerMapRegionGroup> result;
    result.reserve(grouped.size());
    for (auto& [area, region] : grouped) {
        std::sort(region.scenes.begin(), region.scenes.end(),
                  [currentFirst](const auto* a, const auto* b) {
            if (currentFirst && a->currentScene != b->currentScene)
                return a->currentScene;
            if (a->scene.name != b->scene.name) return a->scene.name < b->scene.name;
            return a->scene.Key() < b->scene.Key();
        });
        result.push_back(std::move(region));
    }
    std::sort(result.begin(), result.end(), [currentFirst](
        const auto& a, const auto& b) {
        if ((a.area == kOutOfLogicArea) != (b.area == kOutOfLogicArea))
            return b.area == kOutOfLogicArea;
        if (currentFirst && a.containsCurrentScene != b.containsCurrentScene)
            return a.containsCurrentScene;
        if (currentFirst && a.currentRegion != b.currentRegion)
            return a.currentRegion;
        if ((a.area < 0) != (b.area < 0)) return a.area >= 0;
        if (a.name != b.name) return a.name < b.name;
        return a.area < b.area;
    });
    return result;
}
} // namespace SohExtreme
