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

// Group rows by their physical scene. The "Unverified" state is not proof
// of physical reachability, so keep those rows in one last, clearly marked
// group without falsely reporting them as reachable or checked.
// Hash grouping reduces tree allocation/lookup overhead on large AP seeds.
template <typename SceneResolver, typename Filter>
std::vector<TrackerSceneGroup> GroupTrackerRowsByScene(const TrackerSnapshot& snapshot,
    const TrackerScene& current, bool currentFirst, bool onlyCurrent,
    SceneResolver sceneForId, Filter filter) {

    std::vector<TrackerSceneGroup> result;
    std::unordered_map<uint64_t, size_t> index;
    index.reserve(std::min<size_t>(snapshot.rows.size(), 256));

    for (const auto& row : snapshot.rows) {
        const TrackerScene physical = sceneForId(row.id);
        const bool physicallyHere = physical.Matches(current);
        if (onlyCurrent && !physicallyHere) continue;

        // State 3 is the existing "Unverified" category in the client.
        // Keep the row visible under search and keep the filter callback
        // using its real scene, so search names/areas still work.
        if (!filter(row, physical)) continue;

        TrackerScene displayed = physical;
        if (row.state == 3) {
            displayed.scene = kOutOfLogicScene;
            displayed.instance = 0;
            displayed.area = kOutOfLogicArea;
            displayed.name = "Out of Logic";
        }
        const uint64_t key = (static_cast<uint64_t>(static_cast<uint32_t>(displayed.scene)) << 32) |
                             static_cast<uint32_t>(displayed.instance);
        auto iterator = index.find(key);
        size_t groupIndex;
        if (iterator == index.end()) {
            groupIndex = result.size();
            index.emplace(key, groupIndex);
            TrackerSceneGroup group;
            group.scene = displayed;
            result.push_back(std::move(group));
        } else {
            groupIndex = iterator->second;
        }

        auto& group = result[groupIndex];
        if (row.state != 3) {
            if (group.scene.area < 0 && physical.area >= 0) group.scene = physical;
            group.currentScene = group.currentScene || physicallyHere;
            group.currentRegion = group.scene.area >= 0 &&
                                  group.scene.area == current.area;
        }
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
        // Unverified checks must always come after every real scene.
        if ((a.scene.scene == kOutOfLogicScene) !=
            (b.scene.scene == kOutOfLogicScene))
            return b.scene.scene == kOutOfLogicScene;
        if (currentFirst && a.currentScene != b.currentScene)
            return a.currentScene;
        if (currentFirst && a.currentRegion != b.currentRegion)
            return a.currentRegion;
        if ((a.scene.scene < 0) != (b.scene.scene < 0))
            return a.scene.scene >= 0;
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
            ? "Out of Logic"
            : (region.area >= 0 ? nameForArea(region.area) : "Other regions");
        region.currentRegion = region.area >= 0 && region.area == current.area;
        region.containsCurrentScene = region.containsCurrentScene ||
                                      scene.currentScene;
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
            if (a->scene.name != b->scene.name)
                return a->scene.name < b->scene.name;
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
