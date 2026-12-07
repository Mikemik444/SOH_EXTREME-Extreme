"""Extract verified OoT scene switch/ocarina actor placements from a Ship .o2r archive.
No game logic/checks are enabled by this catalog; it is an authoring aid.
Usage: python build_catalog.py path/to/oot.o2r path/to/EnemyRoomMap.json output.json
"""
import json, re, struct, sys, zipfile
from pathlib import Path

ACTOR_OBJ_SWITCH = 0x012A
ACTOR_EN_OKARINA_TAG = 0x012E
ROOM = re.compile(r"^scenes/([^/]+)/([^/]+)_scene/[^/]+_room_(\d+)$")
SCENE_FALLBACKS = {
    "hakasitarelay": 72,  # Windmill and Dampe's Grave
    "hakaana_ouke": 65,   # Royal Family's Tomb
    "spot02": 83,        # Graveyard
    "spot03": 84,        # Zora's River
    "spot18": 93,        # Gerudo Fortress
    "tokinoma": 67,      # Temple of Time
}

def extract(archive_path, enemy_map_path):
    enemies = json.loads(Path(enemy_map_path).read_text(encoding="utf-8"))
    scenes_by_prefix = {}
    for enemy in enemies.values():
        resource = enemy.get("resource")
        if resource is not None and enemy.get("scene") is not None:
            prefix = resource.rsplit("_room_", 1)[0]
            scene = int(enemy["scene"])
            if prefix in scenes_by_prefix and scenes_by_prefix[prefix] != scene:
                raise ValueError(f"Conflicting scene IDs for {prefix}")
            scenes_by_prefix[prefix] = scene
    result=[]
    with zipfile.ZipFile(archive_path) as archive:
        for name in archive.namelist():
            m=ROOM.fullmatch(name)
            if not m:continue
            blob=archive.read(name)
            if blob[4:8]!=b"MORO":continue
            candidates=[]
            for at in range(64,len(blob)-8):
                if blob[at:at+4]!=b"\x01\x00\x00\x00":continue
                count=struct.unpack_from("<I",blob,at+4)[0]
                end=at+8+count*16
                if not (1<=count<=150 and end<=len(blob)):continue
                if end+4<=len(blob) and struct.unpack_from("<I",blob,end)[0]>25:continue
                rows=[struct.unpack_from("<HhhhhhhH",blob,at+8+i*16) for i in range(count)]
                if any(a[0]>0x1D6 for a in rows):continue
                candidates.append(rows)
            if len(candidates)>1:raise ValueError(f"Multiple possible actor lists in {name}: {len(candidates)}")
            for rows in candidates:
                for idx,(actor,x,y,z,rx,ry,rz,params) in enumerate(rows):
                    if actor not in (ACTOR_OBJ_SWITCH,ACTOR_EN_OKARINA_TAG):continue
                    variant,scene_name,room=m.groups()
                    scene_id=scenes_by_prefix.get(name.rsplit("_room_",1)[0],SCENE_FALLBACKS.get(scene_name))
                    entry=dict(resource=name,layout=variant,scene_name=scene_name,scene_id=scene_id,
                               room=int(room),actor_index=idx,actor_id=actor,pos=[x,y,z],rotation=[rx,ry,rz],params=params)
                    if actor==ACTOR_OBJ_SWITCH:
                        kind=params & 7
                        subtype=(params>>4)&7
                        flag=(params>>8)&0x3F
                        # See ObjSwitchType and its subtype tables. Only permanent switch mode 0
                        # and persistent scene flags are eligible for switch-flag items.
                        entry.update(category="switch",switch_flag=flag,switch_kind=kind,subtype=subtype,
                                     persistent_flag=flag<32,
                                     eligible_for_flag_item=(kind in (0,1,2,3,4) and subtype==0 and flag<32),
                                     toggle_candidate=(subtype==1))
                    else:
                        tag_kind=(params>>10)&0x3F
                        entry.update(category="song",song_tag_type=tag_kind,
                                     song_index=(params>>6)&0xF,switch_flag=params&0x3F,
                                     effect_candidate=tag_kind in (1,2,4,6,7))
                    result.append(entry)
    return sorted(result,key=lambda x:(x["layout"],x["scene_name"],x["room"],x["actor_index"]))

if __name__=="__main__":
    if len(sys.argv)!=4:raise SystemExit(__doc__)
    records=extract(sys.argv[1],sys.argv[2])
    Path(sys.argv[3]).write_text(json.dumps({"format_version":1,"source":"Ship OoT .o2r room actor list",
        "note":"Raw placements, NOT validated gameplay checks or AP rules; alternate headers/scripted actors require additional cataloging.",
        "placements":records},indent=2)+"\n",encoding="utf-8")
    from collections import Counter
    print("Placements:",Counter(r["category"] for r in records))
    print("Flag-item candidates:",sum(r.get("eligible_for_flag_item",False) for r in records))
    print("Unmapped scenes:",sorted(set(r["scene_name"] for r in records if r["scene_id"] is None)))
