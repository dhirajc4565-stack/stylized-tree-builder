--!strict
--[[
    studio_assemble_tree.luau (v3)
    Run via Roblox Studio MCP to assemble a stylized anime/Ghibli tree.

    v3 Upgrades:
      - Opt-in mobile-friendly wind sway (`enableWindSway`: tags canopy puffs with
        CollectionService "WindFoliage" + stores drift-free OriginCFrame & WindWeight)
      - Opt-in subtle falling leaves (`enableFallingLeaves`: mobile-friendly Rate = 1.5
        ParticleEmitter using single_leaf_particle.png tinted to foliageColor)
      - Matte wood/bark trunk, balanced dual PointLights, and grounded darker base bushes
]]

local CollectionService = game:GetService("CollectionService")
local Lighting = game:GetService("Lighting")

export type BranchAnchor = {
    offset: Vector3,
    scale: number,
}

export type TreeConfig = {
    name: string,
    trunkTemplate: Instance,          -- MeshPart or Model (procedural or reusable)
    bushTemplate: MeshPart,           -- Imported BushCluster MeshPart
    leafColorMapId: string,           -- "rbxassetid://..." (alpha-bled white leaf PNG)
    whiteRoughnessId: string,         -- "rbxassetid://..." (16x16 white PNG)
    barkColorMapId: string?,          -- Optional "rbxassetid://..." (bark_stylized.png)
    singleLeafParticleId: string?,    -- Optional "rbxassetid://..." (single_leaf_particle.png)
    foliageColor: Color3,
    topLightColor: Color3,
    bottomLightColor: Color3,
    position: Vector3,
    branchAnchors: { BranchAnchor }?, -- Pass nil to auto-generate anchors for a custom trunk
    lightingMode: "hero" | "forest",  -- "hero" = dual PointLights; "forest" = no lights
    addBaseBushes: boolean,
    enableWindSway: boolean?,         -- OPT-IN: default false (mobile-friendly!)
    enableFallingLeaves: boolean?,    -- OPT-IN: default false (great for hero/sakura trees)
    applyWorldLighting: boolean,      -- OPT-IN: keep false to preserve existing map lighting
    seed: number?,
}

local function stripPackageLinks(root: Instance)
    for _, desc in ipairs(root:GetDescendants()) do
        if desc:IsA("PackageLink") then
            desc:Destroy()
        end
    end
end

local function darkenColor(c: Color3, factor: number): Color3
    return Color3.new(
        math.clamp(c.R * factor, 0, 1),
        math.clamp(c.G * factor, 0, 1),
        math.clamp(c.B * factor, 0, 1)
    )
end

local function configureBushAppearance(
    bush: MeshPart,
    leafColorMapId: string,
    whiteRoughnessId: string,
    foliageColor: Color3
)
    bush.DoubleSided = true
    bush.Anchored = true
    bush.CanCollide = false
    bush.CanQuery = false
    bush.CanTouch = false
    bush.CastShadow = true

    local existing = bush:FindFirstChildOfClass("SurfaceAppearance")
    if existing then
        existing:Destroy()
    end

    local sa = Instance.new("SurfaceAppearance")
    sa.ColorMap = leafColorMapId
    sa.RoughnessMap = whiteRoughnessId
    sa.AlphaMode = Enum.AlphaMode.Transparency
    sa.Color = foliageColor
    sa.Parent = bush
end

local function configureMatteTrunk(trunkRoot: Instance, barkColorMapId: string?, whiteRoughnessId: string)
    local targets: { BasePart } = {}
    if trunkRoot:IsA("BasePart") then
        table.insert(targets, trunkRoot)
    end
    for _, d in ipairs(trunkRoot:GetDescendants()) do
        if d:IsA("BasePart") then
            table.insert(targets, d)
        end
    end

    for _, part in ipairs(targets) do
        part.Anchored = true
        part.Material = Enum.Material.Wood
        if part:IsA("MeshPart") then
            local existing = part:FindFirstChildOfClass("SurfaceAppearance")
            if existing then
                existing:Destroy()
            end
            local sa = Instance.new("SurfaceAppearance")
            if barkColorMapId and barkColorMapId ~= "" then
                sa.ColorMap = barkColorMapId
            end
            sa.RoughnessMap = whiteRoughnessId
            sa.AlphaMode = Enum.AlphaMode.Overlay
            sa.Parent = part
        end
    end
end

local function buildAutoAnchorsForCustomTrunk(trunkSize: Vector3): { BranchAnchor }
    local topY = trunkSize.Y * 0.92
    local midY = trunkSize.Y * 0.76
    local spread = math.max(trunkSize.X, trunkSize.Z) * 0.42
    if spread < 4.0 then
        spread = 4.0
    end
    return {
        { offset = Vector3.new(0, topY + 0.6, 0), scale = 1.15 },
        { offset = Vector3.new(-spread * 0.42, topY + 0.2, spread * 0.30), scale = 0.92 },
        { offset = Vector3.new(spread * 0.42, topY + 0.1, -spread * 0.28), scale = 0.90 },
        { offset = Vector3.new(spread * 1.05, midY + 0.3, spread * 0.40), scale = 1.05 },
        { offset = Vector3.new(-spread * 1.05, midY + 0.1, spread * 0.28), scale = 1.02 },
        { offset = Vector3.new(spread * 0.12, midY - 0.2, -spread * 1.00), scale = 0.96 },
        { offset = Vector3.new(-spread * 0.60, midY + 0.9, -spread * 0.80), scale = 0.92 },
        { offset = Vector3.new(spread * 0.72, midY + 1.0, spread * 0.72), scale = 0.88 },
        { offset = Vector3.new(-spread * 0.18, midY + 0.7, spread * 0.95), scale = 0.84 },
    }
end

local function createInvisibleLightPart(
    name: string,
    pos: Vector3,
    color: Color3,
    brightness: number,
    range: number,
    parent: Instance
)
    local part = Instance.new("Part")
    part.Name = name
    part.Size = Vector3.new(0.5, 0.5, 0.5)
    part.Position = pos
    part.Anchored = true
    part.CanCollide = false
    part.CanQuery = false
    part.CanTouch = false
    part.Transparency = 1
    part.CastShadow = false

    local light = Instance.new("PointLight")
    light.Color = color
    light.Brightness = brightness
    light.Range = range
    light.Shadows = false
    light.Parent = part

    part.Parent = parent
end

local function attachFallingLeavesEmitter(
    centerPos: Vector3,
    canopyWidth: number,
    foliageColor: Color3,
    particleTextureId: string?,
    parent: Instance
)
    local emitterPart = Instance.new("Part")
    emitterPart.Name = "FallingLeavesEmitter"
    emitterPart.Size = Vector3.new(math.max(6, canopyWidth * 0.85), 1.5, math.max(6, canopyWidth * 0.85))
    emitterPart.Position = centerPos
    emitterPart.Anchored = true
    emitterPart.CanCollide = false
    emitterPart.CanQuery = false
    emitterPart.CanTouch = false
    emitterPart.Transparency = 1
    emitterPart.CastShadow = false

    local emitter = Instance.new("ParticleEmitter")
    emitter.Name = "FallingLeaves"
    if particleTextureId and particleTextureId ~= "" then
        emitter.Texture = particleTextureId
    end
    emitter.Color = ColorSequence.new({
        ColorSequenceKeypoint.new(0, foliageColor),
        ColorSequenceKeypoint.new(1, darkenColor(foliageColor, 0.88)),
    })
    -- Mobile-friendly gentle rate (1.5 leaves/sec)
    emitter.Rate = 1.5
    emitter.Lifetime = NumberRange.new(4.5, 7.5)
    emitter.Speed = NumberRange.new(0.6, 1.8)
    emitter.SpreadAngle = Vector2.new(35, 35)
    emitter.Drag = 1.6
    emitter.Acceleration = Vector3.new(1.2, -2.2, 0.6)
    emitter.Rotation = NumberRange.new(0, 360)
    emitter.RotSpeed = NumberRange.new(-55, 55)
    emitter.Size = NumberSequence.new({
        NumberSequenceKeypoint.new(0, 0.0),
        NumberSequenceKeypoint.new(0.12, 0.42),
        NumberSequenceKeypoint.new(0.85, 0.38),
        NumberSequenceKeypoint.new(1, 0.0),
    })
    emitter.Transparency = NumberSequence.new({
        NumberSequenceKeypoint.new(0, 0.15),
        NumberSequenceKeypoint.new(0.8, 0.15),
        NumberSequenceKeypoint.new(1, 1.0),
    })
    emitter.LightInfluence = 0.85
    emitter.EmissionDirection = Enum.NormalId.Bottom
    emitter.Parent = emitterPart

    emitterPart.Parent = parent
end

local function applyAnimeDaylightPreset()
    Lighting.Ambient = Color3.fromRGB(48, 68, 112)
    Lighting.OutdoorAmbient = Color3.fromRGB(72, 98, 152)
    Lighting.ColorShift_Top = Color3.fromRGB(255, 238, 185)
    Lighting.EnvironmentDiffuseScale = 0.45
    Lighting.EnvironmentSpecularScale = 0.35
    Lighting.ExposureCompensation = 0.15

    local cc = Lighting:FindFirstChild("AnimeColorCorrection") :: ColorCorrectionEffect?
    if not cc then
        cc = Instance.new("ColorCorrectionEffect")
        cc.Name = "AnimeColorCorrection"
        cc.Parent = Lighting
    end
    cc.Brightness = 0.02
    cc.Contrast = -0.05
    cc.Saturation = 0.22

    local bloom = Lighting:FindFirstChild("AnimeBloom") :: BloomEffect?
    if not bloom then
        bloom = Instance.new("BloomEffect")
        bloom.Name = "AnimeBloom"
        bloom.Parent = Lighting
    end
    bloom.Intensity = 0.35
    bloom.Size = 20
    bloom.Threshold = 1.15
end

local function assembleStylizedTree(cfg: TreeConfig): Model
    local rng = Random.new(cfg.seed or 42)
    local treeModel = Instance.new("Model")
    treeModel.Name = cfg.name

    -- 1. Clone, place & apply matte wood material to Trunk
    local trunk = cfg.trunkTemplate:Clone()
    trunk.Name = "Trunk"
    stripPackageLinks(trunk)
    configureMatteTrunk(trunk, cfg.barkColorMapId, cfg.whiteRoughnessId)
    trunk.Parent = treeModel

    local trunkSize: Vector3
    if trunk:IsA("Model") then
        local _, sz = trunk:GetBoundingBox()
        trunkSize = sz
        trunk:PivotTo(CFrame.new(cfg.position + Vector3.new(0, trunkSize.Y * 0.5, 0)))
    elseif trunk:IsA("BasePart") then
        trunkSize = trunk.Size
        trunk.CFrame = CFrame.new(cfg.position + Vector3.new(0, trunkSize.Y * 0.5, 0))
    else
        error("trunkTemplate must be a Model or BasePart")
    end

    -- 2. Prepare clean BushCluster template
    local masterBush = cfg.bushTemplate:Clone()
    stripPackageLinks(masterBush)
    configureBushAppearance(masterBush, cfg.leafColorMapId, cfg.whiteRoughnessId, cfg.foliageColor)
    local baseBushSize = masterBush.Size

    -- 3. Populate flush-connected Canopy Puffs
    local canopyFolder = Instance.new("Folder")
    canopyFolder.Name = "Canopy"
    canopyFolder.Parent = treeModel

    local anchors = cfg.branchAnchors or buildAutoAnchorsForCustomTrunk(trunkSize)
    local minY, maxY = math.huge, -math.huge
    local minX, maxX = math.huge, -math.huge
    local sumPos = Vector3.zero
    local enableWind = (cfg.enableWindSway == true)

    for i, anchor in ipairs(anchors) do
        local bush = masterBush:Clone()
        bush.Name = "Bush_" .. tostring(i)
        local scaleJitter = anchor.scale * rng:NextNumber(0.94, 1.06)
        bush.Size = baseBushSize * scaleJitter

        local worldPos = cfg.position + anchor.offset
        local rot = CFrame.Angles(
            math.rad(rng:NextNumber(-10, 10)),
            math.rad(rng:NextNumber(0, 360)),
            math.rad(rng:NextNumber(-10, 10))
        )
        local cf = CFrame.new(worldPos) * rot
        bush.CFrame = cf

        -- OPT-IN lightweight wind tagging (skipped completely when enableWindSway == false)
        if enableWind then
            bush:SetAttribute("OriginCFrame", cf)
            bush:SetAttribute("WindWeight", rng:NextNumber(0.75, 1.25))
            CollectionService:AddTag(bush, "WindFoliage")
        end

        bush.Parent = canopyFolder

        minY = math.min(minY, worldPos.Y)
        maxY = math.max(maxY, worldPos.Y)
        minX = math.min(minX, worldPos.X)
        maxX = math.max(maxX, worldPos.X)
        sumPos += worldPos
    end

    -- 4. Optional base bushes (smaller & 18% darker so they ground naturally)
    if cfg.addBaseBushes then
        local darkBaseColor = darkenColor(cfg.foliageColor, 0.82)
        for b = 1, 2 do
            local groundBush = masterBush:Clone()
            groundBush.Name = "BaseBush_" .. tostring(b)
            local sa = groundBush:FindFirstChildOfClass("SurfaceAppearance")
            if sa then
                sa.Color = darkBaseColor
            end
            local s = rng:NextNumber(0.38, 0.52)
            groundBush.Size = baseBushSize * s
            local ang = math.rad(b * 155 + rng:NextNumber(-20, 20))
            local dist = math.max(trunkSize.X, trunkSize.Z) * 0.22 + 1.3
            local pos = cfg.position + Vector3.new(math.cos(ang) * dist, groundBush.Size.Y * 0.30, math.sin(ang) * dist)
            groundBush.CFrame = CFrame.new(pos) * CFrame.Angles(0, math.rad(rng:NextNumber(0, 360)), 0)
            groundBush.Parent = canopyFolder
        end
    end

    masterBush:Destroy()

    local centerXZ = if #anchors > 0 then (sumPos / #anchors) else (cfg.position + Vector3.new(0, trunkSize.Y, 0))

    -- 5. Balanced Dual Canopy PointLights ('hero' mode only)
    if cfg.lightingMode == "hero" and #anchors > 0 then
        local topPos = Vector3.new(centerXZ.X, maxY + 2.2, centerXZ.Z)
        local bottomPos = Vector3.new(centerXZ.X, minY - 1.4, centerXZ.Z)

        createInvisibleLightPart("TopTintLight", topPos, cfg.topLightColor, 0.75, 13, treeModel)

        local clearance = math.max(5.5, (bottomPos.Y - cfg.position.Y) * 0.80)
        createInvisibleLightPart("BottomShadowLight", bottomPos, cfg.bottomLightColor, 0.65, math.min(11, clearance), treeModel)
    end

    -- 6. OPT-IN Falling Leaves ParticleEmitter
    if cfg.enableFallingLeaves == true and #anchors > 0 then
        local canopyWidth = math.max(6, (maxX - minX) + baseBushSize.X)
        local emitterPos = Vector3.new(centerXZ.X, (minY + maxY) * 0.5, centerXZ.Z)
        attachFallingLeavesEmitter(
            emitterPos,
            canopyWidth,
            cfg.foliageColor,
            cfg.singleLeafParticleId or cfg.leafColorMapId,
            treeModel
        )
    end

    -- 7. Optional global anime lighting preset
    if cfg.applyWorldLighting then
        applyAnimeDaylightPreset()
    end

    treeModel.Parent = workspace
    return treeModel
end

return {
    assembleStylizedTree = assembleStylizedTree,
    applyAnimeDaylightPreset = applyAnimeDaylightPreset,
}
