from pathlib import Path
import ctypes as c,json,sys
d=Path(__file__).resolve().parent
import os
os.chdir(d)
import os,ctypes.util
lib=c.CDLL(os.environ.get("LUA54_DLL") or ctypes.util.find_library("lua5.4") or 'lua54.dll')
def fn(name,ret,*types):
 f=getattr(lib,name);f.restype=ret;f.argtypes=types;return f
V=c.c_void_p;I=c.c_int;S=c.c_char_p
L=fn('luaL_newstate',V)()
fn('luaL_openlibs',None,V)(L)
def run(code):
 result=fn('luaL_loadstring',I,V,S)(L,code.encode()) or fn('lua_pcallk',I,V,I,I,I,V,V)(L,0,0,0,None,None)
 if result:raise ValueError(fn('lua_tolstring',S,V,I,V)(L,-1,None).decode())
def lua(v):
 if isinstance(v,dict):return '{'+','.join('['+lua(k)+']='+lua(x) for k,x in v.items())+'}'
 if isinstance(v,list):return '{'+','.join(map(lua,v))+'}'
 if v==None:return 'nil'
 return json.dumps(v,ensure_ascii=False)
def read(k):return json.loads((d/k).read_text(encoding='utf-8-sig'))
init=read('pack/items/atlas.json')
run('available='+lua({x['codes']:True for x in init})+"""
ImageReference={FromPackRelativePath=function(s,p)return p end};Tracker={UiHint=function(_,k,v) if k=="ActivateTab" then currentTab=v end end}; Archipelago={PlayerNumber=-1};ScriptHost={};cache={}
function Tracker:FindObjectForCode(k)
 assert(available[k],k)
 if cache[k]==nil then
  cache[k]={Active=false,SetOverlay=function(o,t)o.v=t end,SetOverlayAlign=function()end,SetOverlayFontSize=function()end,SetOverlayColor=function()end}
 end
 return cache[k]
end
function ScriptHost:LoadScript(p)dofile("pack/"..p)end
function ScriptHost:AddOnFrameHandler(n,f)
 refresh=function(t)
  f(t)
  for i=1,160 do
   f(1)
   if state and state.logic and state.mapCounts and state.mapCounts.logic==state.logic and state.mapCounts.done==state.done and state.mapCounts.area>#AREAS then break end
  end
 end
end

function Archipelago:AddClearHandler(n,f)connect=f end
function Archipelago:AddItemHandler(n,f)item=f end
function Archipelago:AddLocationHandler(n,f)check=f end
dofile("pack/scripts/catalog.lua")
function Archipelago:AddBouncedHandler(k,f)bounce=f end
dofile("pack/scripts/pins.lua")
function ScriptHost:CreateLuaItem()
 return {SetOverlay=function(o,t)o.v=t end,SetOverlayAlign=function()end,SetOverlayColor=function()end,SetOverlayFontSize=function()end}
end
dofile("pack/scripts/survey.lua")
dofile("pack/scripts/buttons.lua")
dofile("pack/scripts/cells.lua")
dofile("pack/scripts/logic.lua")
local solve=SOHLocalLogic
function SOHLocalLogic(s) state=s return solve(s) end
dofile("pack/scripts/atlas.lua")
-- PopTracker restores overlays between loading the pack and the first frame.
Tracker:FindObjectForCode("checkrow1").v="Stale location"
Tracker:FindObjectForCode("status").v="Stale connection"
refresh(1)
assert(cache.checkrow1.v:find("Connect to Archipelago") and cache.checkrow2.v:match("^%s*$") and cache.status.v:find("OFFLINE"))
print("PASS offline labels after restoring a save")
""")


# Item gates, receipt multiplicity, cycle, unknown, and separate child/adult paths.
run("""
Archipelago.PlayerNumber=1
Archipelago.Seed="demo"
Archipelago.CheckedLocations={}
Archipelago.MissingLocations={123,124,125,126,127,128}
local slot={extreme_location_name_to_id={A=123,B=124,C=125,D=126,E=127,F=128},
 poptracker_logic={v=1,g="i2 39 2;o3 2 4;a4 3 1;o5 -1;t6 2 2 3 5;o7 8;o8 7",
 c="123 1 0;124 0 4;125 5 0;126 0 6;127 7 8"}}
connect(slot);refresh(1)
assert(state.logic.ok[123] and not state.logic.ok[124] and state.logic.unknown[125])
assert(state.logic.unknown[128] and not state.logic.ok[127] and not state.logic.unknown[127])
item(0,39);item(0,39);refresh(1);assert(not state.logic.ok[124])
item(1,39);refresh(1);assert(state.logic.ok[124] and state.logic.ok[126])
SOHButtons.cAge.OnLeftClickFunc();refresh(1);assert(state.logic.ok[123] and not state.logic.ok[124])
SOHButtons.cAge.OnLeftClickFunc();refresh(1);assert(not state.logic.ok[123] and state.logic.ok[124])
bounce({data={soh_extreme_map=1,slot=1,seed="demo",valid=1,ids={127},total=6,scene=52,room=0}})
refresh(28);assert(state.logic.ok[124] and not state.logic.ok[127])
check(124);check(124);refresh(1);assert(state.done==1 and not state.logic.ok[124])
connect(slot);refresh(1);assert(state.done==0 and not state.logic.ok[124])
connect({});refresh(1);assert(state.engine=="Unmatched slot" and state.logic.unknown[123])
print('PASS standalone logic and reset')
""")


# A fresh 4.0 roll can change unused Boss Key options and shuffle vanilla
# shelf contents while keeping the same checks. Neither the active mode
# nor the number of locations alone determines which rules apply.
run("""
local original=SOH_PROFILES
local p={triforce_hunt=1,ganons_castle_boss_key=1,shuffle_cross_age_equipment=1,
         ganons_castle_boss_key_stones_required=2,
         ganons_castle_boss_key_medallions_required=4,
         ganons_castle_boss_key_dungeon_rewards_required=5,
         ganons_castle_boss_key_dungeons_required=3,
         ganons_castle_boss_key_skull_tokens_required=40,
         ganons_castle_boss_key_greg_modifier=1}
SOH_PROFILES={{options=p,g="s2 1 1;s3 2 1;a4 2 5;i5 39 1",
               c="123 2 0;124 3 0;125 4 0",
               shelves={"A","B"},goods={"Shield","Tunic"}}}
Archipelago.MissingLocations={123,124,125}
local stock={A="Shield",B="Tunic"}
local function test(k,v,match)
    local opts={}
    for key,value in pairs(p) do opts[key]=value end
    if k then opts[k]=v end
    connect({extreme_all_options=opts,shop_vanilla_items=stock})
    refresh(1)
    if match then
        assert(state.engine=="Pack logic",k)
    else
        assert(state.engine=="Unmatched slot" and state.logic.unknown[123])
        assert(state.mismatch and state.mismatch:find(k,1,true),k)
    end
end
for key,value in pairs(p) do
    if key:find("^ganons_castle_boss_key_") then test(key,0,true) end
end
assert(state.logic.ok[123] and not state.logic.ok[124] and not state.logic.ok[125])
item(0,39);refresh(1);assert(state.logic.ok[125])
stock={A="Tunic",B="Shield"}
test(nil,nil,true)
assert(state.logic.ok[124] and not state.logic.ok[123] and not state.logic.ok[125])
test("shuffle_cross_age_equipment",0,false)
test("triforce_hunt",0,false)
p.triforce_hunt=0
local suffix={"stones","medallions","dungeon_rewards","dungeons","skull_tokens"}
for mode=0,7 do
    p.ganons_castle_boss_key=mode
    for n,field in ipairs(suffix) do
        test("ganons_castle_boss_key_"..field.."_required",0,mode~=n+2)
    end
    test("ganons_castle_boss_key_greg_modifier",0,mode<3 or mode==7)
end
stock={A="Tunic"}
test("shop_vanilla_items",nil,false)
SOH_PROFILES=original
print("PASS legacy options and slot-specific vanilla purchases")
""")

# A regression against the actual bundled 4.0 graph, with only the seven
# Saria's House locations from the map. No player configuration is needed.
run("""
local profile
for _,p in ipairs(SOH_PROFILES) do
    local _,separators=p.c:gsub(";","")
    if separators==5234 and p.options.triforce_hunt==1 then profile=p break end
end
assert(profile and profile.shelves)
local opts,stock={},{}
for k,v in pairs(profile.options) do opts[k]=v end
opts.tricks_in_logic=profile.tricks
opts.song_note_songs=profile.notes
opts.frozen_starting_time=3
opts.rainbow_bridge=2
opts.rainbow_bridge_stones_required=4
opts.ganons_castle_boss_key_medallions_required=1
opts.ganons_castle_boss_key_dungeon_rewards_required=8
opts.ganons_castle_boss_key_dungeons_required=2
opts.ganons_castle_boss_key_skull_tokens_required=37
for i,name in ipairs(profile.shelves) do stock[name]=profile.goods[i] end
Archipelago.MissingLocations={1598,1599,1600,1601,31001095,51001095,80000072}
connect({extreme_all_options=opts,required_trials=profile.trials,shop_vanilla_items=stock})
item(0,149)
refresh(1)
assert(state.engine=="Pack logic" and not next(state.logic.unknown))
for _,id in ipairs({1598,1599,1600,1601,31001095}) do assert(state.logic.ok[id],id) end
assert(not state.logic.ok[51001095] and not state.logic.ok[80000072])
print("PASS Saria's House 4.0")
""")

# PopTracker can connect to a different game in the same room. A foreign
# slot must never be interpreted as matching SoH checks, even if IDs overlap.
run("""
local game="TUNIC"
function Archipelago:GetPlayerGame(player) assert(player==1) return game end
Archipelago.MissingLocations={123,124}
Archipelago.CheckedLocations={125}
local own={poptracker_logic={v=1,g="i2 149 1",c="123 2 0;124 0 1;125 1 1"}}
state=nil
connect({shuffle_enemy_drops=1})
item(0,149,"Grass",1);check(123);refresh(1)
-- The solver callback must never receive a foreign slot.
assert(state==nil and cache.receiptstatus.v:find("0 types"))
assert(cache.status.v:find("TUNIC") and cache.checkrow3.v:find("SOH%-EXTREME"))
game="SOH-EXTREME"
connect(own);item(0,149);refresh(1)
assert(state.logic.ok[123] and state.total==3 and state.done==1 and not state.otherGame)
state=nil
game="Unknown";connect(own)
game="TUNIC";refresh(1)
assert(state==nil and cache.status.v:find("TUNIC"))
game="Unknown";connect(own);refresh(1)
assert(state.ready and state.engine=="Slot logic" and not state.logic.ok[123])
print("PASS game guard and reconnect")
""")

run("""
Archipelago.PlayerNumber=1
Archipelago.Seed="demo"
Archipelago.CheckedLocations={}
Archipelago.MissingLocations={2001,2002,2003,2004,1598,1599,1600,1601,31001095,51001095}
connect({poptracker_logic={v=1,g="",c="2001 1 0;2002 0 1;2003 0 0;2004 0 0;1598 1 0;1599 1 0;1600 1 0;1601 1 0;31001095 1 0;51001095 0 0"}})
refresh(1)
SOHButtons.region13.OnLeftClickFunc()
refresh(1)
local patch=12*43+17
assert(state.pin==13 and #state.buckets[patch].rows==2)
assert(SOHCells[patch].Icon:find("localgo") and SOHCells[patch].Icon:find("_2.png",1,true))
SOHCells[patch].OnLeftClickFunc()
refresh(1)
assert(state.cell==patch and cache.checkstatus2.v:find("2 checks"))
SOHButtons.cAge.OnLeftClickFunc();refresh(1)
assert(state.age==2 and state.buckets[patch].tone=="go")
check(2001);refresh(1)
assert(state.buckets[patch].tone=="stop")
SOHButtons.planZoom.OnLeftClickFunc();refresh(1)
assert(state.zoom and cache.planBase.Icon:find("p13_"))
SOHButtons.planShow.OnLeftClickFunc();refresh(1)
assert(not state.cell and not state.zoom)
SOHButtons.region6.OnLeftClickFunc();refresh(1)
assert(state.pin==6 and cache.planBase.Icon:find("p6_0.png"))
local function scene(scene,room,seed)
 bounce({data={soh_extreme_map=1,slot=1,seed=seed,total=10,scene=scene,room=room}})
 refresh(1)
end
scene(0,3,"wrong");assert(state.pin==6)
scene(0,3,"demo");assert(state.pin==1 and state.where=="Room 03" and currentTab=="Area maps")
SOHButtons.planFollow.OnLeftClickFunc();scene(85,0,"demo");assert(state.pin==1)
SOHButtons.planFollow.OnLeftClickFunc();refresh(1);assert(state.pin==13)
scene(41,0,"demo");assert(state.pin==13 and state.where=="KF Saria's House")
SOHButtons.region0.OnLeftClickFunc();assert(currentTab=="Map")
print("PASS spatial markers, age, selection, zoom, scene changes and manual mode")
""")

# Exercise the handlers registered on real pack items, without changing a
# toggle's state in the test. Press each repeatedly in the same direction.
run("""
local function click(code)
    SOHButtons[code].OnLeftClickFunc()
    refresh(1)
end
for code,button in pairs(SOHButtons) do
    assert(type(button.OnLeftClickFunc)=="function",code)
    assert(button:CanProvideCodeFunc(code) and not button:ProvidesCodeFunc(code),code)
end
local ids={2001,2002,2003,2004,2005,2006,2007,2008,2009,2010,1598,1599,1600,1601,31001095,51001095,80000072,500002001,200002001,700002001}
Archipelago.CheckedLocations={}
Archipelago.MissingLocations=ids
local rules={}
for _,id in ipairs(ids) do rules[#rules+1]=id.." 1 1" end
connect({extreme_location_name_to_id={
    ["Dark World: KF Child Grass 1"]=500002001,["Spirit Run: Forest Temple"]=200002001,
    ["Boss Rush: Forest Temple"]=700002001},
    poptracker_logic={v=1,g="",c=table.concat(rules,";")}})
refresh(1)
assert(#state.available==4)
for i=1,8 do
    click("cWorld")
    assert(state.world==i%4+1)
end
click("region13")
for _,pair in ipairs({{"cAge","age"},{"cScope","scope"}}) do
    for i=1,8 do
        click(pair[1])
        assert(state[pair[2]]==i%4+1)
    end
end
assert(state.cpages>=3 and #state.groupkeys>=3)
for _,pair in ipairs({{"cNext","cPrev","cpage","cpages"},{"cForward","cBack","region","groupkeys"}}) do
    for j=1,2 do
        local n=state[pair[4]]
        if type(n)=="table" then n=#n end
        local delta=j==1 and 1 or -1
        for i=1,n*2 do
            click(pair[j])
            assert(state[pair[3]]==(i*delta)%n+1,pair[j])
        end
    end
end
for i=1,4 do
    click("planLoose")
    assert((state.cell==0)==(i%2==1))
    click("planFollow")
    assert(state.follow==(i%2==0))
end
click("planShow")
for i=1,4 do
    click("planZoom")
    assert(state.zoom==(i%2==1 and 5 or nil))
end
print("PASS repeated World, Age, Status, Room, Page, Unpinned, Follow and Zoom")
click("planZoom")
for _,pair in ipairs({{"Left",4},{"Left",4},{"Up",1},{"Right",2},{"Right",3},{"Down",6},{"Down",9},{"Left",8},{"Left",7},{"Up",4},{"Right",5}}) do
    click("pan"..pair[1])
    assert(state.zoom==pair[2] and cache.planBase.Icon:find("p13_"..pair[2]..".png",1,true))
end
SOHCells[1].OnLeftClickFunc();refresh(1)
assert(state.zoom==1)
SOHCells[860].OnLeftClickFunc();refresh(1)
assert(state.zoom==5)
SOHCells[860].OnRightClickFunc();refresh(1)
assert(state.zoom==9)
click("planZoom")
SOHCells[1].OnRightClickFunc();refresh(1)
assert(state.zoom==1)
click("planShow")
local bucket=12*43+17
SOHCells[bucket].OnRightClickFunc();refresh(1)
local original=state.zoom
local found=false
for index,b in pairs(state.buckets) do
    if b.rows[1] then
        SOHCells[index].OnLeftClickFunc();refresh(1)
        assert(state.cell==index and state.zoom==original)
        found=true
        break
    end
end
assert(found)
click("region6")
assert(not state.zoom and not state.cell)
print("PASS all nine views, edge panning, marker selection, boundaries and reset")
""")
# Verify large overview updates finish in bounded steps and preserve counts.
run("""
local ids,names,rules={},{},{}
for k=1,9000 do
    local id=940000000+k
    ids[k]=id
    names["Marker "..k]=id
    rules[k]=id.." 1 1"
end
Archipelago.MissingLocations=ids
connect({extreme_location_name_to_id=names,poptracker_logic={v=1,g="",c=table.concat(rules,";")}})
refresh(1)
local function totals()
    local left,go=0,0
    for _,v in ipairs(state.mapCounts.groups) do left=left+v.left go=go+v.reachable end
    return left,go
end
local before=state.mapCounts
local left,go=totals()
assert(left==9000 and go==left)
SOHButtons.cNext.OnLeftClickFunc()
refresh(1)
assert(state.mapCounts==before)
check(ids[1]);refresh(1)
left,go=totals()
assert(left==8999 and go==left and state.mapCounts~=before)
print("PASS batched counts, cache reuse and invalidation")
""")

