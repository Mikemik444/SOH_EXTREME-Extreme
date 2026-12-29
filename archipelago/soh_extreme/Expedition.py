"""Optional physical actions. IDs are disjoint for shared, Child and Adult.
Build after entrance finalization so each layout can prune its own rooms.
"""
from . import SceneTransitions, DarkQuest as Q
from ._vendor_oot_soh import LogicHelpers as H
from ._vendor_oot_soh.Enums import Ages, Items, Regions
from ._vendor_oot_soh.Locations import SohLocation
from .QuestGraph import GRAPH, CHECKS, PHYSICAL_ROOMS

DEATHS = {f"Game Over {n}": 13100000+n for n in range(1,6)}
WATER = {
    56: Regions.LH_LAB, 73: Regions.LH_FISHING_HOLE, 81: Regions.HYRULE_FIELD,
    84: Regions.ZORA_RIVER, 85: Regions.KOKIRI_FOREST, 87: Regions.LAKE_HYLIA,
    88: Regions.ZORAS_DOMAIN, 89: Regions.ZORAS_FOUNTAIN, 90: Regions.GERUDO_VALLEY,
    91: Regions.LOST_WOODS, 95: Regions.HYRULE_CASTLE_GROUNDS,
}
# The three fairy grottos load a separate fountain scene. Do not treat
# them as the ordinary shared grotto scene or use a room number as an ID.
OUTDOORS = {81:Regions.HYRULE_FIELD,82:Regions.KAKARIKO_VILLAGE,
            83:Regions.THE_GRAVEYARD,84:Regions.ZORA_RIVER,
            85:Regions.KOKIRI_FOREST,86:Regions.SACRED_FOREST_MEADOW,
            87:Regions.LAKE_HYLIA,88:Regions.ZORAS_DOMAIN,
            89:Regions.ZORAS_FOUNTAIN,90:Regions.GERUDO_VALLEY,91:Regions.LOST_WOODS,
            92:Regions.DESERT_COLOSSUS,93:Regions.GERUDO_FORTRESS_OUTSKIRTS,
            94:Regions.HAUNTED_WASTELAND,95:Regions.HYRULE_CASTLE_GROUNDS,
            96:Regions.DEATH_MOUNTAIN_TRAIL,97:Regions.DMC_UPPER_NEARBY,
            98:Regions.GORON_CITY,99:Regions.LON_LON_RANCH,100:Regions.GANONS_CASTLE_GROUNDS}
GROTTOS = {n:Regions[key+'_GROTTO'] for n,key in enumerate((
    'COLOSSUS','LH','ZR_STORMS',None,'ZR_OPEN','DMC_HAMMER','DMC_UPPER','GC',
    'DMT_STORMS','DMT_COW','KAK_OPEN','KAK_REDEAD','HC_STORMS','HF_TEKTITE',
    'HF_NEAR_KAK',None,'HF_NEAR_MARKET','HF_COW','HF_INSIDE_FENCE','HF_OPEN',
    'HF_SOUTHEAST','LLR','SFM_WOLFOS','SFM_STORMS',None,'LW_SCRUBS',
    'LW_NEAR_SHORTCUTS','KF_STORMS','ZD_STORMS','GF_STORMS','GV_STORMS',
    'GV_OCTOROK')) if key}
GROTTOS[32] = Regions.DEKU_THEATER
# Native OcarinaSong order. Free play only, never lessons or scripted prompts.
SONGS = (Items.MINUET_OF_FOREST, Items.BOLERO_OF_FIRE, Items.SERENADE_OF_WATER,
         Items.REQUIEM_OF_SPIRIT, Items.NOCTURNE_OF_SHADOW, Items.PRELUDE_OF_LIGHT,
         Items.SARIAS_SONG, Items.EPONAS_SONG, Items.ZELDAS_LULLABY, Items.SUNS_SONG,
         Items.SONG_OF_TIME, Items.SONG_OF_STORMS)
VARIANTS = ((None,0,''),(Ages.CHILD,1000000,' [Child]'),(Ages.ADULT,2000000,' [Adult]'))
NORMAL = {}
MQ = {}
# A doorway's two sides can occupy different logical regions of one physical room.
# A performance only needs a foothold on one side. Omit submerged Water Temple
# rooms where a doorway is insufficient evidence of a dry playing surface.
for edge in SceneTransitions.CATALOG:
    scene = edge.get('source_scene')
    if scene not in Q.SCENES or edge.get('door',-1) in (None,-1): continue
    for field, side in (('room_from','source'), ('room_to','target')):
        room = edge[field]
        if not 0 <= room < 64 or (scene == 5 and room != 0): continue
        NORMAL.setdefault((scene, room),set()).add(SceneTransitions.region_name(edge[side]))
for region, (_, entries) in GRAPH.items():
    for kind, key, condition in entries:
        if key not in PHYSICAL_ROOMS or key not in CHECKS: continue
        dungeon = CHECKS[key][1]
        scene = 11 if dungeon == 10 else dungeon
        room = PHYSICAL_ROOMS[key]
        if not 0 <= room < 64 or (scene == 5 and room != 0): continue
        MQ.setdefault((scene,room),set()).add(region)

def catalogue(mq, dark):
    prefix = 'Dark World: ' if dark else ''
    offset = 200000000 if dark else 0
    for scene, region in WATER.items():
        for base, title, option in ((13050000,'Enter Water','enter_water_sanity'),
                                    (13051000,'Dive','dive_checks')):
            yield prefix+title+': '+str(region), offset+base+scene, option, scene, None, None
    for locations, start in ((OUTDOORS,13020000),(GROTTOS,13030000)):
        for key, region in locations.items():
            for song, item in enumerate(SONGS):
                yield (f"{prefix}Recital: {region} - {item}",offset+start+key*16+song,
                       'overworld_recitals',key,None,song)
    for scene, room in sorted(MQ if mq else NORMAL):
        dungeon = 10 if scene == 11 else scene
        title = Q.TITLES[dungeon] + (' MQ' if mq else '')
        for song, item in enumerate(SONGS):
            yield (f"{prefix}Recital: {title} Room {room} - {item}",
                   offset+13000000+scene*1024+room*16+song,
                   'dungeon_recitals',scene,room,song)

def registry():
    result = DEATHS.copy()
    for dark, mq in ((False,False),(True,False),(True,True)):
        for title, base, _, scene, room, song in catalogue(mq,dark):
            # MQ and normal room numbers can overlap. Use the same permanent
            # network identity and supply the layout-specific label per seed.
            for _, shift, suffix in VARIANTS:
                result[title.replace(' MQ Room ', ' Room ')+suffix] = base+shift
    return result

class ActionLocation(SohLocation):
    def can_reach_as_age(self,state,age):
        if self.slot is not None and age != self.slot: return False
        if self.dark:
            if not state.has('Light Medallion',self.player): return False
            state = Q.dark_state(self.owner,state)
        old = state._soh_extreme_age[self.player]
        state._soh_extreme_age[self.player] = age
        try:
            return self.access_rule(state)
        finally:
            state._soh_extreme_age[self.player] = old

def add(world):
    o = world.options
    if not any((o.death_checks.value,o.enter_water_sanity.value,o.dive_checks.value,o.dungeon_recitals.value,o.overworld_recitals.value)):
        return
    player = world.player
    active = set(world.passthrough['extreme_active_locations']) if world.using_ut else None
    probe = None if world.using_ut else world.multiworld.get_all_state(allow_partial_entrances=True)
    labels = world._er_labels = getattr(world,'_er_labels',{})
    added = []
    menu = world.get_region('Menu')
    if o.death_checks.value:
        from .DeathAccess import build_rule
        can_die = build_rule(world)
    for name, number in list(DEATHS.items())[:o.death_checks.value]:
        if active is not None and number not in active: continue
        loc = SohLocation(player,name,number,menu)
        loc.access_rule = can_die
        menu.locations.append(loc)
        added.append(loc)
    songs = {}
    routes = {}
    for dark in range(1+int(bool(o.add_dark_world.value))):
        mq = bool(dark and o.dark_world_master_quest.value)
        for title, base, option, scene, room, song in catalogue(mq,dark):
            mode = getattr(o,option).value
            if not mode: continue
            if song is not None and mode == 1 and song != (scene*7+(room or 0))%12: continue
            if room is None:
                if song is None:
                    region = WATER[scene]
                    bundle = (region,world)
                    rule = H.can_swim(bundle)
                    if scene in (88,95): rule &= H.is_child(bundle)
                    if option == 'dive_checks': rule &= H.has_item(Items.BRONZE_SCALE,bundle)
                else:
                    region = (GROTTOS if scene < 81 else OUTDOORS)[scene]
                    bundle = (region,world)
                    rule = H.can_play_song(SONGS[song],bundle)
                    if scene == 95: rule &= H.is_child(bundle)
                    if scene == 100: rule &= H.is_adult(bundle)
                parent = world.get_region(region)
                action = rule.resolve(world)
                world.register_rule_dependencies(action)
                def route(state,p=parent):
                    return p.can_reach(state)
            else:
                dungeon = 10 if scene == 11 else scene
                entry = Q.ENTRIES[dungeon]
                if (dungeon,song) not in songs:
                    songs[dungeon,song] = H.can_play_song(SONGS[song],(entry,world)).resolve(world)
                    world.register_rule_dependencies(songs[dungeon,song])
                action = songs[dungeon,song]
                if (mq,scene,room) not in routes:
                    if mq:
                        parent = world.get_region(entry)
                        solver = world._dark_layouts[dungeon]
                        def route(state,p=parent,r=room,layout=solver):
                            return p.can_reach(state) and ('recital',r) in layout.reachable(state,state._soh_extreme_age[player])
                    else:
                        regions = tuple(world.get_region(key) for key in sorted(NORMAL[scene,room]))
                        parent = regions[0]
                        def route(state,choices=regions):
                            return any(r.can_reach(state) for r in choices)
                    routes[mq,scene,room] = parent,route
                parent,route = routes[mq,scene,room]
            for age, shift, suffix in (VARIANTS[1:] if mode==2 else VARIANTS[:1]):
                number = base+shift
                if active is not None and number not in active: continue
                name = title.replace(' MQ Room ', ' Room ')+suffix
                loc = ActionLocation(player,name,number,parent)
                loc.slot,loc.dark,loc.owner = age,dark,world
                loc.access_rule = lambda state,act=action,reach=route: act(state) and reach(state)
                if dark:
                    loc.item_rule = lambda item: item.player!=player or item.name!='Light Medallion'
                if probe is not None and not loc.can_reach(probe): continue
                parent.locations.append(loc)
                labels[number] = title+suffix
                added.append(loc)
    if active is None:
        extra = [world.create_filler() for _ in added]
        world.item_pool.extend(extra)
        world.multiworld.itempool.extend(extra)
