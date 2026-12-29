// Archipelago's installed OoT conversion tables describe changes against
// regular OoT. Keep scene assets immutable: pointers here live until the
// next scene load. No ROM or extracted MQ archive is created or required.
#include <array>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <nlohmann/json.hpp>

extern "C" bool Archipelago_DarkMQ(int scene);

namespace DarkLayout {
using Data = nlohmann::json;
static std::array<Data, 12> layouts;
static bool ready = false;
static bool Dungeon(int n) { return (n >= 0 && n <= 9) || n == 11; }

static std::array<int16_t, 8> Words(const std::string& row) {
    std::array<int16_t, 8> words{};
    std::istringstream in(row);
    for (auto& v : words) {
        unsigned w;
        if (!(in >> std::hex >> w) || w > 65535) throw std::runtime_error("Invalid actor data");
        v = static_cast<int16_t>(w);
    }
    return words;
}

struct Room {
    std::vector<ActorEntry> actors;
    std::vector<int16_t> objects;
};
struct Scene {
    std::vector<Room> rooms;
    std::vector<TransitionActorEntry> doors;
    std::vector<std::vector<Vec3s>> points;
    std::vector<Path> paths;
    CollisionHeader header{};
    std::vector<CollisionPoly> polys;
    std::vector<SurfaceType> surfaces;
    std::vector<CamData> cameras;

    void Read(const Data& d) {
        const auto& roomList = d.at("Rooms");
        if (roomList.empty() || roomList.size() > 64 || d.at("TActors").size() > 127)
            throw std::runtime_error("Invalid room count");
        rooms.resize(roomList.size());
        for (const auto& src : roomList) {
            auto& room = rooms.at(src.at("Id").get<unsigned>());
            if (src.at("Actors").size() > 255 || src.at("Objects").size() > 64)
                throw std::runtime_error("Invalid room list");
            for (const auto& row : src.at("Actors")) {
                auto v = Words(row.get<std::string>());
                if ((v[0] & 0xFFF) >= ACTOR_ID_MAX) throw std::runtime_error("Invalid actor id");
                room.actors.push_back({v[0], {v[1],v[2],v[3]}, {v[4],v[5],v[6]}, v[7]});
            }
            for (const auto& row : src.at("Objects")) {
                auto id = std::stoul(row.get<std::string>(), nullptr, 16);
                if (id >= OBJECT_ID_MAX) throw std::runtime_error("Invalid object id");
                room.objects.push_back(static_cast<int16_t>(id));
            }
        }
        for (const auto& row : d.at("TActors")) {
            auto v = Words(row.get<std::string>());
            TransitionActorEntry a{};
            for (int j=0; j<2; ++j) {
                a.sides[j].room = static_cast<int8_t>(v[j] >> 8);
                a.sides[j].effects = static_cast<int8_t>(v[j]);
                if (a.sides[j].room < -1 || a.sides[j].room >= static_cast<int>(rooms.size()))
                    throw std::runtime_error("Invalid destination");
            }
            a.id = v[2];
            if (a.id < 0 || a.id >= ACTOR_ID_MAX) throw std::runtime_error("Invalid transition id");
            a.pos = {v[3], v[4], v[5]};
            a.rotY = v[6];
            a.params = v[7];
            doors.push_back(a);
        }
        points.reserve(d.at("Paths").size());
        for (const auto& p : d.at("Paths")) {
            auto& line = points.emplace_back();
            for (const auto& v : p.at("Points"))
                line.push_back({v.at(0).get<s16>(), v.at(1).get<s16>(), v.at(2).get<s16>()});
            if (line.empty() || line.size() > 255) throw std::runtime_error("Invalid path");
            paths.push_back({static_cast<u8>(line.size()), line.data()});
        }
    }
    CollisionHeader* Collision(CollisionHeader* source, const Data& delta) {
        header = *source;
        polys.assign(source->polyList, source->polyList + source->numPolygons);
        size_t count = 0;
        for (const auto& p : polys) count = std::max(count, static_cast<size_t>(p.type)+1);
        surfaces.assign(source->surfaceTypeList, source->surfaceTypeList + count);
        for (const auto& v : delta.at("PolyTypes")) {
            const size_t id = v.at("Id").get<unsigned>();
            if (id > 4096) continue;
            if (id >= surfaces.size()) surfaces.resize(id+1);
            surfaces[id] = {{v.at("High").get<u32>(), v.at("Low").get<u32>()}};
        }
        for (const auto& v : delta.at("Polys")) {
            size_t id = v.at("Id").get<unsigned>(), type = v.at("Type").get<unsigned>();
            if (id >= polys.size() || type >= surfaces.size()) continue;
            auto& p = polys[id];
            p.type = static_cast<u16>(type);
            p.flags_vIA = (p.flags_vIA & 0x1FFF) | ((v.at("Flags").get<unsigned>() & 7) << 13);
        }
        header.polyList = polys.data();
        header.surfaceTypeList = surfaces.data();
        for (const auto& cam : delta.at("Cams")) {
            const auto data = cam.at("Data").get<unsigned>();
            const auto pos = cam.at("PositionIndex").get<int>();
            CamData c{};
            c.cameraSType = static_cast<u16>(data >> 16);
            if (pos >= 0 && static_cast<size_t>(pos) < source->cameraDataListLen && source->cameraDataList) {
                c.camPosData = source->cameraDataList[pos].camPosData;
                if (c.camPosData) c.numCameras = std::min(source->cameraDataList[pos].numCameras, static_cast<s16>(data));
            }
            cameras.push_back(c);
        }
        if (!cameras.empty()) {
            header.cameraDataList = cameras.data();
            header.cameraDataListLen = cameras.size();
        }
        return &header;
    }
};
static Scene current;
static int active = -1;
static Room* loading = nullptr;
static bool Load() {
    if (ready) return true;
    namespace fs = std::filesystem;
    std::vector<fs::path> paths = {"mqu.json", "lib/worlds/oot/data/mqu.json", "worlds/oot/data/mqu.json"};
    if (const auto* base = std::getenv("PROGRAMDATA"))
        paths.emplace_back(fs::path(base) / "Archipelago/lib/worlds/oot/data/mqu.json");
    if (const auto* base = std::getenv("HOME")) {
        paths.emplace_back(fs::path(base) / "Archipelago/lib/worlds/oot/data/mqu.json");
        paths.emplace_back(fs::path(base) / "Archipelago/worlds/oot/data/mqu.json");
    }
    if (const auto* path = std::getenv("SOH_MQU_JSON")) paths.insert(paths.begin(), path);
    for (const auto& path : paths) {
        std::ifstream in(path, std::ios::binary);
        if (!in) continue;
        try {
            auto root = Data::parse(in);
            std::array<Data, 12> parsed;
            for (auto& d : root) {
                const auto id = d.at("Id").get<int>();
                if (!Dungeon(id)) continue;
                Scene validation;
                validation.Read(d);
                const auto& col = d.at("ColDelta");
                for (const auto& v : col.at("Polys")) {
                    for (auto key : {"Id","Flags","Type"}) (void)v.at(key).get<int>();
                }
                for (const auto& v : col.at("PolyTypes")) {
                    for (auto key : {"Id","High","Low"}) (void)v.at(key).get<unsigned>();
                }
                for (const auto& v : col.at("Cams")) {
                    for (auto key : {"Data","PositionIndex"}) (void)v.at(key).get<int>();
                }
                parsed[id] = std::move(d);
            }
            for (int i=0; i<=11; ++i)
                if (Dungeon(i) && parsed[i].is_null()) throw std::runtime_error("Missing dungeon");
            layouts = std::move(parsed);
            SPDLOG_INFO("[Archipelago] Loaded Dark World layouts from {}", path.string());
            return ready = true;
        } catch (const std::exception& ex) {
            SPDLOG_WARN("[Archipelago] Invalid layout data {}: {}", path.string(), ex.what());
        }
    }
    return false;
}

static void Begin(int scene) {
    active = -1;
    current = {};
    loading = nullptr;
    if (!Dungeon(scene) || !Archipelago_DarkMQ(scene) || !Load()) return;
    current.Read(layouts[scene]);
    active = scene;
}
}
extern "C" bool Archipelago_QuestReady() { return DarkLayout::Load(); }
