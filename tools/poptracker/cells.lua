-- Lua items dispatch every click. A toggle can consume the first left-click
-- and stay on until a right-click, and restoring a save can fire toggle watches.
local function makeControl(code, name, image)
    local c=ScriptHost:CreateLuaItem()
    c.Name=name
    c.Icon=image
    c.PotentialCodes={code}
    c.CanProvideCodeFunc=function(_,key) return key==code end
    c.ProvidesCodeFunc=function() return false end
    return c
end

SOHButtons={}
local highlights={}
for code,data in pairs(SOHButtonData) do
    SOHButtons[code]=makeControl(code,data[1],ImageReference:FromPackRelativePath(data[2]))
    highlights[code]=true
end
function SOHSetButton(code,on)
    if highlights[code]~=on then
        highlights[code]=on
        local images=SOHButtonData[code]
        SOHButtons[code].Icon=ImageReference:FromPackRelativePath(images[on and 2 or 3])
    end
end

-- The map background and the hit grid share a north-up coordinate system.
SOHCells={}
local empty=ImageReference:FromPackRelativePath("images/emptyCell.png")
for j=1,860 do
    local c=makeControl("mapcell"..j,"",empty)
    c.OnLeftClickFunc=function() if SOHCellClick then SOHCellClick(j,false) end end
    c.OnRightClickFunc=function() if SOHCellClick then SOHCellClick(j,true) end end
    SOHCells[j]=c
end
