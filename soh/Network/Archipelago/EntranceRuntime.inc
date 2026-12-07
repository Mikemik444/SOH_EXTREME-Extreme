#include <cstddef>
// Included once by ArchipelagoClient.cpp, on the gameplay thread.
#include "EntranceRouting.h"
#include <array>
#include <cmath>
#include <set>
#include <stdexcept>
#include "soh/Enhancements/randomizer/entrance.h"
#include "soh/Enhancements/randomizer/randomizer_entrance.h"
#include "soh/Enhancements/randomizer/randomizer_grotto.h"

namespace SohExtreme::EntranceRuntime {
EntranceRouting routing;
// AP endpoint IDs include synthetic dungeon-room doors beyond the native
// entrance-discovery bitset. Keep discovery keyed by the full endpoint ID.
std::set<int> discoveredEndpoints;
// This map is separate from coupled entrance overrides. A Wallmaster pickup
// provides ONLY a directed transport. It has no artificial reverse endpoint.
struct WallmasterPickupSource { int scene, room, params; };
inline constexpr WallmasterPickupSource kWallmasterPickupSources[] = {
#include "WallmasterPickupSources.inc"
};
std::map<std::pair<int,int>, int> wallmasterPickupDestinations;
// Only a genuine, verified Wallmaster grab arms this separate scene-load path.
bool wallmasterPickupInProgress = false;

bool PhysicalWallmasterPickup(int scene, int room, int params) {
    for (const auto& row : kWallmasterPickupSources)
        if (row.scene == scene && row.room == room && row.params == params) return true;
    return false;
}

bool ConfigureWallmasterPickups(const std::unordered_map<std::string,int>& settings,
                               std::map<std::pair<int,int>, int>& next, std::string& error) {
    next.clear();
    const auto setting = settings.find("ShuffleWallmasterPickups");
    const bool enabled = setting != settings.end() && setting->second != 0;
    if (setting != settings.end() && (setting->second < 0 || setting->second > 1)) {
        error = "Invalid Wallmaster pickup setting"; return false;
    }
    const auto count = settings.find("WallmasterPickupRouteCount");
    const auto fingerprint = settings.find("WallmasterPickupFingerprint");
    if (enabled && (count == settings.end() || fingerprint == settings.end())) {
        error = "Wallmaster pickup map is missing completeness metadata"; return false;
    }
    for (const auto& [key, value] : settings) {
        if (!key.starts_with("WallmasterPickup.")) continue;
        if (!enabled) { error = "Wallmaster pickup routes supplied while disabled"; return false; }
        const std::string suffix = key.substr(sizeof("WallmasterPickup.") - 1);
        const auto dot = suffix.find('.');
        if (dot == std::string::npos || suffix.find('.', dot+1) != std::string::npos) {
            error = "Invalid Wallmaster pickup source"; return false;
        }
        int scene, room;
        try {
            size_t a=0,b=0;
            scene = std::stoi(suffix.substr(0,dot), &a);
            room = std::stoi(suffix.substr(dot+1), &b);
            if (a != dot || b != suffix.size()-dot-1) throw std::invalid_argument("source");
        } catch (...) { error = "Malformed Wallmaster pickup room"; return false; }
        bool permitted = false;
        for (const auto& source : kWallmasterPickupSources) {
            if (source.scene == scene && source.room == room) { permitted = true; break; }
        }
        const auto* destination = EntranceDestinationById(value);
        const auto* endpoint = EntranceEndpointById(value);
        if (!permitted || !destination || !endpoint || endpoint->reverse < 0 || endpoint->door >= 0 ||
            destination->arrivalAgeMask != (kEntranceChildAge | kEntranceAdultAge)) {
            error = "Unreviewed Wallmaster source or unsafe one-way arrival"; return false;
        }
        if (!next.emplace(std::make_pair(scene,room), value).second) {
            error = "Duplicate Wallmaster pickup route"; return false;
        }
    }
    if (!enabled) {
        if (count != settings.end() || fingerprint != settings.end()) {
            error = "Disabled Wallmaster shuffle has route metadata"; return false;
        }
        return true;
    }
    std::set<std::pair<int,int>> sourceRooms;
    for (const auto& row : kWallmasterPickupSources) sourceRooms.insert({row.scene,row.room});
    if (count->second != static_cast<int>(sourceRooms.size()) || next.size() != sourceRooms.size()) {
        error = "Wallmaster one-way map is incomplete"; return false;
    }
    uint32_t hash=2166136261u;
    for (const auto& [source, destination] : next) {
        const uint32_t sourceKey=(static_cast<uint32_t>(source.first)<<8)|static_cast<uint32_t>(source.second);
        for (uint32_t part : {sourceKey, static_cast<uint32_t>(destination)})
            for (int shift=0;shift<32;shift+=8) hash=(hash^((part>>shift)&255u))*16777619u;
    }
    if (fingerprint->second < 0 || (hash & 0x7fffffffu) != static_cast<uint32_t>(fingerprint->second)) {
        error = "Wallmaster pickup map checksum mismatch"; return false;
    }
    return true;
}

// Flushed after a confirmed gameplay crossing, never during scene loading.
bool entranceDiscoveriesDirty = false;

void DiscoverEndpoint(int source) {
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile() ||
        !routing.Contains(source)) return;
    if (discoveredEndpoints.insert(source).second) {
        entranceDiscoveriesDirty = true;
        SPDLOG_DEBUG("[Archipelago] Discovered entrance source {}", source);
    }
}

void RestoreDiscoveredEndpoints(const std::vector<int>& sources) {
    discoveredEndpoints.clear();
    entranceDiscoveriesDirty = false;
    if (!Archipelago_IsCurrentSaveFile()) return;
    for (int source : sources) {
        if (EntranceEndpointById(source)) discoveredEndpoints.insert(source);
    }
}

void FlushDiscoveredEndpoints() {
    if (!entranceDiscoveriesDirty || !routing.Active() || !Archipelago_IsCurrentSaveFile() ||
        !gPlayState || !gPlayState->state.running ||
        gSaveContext.gameMode != GAMEMODE_NORMAL ||
        gPlayState->transitionTrigger != TRANS_TRIGGER_OFF ||
        gSaveContext.health <= 0) return;
    entranceDiscoveriesDirty = false;
    // Use the C++ SaveManager API: Save_SaveSection is not declared for C++ translation units.
    SaveManager::Instance->SaveSection(gSaveContext.fileNum, SECTION_ID_RANDOMIZER, true);
}

// The ordinary transition journal also handles physical doors whose route is
// not remapped. A verified crossing must appear in the entrance tracker too.
void DiscoverCrossingLocation(int64_t locationId) {
    if (locationId <= 0) return;
    for (const auto& endpoint : kEntranceEndpoints) {
        if (endpoint.check == locationId && endpoint.door >= 0) {
            DiscoverEndpoint(endpoint.id);
            return;
        }
    }
}
const EntranceEndpoint* arrival = nullptr;
const EntranceEndpoint* crossingSource = nullptr;
const EntranceEndpoint* crossingTarget = nullptr;
ActorEntry spawnEntry;
CrossingJournal doorJournal;
const EntranceEndpoint* openedDoor = nullptr;
const EntranceEndpoint* lastArrivalSource = nullptr;
const EntranceEndpoint* lastArrivalTarget = nullptr;
bool suppressTransitionChecks = false;
// An actual load/save-to-spawn request may precede this save's slot map.
// Applying settings or reconnecting never creates a new request.
int pendingSpawnAge = -1;
bool slotMapLoaded = false;

// Runtime checkpoints contain position only. Scene switches, timed puzzles,
// clear flags, carried actors and inventory still follow normal scene reloads.
struct SceneReturnPoint {
    bool valid = false;
    int scene = -1, room = -1, age = -1, file = -1, target = -1;
    Vec3f position{};
    s16 yaw = 0;
    int dungeonEntrance = -1;
    // Before the first proven landing this position is a grotto emergence
    // origin. Replaying it must retain the native emergence start mode.
    bool grottoEmergence = false;
};
SceneReturnPoint roomEntry;
// The immediate completed room/doorway transition, including another room in
// the same scene. Its position is the departure side of that doorway.
SceneReturnPoint previousScene;
SceneReturnPoint departingScene;
SceneReturnPoint pendingDeparture;
SceneReturnPoint lastPlayerPosition;
SceneReturnPoint lastGroundPosition;
SceneReturnPoint previousBeforeArrival;
SceneReturnPoint nativeRoomDeparture;
struct RoomBoundaryPoint {
    SceneReturnPoint point;
    int target = -1;
};
std::map<int, RoomBoundaryPoint> roomBoundaryPoints;
int selectedRoomBoundary = -1;
bool pendingDepartureRecorded = false;
bool departingSceneRecorded = false;
bool preserveHistoryForArrival = false;
struct DoorDeparture {
    bool active = false;
    int scene = -1, from = -1, to = -1;
    float x = 0, z = 0, nx = 0, nz = 0, startSide = 0;
    SceneReturnPoint point;
};
DoorDeparture doorDeparture;
SceneReturnPoint restartArrival;
bool dungeonReturnArrival = false;
int returnedDungeonOwner = -1;
struct PendingDungeonReturn {
    bool valid = false, previous = false, forcedPreviousEntrance = false;
    int entrance = -1, age = -1, file = -1;
    SceneReturnPoint point, origin;
    std::map<int, int> routes;
};
PendingDungeonReturn pendingDungeonReturn;
const EntranceDestinationPolicy* sceneArrivalPolicy = nullptr;

bool ReturnPointIsCurrent(const SceneReturnPoint& point);
SceneReturnPoint CaptureReturnPoint(int room = -1);
void CaptureSceneDeparture(bool physicalCrossing = false);
void AdvanceDoorDeparture();
void RememberPlayerPosition();

// A real resolved AP transition owns one arrival. Peeks and Finder labels never
// arm this marker, and a changed map/save or canceled transition discards it.
struct PendingArrival {
    const EntranceEndpoint* source = nullptr;
    const EntranceDestinationPolicy* target = nullptr;
    int resolvedIndex = -1;
    bool prepared = false;
    bool resolutionMismatch = false;
};
PendingArrival pendingArrival;

void CancelTransition() {
    wallmasterPickupInProgress = false;
    pendingArrival = {};
    restartArrival = {};
    dungeonReturnArrival = false;
    returnedDungeonOwner = -1;
    suppressTransitionChecks = false;
    arrival = crossingSource = crossingTarget = openedDoor = nullptr;
    lastArrivalSource = lastArrivalTarget = nullptr;
    doorJournal.Reset();
    doorDeparture = {};
    pendingDeparture = departingScene = nativeRoomDeparture = {};
    pendingDepartureRecorded = departingSceneRecorded = false;
    preserveHistoryForArrival = false;
    roomBoundaryPoints.clear();
    selectedRoomBoundary = -1;
}

void Reset(bool preserveRequestedDungeonReturn = false) {
    routing.Reset();
    discoveredEndpoints.clear();
    entranceDiscoveriesDirty = false;
    slotMapLoaded = false;
    wallmasterPickupDestinations.clear();
    pendingSpawnAge = -1;
    roomEntry = previousScene = departingScene = lastPlayerPosition = lastGroundPosition = previousBeforeArrival = {};
    sceneArrivalPolicy = nullptr;
    // Only LoadSaveMetadata may preserve an explicitly requested same-save,
    // same-seed, same-settings reload. Ordinary file loads always clear it.
    if (!preserveRequestedDungeonReturn) pendingDungeonReturn = {};
    CancelTransition();
}

uint8_t CurrentArrivalAge() {
    return LINK_IS_CHILD ? kEntranceChildAge : kEntranceAdultAge;
}

void ArmArrival(int source, int target) {
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile()) return;
    const auto* policy = EntranceDestinationById(target);
    if (!policy) return; // Configure rejects any unreviewed endpoint.
    pendingArrival = { EntranceEndpointById(source), policy, -1, false };
}

// Called only by the real native resolver, after grotto/room side effects.
// Coupled grotto returns can reuse a saved entrance from elsewhere in the same
// scene. Keep their saved room/position, but use the reviewed scene-load base.
int ResolvedArrival(int target, int resolved) {
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile() || !pendingArrival.target ||
        pendingArrival.target->id != target) return resolved;
    if (pendingArrival.target->kind == kEntranceGrottoReturn) {
        resolved = pendingArrival.target->nativeIndex;
        gSaveContext.respawnFlag = 2;
    }
    pendingArrival.resolutionMismatch = resolved != pendingArrival.target->nativeIndex;
    // The transition's fade reads this index before scene initialization. Keep
    // even a rejected resolution on its reviewed group until recovery runs.
    if (pendingArrival.resolutionMismatch) resolved = pendingArrival.target->nativeIndex;
    pendingArrival.resolvedIndex = resolved;
    return resolved;
}

bool ArrivalTableMatches(const EntranceDestinationPolicy* policy) {
    if (!policy || policy->nativeIndex < 0 || policy->nativeIndex + 3 >= ENTRANCE_TABLE_SIZE) return false;
    for (int layer = 0; layer < 4; ++layer) {
        const auto& expected = policy->normalLayers[layer];
        const auto& actual = gEntranceTable[policy->nativeIndex + layer];
        if (actual.scene != expected.scene || actual.spawn != expected.spawn) return false;
    }
    return true;
}

void ClearIncomingCutscene() {
    gSaveContext.cutsceneIndex = 0;
    gSaveContext.nextCutsceneIndex = 0xFFEF;
    gSaveContext.cutsceneTrigger = 0;
}

bool RecoverRejectedArrival(const char* reason) {
    const int rejected = pendingArrival.target ? pendingArrival.target->id : -1;
    const int reverse = pendingArrival.source ? pendingArrival.source->reverse : -1;
    const uint8_t age = CurrentArrivalAge();
    const int spawn = age == kEntranceChildAge ? ENTR_LINKS_HOUSE_CHILD_SPAWN : ENTR_HYRULE_FIELD_10;
    // A reverse is already resolved. Never send it through the shuffle again.
    const int candidates[] = { reverse, routing.Destination(spawn), ENTR_LINKS_HOUSE_1 };
    for (int target : candidates) {
        const auto* policy = EntranceDestinationById(target);
        if (!EntranceDestinationAllowsAge(policy, age) || !ArrivalTableMatches(policy)) continue;
        SPDLOG_ERROR("[Archipelago] Rejected entrance {} ({}, age {}); recovering to verified entrance {}",
                     rejected, reason, age, target);
        CancelTransition();
        suppressTransitionChecks = true;
        ArmArrival(-1, target);
        gSaveContext.respawnFlag = 0;
        ClearIncomingCutscene();
        gSaveContext.entranceIndex = Grotto_OverrideSpecialEntrance(static_cast<int16_t>(target));
        // CancelTransition() and ArmArrival() reset resolvedIndex to -1.
        // Verify the *newly computed* native index, then explicitly arm it.
        // Comparing pendingArrival.resolvedIndex here always failed before.
        if (gSaveContext.entranceIndex == policy->nativeIndex) {
            pendingArrival.resolvedIndex = policy->nativeIndex;
            pendingArrival.resolutionMismatch = false;
            return true;
        }
    }
    SPDLOG_ERROR("[Archipelago] No verified entrance recovery is available; refusing the scene load");
    CancelTransition();
    return false;
}

// The fade reads the table before Play_Init. Do not let inherited cutscene
// layers index beyond the verified group while this exact AP arrival is queued.
int TransitionLayer(int nextEntrance, int layer) {
    if (routing.Active() && Archipelago_IsCurrentSaveFile() && pendingArrival.target &&
        pendingArrival.resolvedIndex == nextEntrance && gSaveContext.gameMode == GAMEMODE_NORMAL) return 0;
    return layer;
}

bool BeforeSceneInit() {
    const int linkAge = LINK_IS_CHILD ? LINK_AGE_CHILD : LINK_AGE_ADULT;
    if ((roomEntry.scene >= 0 && (roomEntry.age != linkAge || roomEntry.file != gSaveContext.fileNum)) ||
        (previousScene.valid && (previousScene.age != linkAge || previousScene.file != gSaveContext.fileNum))) {
        roomEntry = previousScene = lastPlayerPosition = lastGroundPosition = previousBeforeArrival = {};
        pendingDeparture = {};
        pendingDepartureRecorded = false;
        preserveHistoryForArrival = false;
    }
    departingSceneRecorded = pendingDepartureRecorded && !preserveHistoryForArrival;
    departingScene = departingSceneRecorded ? pendingDeparture : SceneReturnPoint{};
    pendingDeparture = {};
    pendingDepartureRecorded = false;
    doorDeparture = {};
    lastPlayerPosition = {};
    lastGroundPosition = {};
    nativeRoomDeparture = {};
    roomBoundaryPoints.clear();
    selectedRoomBoundary = -1;
    returnedDungeonOwner = restartArrival.valid ? restartArrival.dungeonEntrance : -1;
    roomEntry = {};
    sceneArrivalPolicy = nullptr;
    // Game over assigns a respawn flag after resolving this explicit return.
    // It must not restore the departed scene's temporary flags, including on
    // AP saves with entrance shuffle disabled and no shuffled arrival marker.
    if (dungeonReturnArrival && Archipelago_IsCurrentSaveFile()) gSaveContext.respawnFlag = 0;
    if (!pendingArrival.target) return true;
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile() || gSaveContext.gameMode != GAMEMODE_NORMAL ||
        pendingArrival.resolvedIndex < 0 || gSaveContext.entranceIndex != pendingArrival.resolvedIndex) {
        CancelTransition();
        return true; // An unrandomized story transition superseded the request.
    }
    const uint8_t age = CurrentArrivalAge();
    const auto* source = pendingArrival.source ? EntranceDestinationById(pendingArrival.source->id) : nullptr;
    if (!EntranceDestinationAllowsAge(pendingArrival.target, age) ||
        (source && (source->sourceAgeMask & age) == 0)) {
        if (!RecoverRejectedArrival("destination is unavailable at the current age")) return false;
    } else if (pendingArrival.resolutionMismatch ||
               pendingArrival.resolvedIndex != pendingArrival.target->nativeIndex ||
               !ArrivalTableMatches(pendingArrival.target)) {
        if (!RecoverRejectedArrival("native scene/spawn does not match the verified destination")) return false;
    }
    ClearIncomingCutscene();
    sceneArrivalPolicy = pendingArrival.target;
    pendingArrival.prepared = true;
    return true;
}

bool AfterSceneConditions() {
    if (!pendingArrival.prepared || !pendingArrival.target) return true;
    // ConditionalTriggers may deliberately schedule a legitimate story scene,
    // including its reward/quest flags. Preserve that newly scheduled behavior.
    // Boss intros run later, after scene spawn, and are not suppressed here.
    if (gSaveContext.gameMode != GAMEMODE_NORMAL || gSaveContext.cutsceneIndex != 0 ||
        gSaveContext.nextCutsceneIndex != 0xFFEF ||
        gSaveContext.entranceIndex != pendingArrival.resolvedIndex) {
        pendingArrival = {};
        arrival = nullptr;
        restartArrival = {};
        dungeonReturnArrival = false;
        returnedDungeonOwner = -1;
        sceneArrivalPolicy = nullptr;
        preserveHistoryForArrival = false;
        return true;
    }
    // Normal engine setup selects only one of these four verified layers,
    // including Hyrule Field/Kokiri Forest's ordinary story-based variants.
    if (!EntranceDestinationAllowsAge(pendingArrival.target, CurrentArrivalAge()) ||
        !ArrivalTableMatches(pendingArrival.target)) {
        if (!RecoverRejectedArrival("arrival changed before normal scene selection")) return false;
    }
    // A spawn/age-warp can enter through a shuffled spawn endpoint without
    // passing Entrance_OverrideNextIndex/Complete(). Record it only after the
    // destination scene has passed the same validation as an ordinary arrival.
    if (pendingArrival.source) {
        DiscoverEndpoint(pendingArrival.source->id);
    }
    pendingArrival = {};
    return true;
}

// File-select and cached/live settings use the same validation as installation.
// No Context, CVar or engine table is changed by this preflight.
bool Validate(const std::unordered_map<std::string, int>& settings, EntranceRouting& next, std::string& error) {
    if (!next.Configure(settings, error)) return false;
    std::map<std::pair<int,int>,int> pickupRoutes;
    if (!ConfigureWallmasterPickups(settings, pickupRoutes, error)) return false;
    if (!pickupRoutes.empty() && !next.Active()) {
        error = "Wallmaster one-way routing requires the physical entrance graph"; return false;
    }
    for (const auto& [source, target] : next.Routes()) {
        for (int id : { source, target }) {
            const auto* policy = EntranceDestinationById(id);
            const auto* endpoint = EntranceEndpointById(id);
            if (!policy || !endpoint || policy->nativeIndex < 0 ||
                policy->nativeIndex + 3 >= ENTRANCE_TABLE_SIZE ||
                (endpoint->door >= 0) != (policy->kind == kEntranceRoomDoor) ||
                (endpoint->door >= 0 && endpoint->anchor != policy->nativeIndex)) {
                error = "Entrance destination has no valid reviewed native scene-load base";
                return false;
            }
        }
    }
    const auto sceneCount = std::count_if(next.Routes().begin(), next.Routes().end(), [](const auto& pair) {
        return EntranceEndpointById(pair.first)->door < 0;
    });
    if (sceneCount > ENTRANCE_OVERRIDES_MAX_COUNT) {
        error = "The seed's entrance map exceeds this client's capacity. Update the SOH-EXTREME client.";
        return false;
    }
    return true;
}

bool Apply(const std::unordered_map<std::string, int>& settings) {
    std::string error;
    EntranceRouting next;
    if (!Validate(settings, next, error)) {
        SPDLOG_ERROR("[Archipelago] Entrance mapping rejected: {}", error);
        return false;
    }
    const auto context = Rando::Context::GetInstance();
    if (!context) {
        SPDLOG_ERROR("[Archipelago] Randomizer context unavailable for entrance routing");
        return false;
    }
    const bool sameRoutes = routing.Routes() == next.Routes() &&
                            routing.UsesPreviousSceneReturn() == next.UsesPreviousSceneReturn();
    if (!sameRoutes) {
        CancelTransition();
        roomEntry = previousScene = departingScene = lastPlayerPosition = lastGroundPosition = previousBeforeArrival = {};
        sceneArrivalPolicy = nullptr;
        // A menu request survives only its own table reinstall and semantics.
        if (pendingDungeonReturn.routes != next.Routes() ||
            pendingDungeonReturn.previous != next.UsesPreviousSceneReturn())
            pendingDungeonReturn = {};
    }
    std::map<std::pair<int,int>,int> pickups;
    if (!ConfigureWallmasterPickups(settings, pickups, error)) return false;
    wallmasterPickupDestinations = std::move(pickups);
    routing = std::move(next);
    slotMapLoaded = true;
    // This derived option has NO CVar. SetAllToContext therefore resets it to
    // false, and AP never calls the native seed generator's FinalizeSettings.
    // Without restoring it here, scene -> room-door routes load the dungeon's
    // anchor lobby instead of the paired room, and shuffled starting spawns
    // are ignored. The validated slot map owns this flag, including on reload.
    context->GetOption(RSK_SHUFFLE_ENTRANCES).Set(routing.Active() ? RO_GENERIC_ON : RO_GENERIC_OFF);
    context->GetOption(RSK_DECOUPLED_ENTRANCES).Set(RO_GENERIC_OFF);
    auto* overrides = Randomizer_GetEntranceOverrides();
    std::array<EntranceOverride, ENTRANCE_OVERRIDES_MAX_COUNT> nextOverrides{};
    size_t n = 0;
    for (const auto& [source, target] : routing.Routes()) {
        const auto* a = EntranceEndpointById(source);
        const auto* b = EntranceEndpointById(target);
        // Door sources are dispatched by physical door crossing, not indexed
        // through the game's scene entrance table. Scene -> door is supported.
        if (a->door >= 0) continue;
        if (n >= ENTRANCE_OVERRIDES_MAX_COUNT) {
            SPDLOG_ERROR("[Archipelago] Entrance mapping exceeds native capacity");
            return false;
        }
        nextOverrides[n++] = { 0, static_cast<int16_t>(source), static_cast<int16_t>(a->reverse),
                               static_cast<int16_t>(target), static_cast<int16_t>(b->reverse) };
    }
    const bool sameOverrides = std::equal(nextOverrides.begin(), nextOverrides.end(), overrides,
        [](const EntranceOverride& a, const EntranceOverride& b) {
            return a.type == b.type && a.index == b.index && a.destination == b.destination &&
                   a.override == b.override && a.overrideDestination == b.overrideDestination;
        });
    std::copy(nextOverrides.begin(), nextOverrides.end(), overrides);
    // SetAllToContext resets options, not the installed native entrance table.
    // Reinitializing an unchanged live map also resets grottoId/return state.
    // New loads call Reset first; changed or externally reset arrays still need
    // installation, and non-gameplay initialization must rebuild the table.
    if (!sameRoutes || !sameOverrides || !Archipelago_IsCurrentSaveFile() ||
        !gPlayState || !gPlayState->state.running) {
        Entrance_Init();
    }
    return true;
}

void Record(int source) {
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile()) return;
    const auto* a = EntranceEndpointById(source);
    if (!a) return;
    const int target = routing.Destination(source);
    const auto* destination = EntranceDestinationById(target);
    // Log the physical source and selected destination separately: the scene
    // number alone cannot prove a shuffled boss entrance was dispatched.
    if (Entrance_IsBossScene(a->scene) && destination) {
        SPDLOG_INFO("[Archipelago] Boss route source {} -> destination {} (scene {}, native {})",
                    source, target, destination->normalLayers[0].scene, destination->nativeIndex);
    }
    // Safety is independent of check credit. Also guard an unshuffled special
    // exit when mixed entrances made its shared interior reachable at either age.
    if (gSaveContext.gameMode == GAMEMODE_NORMAL &&
        (routing.Contains(source) || !EntranceDestinationAllowsAge(destination, CurrentArrivalAge())))
        ArmArrival(source, target);
    if (suppressTransitionChecks || !routing.Contains(source)) return;
    // Save/death warp paths can use the same entrance indices. They are never
    // traversal checks, even though their destination still follows the map.
    if (!gPlayState || gSaveContext.health <= 0 || gSaveContext.gameMode != GAMEMODE_NORMAL ||
        gPlayState->gameOverCtx.state != GAMEOVER_INACTIVE) return;
    CaptureSceneDeparture(true);
    crossingSource = a;
    crossingTarget = EntranceEndpointById(routing.Destination(source));
}

void BeginDoor(int door, int from, int to, const Actor* actor, int side) {
    openedDoor = nullptr; doorJournal.Reset();
    doorDeparture = {};
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile() || !gPlayState || !actor) return;
    const auto* player = GET_PLAYER(gPlayState);
    if (!player || from < 0 || to < 0) return;
    // Capture the source side before the open animation carries Link through.
    // This also tracks ordinary native room doors when another ER pool is on.
    const float nx = Math_SinS(actor->shape.rot.y), nz = Math_CosS(actor->shape.rot.y);
    const float offset = (player->actor.world.pos.x - actor->world.pos.x) * nx +
                         (player->actor.world.pos.z - actor->world.pos.z) * nz;
    doorDeparture = { true, gPlayState->sceneNum, from, to, actor->world.pos.x, actor->world.pos.z,
                      nx, nz, offset > 0.0f ? 1.0f : offset < 0.0f ? -1.0f : side == 1 ? 1.0f : -1.0f,
                      CaptureReturnPoint(from) };
    const Crossing* crossing = FindDoorCrossing(gPlayState->sceneNum, door, from, to,
                                               actor->world.pos.x, actor->world.pos.z, side);
    if (!crossing) {
        // Original catalog coordinates are authored/rounded scene coordinates.
        // Some runtime actors have a small positional offset. Door index,
        // directed rooms and nearest physical position are still authoritative.
        float nearest = 96.0f * 96.0f;
        for (const auto& candidate : kCrossings) {
            if (candidate.kind != CrossingKind::Door ||
                candidate.source != gPlayState->sceneNum || candidate.door != door ||
                candidate.fromRoom != from || candidate.toRoom != to ||
                (from == to && candidate.side != side)) continue;
            const float dx = actor->world.pos.x - candidate.x;
            const float dz = actor->world.pos.z - candidate.z;
            const float distanceSq = dx * dx + dz * dz;
            if (distanceSq < nearest) {
                nearest = distanceSq;
                crossing = &candidate;
            }
        }
    }
    if (!crossing) return;
    for (const auto& row : kEntranceEndpoints) {
        if (row.check == crossing->location && routing.Contains(row.id)) {
            // The validated map keeps Ruto's essential doors at identity.
            // Use the ordinary room/check path so the held actor survives.
            if (IsLocalCarrierDoor(row.id) && routing.Destination(row.id) == row.id) return;
            openedDoor = &row; break;
        }
    }
    if (!openedDoor) return;
    doorJournal.BeginDoor(crossing, player->actor.world.pos.x, player->actor.world.pos.z,
                          Math_SinS(actor->shape.rot.y), Math_CosS(actor->shape.rot.y));
}

void AdvanceDoor() {
    if (openedDoor) AdvanceDoorDeparture();
    if (!openedDoor || !gPlayState) {
        RememberPlayerPosition();
        return;
    }
    const auto* player = GET_PLAYER(gPlayState);
    if (!player) return;
    const auto check = doorJournal.AdvanceDoor(gPlayState->sceneNum, gPlayState->roomCtx.curRoom.num,
        player->actor.world.pos.x, player->actor.world.pos.z, gSaveContext.health > 0);
    if (!check) return;
    const int source = openedDoor->id;
    openedDoor = nullptr;
    DiscoverEndpoint(source);
    Record(source);
    const int target = routing.Destination(source);
    // Only crossing a physically opened door gets here. Its lock, combat clear
    // flag, source soul and abilities have already been enforced by the actor.
    gSaveContext.respawnFlag = 0;
    gSaveContext.nextCutsceneIndex = 0xFFEF;
    gPlayState->nextEntranceIndex = Grotto_OverrideSpecialEntrance(static_cast<int16_t>(target));
    gPlayState->transitionTrigger = TRANS_TRIGGER_START;
    gPlayState->transitionType = TRANS_TYPE_FADE_BLACK_FAST;
}

int ResolveDoor(int target, bool peek) {
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile()) return target;
    const auto* row = EntranceEndpointById(target);
    if (!row || row->door < 0) return target;
    if (!peek) {
        if (!pendingArrival.target || pendingArrival.target->id != target) ArmArrival(-1, target);
        arrival = row;
        gSaveContext.respawnFlag = 0;
        gSaveContext.nextCutsceneIndex = 0xFFEF;
        // No temporary room flags from the source scene survive the warp.
        gSaveContext.respawn[RESPAWN_MODE_RETURN].tempSwchFlags = 0;
        gSaveContext.respawn[RESPAWN_MODE_RETURN].tempCollectFlags = 0;
    }
    return peek ? row->anchor : ResolvedArrival(target, row->anchor);
}

int SpawnRoom(int scene, int room) {
    if (Archipelago_IsCurrentSaveFile() && restartArrival.valid && CrossingScene(restartArrival.scene) == CrossingScene(scene))
        return restartArrival.room;
    return Archipelago_IsCurrentSaveFile() && arrival && arrival->scene == scene ? arrival->room : room;
}

bool SpawnPosition(int scene) {
    if (!Archipelago_IsCurrentSaveFile() || !gPlayState || !gPlayState->linkActorEntry) return false;
    if (restartArrival.valid && CrossingScene(restartArrival.scene) == CrossingScene(scene)) {
        spawnEntry = *gPlayState->linkActorEntry;
        spawnEntry.pos.x = static_cast<s16>(restartArrival.position.x);
        spawnEntry.pos.y = static_cast<s16>(restartArrival.position.y);
        spawnEntry.pos.z = static_cast<s16>(restartArrival.position.z);
        spawnEntry.rot.y = restartArrival.yaw;
        spawnEntry.params = restartArrival.grottoEmergence ? 0x04FF : 0x0DFF;
        gPlayState->linkActorEntry = &spawnEntry;
        restartArrival = {};
        arrival = nullptr;
        return true;
    }
    if (!arrival || arrival->scene != scene) return false;
    spawnEntry = *gPlayState->linkActorEntry;
    const s16 yaw = static_cast<s16>(arrival->yaw + (arrival->side ? 0x8000 : 0));
    spawnEntry.pos.x = static_cast<s16>(arrival->x + Math_SinS(yaw) * 60.0f);
    spawnEntry.pos.y = static_cast<s16>(arrival->y);
    spawnEntry.pos.z = static_cast<s16>(arrival->z + Math_CosS(yaw) * 60.0f);
    spawnEntry.rot.y = yaw;
    spawnEntry.params = 0x0DFF;
    gPlayState->linkActorEntry = &spawnEntry;
    arrival = nullptr;
    return true;
}

int64_t Complete(int scene) {
    const auto* source = crossingSource;
    const auto* target = crossingTarget;
    crossingSource = crossingTarget = nullptr;
    openedDoor = nullptr; doorJournal.Reset();
    dungeonReturnArrival = false;
    const bool arrived = !suppressTransitionChecks && source && target &&
                         CrossingScene(target->scene) == CrossingScene(scene);
    if (source && target && Entrance_IsBossScene(target->scene)) {
        if (arrived) {
            SPDLOG_INFO("[Archipelago] Boss arrival confirmed: source {} destination {} scene {}",
                        source->id, target->id, scene);
        } else if (!suppressTransitionChecks) {
            SPDLOG_WARN("[Archipelago] Boss arrival mismatch: source {} destination {} expected scene {}, got {}",
                        source->id, target->id, target->scene, scene);
        }
    }
    if (arrived) DiscoverEndpoint(source->id);
    suppressTransitionChecks = false;
    lastArrivalSource = arrived ? source : nullptr;
    lastArrivalTarget = arrived ? target : nullptr;
    return arrived ? source->check : 0;
}

bool ReturnFromUnsafeArrival() {
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile() || !gPlayState ||
        gPlayState->transitionTrigger != TRANS_TRIGGER_OFF) return false;
    const auto* source = lastArrivalSource;
    const auto* target = lastArrivalTarget;
    // Consume this history before loading: a second wet arrival cannot bounce
    // back through this recovery again. A one-way arrival has no reverse.
    lastArrivalSource = lastArrivalTarget = nullptr;
    if (!source || !target || source->reverse < 0 ||
        CrossingScene(target->scene) != CrossingScene(gPlayState->sceneNum)) return false;
    const int destination = source->reverse;
    const auto priorHistory = previousBeforeArrival;
    CancelTransition();
    // The rejected wet room must not become a return destination. Returning
    // to the source restores the history that source had before this crossing.
    previousScene = ReturnPointIsCurrent(priorHistory) ? priorHistory : SceneReturnPoint{};
    suppressTransitionChecks = true;
    ArmArrival(-1, destination);
    gSaveContext.respawnFlag = 0;
    gSaveContext.nextCutsceneIndex = 0xFFEF;
    // source->reverse is already the resolved return endpoint. Looking it up
    // in the shuffle map again would send Link through an unrelated entrance.
    gPlayState->nextEntranceIndex = Grotto_OverrideSpecialEntrance(static_cast<int16_t>(destination));
    gPlayState->transitionTrigger = TRANS_TRIGGER_START;
    gPlayState->transitionType = TRANS_TYPE_FADE_BLACK_FAST;
    return true;
}
bool ReturnPolicyMatches(const EntranceDestinationPolicy* policy, int scene, int nativeIndex) {
    if (!EntranceDestinationAllowsAge(policy, CurrentArrivalAge()) ||
        !ArrivalTableMatches(policy) || policy->nativeIndex != nativeIndex) return false;
    const int firstLayer = LINK_IS_CHILD ? 0 : 2;
    return CrossingScene(policy->normalLayers[firstLayer].scene) == CrossingScene(scene) ||
           CrossingScene(policy->normalLayers[firstLayer + 1].scene) == CrossingScene(scene);
}

bool ReturnPointIsCurrent(const SceneReturnPoint& point) {
    return Archipelago_IsCurrentSaveFile() && point.valid && point.file == gSaveContext.fileNum &&
           point.age == (LINK_IS_CHILD ? LINK_AGE_CHILD : LINK_AGE_ADULT);
}

SceneReturnPoint CaptureReturnPoint(int room) {
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile() || !gPlayState ||
        gSaveContext.gameMode != GAMEMODE_NORMAL || gSaveContext.health <= 0 ||
        gPlayState->gameOverCtx.state != GAMEOVER_INACTIVE) return {};
    const auto* player = GET_PLAYER(gPlayState);
    if (!player) return {};
    const auto& pos = player->actor.world.pos;
    for (float axis : {pos.x, pos.y, pos.z})
        if (!std::isfinite(axis) || axis < -32768.0f || axis > 32767.0f) return {};
    if (room < 0) room = gPlayState->roomCtx.curRoom.num;
    if (room < 0 || room >= gPlayState->numRooms) return {};
    SceneReturnPoint point = roomEntry;
    point.valid = ReturnPointIsCurrent(roomEntry) &&
                  CrossingScene(roomEntry.scene) == CrossingScene(gPlayState->sceneNum);
    point.scene = gPlayState->sceneNum;
    point.room = room;
    point.age = LINK_IS_CHILD ? LINK_AGE_CHILD : LINK_AGE_ADULT;
    point.file = gSaveContext.fileNum;
    point.position = pos;
    point.yaw = player->actor.shape.rot.y;
    return point;
}

void RememberPlayerPosition() {
    if (!gPlayState || gPlayState->transitionTrigger != TRANS_TRIGGER_OFF || doorDeparture.active ||
        pendingDepartureRecorded || suppressTransitionChecks ||
        roomEntry.room != gPlayState->roomCtx.curRoom.num) return;
    const auto point = CaptureReturnPoint();
    if (point.scene >= 0) {
        auto* player = GET_PLAYER(gPlayState);
        // Door_Ana can keep updating while Link falls into its trigger. That
        // falling/trigger point is not the usable departure side of the hole.
        if (!player || Grotto_HasPendingReturnLanding() || !Grotto_CanCaptureReturnPoint(&player->actor)) return;
        lastPlayerPosition = point;
        if (player->actor.bgCheckFlags & BGCHECKFLAG_GROUND) lastGroundPosition = point;
    }
}

bool PrepareDungeonVoidOut() {
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile() || !gPlayState ||
        Entrance_GetDungeonSpawn(gPlayState->sceneNum) < 0 ||
        gSaveContext.entranceIndex < 0 || gSaveContext.entranceIndex >= ENTRANCE_TABLE_SIZE) return false;

    // AP scene-to-door routes use a reviewed native entrance as their scene
    // anchor. A stale anchor for another scene must never be used for voiding.
    if (gEntranceTable[gSaveContext.entranceIndex].scene != gPlayState->sceneNum) return false;
    const SceneReturnPoint* landing = nullptr;
    if (ReturnPointIsCurrent(lastGroundPosition) &&
        lastGroundPosition.scene == gPlayState->sceneNum) {
        landing = &lastGroundPosition;
    } else if (ReturnPointIsCurrent(roomEntry) && roomEntry.scene == gPlayState->sceneNum) {
        landing = &roomEntry;
    }
    if (!landing || landing->room < 0 || landing->room >= gPlayState->numRooms) return false;
    for (float axis : {landing->position.x, landing->position.y, landing->position.z}) {
        if (!std::isfinite(axis) || axis < -32768.0f || axis > 32767.0f) return false;
    }
    RespawnData point{};
    point.entranceIndex = gSaveContext.entranceIndex;
    point.roomIndex = landing->room;
    point.playerParams = 0x0DFF;
    point.pos = landing->position;
    point.yaw = landing->yaw;
    point.tempSwchFlags = gPlayState->actorCtx.flags.tempSwch;
    point.tempCollectFlags = gPlayState->actorCtx.flags.tempCollect;
    gSaveContext.respawn[RESPAWN_MODE_DOWN] = point;
    return true;
}

// The post-Ganondorf collapse is a fixed scripted sequence, not a shuffled
// dungeon. A void-out must restart the *current collapse stage* so Zelda's
// state machine sees the same native scene/spawn it was already following.
// The generic "return to previous physical entrance" history may still point
// to the normal Ganondorf tower or a shuffled dungeon; never use it here.
// Prefer the exact current scene's entrance to keep stage progress. If a
// stale index does not point into the current scene, use its safe native start.
// No new AP crossing or item may be created by this recovery.
bool RestartFinalCastleEscape() {
    if (!Archipelago_IsCurrentSaveFile() || !gPlayState ||
        gSaveContext.gameMode != GAMEMODE_NORMAL) return false;

    int fallback = -1;
    switch (gPlayState->sceneNum) {
        case SCENE_GANONS_TOWER_COLLAPSE_EXTERIOR:
            fallback = ENTR_GANONS_TOWER_COLLAPSE_EXTERIOR_0;
            break;
        case SCENE_GANONS_TOWER_COLLAPSE_INTERIOR:
            fallback = ENTR_GANONS_TOWER_COLLAPSE_INTERIOR_0;
            break;
        case SCENE_INSIDE_GANONS_CASTLE_COLLAPSE:
            fallback = ENTR_INSIDE_GANONS_CASTLE_COLLAPSE_0;
            break;
        default:
            // The original final Ganon fight has its own sword/respawn rules.
            return false;
    }

    const auto matchesCurrentScene = [&](int entrance) {
        return entrance >= 0 && entrance < ENTRANCE_TABLE_SIZE &&
               gEntranceTable[entrance].scene == gPlayState->sceneNum;
    };
    const int current = gSaveContext.entranceIndex;
    const int checkpoint = matchesCurrentScene(current) ? current : fallback;
    if (!matchesCurrentScene(checkpoint)) return false;

    CancelTransition();
    // This fade is a recovery, not a new physical doorway. Clearing scene
    // departure history also prevents a second fall from using the tower.
    previousScene = previousBeforeArrival = {};
    suppressTransitionChecks = true;
    dungeonReturnArrival = true;
    preserveHistoryForArrival = true;
    pendingSpawnAge = -1;
    gSaveContext.respawnFlag = 0;
    // Use the exact native scene entrance; never reapply entrance shuffling.
    gSaveContext.entranceIndex = static_cast<s16>(checkpoint);
    SPDLOG_INFO("[Archipelago] Castle escape void: restarting scene {} at native entrance {} (from {})",
                gPlayState->sceneNum, checkpoint, current);
    return true;
}

void RememberGrottoLanding() {
    if (!gPlayState || !ReturnPointIsCurrent(roomEntry) ||
        roomEntry.scene != gPlayState->sceneNum || roomEntry.room != gPlayState->roomCtx.curRoom.num) return;
    const int id = Grotto_CurrentGrotto();
    const auto* policy = EntranceDestinationById(roomEntry.target);
    if (id < 0 || id >= NUM_GROTTOS || !policy || policy->kind != kEntranceGrottoReturn ||
        policy->id != ENTRANCE_GROTTO_EXIT_START + id) return;
    const auto point = CaptureReturnPoint();
    if (!ReturnPointIsCurrent(point)) return;
    roomEntry.position = point.position;
    roomEntry.yaw = point.yaw;
    roomEntry.grottoEmergence = false;
    lastPlayerPosition = lastGroundPosition = roomEntry;
    // Previous-scene/history ownership is deliberately unchanged.
}

void ObserveRoomBoundary(int transition, int physicalRoom, int otherRoom, bool vertical) {
    if (!gPlayState || transition < 0 || transition >= gPlayState->transiActorCtx.numActors ||
        physicalRoom != roomEntry.room || otherRoom < 0 || otherRoom == physicalRoom) return;
    auto point = CaptureReturnPoint(physicalRoom);
    if (point.scene < 0) return;
    if (vertical) {
        // A point already falling through a shaft is not a usable return side.
        // Keep the last grounded position from this room, or its real arrival.
        point = ReturnPointIsCurrent(lastGroundPosition) && lastGroundPosition.scene == point.scene &&
                        lastGroundPosition.room == physicalRoom ? lastGroundPosition : roomEntry;
    }
    roomBoundaryPoints[transition] = { point, otherRoom };
    if (selectedRoomBoundary == transition && nativeRoomDeparture.scene == point.scene &&
        nativeRoomDeparture.room == physicalRoom) nativeRoomDeparture = point;
}

void SelectRoomBoundary(int transition, int target) {
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile() || !gPlayState ||
        roomEntry.scene != gPlayState->sceneNum || target == roomEntry.room ||
        target < 0 || target >= gPlayState->numRooms) return;
    const auto found = roomBoundaryPoints.find(transition);
    if (found != roomBoundaryPoints.end() && found->second.target == target &&
        found->second.point.scene == roomEntry.scene && found->second.point.room == roomEntry.room &&
        found->second.point.age == roomEntry.age && found->second.point.file == roomEntry.file) {
        nativeRoomDeparture = found->second.point;
    } else {
        // An unobserved warp/debug-camera load cannot invent a safe doorway
        // coordinate. Its successful room-entry checkpoint is still usable.
        nativeRoomDeparture = roomEntry;
    }
    selectedRoomBoundary = transition;
}

void BeginNativeRoomChange(int target) {
    // Some dungeon passageways preload a new room without going through
    // Player's door-open actor callback. Select only the nearest authoritative
    // physical doorway in the current room; the crossing journal still waits
    // until Link actually passes its plane before granting discovery/routing.
    if (!openedDoor && routing.Active() && Archipelago_IsCurrentSaveFile() &&
        gPlayState && target >= 0 && target < gPlayState->numRooms &&
        gSaveContext.gameMode == GAMEMODE_NORMAL) {
        const Player* player = GET_PLAYER(gPlayState);
        const int sourceRoom = gPlayState->roomCtx.curRoom.num;
        if (player && sourceRoom >= 0 && sourceRoom != target) {
            const Crossing* closest = nullptr;
            const EntranceEndpoint* source = nullptr;
            float nearestDistanceSq = 180.0f * 180.0f;
            for (const auto& crossing : kCrossings) {
                if (crossing.kind != CrossingKind::Door ||
                    crossing.source != gPlayState->sceneNum ||
                    crossing.fromRoom != sourceRoom || crossing.toRoom != target) continue;
                const EntranceEndpoint* endpoint = nullptr;
                for (const auto& row : kEntranceEndpoints) {
                    if (row.door >= 0 && row.check == crossing.location) {
                        endpoint = &row;
                        break;
                    }
                }
                if (!endpoint || !routing.Contains(endpoint->id)) continue;
                const float dx = player->actor.world.pos.x - crossing.x;
                const float dz = player->actor.world.pos.z - crossing.z;
                const float distanceSq = dx * dx + dz * dz;
                if (distanceSq < nearestDistanceSq) {
                    nearestDistanceSq = distanceSq;
                    closest = &crossing;
                    source = endpoint;
                }
            }
            if (closest && source) {
                openedDoor = source;
                doorJournal.BeginDoor(closest, player->actor.world.pos.x,
                                      player->actor.world.pos.z,
                                      Math_SinS(source->yaw), Math_CosS(source->yaw));
                SPDLOG_DEBUG("[Archipelago] Room-change fallback armed dungeon door {}", source->id);
            }
        }
    }
    if (!gPlayState || target < 0 || target >= gPlayState->numRooms ||
        target == roomEntry.room || nativeRoomDeparture.scene >= 0 ||
        roomEntry.scene != gPlayState->sceneNum) return;
    const auto point = CaptureReturnPoint(roomEntry.room);
    if (point.scene < 0) return;
    // Actual hallway predicates select their observed source-side point first.
    // Other native door actors provide their pre-open position. A request with
    // neither source proof falls back to the room's successful arrival.
    nativeRoomDeparture = doorDeparture.active ? doorDeparture.point : roomEntry;
}

// Ordinary scene-exit polygons are detected during Player_Update. Retain the
// last completed normal frame, before Link stepped onto that exit polygon.
// Door actors instead supply their exact source-side position at BeginDoor.
void CaptureSceneDeparture(bool physicalCrossing) {
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile() || !gPlayState ||
        pendingDepartureRecorded || suppressTransitionChecks || dungeonReturnArrival ||
        preserveHistoryForArrival || gSaveContext.health <= 0 ||
        gSaveContext.gameMode != GAMEMODE_NORMAL ||
        gPlayState->gameOverCtx.state != GAMEOVER_INACTIVE ||
        (gSaveContext.respawnFlag != 0 && gSaveContext.respawnFlag != -2 && gSaveContext.respawnFlag != 2) ||
        (!physicalCrossing && gPlayState->nextEntranceIndex == gSaveContext.entranceIndex)) return;
    const auto point = CaptureReturnPoint();
    if (point.scene < 0) return;
    pendingDeparture = lastPlayerPosition.scene == point.scene && lastPlayerPosition.room == point.room &&
                               lastPlayerPosition.age == point.age && lastPlayerPosition.file == point.file ?
                           lastPlayerPosition : point;
    pendingDepartureRecorded = true;
}

void AdvanceDoorDeparture() {
    if (!doorDeparture.active || !gPlayState) return;
    const auto* player = GET_PLAYER(gPlayState);
    if (!player || gSaveContext.health <= 0 || gPlayState->gameOverCtx.state != GAMEOVER_INACTIVE ||
        gPlayState->sceneNum != doorDeparture.scene ||
        doorDeparture.point.file != gSaveContext.fileNum ||
        doorDeparture.point.age != (LINK_IS_CHILD ? LINK_AGE_CHILD : LINK_AGE_ADULT)) {
        doorDeparture = {};
        return;
    }
    const int room = gPlayState->roomCtx.curRoom.num;
    if (room != doorDeparture.from && room != doorDeparture.to) {
        doorDeparture = {};
        return;
    }
    const float offset = (player->actor.world.pos.x - doorDeparture.x) * doorDeparture.nx +
                         (player->actor.world.pos.z - doorDeparture.z) * doorDeparture.nz;
    if (room == doorDeparture.to && std::fabs(offset) > 4.0f && offset * doorDeparture.startSide < 0.0f) {
        pendingDeparture = doorDeparture.point;
        pendingDepartureRecorded = true;
        doorDeparture = {};
    }
}

// Called after Link/room initialization and after a native room change commits.
// Play_SetupRespawnPoint can instead run at a death position, so it is not used
// as evidence that Link successfully entered a room.
void RecordRoomEntry() {
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile() || !gPlayState ||
        gSaveContext.gameMode != GAMEMODE_NORMAL || gSaveContext.cutsceneIndex >= 0xFFF0 ||
        gSaveContext.health <= 0 || gPlayState->roomCtx.curRoom.num < 0 ||
        gPlayState->roomCtx.curRoom.num >= gPlayState->numRooms) return;
    const auto* player = GET_PLAYER(gPlayState);
    if (!player) return;
    AdvanceDoorDeparture();
    // Native room loading happens before a mapped door's scene reload. That
    // intermediate room is neither the arrival checkpoint nor previous room.
    if (openedDoor || crossingSource) {
        if (!pendingDepartureRecorded && roomEntry.scene == gPlayState->sceneNum &&
            roomEntry.room == gPlayState->roomCtx.curRoom.num) {
            openedDoor = nullptr;
            doorJournal.Reset();
            doorDeparture = {};
            nativeRoomDeparture = {};
            roomBoundaryPoints.clear();
            selectedRoomBoundary = -1;
        }
        return;
    }
    if (!pendingDepartureRecorded && nativeRoomDeparture.scene == gPlayState->sceneNum &&
        roomEntry.scene == gPlayState->sceneNum && roomEntry.room != gPlayState->roomCtx.curRoom.num) {
        pendingDeparture = nativeRoomDeparture;
        pendingDepartureRecorded = true;
    }
    if (!departingSceneRecorded && !pendingDepartureRecorded && roomEntry.scene == gPlayState->sceneNum &&
        roomEntry.room == gPlayState->roomCtx.curRoom.num) {
        // A hallway/shutter can finish back in its original room after Link
        // abandons a preload. That is not a new arrival or death checkpoint.
        doorDeparture = {};
        nativeRoomDeparture = {};
        roomBoundaryPoints.clear();
        selectedRoomBoundary = -1;
        return;
    }
    const auto& pos = player->actor.world.pos;
    for (float axis : {pos.x, pos.y, pos.z}) {
        if (!std::isfinite(axis) || axis < -32768.0f || axis > 32767.0f) return;
    }
    const auto matches = [&](const EntranceDestinationPolicy* policy) {
        return ReturnPolicyMatches(policy, gPlayState->sceneNum, gSaveContext.entranceIndex);
    };
    const auto* policy = sceneArrivalPolicy;
    if (!matches(policy)) {
        policy = EntranceDestinationById(gSaveContext.entranceIndex);
        if (!matches(policy)) {
            policy = nullptr;
            for (const auto& row : kEntranceEndpoints) {
                const auto* candidate = EntranceDestinationById(row.id);
                // Shared grotto bases do not identify their contents/return.
                // Only an actual resolved grotto arrival may select those.
                if (candidate && candidate->kind != kEntranceGrottoLoad &&
                    candidate->kind != kEntranceGrottoReturn && matches(candidate)) {
                    policy = candidate;
                    break;
                }
            }
        }
    }
    int dungeonEntrance = Entrance_GetDungeonSpawn(gPlayState->sceneNum);
    if (policy && Entrance_IsBossScene(gPlayState->sceneNum)) {
        if (returnedDungeonOwner >= 0) {
            dungeonEntrance = returnedDungeonOwner;
        } else if (ReturnPointIsCurrent(roomEntry) && roomEntry.scene == gPlayState->sceneNum) {
            dungeonEntrance = roomEntry.dungeonEntrance;
        } else if (ReturnPointIsCurrent(departingScene) && departingScene.dungeonEntrance >= 0) {
            // A shuffled boss belongs to the dungeon Link actually came from.
            dungeonEntrance = departingScene.dungeonEntrance;
        } else {
            const auto* boss = EntranceEndpointById(policy->id);
            const auto* back = boss && boss->reverse >= 0 ?
                EntranceEndpointById(routing.Destination(boss->reverse)) : nullptr;
            if (back && !Entrance_IsBossScene(back->scene)) {
                const int sourceDungeon = Entrance_GetDungeonSpawn(back->scene);
                if (sourceDungeon >= 0) dungeonEntrance = sourceDungeon;
            }
        }
    }
    returnedDungeonOwner = -1;
    if (!preserveHistoryForArrival && (departingSceneRecorded || pendingDepartureRecorded)) {
        const auto& source = departingSceneRecorded ? departingScene : pendingDeparture;
        previousBeforeArrival = previousScene;
        previousScene = ReturnPointIsCurrent(source) ? source : SceneReturnPoint{};
    }
    departingScene = pendingDeparture = {};
    departingSceneRecorded = pendingDepartureRecorded = false;
    preserveHistoryForArrival = false;
    doorDeparture = {};
    nativeRoomDeparture = {};
    roomBoundaryPoints.clear();
    selectedRoomBoundary = -1;
    sceneArrivalPolicy = policy;
    // Remember that a distinct normal scene was entered even if its scripted
    // entry is not a reviewed return destination (for example Ganondorf).
    // Entering it may return to the prior Tower, but leaving it must not keep
    // an older scene mislabeled as the immediate previous scene.
    roomEntry = {policy != nullptr, gPlayState->sceneNum, gPlayState->roomCtx.curRoom.num,
                 LINK_IS_CHILD ? LINK_AGE_CHILD : LINK_AGE_ADULT, gSaveContext.fileNum,
                 policy ? policy->id : -1, pos, player->actor.shape.rot.y, dungeonEntrance,
                 policy && policy->kind == kEntranceGrottoReturn && Grotto_HasPendingReturnLanding()};
    lastPlayerPosition = roomEntry;
    lastGroundPosition = {};
    if (player->actor.bgCheckFlags & BGCHECKFLAG_GROUND) lastGroundPosition = roomEntry;
}

// The slot's authoritative route map is the only source for whether dungeon
// *room doors* were shuffled. Identity routes still count: their presence
// means the whole room-door pool participates in this seed. No UI CVar or
// saved native entrance may substitute for the physical doorway history.
bool DungeonDoorsShuffled() {
    if (!Archipelago_IsCurrentSaveFile() || !routing.Active()) return false;
    for (const auto& [source, destination] : routing.Routes()) {
        const auto* endpoint = EntranceEndpointById(source);
        if (endpoint && endpoint->door >= 0) return true;
    }
    return false;
}

// A saved position is a valid return only when it belongs to this save and
// age, names a reviewed scene-load destination, and has a usable room/position.
// Merely knowing the native dungeon entrance is NOT such a return.
bool VerifiedPhysicalReturnPoint(const SceneReturnPoint& point) {
    if (!ReturnPointIsCurrent(point) || point.target < 0 || point.room < 0) return false;
    const auto* policy = EntranceDestinationById(point.target);
    if (!EntranceDestinationAllowsAge(policy, CurrentArrivalAge()) ||
        !ArrivalTableMatches(policy)) return false;
    for (float axis : {point.position.x, point.position.y, point.position.z}) {
        if (!std::isfinite(axis) || axis < -32768.0f || axis > 32767.0f) return false;
    }
    return true;
}

int DungeonReturnMode() {
    if (!Archipelago_IsCurrentSaveFile()) return AP_DUNGEON_RETURN_SPAWN;
    // With shuffled room doors, death/void/save-menu returns MUST NOT make the
    // original dungeon entry reachable. Only a proven physical exit is valid;
    // otherwise the caller must use the configured AP age spawn.
    if (DungeonDoorsShuffled()) {
        return gPlayState && VerifiedPhysicalReturnPoint(previousScene)
            ? AP_DUNGEON_RETURN_PREVIOUS_SCENE : AP_DUNGEON_RETURN_NO_PREVIOUS_SCENE;
    }
    if (!routing.UsesPreviousSceneReturn()) return AP_DUNGEON_RETURN_SPAWN;
    if (gPlayState && VerifiedPhysicalReturnPoint(previousScene))
        return AP_DUNGEON_RETURN_PREVIOUS_SCENE;
    return AP_DUNGEON_RETURN_NO_PREVIOUS_SCENE;
}

PendingDungeonReturn BuildDungeonReturn() {
    PendingDungeonReturn request;
    if (!Archipelago_IsCurrentSaveFile() || !gPlayState) return request;
    const int mode = DungeonReturnMode();
    if (mode == AP_DUNGEON_RETURN_NO_PREVIOUS_SCENE) return request;
    request.previous = mode == AP_DUNGEON_RETURN_PREVIOUS_SCENE;
    if (request.previous) {
        request.point = previousScene;
        // Dungeon-only door shuffles also return through the last actual door,
        // even though their pool is not mixed with overworld entrances.
        request.forcedPreviousEntrance = DungeonDoorsShuffled();
    } else {
        request.entrance = ReturnPointIsCurrent(roomEntry) && roomEntry.scene == gPlayState->sceneNum ?
            roomEntry.dungeonEntrance : Entrance_GetDungeonSpawn(gPlayState->sceneNum);
        if (request.entrance < 0) return {};
    }
    request.valid = true;
    request.origin = CaptureReturnPoint();
    if (request.origin.scene < 0) request.origin = roomEntry;
    request.age = LINK_IS_CHILD ? LINK_AGE_CHILD : LINK_AGE_ADULT;
    request.file = gSaveContext.fileNum;
    request.routes = routing.Routes();
    return request;
}

bool ApplyDungeonReturn(const PendingDungeonReturn& request) {
    if (!request.valid || !Archipelago_IsCurrentSaveFile() || request.file != gSaveContext.fileNum ||
        request.age != (LINK_IS_CHILD ? LINK_AGE_CHILD : LINK_AGE_ADULT) ||
        request.routes != routing.Routes()) return false;
    const EntranceDestinationPolicy* policy = nullptr;
    if (request.previous) {
        if ((!routing.UsesPreviousSceneReturn() && !request.forcedPreviousEntrance) ||
            !ReturnPointIsCurrent(request.point)) return false;
        policy = EntranceDestinationById(request.point.target);
        if (!EntranceDestinationAllowsAge(policy, CurrentArrivalAge()) || !ArrivalTableMatches(policy)) return false;
    } else if (routing.Active()) {
        // Use the native dungeon entryway, already resolved. Adult arrivals in
        // child dungeons can share a reviewed room-door anchor; the policy is
        // checked without applying that door's custom room/position.
        for (const auto& candidate : kEntranceDestinationPolicies) {
            if (candidate.nativeIndex == request.entrance &&
                EntranceDestinationAllowsAge(&candidate, CurrentArrivalAge()) && ArrivalTableMatches(&candidate)) {
                policy = &candidate;
                break;
            }
        }
        if (!policy) return false;
    }
    CancelTransition();
    pendingSpawnAge = -1;
    suppressTransitionChecks = true;
    dungeonReturnArrival = true;
    gSaveContext.respawnFlag = 0;
    ClearIncomingCutscene();
    if (request.previous) {
        ArmArrival(-1, request.point.target);
        // A saved physical endpoint is already resolved. Do not shuffle it
        // again. The native resolver restores the correct shared-grotto ID.
        gSaveContext.entranceIndex = Grotto_OverrideSpecialEntrance(static_cast<s16>(request.point.target));
        restartArrival = request.point;
        arrival = nullptr;
    } else {
        gSaveContext.entranceIndex = request.entrance;
        if (policy) {
            ArmArrival(-1, policy->id);
            ResolvedArrival(policy->id, request.entrance);
        }
    }
    gSaveContext.respawnFlag = 0;
    roomEntry = request.origin;
    pendingDeparture = request.origin;
    pendingDepartureRecorded = true;
    return true;
}

// Genuine void-outs and Wallmasters return to the physical entrance Link last
// crossed, irrespective of whether its entrance pool was mixed. This is an
// emergency relocation, never a bidirectional graph edge or a new AP check.
// Prefer the actual previous-side doorway; immediately after spawning, the
// successfully entered room is the only documented safe fallback.
bool ReturnToPreviousEntrance() {
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile() || !gPlayState ||
        gPlayState->transitionTrigger != TRANS_TRIGGER_OFF ||
        gSaveContext.gameMode != GAMEMODE_NORMAL) return false;

    const auto validPoint = [](const SceneReturnPoint& point) {
        return VerifiedPhysicalReturnPoint(point);
    };

    const SceneReturnPoint* point = nullptr;
    if (validPoint(previousScene)) {
        point = &previousScene;
    } else if (validPoint(roomEntry) &&
               CrossingScene(roomEntry.scene) == CrossingScene(gPlayState->sceneNum)) {
        point = &roomEntry;
    }
    if (!point) return false;

    PendingDungeonReturn request;
    request.valid = true;
    request.previous = true;
    request.forcedPreviousEntrance = true;
    request.point = *point;
    request.origin = CaptureReturnPoint();
    if (request.origin.scene < 0) request.origin = roomEntry;
    request.age = LINK_IS_CHILD ? LINK_AGE_CHILD : LINK_AGE_ADULT;
    request.file = gSaveContext.fileNum;
    request.routes = routing.Routes();
    const auto earlierHistory = previousBeforeArrival;
    const int destination = request.point.target;
    if (!ApplyDungeonReturn(request)) return false;
    // Do not treat this forced relocation as a new entrance crossing. The
    // abandoned hazard also must not become the next void-out destination.
    previousScene = validPoint(earlierHistory) ? earlierHistory : SceneReturnPoint{};
    previousBeforeArrival = {};
    pendingDeparture = {};
    pendingDepartureRecorded = false;
    preserveHistoryForArrival = true;
    SPDLOG_INFO("[Archipelago] Forced return to last physical entrance {} (scene {}, room {}); no crossing check",
                destination, request.point.scene, request.point.room);
    return true;
}

bool RequestDungeonReturn() {
    pendingDungeonReturn = BuildDungeonReturn();
    pendingSpawnAge = -1;
    return pendingDungeonReturn.valid;
}

bool RestoreDungeonReturn() {
    if (!pendingDungeonReturn.valid) return false;
    if (!slotMapLoaded) return true; // Complete the request when its own map arrives.
    const auto request = std::move(pendingDungeonReturn);
    pendingDungeonReturn = {};
    return ApplyDungeonReturn(request);
}

bool RespawnInCurrentRoom() {
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile() || !gPlayState ||
        !ReturnPointIsCurrent(roomEntry) ||
        CrossingScene(roomEntry.scene) != CrossingScene(gPlayState->sceneNum)) return false;
    const auto point = roomEntry;
    const auto history = previousScene;
    const auto* policy = EntranceDestinationById(point.target);
    if (!EntranceDestinationAllowsAge(policy, CurrentArrivalAge()) || !ArrivalTableMatches(policy)) return false;
    CancelTransition();
    pendingSpawnAge = -1;
    suppressTransitionChecks = true;
    dungeonReturnArrival = true;
    preserveHistoryForArrival = true;
    gSaveContext.respawnFlag = 0;
    ClearIncomingCutscene();
    ArmArrival(-1, point.target);
    // A death reload uses the successful room arrival, not the current death
    // position, the menu return target, or a second shuffle lookup.
    gSaveContext.entranceIndex = Grotto_OverrideSpecialEntrance(static_cast<s16>(point.target));
    restartArrival = point;
    arrival = nullptr;
    roomEntry = point;
    previousScene = history;
    gSaveContext.respawnFlag = 0;
    return true;
}

bool GameOverDungeonReturn() {
    pendingDungeonReturn = {};
    if (RespawnInCurrentRoom()) return true;
    // Disabled ER and unreviewed scripted battle entries retain the native
    // dungeon-safe fallback; they cannot manufacture a playable checkpoint.
    return ApplyDungeonReturn(BuildDungeonReturn());
}

// Wallmaster grabs are optional fixed one-way entrance sources. This is a
// deliberate entrance, not a voidout and never opens an artificial reverse.
// The ordinary physical previous-entrance behavior is preserved when the
// option is off, an enemy was dynamically spawned, or the scene is unlisted.
bool WallmasterPickup(int params) {
    if (!routing.Active() || !Archipelago_IsCurrentSaveFile() || !gPlayState ||
        gSaveContext.gameMode != GAMEMODE_NORMAL || gSaveContext.health <= 0 ||
        gPlayState->gameOverCtx.state != GAMEOVER_INACTIVE ||
        gPlayState->transitionTrigger != TRANS_TRIGGER_OFF) return false;
    const int scene=gPlayState->sceneNum, room=gPlayState->roomCtx.curRoom.num;
    if (!PhysicalWallmasterPickup(scene,room,params)) return false;
    const auto mapped=wallmasterPickupDestinations.find({scene,room});
    if (mapped == wallmasterPickupDestinations.end()) return false;
    const auto* dest = EntranceDestinationById(mapped->second);
    if (!EntranceDestinationAllowsAge(dest,CurrentArrivalAge()) || !ArrivalTableMatches(dest)) {
        SPDLOG_ERROR("[Archipelago] Rejected Wallmaster one-way arrival {} from scene {} room {}",
                     mapped->second,scene,room);
        return false;
    }
    CancelTransition();
    roomEntry = previousScene = previousBeforeArrival = {};
    suppressTransitionChecks = true;
    dungeonReturnArrival = true;
    pendingSpawnAge = -1;
    gSaveContext.respawnFlag = 0;
    ClearIncomingCutscene();
    ArmArrival(-1,mapped->second);
    wallmasterPickupInProgress = true;
    gSaveContext.entranceIndex = static_cast<s16>(dest->nativeIndex);
    pendingArrival.resolvedIndex = dest->nativeIndex;
    SPDLOG_INFO("[Archipelago] Wallmaster one-way pickup: scene {} room {} -> endpoint {}",
                scene,room,mapped->second);
    return true;
}

// Unshuffled Wallmasters retain ordinary physical previous-door returns.
bool WallmasterPickupInProgress() {
    return wallmasterPickupInProgress && pendingArrival.target != nullptr;
}

bool WallmasterReturn() {
    return ReturnToPreviousEntrance();
}

void CancelDungeonReturn() {
    pendingDungeonReturn = {};
    restartArrival = {};
    dungeonReturnArrival = false;
    returnedDungeonOwner = -1;
    roomEntry = previousScene = departingScene = pendingDeparture = lastPlayerPosition = lastGroundPosition = previousBeforeArrival = nativeRoomDeparture = {};
    pendingDepartureRecorded = departingSceneRecorded = preserveHistoryForArrival = false;
    doorDeparture = {};
    roomBoundaryPoints.clear();
    selectedRoomBoundary = -1;
    sceneArrivalPolicy = nullptr;
}

// Resolves an actual spawn request, not a UI preview. Both load and the save
// menu use this path so an age change cannot retain the previous age's room.
bool SavewarpForAge(int age) {
    if (!Archipelago_IsCurrentSaveFile() || (age != LINK_AGE_CHILD && age != LINK_AGE_ADULT)) return false;
    pendingSpawnAge = -1;
    CancelDungeonReturn();
    // A verified legacy/disabled map is different from slot data not loaded yet.
    // It must retain ordinary native savewarp behavior without a future request.
    if (slotMapLoaded && !routing.Active()) return false;
    CancelTransition();
    if (!slotMapLoaded) {
        // Do not let the caller fall through to the native dungeon savewarp
        // while the AP entrance map is still arriving. Use a safe age-native
        // staging entrance, then ServicePendingSpawn applies the authoritative
        // shuffled destination once the slot map is validated.
        pendingSpawnAge = age;
        gSaveContext.respawnFlag = 0;
        gSaveContext.entranceIndex = age == LINK_AGE_CHILD ? ENTR_LINKS_HOUSE_1 : ENTR_HYRULE_FIELD_10;
        gSaveContext.cutsceneIndex = 0;
        gSaveContext.nextCutsceneIndex = 0xFFEF;
        return true;
    }
    suppressTransitionChecks = true;
    const int source = age == LINK_AGE_CHILD ? ENTR_LINKS_HOUSE_CHILD_SPAWN : ENTR_HYRULE_FIELD_10;
    ArmArrival(source, routing.Destination(source));
    gSaveContext.respawnFlag = 0;
    // New child saves retain the opening cutscene until SkipIntro runs. An AP
    // spawn is already resolved; it must not depend on a second native peek.
    gSaveContext.cutsceneIndex = 0;
    gSaveContext.nextCutsceneIndex = 0xFFEF;
    gSaveContext.entranceIndex = Grotto_OverrideSpecialEntrance(routing.Destination(source));
    return true;
}

bool ServicePendingSpawn(bool safeToTransition) {
    if (pendingDungeonReturn.valid) {
        if (!Archipelago_IsCurrentSaveFile() || pendingDungeonReturn.file != gSaveContext.fileNum ||
            pendingDungeonReturn.age != (LINK_IS_CHILD ? LINK_AGE_CHILD : LINK_AGE_ADULT)) {
            pendingDungeonReturn = {};
            return false;
        }
        if (!safeToTransition || !slotMapLoaded || !gPlayState || !gPlayState->state.running ||
            gSaveContext.gameMode != GAMEMODE_NORMAL || gSaveContext.health <= 0 ||
            gPlayState->gameOverCtx.state != GAMEOVER_INACTIVE ||
            gPlayState->transitionTrigger != TRANS_TRIGGER_OFF) return false;
        const int currentEntrance = gSaveContext.entranceIndex;
        if (!RestoreDungeonReturn()) return false;
        const int destination = gSaveContext.entranceIndex;
        gSaveContext.entranceIndex = currentEntrance;
        gPlayState->nextEntranceIndex = destination;
        gPlayState->transitionTrigger = TRANS_TRIGGER_START;
        gPlayState->transitionType = TRANS_TYPE_FADE_BLACK_FAST;
        return true;
    }
    if (pendingSpawnAge < 0) return false;
    if (!Archipelago_IsCurrentSaveFile()) {
        pendingSpawnAge = -1;
        return false;
    }
    if (slotMapLoaded && !routing.Active()) {
        pendingSpawnAge = -1;
        return false;
    }
    if (!safeToTransition || !slotMapLoaded || !routing.Active() || !gPlayState ||
        !gPlayState->state.running || gSaveContext.gameMode != GAMEMODE_NORMAL || gSaveContext.health <= 0 ||
        gPlayState->gameOverCtx.state != GAMEOVER_INACTIVE ||
        gPlayState->transitionTrigger != TRANS_TRIGGER_OFF) return false;
    const int age = pendingSpawnAge;
    if (age != (LINK_IS_CHILD ? LINK_AGE_CHILD : LINK_AGE_ADULT)) {
        // A later intentional age change supersedes a still-unresolved load.
        pendingSpawnAge = -1;
        return false;
    }
    const int currentEntrance = gSaveContext.entranceIndex;
    // Consume the request before starting the transition. The already-running
    // scene keeps its entrance index until the engine commits the next scene.
    if (!SavewarpForAge(age)) return false;
    const int destination = gSaveContext.entranceIndex;
    gSaveContext.entranceIndex = currentEntrance;
    gPlayState->nextEntranceIndex = destination;
    gPlayState->transitionTrigger = TRANS_TRIGGER_START;
    gPlayState->transitionType = TRANS_TYPE_FADE_BLACK_FAST;
    return true;
}
} // namespace SohExtreme::EntranceRuntime

// Expose the full authoritative AP map to the entrance tracker, including
// synthetic dungeon-room-door routes omitted from the native scene table.
extern "C" size_t Archipelago_CopyEntranceTrackerRoutes(EntranceOverride* outRoutes, size_t capacity) {
    const auto& routes = SohExtreme::EntranceRuntime::routing.Routes();
    const size_t count = routes.size();
    if (outRoutes == nullptr || capacity == 0) return count;

    size_t written = 0;
    for (const auto& [source, target] : routes) {
        if (written >= capacity) break;
        const auto* a = SohExtreme::EntranceEndpointById(source);
        const auto* b = SohExtreme::EntranceEndpointById(target);
        if (!a || !b) continue;
        outRoutes[written++] = { 0, static_cast<int16_t>(source), static_cast<int16_t>(a->reverse),
                                 static_cast<int16_t>(target), static_cast<int16_t>(b->reverse) };
    }
    return written;
}

extern "C" bool Archipelago_IsEntranceDiscovered(int entranceId) {
    if (!Archipelago_IsCurrentSaveFile()) return false;
    if (SohExtreme::EntranceRuntime::discoveredEndpoints.contains(entranceId)) return true;
    // Upgrade older saves: an already sent AP transition check proves this
    // physical source was crossed, even if the in-memory journal was reset.
    const auto* endpoint = SohExtreme::EntranceEndpointById(entranceId);
    if (!endpoint || endpoint->door < 0 || endpoint->check <= 0) return false;
    for (int64_t location : std::array<int64_t, 3>{
             endpoint->check, endpoint->check + int64_t{20000000},
             endpoint->check + int64_t{40000000}}) {
        if (Archipelago_IsLocationActive(location) &&
            Archipelago_IsLocationSubmitted(location)) return true;
    }
    return false;
}

extern "C" bool Archipelago_EntranceShuffleActive(void) {
    return Archipelago_IsCurrentSaveFile() && SohExtreme::EntranceRuntime::routing.Active();
}
extern "C" void Archipelago_CancelEntranceTransition(void) {
    SohExtreme::EntranceRuntime::CancelTransition();
    SohExtreme::EntranceRuntime::suppressTransitionChecks = true;
}
extern "C" bool Archipelago_EntranceReturnFromUnsafeArrival(void) {
    return SohExtreme::EntranceRuntime::ReturnFromUnsafeArrival();
}
extern "C" void Archipelago_RecordEntrance(int source) { SohExtreme::EntranceRuntime::Record(source); }
extern "C" int Archipelago_ResolvedEntranceArrival(int target, int resolved) {
    return SohExtreme::EntranceRuntime::ResolvedArrival(target, resolved);
}
extern "C" int Archipelago_EntranceTransitionLayer(int nextEntrance, int layer) {
    return SohExtreme::EntranceRuntime::TransitionLayer(nextEntrance, layer);
}
extern "C" bool Archipelago_EntranceBeforeSceneInit(void) {
    return SohExtreme::EntranceRuntime::BeforeSceneInit();
}
extern "C" bool Archipelago_EntranceAfterSceneConditions(void) {
    return SohExtreme::EntranceRuntime::AfterSceneConditions();
}
extern "C" int Archipelago_ResolveDoorArrival(int target, bool peek) {
    return SohExtreme::EntranceRuntime::ResolveDoor(target, peek);
}
extern "C" int Archipelago_EntranceSpawnRoom(int scene, int room) {
    return SohExtreme::EntranceRuntime::SpawnRoom(scene, room);
}
extern "C" bool Archipelago_EntranceSpawnPosition(int scene) {
    return SohExtreme::EntranceRuntime::SpawnPosition(scene);
}
extern "C" const char* Archipelago_EntranceDestinationName(int source) {
    const auto& routing = SohExtreme::EntranceRuntime::routing;
    if (!routing.Contains(source) || !Archipelago_IsCurrentSaveFile()) return nullptr;
    const auto* target = SohExtreme::EntranceEndpointById(routing.Destination(source));
    return target ? target->name : nullptr;
}

extern "C" int Archipelago_EntranceDestination(int source) {
    return Archipelago_IsCurrentSaveFile() ? SohExtreme::EntranceRuntime::routing.Destination(source) : source;
}

extern "C" void Archipelago_EntranceRecordRoomEntry(void) {
    SohExtreme::EntranceRuntime::RecordRoomEntry();
}
extern "C" void Archipelago_EntranceRememberGrottoLanding(void) {
    SohExtreme::EntranceRuntime::RememberGrottoLanding();
}
extern "C" void Archipelago_EntranceBeginRoomChange(int target) {
    SohExtreme::EntranceRuntime::BeginNativeRoomChange(target);
}
extern "C" void Archipelago_EntranceObserveRoomBoundary(int transition, int physicalRoom, int otherRoom, bool vertical) {
    SohExtreme::EntranceRuntime::ObserveRoomBoundary(transition, physicalRoom, otherRoom, vertical);
}
extern "C" void Archipelago_EntranceSelectRoomBoundary(int transition, int target) {
    SohExtreme::EntranceRuntime::SelectRoomBoundary(transition, target);
}
extern "C" bool Archipelago_EntranceDungeonDoorsShuffled(void) {
    return SohExtreme::EntranceRuntime::DungeonDoorsShuffled();
}
extern "C" int Archipelago_EntranceDungeonReturnMode(void) {
    return SohExtreme::EntranceRuntime::DungeonReturnMode();
}
extern "C" bool Archipelago_EntranceRequestDungeonReturn(void) {
    return SohExtreme::EntranceRuntime::RequestDungeonReturn();
}
extern "C" bool Archipelago_EntranceRestoreDungeonReturn(void) {
    return SohExtreme::EntranceRuntime::RestoreDungeonReturn();
}
extern "C" bool Archipelago_EntranceGameOverDungeonReturn(void) {
    return SohExtreme::EntranceRuntime::GameOverDungeonReturn();
}
extern "C" bool Archipelago_EntranceWallmasterPickupInProgress(void) {
    return SohExtreme::EntranceRuntime::WallmasterPickupInProgress();
}
extern "C" bool Archipelago_EntranceWallmasterPickup(int actorParams) {
    return SohExtreme::EntranceRuntime::WallmasterPickup(actorParams);
}
extern "C" bool Archipelago_EntranceWallmasterReturn(void) {
    return SohExtreme::EntranceRuntime::WallmasterReturn();
}
extern "C" bool Archipelago_EntranceDungeonReturnInProgress(void) {
    return Archipelago_IsCurrentSaveFile() && SohExtreme::EntranceRuntime::dungeonReturnArrival;
}
extern "C" void Archipelago_EntranceCancelDungeonReturn(void) {
    SohExtreme::EntranceRuntime::CancelDungeonReturn();
}

extern "C" bool Archipelago_EntranceSavewarpForAge(int age) {
    return SohExtreme::EntranceRuntime::SavewarpForAge(age);
}
extern "C" bool Archipelago_EntranceSavewarp(void) {
    // The AP root graph guarantees the current age's saved slot destination.
    return Archipelago_EntranceSavewarpForAge(LINK_IS_CHILD ? LINK_AGE_CHILD : LINK_AGE_ADULT);
}
extern "C" void Archipelago_CancelPendingEntranceSpawn(void) {
    SohExtreme::EntranceRuntime::pendingSpawnAge = -1;
    SohExtreme::EntranceRuntime::CancelTransition();
}
