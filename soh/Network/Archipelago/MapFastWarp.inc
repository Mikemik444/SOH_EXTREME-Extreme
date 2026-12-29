// Fast travel reuses a confirmed arrival, never the shuffled entrance leading to it.
namespace {
int WorldPointForScene(int scene) {
    switch (scene) {
        case SCENE_HAUNTED_WASTELAND: return 0;
        case SCENE_GERUDOS_FORTRESS: return 1;
        case SCENE_GERUDO_VALLEY: return 2;
        case SCENE_LAKE_HYLIA: return 3;
        case SCENE_LON_LON_RANCH: return 4;
        case SCENE_MARKET_DAY: case SCENE_MARKET_NIGHT: case SCENE_MARKET_RUINS: return 5;
        case SCENE_HYRULE_FIELD: return 6;
        case SCENE_DEATH_MOUNTAIN_TRAIL: case SCENE_DEATH_MOUNTAIN_CRATER: return 7;
        case SCENE_KAKARIKO_VILLAGE: return 8;
        case SCENE_LOST_WOODS: return 9;
        case SCENE_KOKIRI_FOREST: return 10;
        case SCENE_ZORAS_DOMAIN: return 11;
        default: return -1;
    }
}
constexpr int kWorldPoints = 12;
struct MapVisits {
    // Zero is unvisited. Store index + 1 to keep index 0 representable.
    std::array<int, 2 * kWorldPoints> arrivals{};
    // DarkWorld.inc swaps the legacy latest-arrival array with world progress.
    // Extended history is saved together, indexed separately by world and age.
    static constexpr int slots = 2 * kWorldPoints;
    static constexpr int unknown = 32768;
    using Position = std::array<int, 2>;
    std::array<std::map<int, Position>, 2 * slots> history{};
    int pending = -1;
    int Index(int point) const { return (LINK_IS_CHILD ? 0 : kWorldPoints) + point; }
    int Slot(int point) const { return (Archipelago_InDarkWorld() ? slots : 0) + Index(point); }
    bool Enabled() const {
        return ArchipelagoClient::GetInstance().IsGameplaySessionActive() &&
               ArchipelagoClient::GetInstance().IsCurrentSaveArchipelago() &&
               CVarGetInteger(CVAR_RANDOMIZER_SETTING("MapFastWarp"), 0) != 0;
    }
    bool Valid(int point, int entrance) const {
        if (point < 0 || point >= kWorldPoints || entrance < 0 || entrance > ENTR_MAX - 4) return false;
        const int layer = LINK_IS_CHILD ? 0 : 2;
        return WorldPointForScene(gEntranceTable[entrance + layer].scene) == point &&
               WorldPointForScene(gEntranceTable[entrance + layer + 1].scene) == point;
    }
    void Visit(int scene) {
        pending = -1;
        captureSpawn = false;
        if (!Enabled() || gSaveContext.sceneLayer < 0 || gSaveContext.sceneLayer > SCENE_LAYER_ADULT_NIGHT) return;
        const int point = WorldPointForScene(scene);
        const int entrance = gSaveContext.entranceIndex;
        if (!Valid(point, entrance) || gEntranceTable[entrance + gSaveContext.sceneLayer].scene != scene) return;
        auto& seen = history[Slot(point)];
        auto& latest = arrivals[Index(point)];
        // Keep a pre-upgrade arrival even if the first new visit uses another gate.
        if (Valid(point, latest - 1)) seen.try_emplace(latest - 1, Position{unknown, unknown});
        seen.try_emplace(entrance, Position{unknown, unknown});
        latest = entrance + 1;
        captureSpawn = true;
    }
    bool captureSpawn = false;
    void RecordSpawn() {
        if (!captureSpawn || !gPlayState || !gPlayState->linkActorEntry) return;
        const int point = WorldPointForScene(gPlayState->sceneNum);
        const int entrance = gSaveContext.entranceIndex;
        if (!Valid(point, entrance) || arrivals[Index(point)] != entrance + 1) return;
        auto& seen = history[Slot(point)];
        auto it = seen.find(entrance);
        if (it == seen.end()) return;
        const auto& pos = gPlayState->linkActorEntry->pos;
        it->second = {pos.x, pos.z};
        captureSpawn = false;
    }
    // The pause map's area boxes (z_kaleido_map_PAL.c), with +Z south.
    // Use canonical axes in both worlds: mirroring reflects the source and
    // destination together. Raw scene coordinates are only locally comparable.
    static constexpr Position centers[] = {
        {7,0}, {35,-26}, {60,-28}, {64,-16}, {73,12}, {67,-2}, {-25,50},
        {99,-20}, {96,-31}, {-51,-10}, {58,6}, {-93,-29}, {-60,-27},
        {-78,-24}, {6,-28}, {10,-41}, {35,-44}, {40,-51}, {27,-47},
        {-1,-3}, {45,-28}, {10,-41}
    };
    static int Area(int scene) {
        if (scene >= SCENE_HYRULE_FIELD && scene <= SCENE_LON_LON_RANCH)
            return scene - SCENE_HYRULE_FIELD;
        if (scene == SCENE_OUTSIDE_GANONS_CASTLE) return 15;
        if (scene >= SCENE_MARKET_ENTRANCE_DAY && scene <= SCENE_MARKET_RUINS) return 14;
        return -1;
    }
    int Destination(int point) const {
        if (!Enabled() || point < 0 || point >= kWorldPoints) return -1;
        const int latest = arrivals[Index(point)] - 1;
        int best = Valid(point, latest) ? latest : -1;
        const auto& seen = history[Slot(point)];
        if (!gPlayState || seen.empty()) return best;
        const int origin = gPlayState->sceneNum;
        const int area = Area(origin) >= 0 ? Area(origin) : gSaveContext.worldMapArea;
        const auto* player = GET_PLAYER(gPlayState);
        int bestRank = -1;
        double bestScore = 0;
        for (const auto& [entry, pos] : seen) {
            if (!Valid(point, entry)) continue;
            const int scene = gEntranceTable[entry + (LINK_IS_CHILD ? 0 : 2)].scene;
            const int target = Area(scene);
            const auto* route = SohExtreme::EntranceEndpointById(entry);
            const int side = route ? Area(route->sourceScene) : -1;
            int rank = 0;
            double score = 0;
            if (origin == scene) {
                if (player && pos[0] != unknown) {
                    const double dx = pos[0] - player->actor.world.pos.x;
                    const double dz = pos[1] - player->actor.world.pos.z;
                    rank = 4;
                    score = -(dx * dx + dz * dz);
                } else rank = 3;
            } else if (area >= 0 && area < 22 && target >= 0) {
                // Prefer the connecting border, then the gate furthest toward
                // the source on the destination's map. Never follow a shuffle
                // in reverse or count an unvisited entrance as a candidate.
                rank = (route && (route->sourceScene == origin || (area != target && side == area))) ? 2 : 0;
                if (pos[0] != unknown) {
                    rank = rank ? 3 : 1;
                    score = double(centers[area][0] - centers[target][0]) * pos[0] +
                            double(centers[area][1] - centers[target][1]) * pos[1];
                }
            }
            if (rank > bestRank || (rank == bestRank && (score > bestScore ||
                (score == bestScore && entry == latest)))) {
                bestRank = rank;
                bestScore = score;
                best = entry;
            }
        }
        return best;
    }
    void Finish() {
        RecordSpawn();
        if (pending < 0 || !gPlayState || gPlayState->pauseCtx.state != 0) return;
        const int slot = pending;
        pending = -1;
        const int point = slot % kWorldPoints;
        const int dest = Destination(point);
        if (dest < 0 || Slot(point) != slot || gPlayState->transitionTrigger != TRANS_TRIGGER_OFF ||
            gPlayState->transitionMode != TRANS_MODE_OFF || gPlayState->gameOverCtx.state != GAMEOVER_INACTIVE) return;
        // Direct travel is not a door check, a warp song or a new entrance discovery.
        Archipelago_CancelEntranceTransition();
        gSaveContext.respawnFlag = 0;
        gSaveContext.nextCutsceneIndex = 0xFFEF;
        gPlayState->nextEntranceIndex = dest;
        gPlayState->transitionType = TRANS_TYPE_FADE_BLACK;
        gSaveContext.nextTransitionType = TRANS_TYPE_FADE_BLACK;
        gPlayState->transitionTrigger = TRANS_TRIGGER_START;
    }
};
MapVisits mapVisits;
}

extern "C" void Archipelago_MapVisitedPoints(uint8_t* points) {
    if (!mapVisits.Enabled()) return;
    for (int i = 0; i < kWorldPoints; ++i) {
        if (mapVisits.Destination(i) >= 0) points[i] = 2;
        else if (points[i] == 2) points[i] = 1;
    }
}
extern "C" int Archipelago_RequestMapWarp(int point) {
    if (Medallion_Run()) return -1;
    if (!mapVisits.Enabled()) return 0;
    if (!gPlayState || mapVisits.Destination(point) < 0 || gPlayState->transitionMode != TRANS_MODE_OFF ||
        gPlayState->transitionTrigger != TRANS_TRIGGER_OFF || gPlayState->gameOverCtx.state != GAMEOVER_INACTIVE)
        return -1;
    mapVisits.pending = mapVisits.Slot(point);
    return 1;
}
void ArchipelagoClient::LoadMapVisits(const std::string& data) {
    mapVisits = {};
    if (!currentSaveIsArchipelago || data.empty()) return;
    const auto values = nlohmann::json::parse(data, nullptr, false);
    if (!values.is_array()) return;
    const bool extended = values.size() == 2 && values[0].is_array() && values[1].is_array();
    const auto& latest = extended ? values[0] : values;
    if (latest.size() != mapVisits.arrivals.size()) return;
    for (size_t i = 0; i < latest.size(); ++i)
        if (latest[i].is_number_integer() && latest[i] > 0 && latest[i] <= ENTR_MAX)
            mapVisits.arrivals[i] = latest[i].get<int>();
    if (!extended) return;
    for (const auto& row : values[1]) {
        if (!row.is_array() || row.size() != 4 ||
            !std::all_of(row.begin(), row.end(), [](const auto& n) {
                return n.is_number_integer() && n >= -32768 && n <= MapVisits::unknown;
            })) continue;
        const int slot = row[0].get<int>(), entry = row[1].get<int>();
        if (slot < 0 || slot >= int(mapVisits.history.size()) || entry < 0 || entry > ENTR_MAX - 4) continue;
        mapVisits.history[slot][entry] = {row[2].get<int>(), row[3].get<int>()};
    }
}
