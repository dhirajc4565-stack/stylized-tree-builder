--!strict
--[[
    wind_foliage_client.client.luau
    Place in StarterPlayer.StarterPlayerScripts ONLY when wind sway is enabled.

    Mobile-First Performance Design:
      - Zero server load (100% client-side).
      - Uses workspace:BulkMoveTo(..., Enum.BulkMoveMode.FireCFrameChanged) — single
        batched engine call per frame instead of individual CFrame writes.
      - Distance culling (MAX_DISTANCE = 110 studs) + behind-camera culling (skips
        trees behind the player's view).
      - 30 Hz update throttle (smooth on phones, cuts CPU work in half vs 60+ Hz).
      - Hard cap of MAX_ACTIVE_PER_FRAME = 140 bushes so even dense forests never drop FPS.
      - Reacts live to workspace.GlobalWind (falls back to a gentle breeze if GlobalWind is 0).
]]

local CollectionService = game:GetService("CollectionService")
local RunService = game:GetService("RunService")

local TAG = "WindFoliage"
local MAX_DISTANCE = 110            -- Studs from camera; distant trees skip animation
local MAX_DISTANCE_SQ = MAX_DISTANCE * MAX_DISTANCE
local UPDATE_INTERVAL = 1 / 30      -- 30 Hz smooth mobile-friendly sway
local MAX_ACTIVE_PER_FRAME = 140    -- Protects low-end phones in dense forests
local BASE_SWAY_RAD = math.rad(3.2) -- Subtle anime breeze angle

type FoliageEntry = {
    part: BasePart,
    origin: CFrame,
    pos: Vector3,
    phase: number,
    weight: number,
}

local entries: { [BasePart]: FoliageEntry } = {}

local function registerPart(inst: Instance)
    if not inst:IsA("BasePart") then
        return
    end
    local originAttr = inst:GetAttribute("OriginCFrame")
    local origin: CFrame = if typeof(originAttr) == "CFrame" then originAttr else inst.CFrame
    local weightAttr = inst:GetAttribute("WindWeight")
    local weight: number = if typeof(weightAttr) == "number" then weightAttr else 1.0
    local p = origin.Position
    -- Spatial phase creates a natural wave ripple across the canopy
    local phase = (p.X * 0.11) + (p.Z * 0.11) + (p.Y * 0.05)

    entries[inst] = {
        part = inst,
        origin = origin,
        pos = p,
        phase = phase,
        weight = weight,
    }
end

local function unregisterPart(inst: Instance)
    if inst:IsA("BasePart") then
        entries[inst] = nil
    end
end

for _, inst in ipairs(CollectionService:GetTagged(TAG)) do
    registerPart(inst)
end
CollectionService:GetInstanceAddedSignal(TAG):Connect(registerPart)
CollectionService:GetInstanceRemovedSignal(TAG):Connect(unregisterPart)

local partsBuffer: { BasePart } = {}
local cframesBuffer: { CFrame } = {}
local elapsed = 0
local accum = 0

RunService.RenderStepped:Connect(function(dt: number)
    elapsed += dt
    accum += dt
    if accum < UPDATE_INTERVAL then
        return
    end
    accum = 0

    local camera = workspace.CurrentCamera
    if not camera then
        return
    end

    local camCF = camera.CFrame
    local camPos = camCF.Position
    local camLook = camCF.LookVector

    -- Read live Roblox GlobalWind (with gentle default breeze if GlobalWind is 0)
    local windVec = workspace.GlobalWind
    local windMag = windVec.Magnitude
    local windDirX, windDirZ: number, number
    local speedMult: number
    local ampMult: number

    if windMag > 0.5 then
        local flat = Vector3.new(windVec.X, 0, windVec.Z)
        if flat.Magnitude > 0.01 then
            flat = flat.Unit
            windDirX, windDirZ = flat.X, flat.Z
        else
            windDirX, windDirZ = 1, 0.35
        end
        speedMult = math.clamp(1.2 + windMag * 0.08, 1.2, 3.8)
        ampMult = math.clamp(0.7 + windMag * 0.05, 0.7, 2.2)
    else
        windDirX, windDirZ = 0.9, 0.43
        speedMult = 1.65
        ampMult = 1.0
    end

    table.clear(partsBuffer)
    table.clear(cframesBuffer)

    local count = 0
    local t = elapsed * speedMult

    for part, data in pairs(entries) do
        if not part.Parent then
            entries[part] = nil
            continue
        end

        local diff = data.pos - camPos
        local distSq = diff.X * diff.X + diff.Y * diff.Y + diff.Z * diff.Z
        if distSq > MAX_DISTANCE_SQ then
            continue
        end

        -- Skip foliage well behind camera (with generous margin so side canopies never pop)
        if distSq > 225 and (diff.X * camLook.X + diff.Y * camLook.Y + diff.Z * camLook.Z) < -8 then
            continue
        end

        -- Layered primary wave + gentle gust harmonic
        local wave = math.sin(t + data.phase) * 0.72 + math.sin(t * 2.13 + data.phase * 1.7) * 0.28
        local angle = wave * BASE_SWAY_RAD * ampMult * data.weight

        local rotX = angle * windDirZ
        local rotZ = -angle * windDirX
        local swayCF = data.origin * CFrame.Angles(rotX, angle * 0.35, rotZ)

        count += 1
        partsBuffer[count] = part
        cframesBuffer[count] = swayCF

        if count >= MAX_ACTIVE_PER_FRAME then
            break
        end
    end

    if count > 0 then
        workspace:BulkMoveTo(partsBuffer, cframesBuffer, Enum.BulkMoveMode.FireCFrameChanged)
    end
end)
