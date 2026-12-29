-- Data-only reachability. No sockets, game log, Python process or placement data.
-- 0 = unreachable, 1 = unconditional, -1 = unknown. Region and event gates
-- can form cycles. Only a receipt or an unconditional edge starts a cycle.
local function flag(x)
    if x==true then return 1 elseif x==false then return 0 end
    return tonumber(x)
end

local function same(a,b)
    local t={}
    for _,v in ipairs(a or {}) do t[#t+1]=v end
    table.sort(t)
    return table.concat(t,"/")==table.concat(b or {},"/")
end

-- The APWorld rolls all six boss key options, including inactive ones.
-- Match the dependencies used by can_trigger_lacs. Always compare the
-- hunt toggle and boss key mode themselves. Unknown modes stay strict.
local bossKeyModes={
    ganons_castle_boss_key_stones_required=3,
    ganons_castle_boss_key_medallions_required=4,
    ganons_castle_boss_key_dungeon_rewards_required=5,
    ganons_castle_boss_key_dungeons_required=6,
    ganons_castle_boss_key_skull_tokens_required=7,
    ganons_castle_boss_key_greg_modifier="greg"
}

local function active(options,k)
    local setting=bossKeyModes[k]
    if not setting then return true end
    if options.triforce_hunt==1 then return false end
    local mode=options.ganons_castle_boss_key
    if not mode or mode<0 or mode>7 then return true end
    if setting=="greg" then return mode>=3 and mode<=6 end
    return mode==setting
end

local function matchingShelves(profile,stock)
    if not profile.shelves then return true end
    if type(stock)~="table" then return false end
    local present,shelves={},{}
    for name,item in pairs(stock) do
        shelves[#shelves+1]=name
        present[item]=true
    end
    if not same(shelves,profile.shelves) then return false end
    local goods={}
    for item in pairs(present) do goods[#goods+1]=item end
    return same(goods,profile.goods)
end

local function choose(s)
    local data=s.slot.poptracker_logic
    if type(data)=="table" and data.v==1 and type(data.g)=="string" and type(data.c)=="string" then return data,"Slot logic" end
    if not SOH_PROFILES then ScriptHost:LoadScript("scripts/profiles.lua") end
    local nearest
    for _,profile in ipairs(SOH_PROFILES) do
        if (profile.options.add_dark_world==nil)==(s.options.add_dark_world==nil) then
            local different={}
            for k,v in pairs(profile.options) do
                local x=s.options[k]
                if x==nil then x=s.slot[k] end
                if flag(x)~=v and active(profile.options,k) then different[#different+1]=k end
            end
            if not same(s.options.tricks_in_logic,profile.tricks) then different[#different+1]="tricks_in_logic" end
            if not same(s.options.song_note_songs,profile.notes) then different[#different+1]="song_note_songs" end
            if not same(s.slot.required_trials,profile.trials) then different[#different+1]="required_trials" end
            if not matchingShelves(profile,s.slot.shop_vanilla_items) then different[#different+1]="shop_vanilla_items" end
            if #different==0 then return profile,"Pack logic" end
            if not nearest or #different<#nearest then nearest=different end
        end
    end
    if nearest then
        table.sort(nearest)
        s.mismatch=nearest[1]..(#nearest>1 and ("  +"..(#nearest-1).." more") or "")
        print("SOH-EXTREME unmatched settings / "..table.concat(nearest,", "))
    end
end

local function source(s,data,op,x,y)
    local items=s.quantities
    if op=="i" then return (items[x] or 0)>=y end
    if op=="f" then return flag(s.options.frozen_starting_time)==x end
    if op=="b" then
        if flag(s.options.rainbow_bridge)~=x then return false end
        if x==6 then return (items[y] or 0)>=(tonumber(s.options.rainbow_bridge_skull_tokens_required) or 101) end
        local group=({[2]="stones",[3]="medallions",[4]="dungeon_rewards",[5]="dungeons"})[x]
        return not group or flag(s.options["rainbow_bridge_"..group.."_required"])==y
    end
    if op=="s" then
        return s.slot.shop_vanilla_items[data.shelves[x]]==data.goods[y]
    end
    if op=="p" then
        local price=tonumber((s.slot.shop_prices or {})[data.prices[x]]) or 500
        local count=(items[y] or 0)
        return price<=0 or count>=(price<=99 and 1 or price<=200 and 2 or price<=500 and 3 or 4)
    end
end

-- PopTracker limits the instruction count of each callback. Keep parser
-- cursors and the event propagation queue between frames, including on 25k slots.
local function loadGraph(s)
    local data=s.data
    if not s.graph then
        s.graph={uses={},need={},sources={},checks={},unknown=false,
                 gates=data.g:gmatch("([a-z])([%d %-]+)"),
                 outputs=data.c:gmatch("(%d+) (%-?%d+) (%-?%d+)")}
    end
    local graph=s.graph
    local uses=graph.uses
    if graph.gates then
        for i=1,1800 do
            local op,rest=graph.gates()
            if not op then graph.gates=nil break end
            local numbers=rest:gmatch("%-?%d+")
            local gate=tonumber(numbers())
            if op=="i" or op=="p" or op=="f" or op=="b" or op=="s" then
                graph.sources[gate]={op,tonumber(numbers()),tonumber(numbers() or "")}
            else
                local need=op=="t" and tonumber(numbers()) or 1
                local count=0
                for val in numbers do
                    local input=tonumber(val)
                    if input==-1 then graph.unknown=true end
                    local list=uses[input]
                    if not list then list={} uses[input]=list end
                    list[#list+1]=gate
                    count=count+1
                end
                graph.need[gate]=op=="a" and count or need
            end
        end
        return false
    end
    if graph.outputs then
        for i=1,5500 do
            local id,a,b=graph.outputs()
            if not id then graph.outputs=nil break end
            graph.checks[tonumber(id)]={tonumber(a),tonumber(b)}
        end
        return false
    end
    return true
end

local function sweep(s)
    local graph=s.graph
    if s.compute then
        local ok,queue={[1]=true},{1}
        for k,t in pairs(graph.sources) do
            if source(s,s.data,t[1],t[2],t[3]) then ok[k]=true queue[#queue+1]=k end
        end
        s.work={index=1,ok=ok,queue=queue,counts={},definite={}}
        s.compute=false
    end
    local w=s.work
    if not w then return true end
    local ok,queue,counts=w.ok,w.queue,w.counts
    local budget=7500
    while w.index<=#queue do
        local current=queue[w.index]
        if not w.upper then w.definite[current]=true end
        local users=graph.uses[current]
        w.index=w.index+1
        budget=budget-1
        if users then
            budget=budget-#users
            for _,k in ipairs(users) do
                if not ok[k] then
                    counts[k]=(counts[k] or 0)+1
                    if counts[k]>=graph.need[k] then ok[k]=true queue[#queue+1]=k end
                end
            end
        end
        if budget<=0 then return false end
    end
    if graph.unknown and not w.upper then
        w.upper=true ok[-1]=true queue[#queue+1]=-1
        return false
    end
    s.definite,s.possible=w.definite,ok
    s.work=nil
    return false
end

function SOHLocalLogic(s)
    if not s.data then
        s.data,s.engine=choose(s)
        if not s.data then
            s.compute=false
            s.engine="Unmatched slot"
            return {ok={},unknown=s.locations}
        end
    end
    if not loadGraph(s) or not sweep(s) then return nil end
    local result=s.result or {ok={},unknown={},n=0}
    s.result=result
    for step=1,6500 do
        local id=next(s.locations,result.cursor)
        if id==nil then
            s.result=nil
            print("SOH-EXTREME "..s.engine.." / "..result.n.." reachable")
            return result
        end
        result.cursor=id
        if not s.checked[id] then
            local pair=s.graph.checks[id]
            if not pair then result.unknown[id]=true
            else
                local child=s.age~=3 and pair[1] or 0
                local adult=s.age~=2 and pair[2] or 0
                if s.definite[child] or s.definite[adult] then
                    result.ok[id]=true result.n=result.n+1
                elseif child==-1 or adult==-1 or s.possible[child] or s.possible[adult] then
                    result.unknown[id]=true
                end
            end
        end
    end
end
