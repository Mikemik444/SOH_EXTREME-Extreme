-- SOH-EXTREME. This pack only consumes Archipelago events.
local dark = "Dark World: "
local worlds = {"Light World", "Dark World", "Spirit Run", "Boss Rush"}
local tones = { "#8fe5c8", "#cfb4ff", "#ffd585", "#ffa08f" }
local gold, mint, grey = "#f4cd89", tones[1], "#a7bfcd"
local objects, labels = {}, {}
local function obj(k)
    if SOHButtons[k] then return SOHButtons[k] end
    if not objects[k] then objects[k] = Tracker:FindObjectForCode(k) end
    return objects[k]
end
local function text(k, value, color, size)
    local o = obj(k)
    local str = "  "..value
    local sz = size or (str:len() > 94 and 11 or str:len() > 80 and 12 or 14)
    local sig = str..(color or grey)..sz
    if labels[k] ~= sig then
        labels[k] = sig
        o:SetOverlayAlign("left")
        o:SetOverlayFontSize(sz)
        o:SetOverlayColor(color or "#dce9f0")
        o:SetOverlay(str)
    end
end
local function human(key)
    return (tostring(key):gsub("_"," "):gsub("^%l",string.upper))
end
local function value(k,v)
    if v==nil then return "Unspecified" end
    if type(v)=="table" then
        local parts={}
        for a,b in pairs(v) do
            local key = type(a)=="number" and "" or (tostring(a).." ")
            parts[#parts+1]=key..tostring(b)
        end
        table.sort(parts)
        return #parts==0 and "None" or table.concat(parts,", ")
    end
    local names=OPTIONS[k]
    local enum=names and names[tostring(v)]
    if enum=="true" or v==true then return "On" end
    if enum=="false" or v==false then return "Off" end
    return human(enum or v)
end
local function cycle(n,delta,length) return (n-1+delta)%math.max(1,length)+1 end
local function keys(t)
    local a={}
    for k in pairs(t) do a[#a+1]=k end
    table.sort(a)
    return a
end
local function short(s,n)
    if #s<=n then return s end
    return s:sub(1,n-3).."..."
end
local function rows(k,lines,page,size)
    for n=1,size do
        local line=lines[(page-1)*size+n]
        text(k..n,line and line[1] or "",line and line[2])
    end
end
local function worldOf(name)
    if name:sub(1,12)==dark then return 2,name:sub(13) end
    if name:sub(1,12)=="Spirit Run: " then return 3,name:sub(13) end
    if name:sub(1,11)=="Boss Rush: " then return 4,name:sub(12) end
    return 1,name
end
local function settingGroup(k)
    if k:find("soul") then return 2 end
    if k:find("switch") or k:find("check") or k:find("sanity") or k:find("drops") then return 3 end
    if k:find("entrance") or k:find("dungeon") or k:find("key") or k:find("trial") then return 4 end
    if k:find("dark_world") or k:find("medallion") or k:find("song") or k:find("recital") then return 5 end
    return 6
end
local function category(name)
    if name:find("Soul") then return 2 end
    if name:find("Switch") then return 3 end
    if name:find("Key") or name:find("Compass") or name:find(" Map") or name:find("Silver:") then return 4 end
    if name:find("Song") or name:find("Medallion") or SONGS[name] or SONGS[name:gsub("^Progressive ","")] then return 5 end
    return 6
end
local abbreviations={KF="Kokiri Forest",LW="Lost Woods",SFM="Sacred Forest Meadow",HF="Hyrule Field",
    LLR="Lon Lon Ranch",KAK="Kakariko Village",GY="Graveyard",GC="Goron City",DMT="Death Mountain Trail",
    DMC="Death Mountain Crater",ZR="Zora's River",ZD="Zora's Domain",ZF="Zora's Fountain",LH="Lake Hylia",
    GV="Gerudo Valley",GF="Gerudo Fortress",HC="Hyrule Castle",OGC="Outside Ganon's Castle",
    GTG="Gerudo Training Ground",DC="Dodongo's Cavern",BOTW="Bottom of the Well",TOT="Temple of Time",
    DDAN="Dodongo's Cavern",MIZUSIN="Water Temple",BMORI1="Forest Temple",HAKADAN="Shadow Temple",
    JYASINZOU="Spirit Temple",HIDAN="Fire Temple",YDAN="Deku Tree",BDAN="Jabu Jabu's Belly"}
local dungeons={"Deku Tree","Dodongo's Cavern","Jabu Jabu's Belly","Forest Temple","Fire Temple","Water Temple","Shadow Temple","Spirit Temple","Bottom of the Well","Ice Cavern","Gerudo Training Ground","Ganon's Castle","Gerudo Fortress","Treasure Game"}
local areas={"Kokiri Forest","Lost Woods","Sacred Forest Meadow","Lake Hylia","Hyrule Field","Kakariko Village","Graveyard","Goron City","Death Mountain Trail","Death Mountain Crater","Zora's River","Zora's Domain","Zora's Fountain","Gerudo Valley","Hyrule Castle","Desert Colossus","Lon Lon Ranch","Market","Temple of Time","Haunted Wasteland","Castle Grounds"}
local S,dirty
local areaIndex
local function reset()
    S={flags={{},{}},souls={{},{}},itemInfo={},quantities={},compute=true,follow=true,byArea={{},{},{},{}},pin=13,cdirty=true,counts={},seen={},hist={},latest={},options={},settings={},locations={},checked={},ids={},
       total=0,done=0,count={0,0,0,0},got={0,0,0,0},slot={},world=1,age=1,scope=1,group=1,
       region=1,cpage=1,category=1,rworld=1,rpage=1,order=1,opage=1,ogroup=1,dpage=1,
       sworld=1,dworld=1,spage=1,available={1},lastIndex=-1}
    dirty=true
    labels={}
end
reset()
local function options(k)
    local v=S.options[k]
    if v==nil then v=S.slot[k] end
    return value(k,v)
end
local function checked(id)
    if S.otherGame then return end
    id=tonumber(id)
    if not id or S.checked[id] then return end
    S.checked[id]=true
    local rec=S.locations[id]
    if rec then
        S.done=S.done+1
        S.got[rec.world]=S.got[rec.world]+1
        S.cdirty=true
        dirty=true
    end
end
-- A tracker can attach to any player in a multiworld. IDs are local
-- to a game, so check the server's slot_info before using catalogs.
local function otherGame()
    local player=Archipelago.PlayerNumber
    if not player or player<0 or not Archipelago.GetPlayerGame then return end
    local game=Archipelago:GetPlayerGame(player)
    if type(game)=="string" and game~="" and game~="Unknown" and game~="SOH-EXTREME" then
        return game
    end
end
local function rejectSlot(game)
    reset()
    S.otherGame=game
    Tracker:UiHint("ActivateTab","Map")
    print("SOH-EXTREME skipped another game's slot")
end
local function connected(data)
    local game=otherGame()
    if game then return rejectSlot(game) end
    reset()
    data=data or {}
    S.slot=data
    S.options=data.extreme_all_options or {}
    if not next(S.options) then
        for key in pairs(OPTIONS) do S.options[key]=data[key] end
    end
    for _,k in ipairs(keys(S.options)) do
        local val=options(k)
        -- Do not show potentially private connection fields or seed placement plans.
        if not k:lower():find("password") and not k:lower():find("plando") then
            S.settings[#S.settings+1]={human(k).."     /     "..short(val,63),settingGroup(k)}
        end
    end
    local named={}
    for name,id in pairs(data.extreme_location_name_to_id or {}) do named[tonumber(id)]=name end
    local function add(id)
        id=tonumber(id)
        if not id or S.locations[id] then return end
        if not named[id] and not LOCATION_NAMES then ScriptHost:LoadScript("scripts/locations.lua") end
        local name=named[id] or (LOCATION_NAMES and LOCATION_NAMES[id]) or ("AP check "..id)
        local world,label=worldOf(name)
        if world==2 and label:find(" MQ ") then S.hasMQ=true end
        local adult=name.." [Adult]"
        if named[id+70000000]==adult or named[id+10000000]==adult or named[id+60000000]==adult then
            label=label.." [Child]"
        end
        local age=label:find("%[Child%]") and 2 or label:find("%[Adult%]") and 3 or 4
        local kind=label:match("^([^:]+): ") or "Other"
        if kind=="EXTREME" or #kind>26 then kind="Other" end
        local rec={id=id,name=label,world=world,age=age,kind=kind}
        rec.pin,rec.room=areaIndex(rec)
        if rec.room<0 and (rec.pin<=12 or rec.pin==32) and SURVEY and SURVEY[id] then
            rec.room=math.floor(SURVEY[id]/10000000)-1
        end
        rec.roomName=SUB[id] or (rec.room<0 and "Area only" or string.format("Room %02d",rec.room))
        local list=S.byArea[world][rec.pin] or {}
        S.byArea[world][rec.pin]=list
        list[#list+1]=rec
        S.locations[id]=rec
        S.count[world]=S.count[world]+1
        S.total=S.total+1
    end
    local done=Archipelago.CheckedLocations or {}
    local open=Archipelago.MissingLocations or {}
    if #done+#open>0 then
        for _,id in ipairs(done) do add(id) end
        for _,id in ipairs(open) do add(id) end
    elseif data.extreme_active_locations then
        for _,id in ipairs(data.extreme_active_locations) do add(id) end
    else
        for id in pairs(named) do add(id) end
    end
    for _,id in ipairs(done) do checked(id) end
    for x=2,4 do if S.count[x]>0 then S.available[#S.available+1]=x end end
    Tracker:UiHint("ActivateTab","Map")
    S.ready=true
    S.cdirty=true
    print("SOH-EXTREME connected  "..S.total.." checks, "..#S.settings.." settings")
end
-- Classify each distinct receipt once. Scanning every item for every
-- dungeon on every button press can exceed the Lua callback budget.
local function indexItem(name)
    local w,raw=worldOf(name)
    S.itemInfo[name]={world=w,category=category(name)}
    if w>2 then return end
    if raw:find("Soul") then
        local list=S.souls[w]
        list[#list+1]={raw,tones[w]}
        S.soulSort=true
    end
    if not raw:find("^Unlocked Switch:") then return end
    local words=raw:gsub("[^%a ]","")
    for _,d in ipairs(dungeons) do
        if raw:find(d,1,true) or words:find(d:gsub("[^%a ]",""),1,true) then
            local flags=S.flags[w][d] or {}
            local num=raw:match("Flag (%d+)") or "?"
            flags[#flags+1]=num..(raw:match("%[Child%]") and "C" or raw:match("%[Adult%]") and "A" or "")
            S.flags[w][d]=flags
        end
    end
end
local function received(index,id,name,player)
    if S.otherGame then return end
    index=tonumber(index)
    if not index or S.seen[index] then return end
    S.seen[index]=true
    local code=tonumber(id)
    if code then S.quantities[code]=(S.quantities[code] or 0)+1 end
    S.compute=true S.cdirty=true
    local n=NAMES[tonumber(id)] or name or ("Item "..tostring(id))
    if not S.itemInfo[n] then indexItem(n) end
    S.receipts=nil
    S.counts[n]=(S.counts[n] or 0)+1
    S.latest[n]=math.max(S.latest[n] or -1,index)
    if index>S.lastIndex then S.lastIndex=index S.last=n end
    dirty=true
end
local function have(name) return S.counts[name] or 0 end
local function paintIcons()
    local notes={}
    for i=1,74 do
        local n=have(string.format("Song Note %02d",i))
        if n>0 then notes[i]=true end
    end
    local songOff=0
    for id=66,77 do
        local song=NAMES[id]
        local len=SONGS[song]
        local legacy=0
        for x=1,len do if notes[songOff+x] then legacy=legacy+1 end end
        songOff=songOff+len
        notes[song]=legacy
    end
    for k,rec in pairs(ICON_DATA) do
        local name,mode=rec[1],rec[2]
        if mode=="soul" and S.sworld==2 then name=dark..name end
        local n=have(name)
        local badge=n>1 and tostring(n) or ""
        if name=="Bottles" then
            n=0
            for id=54,65 do n=n+have(NAMES[id]) end
            badge=n>0 and tostring(n) or ""
        elseif mode=="song" then
            local w,base=worldOf(name)
            local prefix=w==2 and dark or ""
            local max=SONGS[base]
            local count=math.max(have(prefix.."Progressive "..base),notes[name] or 0)
            if n>0 then count=max end
            badge=count>0 and math.min(max,count).."/"..max or ""
            n=count>=max and 1 or 0
        end
        local o=obj(k)
        if o.Active~=(n>0) then o.Active=n>0 end
        o:SetOverlayColor(gold)
        o:SetOverlayFontSize(13)
        o:SetOverlay(badge)
    end
end
local function showSummary()
    if S.otherGame then
        local message="Wrong slot    /    "..short(S.otherGame,42)
        text("status",message,"#ff9e90")
        text("stream",message,"#ff9e90")
        text("last","Use AP to reconnect with your SOH-EXTREME player name.",gold)
        text("summary1","This slot belongs to "..short(S.otherGame,45)..".",gold)
        text("summary2","The tracker ignored its checks and items.")
        text("summary3","Connect to your SOH-EXTREME slot to load settings.",grey)
        return
    end
    if not S.ready then
        text("stream","OFFLINE",gold)
        text("status","OFFLINE    /    Use the AP button or the SOH-EXTREME launcher",gold)
        text("last","Waiting for a slot. No checks will be sent from this tracker.",grey)
        text("summary1","Gear is shared. Songs, medallions and souls are tracked per world.",mint)
        text("summary2","Use Locations for the active server list and Receipts for every item.")
        text("summary3","Settings are loaded from the connected slot.",grey)
        return
    end
    local totals={}
    for _,w in ipairs(S.available) do
        totals[#totals+1]=worlds[w]:gsub(" World","").."  "..S.got[w].."/"..S.count[w]
    end
    local title=table.concat(totals,"     ")
    local prefix=Archipelago.PlayerNumber and Archipelago.PlayerNumber<0 and "LAST SYNC    " or ""
    text("status",prefix..S.done.." / "..S.total.."    |    "..title,mint)
    text("stream",S.done.." / "..S.total.."     "..title,mint)
    text("last",S.mismatch and ("Unmatched setting    /    "..human(S.mismatch)) or S.last and ("RECEIVED    /    "..short(S.last,81)) or "Waiting for item receipts",gold)
    local hunt=S.slot.triforce_hunt==1 or S.slot.triforce_hunt==true
    local goal=hunt and ("Triforce   "..have("Triforce Piece").." / "..tostring(S.slot.triforce_hunt_pieces_required or "?")) or "Defeat Ganon"
    text("summary1",goal.."     |     Cross-age  "..options("shuffle_cross_age_equipment").."     |     Dark MQ  "..options("dark_world_master_quest"),gold)
    text("summary2","Flags   "..options("switch_flag_item").."     |     Switch checks   "..options("switch_sends_check").."     |     Notes   "..options("song_note_shuffle"))
    text("summary3","APWorld  "..tostring(S.slot.apworld_version or "legacy").."    /    "..#S.settings.." settings    /    "..S.total-S.done.." remaining",grey)
end
local function showSouls()
    local list=S.souls[S.sworld]
    if S.soulSort then
        for _,souls in ipairs(S.souls) do table.sort(souls,function(a,b) return a[1]<b[1] end) end
        S.soulSort=false
    end
    local pages=math.max(1,math.ceil(#list/3))
    S.spages=pages
    text("soulstatus",worlds[S.sworld].."    /    "..#list.." distinct souls     |     Regional copies in Receipts     |     "..S.spage.." / "..pages,tones[S.sworld])
    rows("soultext",list,S.spage,3)
end
local function showDungeons()
    local lines={}
    local prefix=S.dworld==2 and dark or ""
    for _,d in ipairs(dungeons) do
        local n=d
        if d=="Deku Tree" then n="Great Deku Tree" end
        if d=="Jabu Jabu's Belly" then n="Jabu-Jabu's Belly" end
        if d=="Gerudo Training Ground" and S.dworld==1 then n="Training Ground" end
        local line={}
        for _,part in ipairs({"Small Key","Key Ring","Boss Key","Map","Compass"}) do
            local amt=have(prefix..n.." "..part)
            if amt>0 then line[#line+1]=(part=="Small Key" and "Keys  "..amt or part) end
        end
        local flags=S.flags[S.dworld][d] or {}
        table.sort(flags)
        local bits=table.concat(line,"    ")
        lines[#lines+1]={d.."    /    "..(#line>0 and bits or "—")..(#flags>0 and "     •     "..#flags.." flags" or ""),#line+#flags>0 and tones[S.dworld] or grey}
        for i=1,#flags,13 do lines[#lines+1]={"       Flags     "..table.concat(flags,"    ",i,math.min(i+12,#flags)),gold} end
    end
    S.dpages=math.ceil(#lines/14)
    text("dungeonstatus",worlds[S.dworld].."    /    C = Child     A = Adult    /    Page "..S.dpage.." of "..S.dpages,tones[S.dworld])
    rows("dungeon",lines,S.dpage,14)
end

local ages={"Any age","Child","Adult","Unsplit"}
local scopes={"Missing","Reachable","Checked","All"}
areaIndex=function(r)
    local packed=PINS[r.id]
    if packed then return math.floor(packed/128),packed%128-1 end
    return #AREAS,-1
end
local function included(r)
    return S.age==1 or r.age==S.age or r.age==4
end
local function listFor(w,k)
    return S.byArea[w][k] or {}
end
-- Scene numbers are taken from SoH's scene table, including its alternate market setups.
-- Shared interiors are selected only with a known source.
local scenes={
    [0]=1,[1]=2,[2]=3,[3]=4,[4]=5,[5]=6,[6]=7,[7]=8,[8]=9,[9]=10,[10]=11,[11]=12,[12]=32,[13]=11,[14]=11,[15]=11,[16]=17,
    [17]=1,[18]=2,[19]=3,[20]=4,[21]=5,[22]=6,[23]=7,[24]=8,[25]=11,[26]=11,
    [27]=17,[28]=17,[29]=17,[30]=17,[31]=17,[32]=17,[33]=17,[34]=17,[35]=19,[36]=19,[37]=19,
    [38]=13,[39]=13,[40]=13,[41]=13,[42]=21,[43]=17,
    [45]=13,[46]=24,[47]=27,[48]=21,[49]=17,[50]=17,[51]=17,[52]=13,[53]=17,[54]=20,[55]=21,[56]=29,[57]=30,[58]=22,
    [63]=22,[64]=22,[65]=22,
    [67]=19,
    [69]=18,[70]=18,
    [73]=29,[74]=18,[75]=17,[76]=20,[77]=17,[78]=21,[79]=11,
    [80]=21,[81]=16,[82]=21,[83]=22,[84]=26,[85]=13,[86]=15,[87]=29,[88]=27,[89]=28,[90]=30,[91]=14,[92]=34,[93]=31,[94]=33,[95]=18,[96]=23,[97]=25,[98]=24,[99]=20,[100]=18
}
local function scenePin(scene,previous)
    if scene==44 or scene==66 then
        if previous==21 or previous==17 then return previous end
    elseif scene==72 then
        if previous==21 or previous==22 then return previous end
    elseif scene>=59 and scene<=62 then
        return previous
    else return scenes[scene] end
end
local function detail(w,groups)
    local room=tonumber(S.where:match("^Room (%d+)$"))
    local dungeon=S.pin<=12
    local mq=w==2 and S.pin~=11 and (S.options.dark_world_master_quest==1 or S.options.dark_world_master_quest==true or S.hasMQ)
    local maps=MINIS and not (mq and dungeon) and MINIS[S.pin*128+(dungeon and room and room+1 or 0)]
    local floor=cycle(S.floor or 1,0,maps and #maps or 1)
    local path=maps and maps[floor][1] or (S.pin<=34 and ("images/plans/p"..S.pin.."_0.png") or "images/map.png")
    if S.image~=path then
        obj("mini").Icon=ImageReference:FromPackRelativePath(path)
        S.image=path
    end
    local caption=AREAS[S.pin]
    if maps then
        if room and dungeon then caption=caption.."  /  "..S.where end
        if #maps>1 then caption=caption.."  /  "..maps[floor][2] end
    elseif mq and dungeon then caption=caption.." MQ  /  Area overview"
    elseif dungeon and not room and MINIS then caption="Select a room for its minimap"
    else caption=caption.."  /  Area overview" end
    text("minititle",caption,gold,12)
    text("scene",(S.follow and "Following   " or "Manual   ")..(S.live or "Waiting for SoH").."     /     "..worlds[w],tones[w],13)
    text("roomheader",(S.group==1 and "Rooms" or "Types").."    /    matching checks     •     Select a group below",grey,13)
    SOHSetButton("follow",S.follow)
    SOHSetButton("autoScene",S.follow)
    SOHSetButton("allRooms",S.where=="All")
    SOHSetButton("floor",maps~=nil and #maps>1)
    local start=math.floor(math.max(0,S.region-2)/40)*40
    S.groupStart=start
    for i=1,40 do
        local k=S.groupkeys[start+i+1]
        local title=k and k:gsub("^[A-Z][A-Z]+ ",""):gsub("^Kak ",""):gsub("^Market ",""):gsub("^Graveyard ","") or ""
        local name=k and (short(title,13).."  "..#groups[k]) or ""
        local o=obj("room"..i)
        local selected=k~=nil and S.where==k
        SOHSetButton("room"..i,selected)
        o:SetOverlayAlign("center")
        o:SetOverlayFontSize(#name>13 and 10 or 12)
        o:SetOverlayColor(selected and gold or mint)
        o:SetOverlay(name)
    end
end
local function stateOf(r,ready)
    if S.checked[r.id] then return "done" end
    if not ready or S.logic.unknown[r.id] then return "wait" end
    return S.logic.ok[r.id] and "go" or "stop"
end
local ranks={done=0,stop=1,wait=2,go=3}
local function colorMarker(code,j,tone,selected)
    local o=obj(code..j)
    local path="images/"..code..tone..(selected and "1" or "0")..".png"
    o.Icon=ImageReference:FromPackRelativePath(path)
end
-- PopTracker caps Lua instructions per callback. Refresh the overview in
-- batches and reuse it while browsing, so page clicks never rescan a world.
local function mapReady()
    return S.ready and S.logic and Archipelago.PlayerNumber>=0
end
local function prepareMap()
    local w=S.available[S.world]
    local ready=mapReady()
    local cache=S.mapCounts
    if not cache or cache.world~=w or cache.ready~=ready or cache.logic~=S.logic or
       cache.age~=S.age or cache.done~=S.done then
        cache={world=w,ready=ready,logic=S.logic,age=S.age,done=S.done,groups={},area=1,index=1}
        S.mapCounts=cache
        S.cdirty=true
    end
    local budget=3200
    while cache.area<=#AREAS do
        local j=cache.area
        local rows=listFor(w,j)
        local a=cache.groups[j]
        if not a then
            a={best="done",reachable=0,left=0,rooms={}}
            cache.groups[j]=a
        end
        local last=math.min(#rows,cache.index+budget-1)
        for i=cache.index,last do
            local r=rows[i]
            if included(r) and not S.checked[r.id] then
                local tone=stateOf(r,ready)
                a.left=a.left+1
                if tone=="go" then a.reachable=a.reachable+1 end
                if ranks[tone]>ranks[a.best] then a.best=tone end
                local k=r.roomName
                if ranks[tone]>ranks[a.rooms[k] or "done"] then a.rooms[k]=tone end
            end
        end
        budget=budget-(last-cache.index+1)
        if last==#rows then cache.area=j+1 cache.index=1 else cache.index=last+1 end
        if budget<=0 then return false end
    end
    return true
end
local function paintMap(ready)
    local states=S.mapCounts.groups
    for j=1,#AREAS do
        local a=states[j]
        local best,reachable,left=a.best,a.reachable,a.left
        local tab=obj("area"..j)
        SOHSetButton("area"..j,S.pin==j)
        tab:SetOverlayAlign("center")
        tab:SetOverlayColor(best=="go" and mint or best=="stop" and "#ff9e90" or best=="wait" and gold or grey)
        tab:SetOverlayFontSize(10)
        tab:SetOverlay(not S.ready and "" or left==0 and "–" or (ready and (reachable.." / ") or "")..left)
        colorMarker("pin",j,best,S.pin==j)
    end
    for j,v in ipairs(SPOTS) do
        colorMarker("spot",j,states[v[1]].rooms[v[2]] or "done",S.pin==v[1] and S.where==v[2])
    end
end
-- One item per screen cell. Unplaced checks stay available in the list.
local painted,planImage={},nil
local function location(r)
    local n=SURVEY and SURVEY[r.id]
    if n then return n%1000,math.floor(n/1000)%1000,math.floor(n/1000000)%10 end
end
local function resetFocus()
    S.cell=nil S.zoom=nil S.cpage=1
end
-- Nine overlapping 2x views, indexed left to right and top to bottom.
local function setView(col,row)
    local zoom=1+math.min(2,math.max(0,col))+3*math.min(2,math.max(0,row))
    if zoom~=S.zoom then
        S.zoom=zoom S.cell=nil S.cpage=1 dirty=true
    end
end
local function pan(dx,dy)
    if not S.zoom then return end
    local n=S.zoom-1
    setView(n%3+dx,math.floor(n/3)+dy)
end
local function focusAt(x,y)
    -- Map midpoint (430,200) is the center view. Adjacent views
    -- overlap by half their width and height.
    setView(math.floor(x/215-0.5),math.floor(y/100-0.5))
end
local function changeZoom()
    if S.pin==35 then return end
    if S.zoom then
        S.zoom=nil S.cell=nil S.cpage=1 dirty=true
        return
    end
    local x,y
    local bucket=S.buckets and S.buckets[S.cell or -1]
    if bucket then x,y=location(bucket.rows[1]) end
    if not x and S.where~="All" and S.anchor then x,y=S.anchor[1],S.anchor[2] end
    focusAt(x or 430,y or 200)
end
function SOHCellClick(j,right)
    if not S.buckets or S.pin==35 then return end
    local x,y=(j-1)%43,math.floor((j-1)/43)
    if right and not S.zoom then
        focusAt(x*20+10,y*20+10)
    elseif S.zoom and (right or not S.buckets[j]) then
        -- Click the outer thirds to move, including diagonal motion in corners.
        local dx=x<14 and -1 or x>=29 and 1 or 0
        local dy=y<7 and -1 or y>=13 and 1 or 0
        if dx==0 and dy==0 then S.cell=nil S.cpage=1 dirty=true
        else pan(dx,dy) end
    else
        if S.cell==j or not S.buckets[j] then S.cell=nil else S.cell=j end
        S.cpage=1 dirty=true
    end
end
local locator={"Object","Entrance","Spawn","Room"}
local function regional(list,ready)
    local zoom=S.zoom or 0
    local img=S.pin==35 and "images/map.png" or ("images/plans/p"..S.pin.."_"..zoom..".png")
    if planImage~=img then
        obj("planBase").Icon=ImageReference:FromPackRelativePath(img)
        planImage=img
    end
    for p=1,35 do
        SOHSetButton("region"..p,p==S.pin)
    end
    local scale,dx,dy=1,0,0
    if zoom>0 then scale,dx,dy=2,430*((zoom-1)%3),200*math.floor((zoom-1)/3) end
    local cells,loose,visible={}, {},0
    local xx,yy,n=0,0,0
    for _,rec in ipairs(list) do
        local x,y,where=location(rec)
        if x then
            xx=xx+x yy=yy+y n=n+1
            local a,b=math.floor((x*scale-dx)/20),math.floor((y*scale-dy)/20)
            if a>=0 and a<43 and b>=0 and b<20 then
                visible=visible+1
                local index=b*43+a+1
                local t=cells[index] or {tone="done",rows={}}
                cells[index]=t
                local tone=stateOf(rec,ready)
                if ranks[tone]>ranks[t.tone] then t.tone=tone end
                t.rows[#t.rows+1]=rec
            end
        else loose[#loose+1]=rec end
    end
    S.anchor=n>0 and {xx/n,yy/n} or nil
    S.buckets=cells
    if S.cell and S.cell>0 and not cells[S.cell] then S.cell=nil end
    for j in pairs(painted) do
        if not cells[j] then
            local c=SOHCells[j]
            c.Icon=ImageReference:FromPackRelativePath("images/emptyCell.png")
            c.Name=""
            painted[j]=nil
        end
    end
    for j,t in pairs(cells) do
        local count=#t.rows
        local style=t.tone..(S.cell==j and "1" or "0")
        local title={}
        for i=1,math.min(count,5) do
            local rec=t.rows[i]
            title[#title+1]=rec.name
        end
        if count>5 then title[#title+1]="+"..(count-5).." more" end
        local name=table.concat(title,"\n")
        local tag=name..style
        if painted[j]~=tag then
            local c=SOHCells[j]
            c.Icon=ImageReference:FromPackRelativePath("images/local"..style.."_"..math.min(count,51)..".png")
            c.Name=name
            painted[j]=tag
        end
    end
    local col,row=(zoom-1)%3,math.floor((zoom-1)/3)
    SOHSetButton("panLeft",zoom>0 and col>0)
    SOHSetButton("panRight",zoom>0 and col<2)
    SOHSetButton("panUp",zoom>0 and row>0)
    SOHSetButton("panDown",zoom>0 and row<2)
    SOHSetButton("planZoom",zoom>0)
    SOHSetButton("planFollow",S.follow)
    SOHSetButton("planLoose",S.cell==0)
    SOHSetButton("planShow",S.cell==nil and S.where=="All" and zoom==0)
    local label=short(AREAS[S.pin],20)..(zoom>0 and "  2x" or "")
    text("planTitle",label.."   "..visible.." pinned   "..#loose.." unpinned",gold,#label>13 and 10 or 12)
    if S.cell==0 then return loose end
    if S.cell then return cells[S.cell].rows end
    return list
end

local function showChecks()
    local w=S.available[S.world]
    
    local ready=mapReady()
    if not ready then S.logicValid=false else S.logicValid=true end
    if not S.pin or (S.pin==0) then S.pin=13 end
    if S.cdirty then paintMap(ready) S.cdirty=false end
    local groups,all={},{}
    for _,r in ipairs(listFor(w,S.pin)) do
        local done=S.checked[r.id]
        if included(r) and (S.scope==4 or S.scope==1 and not done or S.scope==2 and not done and ready and S.logic.ok[r.id] or S.scope==3 and done) then
            local k=S.group==1 and r.roomName or r.kind
            local group=groups[k] or {}
            groups[k]=group
            group[#group+1]=r
            all[#all+1]=r
        end
    end
    if S.where and S.where~="All" then groups[S.where]=groups[S.where] or {} end
    S.groupkeys=keys(groups)
    table.insert(S.groupkeys,1,"All")
    groups.All=all
    S.region=1
    for j,k in ipairs(S.groupkeys) do if k==S.where then S.region=j end end
    S.where=S.groupkeys[S.region]
    detail(w,groups)
    SOHSetButton("cWorld",#S.available>1)
    SOHSetButton("cBack",#S.groupkeys>1)
    SOHSetButton("cForward",#S.groupkeys>1)
    if S.otherGame then
        regional({},false)
        S.cpages=1
        SOHSetButton("cPrev",false) SOHSetButton("cNext",false)
        text("caption1","Waiting for SOH-EXTREME",gold,15)
        text("caption2","Wrong game selected",grey,13)
        text("caption3","Change the player name in AP",grey,12)
        text("checkstatus1","Archipelago    /    Wrong slot","#ff9e90",13)
        text("checkstatus2",short(S.otherGame,43),gold,15)
        text("checkstatus3","This map needs a SOH-EXTREME slot.",grey,13)
        rows("checkrow",{
            {"1. Click AP to disconnect."},
            {"2. Click AP again and keep the same server."},
            {"3. Enter your SOH-EXTREME player name."},
            {"4. Connect to load your checks and items."},
        },1,16)
        return
    end
    local list=regional(groups[S.where],ready)
    local hits=0
    if ready then
        -- Stable partition keeps nearby checks in order within each group.
        local first,rest={},{}
        for _,rec in ipairs(list) do
            if S.logic.ok[rec.id] then first[#first+1]=rec else rest[#rest+1]=rec end
        end
        hits=#first
        for _,rec in ipairs(rest) do first[#first+1]=rec end
        list=first
    end
    text("caption1",AREAS[S.pin],gold,15)
    text("caption2",S.where=="All" and worlds[w].."  /  "..ages[S.age] or short(S.where,33),"#e1f1eb",13)
    text("caption3",S.ready and (#list.." "..scopes[S.scope]:lower()..(ready and (S.engine=="Unmatched slot" and "    /    Unknown" or "    /    "..hits.." reachable") or "    /    Offline")) or "Connect to Archipelago",ready and mint or grey,12)
    S.cpages=math.max(1,math.ceil(#list/8))
    SOHSetButton("cPrev",S.cpages>1)
    SOHSetButton("cNext",S.cpages>1)
    S.cpage=math.min(S.cpage,S.cpages)
    text("checkstatus1",worlds[w].."   /   "..ages[S.age].."   /   "..scopes[S.scope].."   /   "..(ready and S.engine or "Offline"),tones[w],13)
    text("checkstatus2",AREAS[S.pin].."    •    "..#list.." checks    /    Page "..S.cpage.." of "..S.cpages,gold,15)
    text("checkstatus3",S.cell and (S.cell==0 and "Unpinned checks   /   All checks to return" or "Selected square    /    Click again to clear    /    Right-click to zoom") or (S.group==1 and "Room" or "Type").."   "..S.region.." / "..#S.groupkeys.."     "..S.where.."    |    Select a square",grey,12)
    for x=1,8 do
        local rec=list[(S.cpage-1)*8+x]
        local line,detail,color="","",grey
        if rec then
            local hit=ready and S.logic.ok[rec.id]
            local tone=stateOf(rec,ready)
            local status=S.checked[rec.id] and "Done" or hit and "Reachable" or tone=="wait" and "Unknown" or "Blocked"
            color=S.checked[rec.id] and grey or hit and mint or tone=="wait" and gold or "#ff9e90"
            line=rec.name
            if #line>68 then
                local split=line:sub(1,62):match("^.*() ") or 60
                detail=line:sub(split).."   /   "
                line=line:sub(1,split-1)
            end
            local _,_,method=location(rec)
            local hint=S.cell and S.cell>0 and method and ("   /   "..locator[method]) or ""
            detail=detail..status..hint.."   /   "..rec.roomName.."   /   #"..rec.id
        elseif x==1 then
            line=not S.ready and "Connect to Archipelago to load checks." or S.scope==2 and not ready and "Connect with the AP button to load logic." or "No matching checks in this view."
        end
        text("checkrow"..(x*2-1),line,color==mint and mint or "#e3f1ef",#line>57 and 12 or 14)
        text("checkrow"..(x*2),detail,color,#detail>62 and 10 or 12)
    end
end
local function selectPin(j)
    resetFocus()
    S.pin=j
    S.floor=1
    S.where=nil
    S.cpage=1
    S.cdirty=true
    dirty=true
end
local interiors={
    [16]="Market Treasure Chest Game",[38]="KF Know It All House",[39]="KF House of Twins",
    [40]="KF Mido's House",[41]="KF Saria's House",[42]="Kak Carpenter Boss House",
    [43]="Market Man in Green House",[45]="KF Kokiri Shop",[46]="GC Shop",[47]="ZD Shop",
    [48]="Kak Potion Shop Front",[49]="Market Potion Shop",[50]="Market Bombchu Shop",
    [51]="Market Mask Shop",[52]="KF Link's House",[53]="Market Dog Lady House",
    [54]="LLR Stables",[55]="Kak Impas House",[56]="LH Lab",[57]="GV Carpenter Tent",
    [58]="Graveyard Dampes House",[63]="Graveyard Heart Piece Grave",[64]="Graveyard Shield Grave",
    [65]="Graveyard Composers Grave",[73]="LH Fishing Hole",[74]="HC Garden",
    [75]="Market Bombchu Bowling",[76]="LLR Talons House",[77]="Market Guard House",
    [78]="Kak Granny's Potion Shop",[80]="Kak House of Skulltula"
}
local function followScene()
    if not S.livePin then return end
    selectPin(S.livePin)
    S.group=1
    if S.room and S.room>=0 and S.livePin<=12 and S.scene<16 then
        S.where=string.format("Room %02d",S.room)
    end
    if interiors[S.scene] then S.where=interiors[S.scene] end
    if S.scene==72 then S.where=S.pin==21 and "Kak Windmill" or "Graveyard Dampes Grave" end
    if S.scene==66 then S.where=S.pin==17 and "Market Shooting Gallery" or "Kak Shooting Gallery" end
    if S.scene==44 then S.where=S.pin==17 and "Market Bazaar" or "Kak Bazaar" end
    Tracker:UiHint("ActivateTab","Area maps")
end
local function onScene(data)
    if type(data.scene)~="number" or data.scene<0 or (S.scene==data.scene and S.room==data.room) then return end
    S.scene=data.scene
    S.room=data.room
    S.livePin=scenePin(data.scene,S.livePin)
    S.live=(S.livePin and AREAS[S.livePin] or "Scene "..data.scene)..(S.room and S.room>=0 and ("  /  Room "..S.room) or "")
    if S.follow then followScene() end
end
local function bounce(packet)
    local data=packet.data or packet
    if not S.ready or type(data)~="table" or data.soh_extreme_map~=1 or data.slot~=Archipelago.PlayerNumber
       or tostring(data.seed)~=tostring(Archipelago.Seed) or data.total~=S.total then return end
    onScene(data)
    S.stale=0
    dirty=true
    S.cdirty=true
end
Archipelago:AddBouncedHandler("SOH optional scene",bounce)
local function showReceipts()
    local groups={"All items","Souls","Switch flags","Keys and dungeon items","Songs and medals","Other"}
    local list=S.receipts
    if not list then
        list={}
        for name,info in pairs(S.itemInfo) do
            if (S.rworld==1 or S.rworld-1==info.world) and (S.category==1 or info.category==S.category) then
                list[#list+1]={have(name).." x     "..name,tones[info.world],S.latest[name],name}
            end
        end
        if S.order==1 then table.sort(list,function(a,b)return a[3]>b[3]end)
        else table.sort(list,function(a,b)return a[4]<b[4]end) end
        S.receipts=list
    end
    S.rpages=math.max(1,math.ceil(#list/15))
    text("receiptstatus",({"All worlds","Shared + Light","Dark World"})[S.rworld].."    /    "..groups[S.category].."    /    "..(S.order==1 and "Latest" or "A to Z").."    /    "..#list.." types    /    "..S.rpage.." of "..S.rpages,gold)
    rows("receipt",list,S.rpage,15)
end
local function showSettings()
    local groups={"All options","Souls","Checks","Dungeons and entrances","Worlds and songs","Other"}
    local list={}
    for _,r in ipairs(S.settings) do
        if S.ogroup==1 or S.ogroup==r[2] then list[#list+1]={r[1],#list%2==0 and mint or "#d7e7ed"} end
    end
    S.opages=math.max(1,math.ceil(#list/15))
    text("optionstatus",groups[S.ogroup].."    /    "..#list.." settings    /    Page "..S.opage.." of "..S.opages,gold)
    rows("option",list,S.opage,15)
end
local function press(k)
    if k=="cWorld" and #S.available<2 then return end
    if (k=="cBack" or k=="cForward") and (not S.groupkeys or #S.groupkeys<2) then return end
    local delta=k:find("Prev") and -1 or 1
    local id=k:sub(1,1)
    if k:find("Prev") or k:find("Next") then
        S[id.."page"]=cycle(S[id.."page"],delta,S[id.."pages"] or 1)
    elseif id=="c" then
        resetFocus()
        S.cdirty=true S.floor=1
        if k=="cWorld" then S.world=cycle(S.world,1,#S.available)
        elseif k=="cAge" then S.age=cycle(S.age,1,4)
        elseif k=="cScope" then S.scope=cycle(S.scope,1,4)
        elseif k=="cGroup" then S.group=cycle(S.group,1,2)
        else S.region=cycle(S.region,k=="cBack" and -1 or 1,#(S.groupkeys or {})) S.where=S.groupkeys[S.region] end
        if k=="cWorld" and S.available[S.world]>=3 then S.pin=4 end
        if k~="cBack" and k~="cForward" then S.cdirty=true S.where=nil end
        S.cpage=1
    elseif k=="sWorld" or k=="dWorld" then
        S[id.."world"]=cycle(S[id.."world"],1,2)
        S[id.."page"]=1
    elseif k=="oGroup" then S.ogroup=cycle(S.ogroup,1,6) S.opage=1
    elseif id=="r" then
        S.receipts=nil
        if k=="rWorld" then S.rworld=cycle(S.rworld,1,3)
        elseif k=="rCategory" then S.category=cycle(S.category,1,6)
        else S.order=cycle(S.order,1,2) end
        S.rpage=1
    end
    dirty=true
end
local function bind(code,action)
    local b=assert(SOHButtons[code],code)
    b.OnLeftClickFunc=action
    b.OnRightClickFunc=action
end
for _,k in ipairs({"sWorld","sPrev","sNext","dWorld","dPrev","dNext","cWorld","cAge","cScope","cGroup","cBack","cForward","cPrev","cNext","oGroup","oPrev","oNext","rWorld","rCategory","rOrder","rPrev","rNext"}) do
    bind(k,function() press(k) end)
end
bind("panLeft",function() pan(-1,0) end)
bind("panRight",function() pan(1,0) end)
bind("panUp",function() pan(0,-1) end)
bind("panDown",function() pan(0,1) end)
bind("region0",function() Tracker:UiHint("ActivateTab","Map") end)
for j=1,#AREAS do
    local function choose() selectPin(j) S.group=1 end
    bind("region"..j,choose)
    bind("pin"..j,choose)
    bind("area"..j,choose)
end
for j,v in ipairs(SPOTS) do
    bind("spot"..j,function()
        selectPin(v[1]) S.group=1 S.where=v[2]
    end)
end
for j=1,40 do
    bind("room"..j,function()
        local key=S.groupkeys and S.groupkeys[(S.groupStart or 0)+j+1]
        if not key then return end
        resetFocus()
        S.where=key S.cdirty=true S.floor=1 dirty=true
    end)
end
local function toggleFollow()
    S.follow=not S.follow
    if S.follow then followScene() end
    dirty=true
end
local function allRooms()
    resetFocus() S.cdirty=true S.where=nil S.floor=1 dirty=true
end
bind("follow",toggleFollow)
bind("autoScene",toggleFollow)
bind("planFollow",toggleFollow)
bind("allRooms",allRooms)
bind("planShow",allRooms)
bind("planZoom",changeZoom)
bind("planLoose",function()
    if S.cell==0 then S.cell=nil else S.cell=0 end
    S.cpage=1 dirty=true
end)
bind("inspect",function() Tracker:UiHint("ActivateTab","Area maps") end)
bind("floor",function() S.floor=(S.floor or 1)+1 dirty=true end)
local function draw()
    dirty=false
    showSummary()
    paintIcons()
    showSouls()
    showDungeons()
    showChecks()
    showReceipts()
    showSettings()
end
-- The first frame runs after PopTracker has restored saved item overlays.
-- Drawing at script load would cache blank labels before autosave fills them.
local clock,wasOnline=0.08,false
ScriptHost:AddOnFrameHandler("SOH updates",function(elapsed)
    -- Some clients populate slot_info after the clear callback.
    if S.ready and not S.gameChecked and Archipelago.PlayerNumber>=0 then
        local game=otherGame()
        if game then rejectSlot(game) else S.gameChecked=true end
    end
    if S.stale then
        S.stale=S.stale+elapsed
        if S.stale>25 then
            S.live=nil S.scene=nil S.livePin=nil S.stale=nil S.cdirty=true dirty=true
        end
    end
    if S.ready and Archipelago.PlayerNumber>=0 and (not S.logic or S.compute or S.lastAge~=S.age or S.lastDone~=S.done) then
        if S.compute or S.lastAge~=S.age or S.lastDone~=S.done then S.result=nil end
        S.lastAge=S.age S.lastDone=S.done
        if not S.engine then text("status","Loading local logic for "..S.total.." checks",gold) end
        S.logic=SOHLocalLogic(S)
        if S.logic then dirty=true S.cdirty=true end
        return
    end
    clock=clock+elapsed
    local online=Archipelago.PlayerNumber>=0
    if online~=wasOnline then if not online then S.logic=nil end S.cdirty=true dirty=true wasOnline=online end
    if dirty and not prepareMap() then return end
    if clock<0.08 then return end
    clock=0
    if dirty then draw() end
end)
Archipelago:AddClearHandler("SOH slot",connected)
Archipelago:AddItemHandler("SOH item",received)
Archipelago:AddLocationHandler("SOH check",checked)
