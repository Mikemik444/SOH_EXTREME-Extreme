// The active world stays in SaveContext. Store just the inactive world's
// progression, never a second copy of Link's equipment or AP item cursor.
extern "C" void MegaSoul_SwapWorldReceipts(void);
extern "C" bool Archipelago_QuestReady();
static bool WantsDarkMQ() {
    return CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkWorldMasterQuest"), 0) != 0;
}
extern "C" void AudioOcarina_SetDarkMelodies(int enabled);
static RandomizerInf ScopedSoulFlag(int64_t apItemId);
extern "C" void Randomizer_DrawDarkWorldItem(PlayState*, GetItemEntry*);

namespace {
// Stable AP ids match DarkWorld.register_inventory. Reuse native flags so
// collision, actor spawning, interactions and HUD all see the active world.
constexpr int64_t kDarkInventory = 430000000;
static bool SeparateWorldInventory() {
    return CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkWorldInventory"), 0) != 0;
}
static RandomizerInf WorldSoulFlag(int64_t id) {
    if (id >= 195 && id <= 202) return static_cast<RandomizerInf>(RAND_INF_GOHMA_SOUL + id - 195);
    if (id >= 9501000 && id < 9503700) return ScopedSoulFlag(id);
    switch (id) {
        case 9500006: return RAND_INF_ENEMY_SOUL;
        case 9500007: return RAND_INF_NPC_SOUL;
        case 9500008: return RAND_INF_ANIMAL_SOUL;
        case 9500009: return RAND_INF_POT_SOUL;
        case 9500010: return RAND_INF_CRATE_SOUL;
        case 9500011: return RAND_INF_GRASS_SOUL;
        case 9500012: return RAND_INF_ROCK_SOUL;
        case 9500013: return RAND_INF_TREE_SOUL;
        case 9500014: return RAND_INF_BEEHIVE_SOUL;
        case 9500015: return RAND_INF_SIGN_SOUL;
        case 9500016: return RAND_INF_SKULLTULA_SOUL;
        case 9500017: return RAND_INF_BUSINESS_SCRUB_SOUL;
        case 9500095: return RAND_INF_DEATH_MOUNTAIN_CRATER_BEAN_SOUL;
        case 9500096: return RAND_INF_DEATH_MOUNTAIN_TRAIL_BEAN_SOUL;
        case 9500097: return RAND_INF_DESERT_COLOSSUS_BEAN_SOUL;
        case 9500098: return RAND_INF_GERUDO_VALLEY_BEAN_SOUL;
        case 9500099: return RAND_INF_GRAVEYARD_BEAN_SOUL;
        case 9500100: return RAND_INF_KOKIRI_FOREST_BEAN_SOUL;
        case 9500101: return RAND_INF_LAKE_HYLIA_BEAN_SOUL;
        case 9500102: return RAND_INF_LOST_WOODS_BRIDGE_BEAN_SOUL;
        case 9500103: return RAND_INF_LOST_WOODS_BEAN_SOUL;
        case 9500104: return RAND_INF_ZORAS_RIVER_BEAN_SOUL;
        case 9500111: return RAND_INF_ANIMAL_SOUL_COW;
        case 9500112: return RAND_INF_ANIMAL_SOUL_CUCCO;
        case 9500113: return RAND_INF_ANIMAL_SOUL_DOG;
        case 9500114: return RAND_INF_ANIMAL_SOUL_FISH;
        case 9500115: return RAND_INF_ANIMAL_SOUL_BUG;
        case 9500116: return RAND_INF_ANIMAL_SOUL_BUTTERFLY;
        case 9500117: return RAND_INF_ANIMAL_SOUL_FROG;
        case 9500118: return RAND_INF_ANIMAL_SOUL_HORSE;
        case 9500119: return RAND_INF_ENEMY_SOUL_STALFOS;
        case 9500120: return RAND_INF_ENEMY_SOUL_OCTOROK;
        case 9500121: return RAND_INF_ENEMY_SOUL_WALLMASTER;
        case 9500122: return RAND_INF_ENEMY_SOUL_DODONGO;
        case 9500123: return RAND_INF_ENEMY_SOUL_KEESE;
        case 9500124: return RAND_INF_ENEMY_SOUL_TEKTITE;
        case 9500125: return RAND_INF_ENEMY_SOUL_PEAHAT;
        case 9500126: return RAND_INF_ENEMY_SOUL_LIZALFOS_DINOLFOS;
        case 9500127: return RAND_INF_ENEMY_SOUL_GOHMA_LARVA;
        case 9500128: return RAND_INF_ENEMY_SOUL_SHABOM;
        case 9500129: return RAND_INF_ENEMY_SOUL_BABY_DODONGO;
        case 9500130: return RAND_INF_ENEMY_SOUL_BIRI_BARI;
        case 9500131: return RAND_INF_ENEMY_SOUL_TAILPASARAN;
        case 9500132: return RAND_INF_ENEMY_SOUL_TORCH_SLUG;
        case 9500133: return RAND_INF_ENEMY_SOUL_MOBLIN;
        case 9500134: return RAND_INF_ENEMY_SOUL_ARMOS;
        case 9500135: return RAND_INF_ENEMY_SOUL_DEKU_BABA;
        case 9500136: return RAND_INF_ENEMY_SOUL_DEKU_SCRUB;
        case 9500137: return RAND_INF_ENEMY_SOUL_BUBBLE;
        case 9500138: return RAND_INF_ENEMY_SOUL_BEAMOS;
        case 9500139: return RAND_INF_ENEMY_SOUL_FLOORMASTER;
        case 9500140: return RAND_INF_ENEMY_SOUL_REDEAD_GIBDO;
        case 9500141: return RAND_INF_ENEMY_SOUL_FLARE_DANCER;
        case 9500142: return RAND_INF_ENEMY_SOUL_DEAD_HAND;
        case 9500143: return RAND_INF_ENEMY_SOUL_SHELL_BLADE;
        case 9500144: return RAND_INF_ENEMY_SOUL_LIKE_LIKE;
        case 9500145: return RAND_INF_ENEMY_SOUL_SPIKE;
        case 9500146: return RAND_INF_ENEMY_SOUL_ANUBIS;
        case 9500147: return RAND_INF_ENEMY_SOUL_IRON_KNUCKLE;
        case 9500148: return RAND_INF_ENEMY_SOUL_SKULL_KID;
        case 9500149: return RAND_INF_ENEMY_SOUL_FLYING_POT;
        case 9500150: return RAND_INF_ENEMY_SOUL_FREEZARD;
        case 9500151: return RAND_INF_ENEMY_SOUL_STINGER;
        case 9500152: return RAND_INF_ENEMY_SOUL_WOLFOS;
        case 9500153: return RAND_INF_ENEMY_SOUL_GUAY;
        case 9500154: return RAND_INF_ENEMY_SOUL_JABU_TENTACLE;
        case 9500155: return RAND_INF_ENEMY_SOUL_DARK_LINK;
        case 9500156: return RAND_INF_ENEMY_SOUL_DOOR_TRAP;
        case 9500157: return RAND_INF_ENEMY_SOUL_FLYING_FLOOR_TILE;
        case 9500158: return RAND_INF_ENEMY_SOUL_GERUDO_THIEF;
        case 9500159: return RAND_INF_ENEMY_SOUL_POE_SISTER;
        case 9500182: return RAND_INF_ENEMY_SOUL_POE;
        case 9500183: return RAND_INF_ENEMY_SOUL_LEEVER;
        case 9500184: return RAND_INF_ENEMY_SOUL_STALCHILD;
        case 9500185: return RAND_INF_ENEMY_SOUL_BIG_OCTO;
        case 9500450: return RAND_INF_BUSH_SOUL;
        case 9500451: return RAND_INF_BOULDER_SOUL;
        case 9500453: return RAND_INF_SILVER_BOULDER_SOUL;
        case 9500454: return RAND_INF_GOLDEN_BOULDER_SOUL;
        case 9500455: return RAND_INF_RED_BOULDER_SOUL;
        default: return RAND_INF_MAX;
    }
}
static const auto& WorldSoulCatalog() {
    // Same ascending base-id order as the APWorld's per-slot enable masks.
    static const auto catalog = [] {
        std::vector<std::pair<int64_t, RandomizerInf>> result;
        for (int64_t id = 195; id <= 202; ++id) result.emplace_back(id, WorldSoulFlag(id));
        for (int64_t id = 9500006; id < 9503700; ++id) {
            auto flag = WorldSoulFlag(id);
            if (flag != RAND_INF_MAX) result.emplace_back(id, flag);
        }
        return result;
    }();
    return catalog;
}
// The first twenty AP groups have the same order as RandomizerGet.
// The final two MQ castle groups never occur in either layout.
constexpr int64_t kSilverFirst = 9500160;
constexpr int kSilverGroups = 20;
static_assert(RG_SPIRIT_MQ_SILVER_BIG_WALL - RG_SHADOW_SILVER_BLADES + 1 == kSilverGroups);
static int DarkSilverMode() {
    return CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkSilverProgress"), 0);
}
static int8_t& ActiveSilver(int i) {
    return *Randomizer::SilverFieldFromSaveContext(&gSaveContext,
        static_cast<RandomizerGet>(RG_SHADOW_SILVER_BLADES + i));
}
static bool WorldReceipt(int64_t id) {
    if (id >= kSilverFirst && id < kSilverFirst + kSilverGroups) return DarkSilverMode() != 0;
    return (id >= 66 && id <= 97) || (id >= 127 && id <= 132) ||
           (id >= 9500300 && id <= 9500311) || WorldSoulFlag(id) != RAND_INF_MAX;
}
static bool DarkInventoryItem(int64_t id) {
    return id >= kDarkInventory && WorldReceipt(id - kDarkInventory);
}

constexpr int64_t kDarkOffset = 200'000'000;
bool NormalWorldScene(int scene) {
    switch (scene) {
        case SCENE_TEMPLE_OF_TIME:
        case SCENE_GANONS_TOWER:
        case SCENE_GANONS_TOWER_COLLAPSE_INTERIOR:
        case SCENE_INSIDE_GANONS_CASTLE_COLLAPSE:
        case SCENE_GANONDORF_BOSS:
        case SCENE_GANONS_TOWER_COLLAPSE_EXTERIOR:
        case SCENE_GANON_BOSS: return true;
        default: return false;
    }
}

static bool SeparateCastleProgress() {
    return CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkCastleProgress"), 0) != 0;
}

static bool DualKeyScene(int scene) {
    return (scene >= 3 && scene <= 8) || scene == 11;
}
// Only the six medallions and twelve learned songs are local to a world.
constexpr uint32_t kWorldQuestMask = (1u << QUEST_KOKIRI_EMERALD) - 1;
static_assert(QUEST_KOKIRI_EMERALD == 18);
struct WorldProgress {
    uint32_t quest = 0;
    decltype(gSaveContext.sceneFlags) scenes{};
    decltype(gSaveContext.gsFlags) spiders{};
    decltype(gSaveContext.eventChkInf) events{};
    decltype(gSaveContext.itemGetInf) rewards{};
    decltype(gSaveContext.infTable) info{};
    decltype(gSaveContext.highScores) scores{};
    decltype(gSaveContext.ship.randomizerInf) checks{};
    decltype(gSaveContext.inventory.dungeonKeys) keys{};
    // Existing save byte per dungeon: bit 0 boss key, 1 compass, 2 map.
    uint8_t dungeonBits[12]{};
    int8_t silvers[kSilverGroups]{};
    decltype(gSaveContext.ship.stats.dungeonKeys) totals{};
    FaroresWindData wind{}, backupWind{};
    decltype(mapVisits.arrivals) visits{};

    void Capture() {
        quest = gSaveContext.inventory.questItems & kWorldQuestMask;
        std::copy_n(gSaveContext.sceneFlags, std::size(scenes), scenes);
        std::copy_n(gSaveContext.gsFlags, std::size(spiders), spiders);
        std::copy_n(gSaveContext.eventChkInf, std::size(events), events);
        std::copy_n(gSaveContext.itemGetInf, std::size(rewards), rewards);
        std::copy_n(gSaveContext.infTable, std::size(info), info);
        std::copy_n(gSaveContext.highScores, std::size(scores), scores);
        std::copy_n(gSaveContext.ship.randomizerInf, std::size(checks), checks);
        std::copy_n(gSaveContext.inventory.dungeonKeys, std::size(keys), keys);
        for (int i=0; i<12; ++i) dungeonBits[i] = gSaveContext.inventory.dungeonItems[i] & 7;
        std::copy_n(gSaveContext.ship.stats.dungeonKeys, std::size(totals), totals);
        wind = gSaveContext.fw;
        backupWind = gSaveContext.ship.backupFW;
        visits = mapVisits.arrivals;
        if (DarkSilverMode())
            for (int i = 0; i < kSilverGroups; ++i) silvers[i] = ActiveSilver(i);
    }
    void Restore() const {
        std::copy_n(scenes, std::size(scenes), gSaveContext.sceneFlags);
        std::copy_n(spiders, std::size(spiders), gSaveContext.gsFlags);
        std::copy_n(events, std::size(events), gSaveContext.eventChkInf);
        std::copy_n(rewards, std::size(rewards), gSaveContext.itemGetInf);
        std::copy_n(info, std::size(info), gSaveContext.infTable);
        std::copy_n(scores, std::size(scores), gSaveContext.highScores);
        if (SeparateWorldInventory()) {
            gSaveContext.inventory.questItems = (gSaveContext.inventory.questItems & ~kWorldQuestMask) | quest;
            for (int note = 0; note < 74; ++note) {
                const int flag = RAND_INF_SONG_NOTE_0 + note;
                const auto bit = 1U << (flag & 15);
                auto& active = gSaveContext.ship.randomizerInf[flag >> 4];
                active = (active & ~bit) | (checks[flag >> 4] & bit);
            }
            for (const auto& [id, flag] : WorldSoulCatalog()) {
                const auto word = flag >> 4;
                const auto bit = 1U << (flag & 15);
                auto& active = gSaveContext.ship.randomizerInf[word];
                active = (active & ~bit) | (checks[word] & bit);
            }
            for (int i = 0; i < 10; ++i) {
                auto& bits = gSaveContext.inventory.dungeonItems[i];
                bits = (bits & ~6U) | (dungeonBits[i] & 6);
            }
        }
        // Physical collection sites are independent even in legacy saves.
        for (const auto& loc : Rando::StaticData::GetLocationTable()) {
            const auto check = loc.GetCollectionCheck();
            if (check.type != SPOILER_CHK_RANDOMIZER_INF || check.flag >= RAND_INF_MAX) continue;
            const auto word = check.flag >> 4;
            const auto bit = 1U << (check.flag & 15);
            auto& flags = gSaveContext.ship.randomizerInf[word];
            flags = (flags & ~bit) | (checks[word] & bit);
        }
        for (int i=0; i<12; ++i) {
            if (!DualKeyScene(i)) continue;
            gSaveContext.inventory.dungeonKeys[i] = keys[i];
            gSaveContext.ship.stats.dungeonKeys[i] = totals[i];
            auto& equipment = gSaveContext.inventory.dungeonItems[i];
            equipment = (equipment & ~1U) | (dungeonBits[i] & 1);
        }
        gSaveContext.fw = wind;
        gSaveContext.ship.backupFW = backupWind;
        mapVisits.arrivals = visits;
        if (DarkSilverMode())
            for (int i = 0; i < kSilverGroups; ++i) ActiveSilver(i) = silvers[i];
        mapVisits.pending = -1;
    }

    // Serialize fixed-width save fields individually, excluding struct padding
    // and any pointers. A malformed field never gets installed into live state.
    template <class T> static std::string Pack(const T& field) {
        static constexpr char hex[] = "0123456789abcdef";
        const auto* bytes = reinterpret_cast<const unsigned char*>(&field);
        std::string out;
        out.reserve(2 * sizeof(field));
        for (size_t i = 0; i < sizeof(field); ++i) {
            out += hex[bytes[i] >> 4];
            out += hex[bytes[i] & 15];
        }
        return out;
    }
    template <class T> static bool Unpack(const nlohmann::json& field, T& value) {
        if (!field.is_string()) return false;
        const auto& s = field.get_ref<const std::string&>();
        if (s.size() != sizeof(value) * 2) return false;
        auto digit = [](char c) { return c >= '0' && c <= '9' ? c - '0' :
                                        c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1; };
        auto* bytes = reinterpret_cast<unsigned char*>(&value);
        for (size_t i = 0; i < sizeof(value); ++i) {
            const int a = digit(s[2*i]), b = digit(s[2*i + 1]);
            if (a < 0 || b < 0) return false;
            bytes[i] = static_cast<unsigned char>((a << 4) | b);
        }
        return true;
    }
};

// Resolve an age spawn once, using the same verified arrival as a savewarp.
// A world transfer is never an entrance check. Keep the departing entrance
// intact until Play_Destroy commits that scene.
static void TravelToWorldSpawn(bool destinationDark) {
    Archipelago_CancelPendingEntranceSpawn();
    Archipelago_EntranceCancelDungeonReturn();
    Archipelago_CancelEntranceTransition();
    int destination = LINK_IS_CHILD ? ENTR_LINKS_HOUSE_CHILD_SPAWN : ENTR_TEMPLE_OF_TIME_WARP_PAD;
    const int previous = gSaveContext.entranceIndex;
    if (Archipelago_EntranceShuffleActive() && Archipelago_EntranceSavewarp()) {
        destination = gSaveContext.entranceIndex;
        gSaveContext.entranceIndex = previous;
    }
    // The interior forces Light World. Use its outside landing for the
    // default adult spawn (or a shuffled spawn into a Light-only scene).
    if (destinationDark && (destination == ENTR_HYRULE_FIELD_10 ||
        (destination >= 0 && destination <= ENTR_MAX - 4 &&
         NormalWorldScene(gEntranceTable[destination + (LINK_IS_CHILD ? 0 : 2)].scene)))) {
        Archipelago_CancelEntranceTransition();
        destination = ENTR_TEMPLE_OF_TIME_EXTERIOR_DAY_OUTSIDE_TEMPLE;
    }
    gSaveContext.respawnFlag = 0;
    gSaveContext.cutsceneIndex = 0;
    gSaveContext.nextCutsceneIndex = 0xFFEF;
    gSaveContext.cutsceneTrigger = 0;
    gPlayState->nextEntranceIndex = destination;
    gPlayState->transitionType = TRANS_TYPE_FADE_BLACK;
    gSaveContext.nextTransitionType = TRANS_TYPE_FADE_BLACK;
    gPlayState->transitionTrigger = TRANS_TRIGGER_START;
}

// The AP receipt is shared. EVENTCHKINF_OBTAINED_RUTOS_LETTER belongs to
// the Lake Hylia pickup, so never use or set it to represent ownership here.
struct RutoLetter {
    uint8_t slot = ITEM_NONE;
    uint8_t contents = ITEM_NONE;

    static void SetBottle(int index, uint8_t item, PlayState* play) {
        gSaveContext.inventory.items[index] = item;
        for (auto* equips : {&gSaveContext.equips, &gSaveContext.childEquips, &gSaveContext.adultEquips}) {
            for (size_t i = 0; i < std::size(equips->cButtonSlots); ++i) {
                if (equips->cButtonSlots[i] != index) continue;
                equips->buttonItems[i+1] = item;
                if (play && equips == &gSaveContext.equips) Interface_LoadItemIcon1(play, static_cast<uint16_t>(i+1));
            }
        }
    }

    // On scene setup the interface loads its own icons. King Zora's normal
    // and skipped cutscenes set the moved flag after emptying the bottle.
    void Sync(PlayState* play = nullptr) {
        const auto& items = gSaveContext.inventory.items;
        const bool delivered = GET_EVENTCHKINF(EVENTCHKINF_KING_ZORA_MOVED);
        if (delivered && slot != ITEM_NONE) {
            if (items[slot] != ITEM_BOTTLE && items[slot] != ITEM_LETTER_RUTO) return;
            SetBottle(slot, contents, play);
            *this = {};
            return;
        }
        int empty = -1, full = -1;
        for (int i = SLOT_BOTTLE_1; i <= SLOT_BOTTLE_4; ++i) {
            if (items[i] == ITEM_LETTER_RUTO) {
                if (delivered) SetBottle(i, ITEM_BOTTLE, play);
                return;
            }
            if (items[i] == ITEM_BOTTLE) {
                // Inventory_ReplaceItem refreshes only the first live button.
                // A stored age loadout can still point at the old letter.
                if (play && delivered) SetBottle(i, ITEM_BOTTLE, play);
                if (empty < 0) empty = i;
            }
            if (items[i] > ITEM_BOTTLE && items[i] <= ITEM_POE) full = i;
        }
        if (delivered || !Flags_GetRandomizerInf(RAND_INF_OBTAINED_RUTOS_LETTER)) return;
        if (empty >= 0) {
            SetBottle(empty, ITEM_LETTER_RUTO, play);
        } else if (full >= 0 && slot == ITEM_NONE) {
            // Never add a bottle or discard the player's fish, potion, etc.
            slot = full;
            contents = items[full];
            SetBottle(slot, ITEM_LETTER_RUTO, play);
        }
    }
};

struct DarkWorldState {
    RutoLetter letter{};
    WorldProgress other{};
    bool initialized = false, dark = false, requested = false, transferring = false;
    bool Enabled() const {
        return ArchipelagoClient::GetInstance().IsCurrentSaveArchipelago() &&
               CVarGetInteger(CVAR_RANDOMIZER_SETTING("AddDarkWorld"), 0) != 0;
    }
    void Initialize() {
        *this = {};
        if (!Enabled()) return;
        // Called only at new-file creation, before ReceivedItems or gameplay.
        // Both worlds need the same seed defaults (open gates, skipped scenes).
        // Never initialize the other world from a live or reconnected save.
        other.Capture();
        std::fill_n(other.silvers, kSilverGroups, 0);
        if (SeparateWorldInventory()) {
            other.quest = 0;
            for (int note = 0; note < 74; ++note) {
                const int flag = RAND_INF_SONG_NOTE_0 + note;
                other.checks[flag >> 4] &= ~(1U << (flag & 15));
            }
            // A starting normal soul must never seed the inactive snapshot.
            for (const auto& [id, flag] : WorldSoulCatalog())
                other.checks[flag >> 4] &= ~(1U << (flag & 15));
            for (int i = 0; i < 10; ++i) {
                other.dungeonBits[i] = CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkStartCharts"), 0) ? 6 : 0;
            }
        }
        // Start with no castle receipts. Legacy seeds mirror totals on entry.
        other.keys[SCENE_INSIDE_GANONS_CASTLE] = -1;
        other.totals[SCENE_INSIDE_GANONS_CASTLE] = 0;
        for (int i=0; i<12; ++i) {
            if (!DualKeyScene(i)) continue;
            other.keys[i] = -1;
            other.totals[i] = 0;
            other.dungeonBits[i] &= ~1U;
        }
        initialized = true;
    }
    std::string Save() const {
        if (!initialized) return {};
        using P = WorldProgress;
        auto data = nlohmann::json::array({2, dark, P::Pack(other.scenes), P::Pack(other.spiders),
            P::Pack(other.events), P::Pack(other.rewards), P::Pack(other.info), P::Pack(other.scores),
            P::Pack(other.checks), P::Pack(other.keys), P::Pack(other.totals), P::Pack(other.wind),
            P::Pack(other.backupWind), P::Pack(other.visits), P::Pack(other.dungeonBits), other.quest});
        if (letter.slot != ITEM_NONE) {
            data[0] = 3;
            data.push_back(letter.slot);
            data.push_back(letter.contents);
        }
        if (DarkSilverMode()) {
            data[0] = letter.slot == ITEM_NONE ? 4 : 5;
            data.push_back(P::Pack(other.silvers));
        }
        return data.dump();
    }
    void Load(const std::string& data) {
        *this = {};
        if (data.empty() || !Enabled()) return;
        auto j = nlohmann::json::parse(data, nullptr, false);
        using P = WorldProgress;
        if (j.is_array() && ((j.size() == 17 && j[0] == 4) || (j.size() == 19 && j[0] == 5))) {
            if (!P::Unpack(j.back(), other.silvers)) {
                SPDLOG_ERROR("[Archipelago] Invalid Dark World silver counters.");
                return;
            }
            j.erase(j.size() - 1);
            j[0] = j.size() == 16 ? 2 : 3;
        }
        const bool old = j.is_array() && j.size() == 15 && j[0] == 1;
        const bool holding = j.is_array() && j.size() == 18 && j[0] == 3 &&
            j[16].is_number_unsigned() && j[16] >= int(SLOT_BOTTLE_1) && j[16] <= int(SLOT_BOTTLE_4) &&
            j[17].is_number_unsigned() && j[17] > int(ITEM_BOTTLE) && j[17] <= int(ITEM_POE) &&
            j[17] != int(ITEM_LETTER_RUTO);
        const bool current = (holding || (j.is_array() && j.size() == 16 && j[0] == 2)) &&
                             j[15].is_number_unsigned() && j[15] <= kWorldQuestMask;
        if ((!old && !current) || !j[1].is_boolean() ||
            !P::Unpack(j[2], other.scenes) || !P::Unpack(j[3], other.spiders) ||
            !P::Unpack(j[4], other.events) || !P::Unpack(j[5], other.rewards) ||
            !P::Unpack(j[6], other.info) || !P::Unpack(j[7], other.scores) ||
            !P::Unpack(j[8], other.checks) || !P::Unpack(j[9], other.keys) ||
            !P::Unpack(j[10], other.totals) || !P::Unpack(j[11], other.wind) ||
            !P::Unpack(j[12], other.backupWind) || !P::Unpack(j[13], other.visits) || !P::Unpack(j[14], other.dungeonBits)) {
            SPDLOG_ERROR("[Archipelago] Invalid Dark World save section. World travel disabled for this load.");
            return;
        }
        if (current) other.quest = j[15].get<uint32_t>();
        if (holding) letter = {j[16].get<uint8_t>(), j[17].get<uint8_t>()};
        dark = j[1].get<bool>();
        initialized = true;
    }
    bool CanSwitch() const {
        if (!initialized || !Enabled() || !gPlayState || (!dark && !CHECK_QUEST_ITEM(QUEST_MEDALLION_LIGHT)) ||
            !ArchipelagoClient::GetInstance().IsGameplaySessionActive() ||
            gPlayState->transitionTrigger != TRANS_TRIGGER_OFF || gPlayState->transitionMode != TRANS_MODE_OFF ||
            gPlayState->gameOverCtx.state != GAMEOVER_INACTIVE ||
            (NormalWorldScene(gPlayState->sceneNum) && gPlayState->sceneNum != SCENE_TEMPLE_OF_TIME))
            return false;
        return dark || !WantsDarkMQ() || Archipelago_QuestReady();
    }
    void Finish() {
        if (!requested || !gPlayState || gPlayState->pauseCtx.state != 0) return;
        requested = false;
        if (!CanSwitch()) return;
        transferring = true;
        TravelToWorldSpawn(!dark);
    }
    void Enter(int scene) {
        const bool toggle = transferring;
        transferring = requested = false;
        if (!initialized || !Enabled()) return;
        const bool destination = NormalWorldScene(scene) ? false : (dark != toggle);
        if (dark == destination) return;
        // Play_Destroy has committed the old scene. Exchange progress before
        // the destination reads chest, door, room-clear or actor flags.
        WorldProgress leaving;
        leaving.Capture();
        other.Restore();
        // The castle is scene 13, outside the fixed 12-byte dungeonBits
        // array. Its final boss key belongs to the Light World tower only.
        constexpr int castle = SCENE_INSIDE_GANONS_CASTLE;
        if (SeparateCastleProgress()) {
            gSaveContext.inventory.dungeonKeys[castle] = other.keys[castle];
            gSaveContext.ship.stats.dungeonKeys[castle] = other.totals[castle];
        } else {
            // Older servers placed a single key pool. Doors still stay local.
            const int gained = std::max(0, int(leaving.totals[castle]) - int(other.totals[castle]));
            gSaveContext.inventory.dungeonKeys[castle] = gained
                ? std::min(127, std::max(0, int(other.keys[castle])) + gained)
                : other.keys[castle];
        }
        other = leaving;
        dark = destination;
        MegaSoul_SwapWorldReceipts();
    }
};
DarkWorldState darkWorld;

// The same transaction serves live arrivals and save reconstruction.
static void GrantWorldReceipt(int64_t base, bool dark) {
    const bool active = darkWorld.dark == dark;
    if (base >= kSilverFirst && base < kSilverFirst + kSilverGroups && DarkSilverMode()) {
        const int i = static_cast<int>(base - kSilverFirst);
        auto& count = active ? ActiveSilver(i) : darkWorld.other.silvers[i];
        const bool wallet = DarkSilverMode() == 2;
        // Match native wallet grants, even when the receiving dungeon is
        // inactive and ResourceMgr is currently using the opposite layout.
        count = wallet ? 10 : std::min(127, int(count) + 1);
        int total = 5;
        if (dark && WantsDarkMQ()) {
            if (i == 2 || i == 17) total = 10;
            if (i == 10) total = 6;
            if (i == 11) total = 3;
        }
        Rupees_ChangeBy(wallet ? 5 * total : 5);
        return;
    }
    if (base >= 78 && base <= 97) {
        const int scene = (base - 78) % 10;
        const unsigned bit = base < 88 ? 4 : 2;
        if (active) gSaveContext.inventory.dungeonItems[scene] |= bit;
        else darkWorld.other.dungeonBits[scene] |= bit;
        return;
    }
    if ((base >= 66 && base <= 77) || (base >= 127 && base <= 132) ||
        (base >= 9500300 && base <= 9500311)) {
        // AP song order starts with the six ordinary songs, quest bits with warps.
        static constexpr int songs[] = { QUEST_SONG_LULLABY, QUEST_SONG_EPONA, QUEST_SONG_SARIA,
            QUEST_SONG_SUN, QUEST_SONG_TIME, QUEST_SONG_STORMS, QUEST_SONG_MINUET, QUEST_SONG_BOLERO,
            QUEST_SONG_SERENADE, QUEST_SONG_REQUIEM, QUEST_SONG_NOCTURNE, QUEST_SONG_PRELUDE };
        int quest;
        if (base >= 9500300) {
            constexpr int lengths[] = {6,6,6,6,6,6,6,8,5,6,7,6};
            const int song = static_cast<int>(base - 9500300);
            int first = RAND_INF_SONG_NOTE_0;
            for (int i = 0; i < song; ++i) first += lengths[i];
            for (int i = 0; i < lengths[song]; ++i) {
                const int flag = first + i;
                const unsigned bit = 1U << (flag & 15);
                auto& flags = active ? gSaveContext.ship.randomizerInf[flag >> 4] : darkWorld.other.checks[flag >> 4];
                if (flags & bit) continue;
                flags |= bit;
                if (i + 1 != lengths[song]) return;
                break;
            }
            quest = songs[song];
        } else if (base >= 127) {
            quest = QUEST_MEDALLION_FOREST + static_cast<int>(base - 127);
        } else {
            quest = songs[base - 66];
        }
        if (active) gSaveContext.inventory.questItems |= 1U << quest;
        else darkWorld.other.quest |= 1U << quest;
        return;
    }
    const auto flag = WorldSoulFlag(base);
    if (flag == RAND_INF_MAX) return;
    if (active) Flags_SetRandomizerInf(flag);
    else darkWorld.other.checks[flag >> 4] |= 1U << (flag & 15);
}
}

// Event flags are indexed in the AP RequiredTrialMask order, not orb actor order.
// The active save and the inactive snapshot must EACH satisfy the full mask.
extern "C" int Archipelago_CastleBarrierState(void) {
    if (!darkWorld.initialized || !darkWorld.Enabled()) return -1;
    const int required = CVarGetInteger(CVAR_RANDOMIZER_SETTING("RequiredTrialMask"), -1);
    if (required < 0 || required > 63) return -1;
    constexpr int events[] = {
        EVENTCHKINF_COMPLETED_FOREST_TRIAL, EVENTCHKINF_COMPLETED_FIRE_TRIAL,
        EVENTCHKINF_COMPLETED_WATER_TRIAL, EVENTCHKINF_COMPLETED_SHADOW_TRIAL,
        EVENTCHKINF_COMPLETED_SPIRIT_TRIAL, EVENTCHKINF_COMPLETED_LIGHT_TRIAL
    };
    for (int i = 0; i < 6; ++i) {
        if (!(required & (1 << i))) continue;
        const int word = events[i] >> 4;
        const int bit = 1 << (events[i] & 15);
        if (!(gSaveContext.eventChkInf[word] & darkWorld.other.events[word] & bit)) return 0;
    }
    return 1;
}

static constexpr int64_t kDarkKeys = 410000000;
static constexpr int64_t kDarkSwitches = 420000000;
static constexpr int64_t kMirrorFlags = 400000000;
static bool IsDarkKey(int64_t item) {
    return item == kDarkKeys + SCENE_INSIDE_GANONS_CASTLE ||
           (item >= kDarkKeys && item < kDarkKeys+12 && DualKeyScene(static_cast<int>(item-kDarkKeys))) ||
           (item >= kDarkKeys+103 && item <= kDarkKeys+107);
}
static const char* DarkDungeonName(int scene) {
    static constexpr const char* names[] = { "Deku Tree", "Dodongo's Cavern", "Jabu Jabu's Belly",
        "Forest Temple", "Fire Temple", "Water Temple", "Spirit Temple", "Shadow Temple",
        "Bottom of the Well", "Ice Cavern", "Tower", "Gerudo Training Ground" };
    if (scene == SCENE_INSIDE_GANONS_CASTLE) return "Ganon's Castle";
    return scene >= 0 && scene <= 11 ? names[scene] : "Dungeon";
}
static bool GiveWorldKey(bool targetDark, int scene, bool boss, int ring=0) {
    const bool castleKey = !boss && scene == SCENE_INSIDE_GANONS_CASTLE && SeparateCastleProgress();
    if (!darkWorld.initialized || !darkWorld.Enabled() || (!DualKeyScene(scene) && !castleKey)) return false;
    const bool active = darkWorld.dark == targetDark;
    if (boss) {
        if (active) gSaveContext.inventory.dungeonItems[scene] |= 1;
        else darkWorld.other.dungeonBits[scene] |= 1;
        return true;
    }
    auto& count = active ? gSaveContext.inventory.dungeonKeys[scene] : darkWorld.other.keys[scene];
    auto& total = active ? gSaveContext.ship.stats.dungeonKeys[scene] : darkWorld.other.totals[scene];
    if (ring > 0) {
        count = ring;
        total = ring;
    } else {
        count = std::min(127, std::max(0, static_cast<int>(count))+1);
        total = std::min(255, static_cast<int>(total)+1);
    }
    return true;
}
extern "C" bool Archipelago_RouteNormalKey(int scene, int kind) {
    if (!Archipelago_InDarkWorld()) return false;
    if (scene == SCENE_INSIDE_GANONS_CASTLE)
        return GiveWorldKey(false, scene, kind == 2, kind == 1 ? 2 : 0);
    if (!DualKeyScene(scene)) return false;
    static constexpr int ringSizes[] = {0,0,0,5,8,6,5,5,3,0,0,9};
    return GiveWorldKey(false, scene, kind==2, kind==1 ? ringSizes[scene] : 0);
}

extern "C" bool Archipelago_InDarkWorld(void) {
    return darkWorld.dark && darkWorld.Enabled();
}
extern "C" bool Archipelago_DarkMQ(int scene) {
    return ((scene >= 0 && scene <= SCENE_ICE_CAVERN) || scene == SCENE_GERUDO_TRAINING_GROUND) &&
           Archipelago_InDarkWorld() && WantsDarkMQ() && Archipelago_QuestReady();
}
extern "C" bool Archipelago_DarkDataMissing() {
    return darkWorld.initialized && darkWorld.Enabled() && WantsDarkMQ() && !Archipelago_QuestReady();
}
extern "C" bool Archipelago_HasDarkWorld(void) {
    return darkWorld.initialized && darkWorld.Enabled();
}
extern "C" bool Archipelago_CanEnterDarkWorld(void) {
    return !darkWorld.dark && !darkWorld.requested && !darkWorld.transferring && darkWorld.CanSwitch();
}
extern "C" int Archipelago_RequestDarkWorld(void) {
    if (Medallion_Run()) return -1;
    if (!darkWorld.Enabled()) return 0;
    if (!darkWorld.CanSwitch()) return -1;
    darkWorld.requested = true;
    return 1;
}
extern "C" void Archipelago_EnterWorldScene(int scene) {
    darkWorld.Enter(scene);
    // Also repair a pre-fix save already in the world awaiting the letter.
    if (darkWorld.initialized && darkWorld.Enabled()) darkWorld.letter.Sync();
    Medal::Enter(scene);
    AudioOcarina_SetDarkMelodies(Archipelago_InDarkWorld() && SeparateWorldInventory());
}
void ArchipelagoClient::LoadDarkWorld(const std::string& data) {
    Medal::Load(data);
    AudioOcarina_SetDarkMelodies(Archipelago_InDarkWorld() && SeparateWorldInventory());
}
int64_t ArchipelagoClient::WorldLocation(int64_t id) const {
    if (currentSaveIsArchipelago && id > 0 && id < kDarkOffset && Medallion_Run()) {
        if (id >= 13100001 && id <= 13100005) return id; // shared deaths
        const auto exact = id + Medal::Offset(Medallion_Run());
        return activeLocations.contains(exact) ? exact : -1;
    }
    if (id <= 0 || id >= kDarkOffset || !darkWorld.dark || !currentSaveIsArchipelago) return id;
    // Death milestones are the only intentionally global locations. A
    // pruned age, layout or overworld slot cannot claim a Light World item.
    if (id >= 13100001 && id <= 13100005) return id;
    return activeLocations.contains(id + kDarkOffset) ? id + kDarkOffset : -1;
}
