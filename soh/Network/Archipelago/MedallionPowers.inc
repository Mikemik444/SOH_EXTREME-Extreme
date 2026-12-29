// Included by ArchipelagoClient.cpp next to the existing world and map state.
extern "C" void MegaSoul_SwapRunReceipts(std::string* journal);
namespace Medal {
constexpr int Entrances[] = { ENTR_FOREST_TEMPLE_ENTRANCE, ENTR_FIRE_TEMPLE_ENTRANCE,
    ENTR_WATER_TEMPLE_ENTRANCE, ENTR_SHADOW_TEMPLE_ENTRANCE, ENTR_SPIRIT_TEMPLE_ENTRANCE };
constexpr int BossEntrances[] = { ENTR_FOREST_TEMPLE_BOSS_ENTRANCE, ENTR_FIRE_TEMPLE_BOSS_ENTRANCE,
    ENTR_WATER_TEMPLE_BOSS_ENTRANCE, ENTR_SHADOW_TEMPLE_BOSS_ENTRANCE, ENTR_SPIRIT_TEMPLE_BOSS_ENTRANCE };

// Only the ten dungeon and boss scenes change places. Items, AP receipts,
// rupees, health and the medallions must never be rolled back with a run.
struct Bank {
    std::remove_reference_t<decltype(gSaveContext.sceneFlags[0])> scenes[10]{};
    decltype(gSaveContext.ship.randomizerInf) physical{};
    decltype(gSaveContext.gsFlags) spiders{};
    int8_t keys[5]{};
    uint8_t total[5]{};
    FaroresWindData wind{}, backup{};
    std::string receipts;
    void Swap() {
        MegaSoul_SwapRunReceipts(&receipts);
        for (int i=0; i<StageCount; ++i) {
            const int d = DungeonIndex[i];
            std::swap(scenes[i], gSaveContext.sceneFlags[d]);
            std::swap(scenes[i+5], gSaveContext.sceneFlags[d+17]);
            // Found keys are shared. Spending one only opens a door here.
            const int found = std::max(int(gSaveContext.ship.stats.dungeonKeys[d]),
                                       int(gSaveContext.inventory.dungeonKeys[d]));
            const int gained = std::max(0, found - int(total[i]));
            total[i] = found;
            int give = keys[i];
            if (gained) give = std::min(127, std::max(0,give) + gained);
            keys[i] = gSaveContext.inventory.dungeonKeys[d];
            gSaveContext.inventory.dungeonKeys[d] = give;
        }
        std::swap(spiders, gSaveContext.gsFlags);
        std::swap(wind, gSaveContext.fw);
        std::swap(backup, gSaveContext.ship.backupFW);
        // Several RCs may name the same physical bit. Exchange it only once.
        decltype(gSaveContext.ship.randomizerInf) mask{};
        for (const auto& loc : Rando::StaticData::GetLocationTable()) {
            const auto c = loc.GetCollectionCheck();
            if (c.type == SPOILER_CHK_RANDOMIZER_INF && c.flag < RAND_INF_MAX)
                mask[c.flag >> 4] |= 1U << (c.flag & 15);
        }
        for (size_t w=0; w<std::size(mask); ++w) {
            auto& active=gSaveContext.ship.randomizerInf[w];
            const auto change=(active^physical[w]) & mask[w];
            physical[w]^=change;
            active^=change;
        }
    }
    nlohmann::json Save() const {
        using P = WorldProgress;
        return nlohmann::json::array({P::Pack(scenes), P::Pack(physical), P::Pack(keys),
            P::Pack(total), P::Pack(wind), P::Pack(backup), receipts, P::Pack(spiders)});
    }
    bool Read(const nlohmann::json& j) {
        using P = WorldProgress;
        if (!j.is_array() || j.size()!=8 || !j[6].is_string()) return false;
        receipts=j[6].get<std::string>();
        return P::Unpack(j[0],scenes) && P::Unpack(j[1],physical) &&
               P::Unpack(j[2],keys) && P::Unpack(j[3],total) && P::Unpack(j[4],wind) && P::Unpack(j[5],backup) && P::Unpack(j[7],spiders);
    }
};
struct State {
    Bank banks[2]{};
    bool thaw[2]{};
    std::array<int,5> darkTimers{};
    int blaze=0, eclipse=0; bool trial=false;
    int cooldown = 0, hidden = 0;
    int run = 0, stage = 0, pending = -1;
    int entering = 0;
    bool leaving = false, moving = false;
};
static State state;
static bool Enabled() {
    return ArchipelagoClient::GetInstance().IsCurrentSaveArchipelago() &&
           CVarGetInteger(CVAR_RANDOMIZER_SETTING("MedallionEffects"),0)!=0;
}
static bool Ready() {
    return Enabled() && gPlayState && ArchipelagoClient::GetInstance().IsGameplaySessionActive() &&
           gPlayState->transitionTrigger == TRANS_TRIGGER_OFF && gPlayState->transitionMode == TRANS_MODE_OFF &&
           gPlayState->gameOverCtx.state == GAMEOVER_INACTIVE && !state.moving &&
           !darkWorld.transferring && !darkWorld.requested;
}
static void Go(int entrance) {
    state.moving=true;
    Archipelago_CancelEntranceTransition();
    gSaveContext.respawnFlag=0;
    gSaveContext.nextCutsceneIndex=0xFFEF;
    gPlayState->nextEntranceIndex=entrance;
    gPlayState->transitionType=TRANS_TYPE_FADE_BLACK;
    gSaveContext.nextTransitionType=TRANS_TYPE_FADE_BLACK;
    gPlayState->transitionTrigger=TRANS_TRIGGER_START;
}
static bool Refill(bool spend) {
    Ammo slots[]={{ITEM_STICK, int(CUR_CAPACITY(UPG_STICKS)),0}, {ITEM_NUT, int(CUR_CAPACITY(UPG_NUTS)),0},
        {ITEM_BOMB, int(CUR_CAPACITY(UPG_BOMB_BAG)),0}, {ITEM_BOW, int(CUR_CAPACITY(UPG_QUIVER)),0},
        {ITEM_SLINGSHOT, int(CUR_CAPACITY(UPG_BULLET_BAG)),0}, {ITEM_BOMBCHU,50,0}};
    for (auto& a:slots) {
        if (INV_CONTENT(a.item)!=a.item) a.capacity=0;
        a.count=AMMO(a.item);
    }
    if (!CanRefill(slots,std::size(slots),gSaveContext.rupees,gSaveContext.rupeeAccumulator)) return false;
    if (spend) {
        gSaveContext.rupees-=50;
        for (const auto& a:slots) if (a.capacity>0 && a.count<a.capacity) AMMO(a.item)=a.capacity;
    }
    return true;
}
static bool DarkPowers() {
    return !state.run && Archipelago_InDarkWorld() &&
           CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkMedallionRevision"),0)>0;
}
// Validate once in the menu and again before spending anything on unpause.
namespace Vault {
constexpr int64_t Base=390900000;
constexpr int Size=9, Unit=155;
constexpr const char* titles[]={"Briar Crown","Cinder Forge","Moonwell","Twin Mirrors","Veil of Night"};
constexpr const char* hints[]={"Follow the vines. Touch the gold beacons in order.",
    "Cross the embers only when they turn blue.",
    "Touch a blue spring before each gold beacon.",
    "Visit the silver mirror opposite each gold beacon first.",
    "Remember the path when the floor goes dark."};
constexpr const char* maps[][Size]={
 {"..1...2..","..#####..","..#...#..","###.3.###","#...#...#","###.#.###","..#.#.#..","..#####..","....S...."},
 {"1###.###3","#..#.#..#","*..*.*..*","###.2.###","..#.#.#..","..*.*.*..","..#####..","....#....","....S...."},
 {"1##...##2","#.#.o.#.#","#.#####.#","#...#...#","o##.#.##o","..#.#.#..","###.3.###","#...#...#","####S####"},
 {"a###.###1",".#.#.#.#.",".#######.","2..#.#..b","####.####","...###...","c###.#..3","#..#.####","####S...."},
 {"..###...3","..#.#...#","1##.#####","#...#....","###.###.2","..#...#.#","..#####.#","....#...#","....S####"}
};
struct Room {
    int index=-1, step=0, clock=0, y=0, last=-1;
    bool charged=false;
    Vec3f home{};
    PlayState* play=nullptr;
};
static Room room;
static DynaPolyActor platform{};
static CollisionHeader header{};
static SurfaceType surface{};
static Vec3s points[]={{-850,0,-850},{-850,0,850},{850,0,850},{850,0,-850}};
static CollisionPoly faces[2]{};
static bool active() {return room.index>=0 && room.play==gPlayState && gPlayState;}
static void say(std::string msg) {
    Notification::Emit({.prefix="Dark World",.message=msg,.remainingTime=6.0f});
}
static bool complete(int i) {
    auto& ap=ArchipelagoClient::GetInstance();
    return ap.IsExactLocationSubmitted(Base+i*3+2);
}
static void move(Player* p,Vec3f pos) {
    p->actor.world.pos=p->actor.prevPos=pos;
    p->actor.velocity={};
    p->actor.speedXZ=0;
    p->fallStartHeight=(s16)pos.y;
    p->fallDistance=0;
}
static void reset(Player* p) {
    move(p,{0.f,float(room.y+8),4.f*Unit});
    room.last=-1;
}
static void exitRoom(Player* p) {
    move(p,room.home);
    DynaPoly_DeleteBgActor(gPlayState,&gPlayState->colCtx.dyna,platform.bgId);
    room=Room{};
}
static void start(int i,Player* p) {
    if (!SohExtreme::IsPlayerOnDryGround(p) || p->rideActor || p->heldActor ||
        gPlayState->sceneNum<SCENE_HYRULE_FIELD || gPlayState->sceneNum>SCENE_OUTSIDE_GANONS_CASTLE) {
        say("Stand on dry ground outdoors to open the trial."); return;
    }
    auto& col=gPlayState->colCtx;
    if (!col.colHeader || col.colHeader->maxBounds.y>26000) return;
    platform={};
    DynaPolyActor_Init(&platform,0);
    auto& a=platform.actor;
    a.id=ACTOR_BG_DY_YOSEIZO;
    a.category=ACTORCAT_BG;
    a.scale={1,1,1};
    a.world.pos.y=float(col.colHeader->maxBounds.y+1800);
    a.update=[](Actor*,PlayState*){};
    header.minBounds={-850,-1,-850};header.maxBounds={850,1,850};
    header.vtxList=points;header.numVertices=4;
    header.polyList=faces;header.numPolygons=2;header.surfaceTypeList=&surface;
    for(int f=0;f<2;++f){
        faces[f].vtxData[0]=0;faces[f].vtxData[1]=1+f;faces[f].vtxData[2]=2+f;
        faces[f].normal.y=32767;
    }
    platform.bgId=DynaPoly_SetBgActor(gPlayState,&col.dyna,&a,&header);
    if(platform.bgId>=BG_ACTOR_MAX){say("No room here. Try another outdoor area.");return;}
    room=Room{};room.index=i;room.play=gPlayState;room.y=int(a.world.pos.y);
    room.home=p->actor.world.pos;
    while(room.step<3 && ArchipelagoClient::GetInstance().IsExactLocationSubmitted(Base+i*3+room.step)) ++room.step;
    if(room.step==3) room.step=0;
    reset(p);
    say(std::string(titles[i])+" - "+hints[i]);
}
static void tick() {
    if(!active()) return;
    auto* p=GET_PLAYER(gPlayState);
    if(!p) return;
    room.clock+=std::max(1,int(R_UPDATE_RATE));
    auto& pos=p->actor.world.pos;
    int x=int(std::floor(pos.x/Unit+4.5f)),z=int(std::floor(pos.z/Unit+4.5f));
    int i=room.index;
    char tile=x>=0&&x<Size&&z>=0&&z<Size?maps[i][z][x]:'.';
    if(tile=='.'||pos.y<room.y-40||(tile=='*'&&room.clock%240>=150)) {
        reset(p);return;
    }
    if(!(p->actor.bgCheckFlags&1) || room.last==z*Size+x) return;
    room.last=z*Size+x;
    if(tile=='o'||tile=='a'+room.step) {room.charged=true;say("Beacon attuned");}
    if(tile!='1'+room.step) return;
    if((i==2||i==3)&&!room.charged){say(hints[i]);return;}
    auto& ap=ArchipelagoClient::GetInstance();
    const auto id=Base+i*3+room.step;
    if(!ap.IsLocationActive(id)) {say("Reconnect to submit this beacon.");room.last=-1;return;}
    if(!ap.IsExactLocationSubmitted(id)) ap.SendExactLocation(id,true);
    room.charged=false;
    if(++room.step==3) {
        exitRoom(p);
        say(std::string(titles[i])+" awakened!");
    } else say("Beacon "+std::to_string(room.step)+" / 3");
}
static void draw() {
    if(!active())return;
    static std::vector<Vtx> verts;
    static std::vector<Gfx> list;
    verts.clear();list.clear();verts.reserve(24000);
    list.push_back(gsDPPipeSync());
    list.push_back(gsSPMatrix(&gMtxClear,G_MTX_MODELVIEW|G_MTX_LOAD|G_MTX_NOPUSH));
    list.push_back(gsSPClearGeometryMode(G_CULL_BOTH|G_LIGHTING|G_FOG|G_TEXTURE_GEN));
    list.push_back(gsSPSetGeometryMode(G_ZBUFFER|G_SHADE|G_SHADING_SMOOTH));
    list.push_back(gsSPTexture(0,0,0,G_TX_RENDERTILE,G_OFF));
    list.push_back(gsDPSetCycleType(G_CYC_1CYCLE));
    list.push_back(gsDPSetRenderMode(G_RM_AA_ZB_OPA_SURF,G_RM_AA_ZB_OPA_SURF2));
    list.push_back(gsDPSetCombineMode(G_CC_SHADE,G_CC_SHADE));
    auto box=[&](int x,int z,int y,int r,int h,unsigned color){
        auto first=verts.size();
        for(int k=0;k<8;++k){
            int b=k<4?1:3;
            Vtx v=VTX(s16(x+((k&1)?r:-r)),s16(room.y+y+(k<4?0:h)),s16(z+((k&2)?r:-r)),0,0,
                u8((color>>16)*b/3),u8(((color>>8)&255)*b/3),u8((color&255)*b/3),255);
            verts.push_back(v);
        }
        list.push_back(gsSPVertex((uintptr_t)&verts[first],8,0));
        list.push_back(gsSP2Triangles(4,5,7,0,4,7,6,0));
        list.push_back(gsSP2Triangles(0,1,5,0,0,5,4,0));
        list.push_back(gsSP2Triangles(2,3,7,0,2,7,6,0));
        list.push_back(gsSP2Triangles(0,2,6,0,0,6,4,0));
        list.push_back(gsSP2Triangles(1,3,7,0,1,7,5,0));
    };
    constexpr unsigned tint[]={0x39db84,0xff542e,0x29cbff,0xffad44,0xbd75ff};
    int i=room.index;
    for(int z=0;z<Size;++z)for(int x=0;x<Size;++x){
        char c=maps[i][z][x];if(c=='.')continue;
        int a=(x-4)*Unit,b=(z-4)*Unit;
        unsigned edge=tint[i];
        if(c=='*') edge=room.clock%240<150?0x45deff:0xff2222;
        if(i==4&&room.clock%360>200&&c=='#')edge=0x18112b;
        if(i==4 && c=='#' && room.clock%360>200) continue;
        box(a,b,-75,77,74,edge);
        box(a,b,-3,71,3,0x241d39);
        box(a,b,0,60,1,0x41395b);
        if(c=='S')box(a,b,1,42,2,0x61ffab);
        if(c=='*')box(a,b,1,47,2,edge);
        if(c=='o'||c=='a'+room.step||c=='1'+room.step){
            unsigned col=c=='o'?0x35cfff:c=='1'+room.step?0xffcd41:0xe0eaff;
            box(a,b,1,49,3,col);
            box(a,b,4,41,2,0x211731);
            for(int n=0;n<=room.step;++n)box(a+18*n-room.step*9,b,7,6,4,col);
            for(int k=0;k<4;++k)box(a,b,90+((room.clock/2+k*40)%160),9-k*2,12,col);
        }
    }
    for(int k=-4;k<=4;++k) for(int side:{-1,1}) {
        int h=100+((k+5+i)*71%240);
        for(int j=0;j<2;++j){
            int a=j?side*810:k*Unit,b=j?k*Unit:side*810;
            box(a,b,-500,48,500+h,0x34284a);
            box(a,b,h,55,12,tint[i]);box(a,b,h+12,38,45,0x604479);
        }
    }
    list.push_back(gsSPEndDisplayList());

    gSPDisplayList(gPlayState->state.gfxCtx->polyOpa.p++,list.data());

}
}
static bool Awakened(int index) {
    return Enabled() && DarkPowers() && CHECK_QUEST_ITEM(index) && Vault::complete(index);
}
static void Harvest(void* ref) {
    auto* enemy=static_cast<Actor*>(ref);
    if (!enemy || enemy->category!=ACTORCAT_ENEMY || !gPlayState || gSaveContext.health<=0 ||
        !Awakened(QUEST_MEDALLION_FOREST)) return;
    Health_ChangeBy(gPlayState,16);
}
static void Empower(void* ref,bool* update) {
    auto* enemy=static_cast<Actor*>(ref);
    if (!enemy || enemy->category!=ACTORCAT_ENEMY || !*update) return;
    if (state.eclipse>0 && Awakened(QUEST_MEDALLION_SHADOW)) {
        // Keep updating struck enemies so they resolve damage and death animations.
        if (enemy->colChkInfo.health && !(enemy->colChkInfo.damage || (enemy->colorFilterTimer>0)))
            *update=false;
    }
    if (*update && enemy->colChkInfo.damage && Awakened(QUEST_MEDALLION_WATER) &&
        gSaveContext.isMagicAcquired && gSaveContext.magicState==0 && gSaveContext.magic<gSaveContext.magicCapacity)
        gSaveContext.magic=static_cast<s8>(std::min(int(gSaveContext.magicCapacity),gSaveContext.magic+4));
    if (*update && enemy->colChkInfo.damage && state.blaze>0 && Awakened(QUEST_MEDALLION_FIRE))
        enemy->colChkInfo.damage=static_cast<uint8_t>(std::min(255,int(enemy->colChkInfo.damage)*3));
}
static bool CastDark(int quest, bool apply) {
    auto* link=GET_PLAYER(gPlayState);
    auto& save=gSaveContext;
    if (!link || save.health<=0) return false;
    auto& timer=state.darkTimers[quest-QUEST_MEDALLION_FOREST];
    if (timer && quest!=QUEST_MEDALLION_WATER) return false;
    switch (quest) {
        case QUEST_MEDALLION_FOREST:
            if (save.health>=save.healthCapacity || save.rupees+std::min(0,int(save.rupeeAccumulator))<20) return false;
            if (apply) {
                save.rupees-=20;
                save.health=std::min(int(save.healthCapacity),save.health+32);
            }
            return true;
        case QUEST_MEDALLION_FIRE:
            if (link->invincibilityTimer!=0) return false;
            if (apply) {
                link->invincibilityTimer=-100;
                timer=60*Seconds;
            }
            return true;
        case QUEST_MEDALLION_WATER:
            if (apply) {
                state.thaw[1]=!state.thaw[1];
                if (!timer && save.isMagicAcquired && save.magicState==0 && save.magic<save.magicCapacity) {
                    save.magic=save.magicCapacity;
                    timer=90*Seconds;
                }
                if (LINK_IS_ADULT && gPlayState->sceneNum==SCENE_ZORAS_DOMAIN) Go(ENTR_ZORAS_DOMAIN_ENTRANCE);
                if (LINK_IS_ADULT && gPlayState->sceneNum==SCENE_LAKE_HYLIA) Go(ENTR_LAKE_HYLIA_NORTH_EXIT);
            }
            return true;
        case QUEST_MEDALLION_SHADOW: {
            bool found=false;
            for (Actor* a=gPlayState->actorCtx.actorLists[ACTORCAT_ENEMY].head;a;a=a->next) {
                if (!a->update || a->xyzDistToPlayerSq>500.0f*500.0f) continue;
                found=true;
                if (apply && a->freezeTimer<100) a->freezeTimer=100;
            }
            if (apply && found) timer=60*Seconds;
            return found;
        }
        case QUEST_MEDALLION_SPIRIT: {
            if (save.health<=16 || save.healthAccumulator<0) return false;
            bool found=false;
            for (auto a : {Ammo{ITEM_BOW,int(CUR_CAPACITY(UPG_QUIVER)),0},
                           Ammo{ITEM_SLINGSHOT,int(CUR_CAPACITY(UPG_BULLET_BAG)),0},
                           Ammo{ITEM_BOMB,int(CUR_CAPACITY(UPG_BOMB_BAG)),0}}) {
                if (INV_CONTENT(a.item)!=a.item || AMMO(a.item)>=a.capacity) continue;
                found=true;
                if (apply) AMMO(a.item)=std::min(a.capacity,AMMO(a.item)+10);
            }
            if (apply && found) save.health-=16;
            return found;
        }
        default: return false;
    }
}

static void Leave() {
    state.leaving=true;
    state.moving=true;
    TravelToWorldSpawn(false);
}
static void Finish() {
    if (state.pending<0 || !gPlayState || gPlayState->pauseCtx.state!=0) return;
    const auto quest=state.pending;
    state.pending=-1;
    if (!Ready()) return;
    if (DarkPowers() && CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkMedallionRevision"),0)>=2) {
        auto* p=GET_PLAYER(gPlayState);
        if(!p || !CHECK_QUEST_ITEM(quest)) return;
        if(Vault::active()) {Vault::exitRoom(p);return;}
        if(state.trial) {Vault::start(quest,p);return;}
        if(quest==QUEST_MEDALLION_WATER){
            CastDark(quest,true);
            return;
        }
        if(!Awakened(quest))return;
        auto& cd=state.darkTimers[quest];
        if(cd){Vault::say("Recharging - "+std::to_string((cd+59)/60)+"s");return;}
        if(quest==QUEST_MEDALLION_FIRE){state.blaze=25*Seconds;Vault::say("Cinder Forge - triple enemy damage dealt for 25s");}
        if(quest==QUEST_MEDALLION_SHADOW){state.eclipse=15*Seconds;state.hidden=state.eclipse;Vault::say("Veil of Night - time stopped for 15s");}
        if(quest==QUEST_MEDALLION_SPIRIT){p->invincibilityTimer=-120;state.hidden=20*Seconds;Vault::say("Twin Mirrors - ward and 20s of concealment");}
        if(quest==QUEST_MEDALLION_FOREST){Health_ChangeBy(gPlayState,64);Vault::say("Briar Crown - heal four hearts and drain one per kill");}
        cd=60*Seconds;
        return;
    }
    if (DarkPowers()) { if (CHECK_QUEST_ITEM(quest)) CastDark(quest,true); return; }
    if (quest==QUEST_MEDALLION_FOREST) { Refill(true); return; }
    if (quest==QUEST_MEDALLION_SHADOW) {
        state.hidden=ShadowDuration;
        state.cooldown=ShadowCooldown;
        return;
    }
    if (quest==QUEST_MEDALLION_WATER) {
        const int world=Archipelago_InDarkWorld()?1:0;
        state.thaw[world]=!state.thaw[world];
        // Reload away from the ice. Refreezing must not trap a swimmer below it.
        if (LINK_IS_ADULT && gPlayState->sceneNum==SCENE_ZORAS_DOMAIN) Go(ENTR_ZORAS_DOMAIN_ENTRANCE);
        if (LINK_IS_ADULT && gPlayState->sceneNum==SCENE_LAKE_HYLIA) Go(ENTR_LAKE_HYLIA_NORTH_EXIT);
        return;
    }
    if (state.run) { Leave(); return; }
    state.entering=quest==QUEST_MEDALLION_SPIRIT ? Spirit : Rush;
    state.stage=0;
    if (darkWorld.dark) darkWorld.transferring=true;
    Go(state.entering==Spirit ? Entrances[0] : BossEntrances[0]);
}
static void Enter(int scene) {
    // Called after Play_Destroy saves the departing scene and before the next
    // actor list reads scene flags. A normal dungeon exit also ends the run.
    Vault::room={};
    if (state.run && (state.leaving || !InCourse(state.run,state.stage,scene))) {
        state.banks[state.run-1].Swap();
        state.run=0;
        state.stage=0;
    }
    if (state.entering && InCourse(state.entering,0,scene)) {
        state.run=state.entering;
        state.banks[state.run-1].Swap();
    }
    state.entering=0;
    state.moving=state.leaving=false;
}
static std::string Save() {
    const auto dark=darkWorld.Save();
    if (!Enabled()) return dark;
    return nlohmann::json::array({"medals1",dark,state.thaw[0],state.thaw[1],state.hidden,state.cooldown,
            state.run,state.stage,0, // index 8 was the legacy return entrance
            state.banks[0].Save(),state.banks[1].Save(),state.darkTimers}).dump();
}
static void Load(const std::string& data) {
    state=State{};
    if (data.empty() || data.find("\"medals1\"")==std::string::npos) { darkWorld.Load(data); return; }
    auto j=nlohmann::json::parse(data,nullptr,false);
    if (!j.is_array() || (j.size()!=11 && j.size()!=12) || j[0]!="medals1" || !j[1].is_string()) { darkWorld.Load({}); return; }
    darkWorld.Load(j[1].get<std::string>());
    if (!j[2].is_boolean() || !j[3].is_boolean()) return;
    for (int i=4;i<=8;++i) if (!j[i].is_number_unsigned() || j[i]>65535) return;
    if (j[6]>2 || j[7]>=StageCount || j[8]>=ENTR_MAX || !state.banks[0].Read(j[9]) ||
        !state.banks[1].Read(j[10])) { state=State{}; return; }
    state.thaw[0]=j[2].get<bool>();
    state.thaw[1]=j[3].get<bool>();
    state.hidden=std::min(ShadowDuration,j[4].get<int>());
    state.cooldown=std::min(ShadowCooldown,j[5].get<int>());
    state.run=j[6].get<int>();
    if (j.size()==12 && j[11].is_array() && j[11].size()==5) {
        for (int i=0;i<5;++i) if (j[11][i].is_number_unsigned() && j[11][i]<=90*Seconds)
            state.darkTimers[i]=j[11][i].get<int>();
    }
    state.stage=j[7].get<int>();
}
static void Tick() {
    if (!Enabled() || !gPlayState || gPlayState->pauseCtx.state!=0) return;
    const int elapsed=std::max(1,int(R_UPDATE_RATE));
    Vault::tick();
    state.blaze=std::max(0,state.blaze-elapsed);
    state.eclipse=std::max(0,state.eclipse-elapsed);
    for (auto& t:state.darkTimers) t=std::max(0,t-elapsed);
    state.hidden=std::max(0,state.hidden-elapsed);
    state.cooldown=std::max(0,state.cooldown-elapsed);
}
}
extern "C" bool Medallion_PowersEnabled(void) { return Medal::Enabled(); }
extern "C" int Medallion_Run(void) { return Medal::state.run && ArchipelagoClient::GetInstance().IsCurrentSaveArchipelago() ? Medal::state.run : 0; }
extern "C" bool Medallion_Thawed(void) {
    return Medal::Enabled() && Medal::state.thaw[Archipelago_InDarkWorld()?1:0];
}
extern "C" bool Medallion_Hidden(void) { return Medal::state.hidden>0 && Medal::Enabled(); }
extern "C" int Medallion_Request(int quest) {
    using namespace Medal;
    if (!Enabled()) return 0;
    if (!Ready() || state.pending!=-1 || quest<QUEST_MEDALLION_FOREST || quest>=QUEST_MEDALLION_LIGHT) return -1;
    const bool control=quest==QUEST_MEDALLION_FIRE || quest==QUEST_MEDALLION_SPIRIT;
    if (state.run && control) {
        if ((quest==QUEST_MEDALLION_FIRE)!=(state.run==Rush)) return -1;
    } else if (!CHECK_QUEST_ITEM(quest)) return -1;
    if (DarkPowers() && CVarGetInteger(CVAR_RANDOMIZER_SETTING("DarkMedallionRevision"),0)>=2) {
        state.trial=(gPlayState->state.input[0].cur.button&BTN_Z) || (quest!=QUEST_MEDALLION_WATER && !Vault::complete(quest));
        state.pending=quest;
        return 1;
    }
    if (DarkPowers()) {
        if (!CastDark(quest,false)) return -1;
        state.pending=quest;
        return 1;
    }
    if (quest==QUEST_MEDALLION_SHADOW && state.cooldown) return -1;
    if (quest==QUEST_MEDALLION_FOREST && !Refill(false)) return -1;
    state.pending=quest;
    return 1;
}
extern "C" bool Medallion_UseBlueWarp(int scene) {
    using namespace Medal;
    if (!Medallion_Run() || scene<20 || !InCourse(state.run,state.stage,scene)) return false;
    if (state.moving) return true;
    auto& client=ArchipelagoClient::GetInstance();
    const int step=state.stage;
    // This portal bypasses the stock cutscene, including its item and story flags.
    // Check IDs remain exact even if delivery waits for the connection.
    for (const int64_t base : {int64_t(BossIds[step]),WarpIds[step],
                              WarpIds[step]+(LINK_IS_CHILD?20000000:40000000)}) {
        const auto id=base+Offset(state.run);
        if (client.IsLocationActive(id) && !client.IsExactLocationSubmitted(id)) client.SendExactLocation(id,true);
    }
    if (step+1==StageCount) Leave();
    else {
        ++state.stage;
        Go(state.run==Spirit?Entrances[state.stage]:BossEntrances[state.stage]);
    }
    return true;
}
