---
name: stylized-tree-builder
description: Build mobile-friendly anime/Ghibli-style painterly trees for Roblox Studio using Blender MCP and Roblox Studio MCP (v4.0). Includes token-efficient ReplicatedStorage/TreeKit asset reuse, fine painterly alpha-bled leaf & particle textures, flat-lit anime trunk normals + auto bark contrast boost, Blender leaf-card clusters with selectable Data Transfer custom normal modes, parallel-transport anti-twist trunks, and opt-in mobile wind sway + falling leaves.
---

# Stylized Tree Builder v4.0 (Anime / Ghibli Pipeline for Roblox Studio)

Use this skill whenever the user asks to create, design, or assemble stylized anime/Ghibli-style trees in Blender + Roblox Studio. Compatible with **Google Antigravity**, **Claude Code**, and **Gemini CLI**.

> *For ground bushes, ferns, grass clumps, and wildflowers around tree bases, use the companion `stylized-plant-builder` skill.*

## Mandatory Pre-Build Questions (Ask First If Unspecified)

Before running any phase, check if the user already specified these options. If not, ask briefly in **one short message**:
1. **Tree variety & trunk:** Which preset (`anime_oak`, `sakura`, `autumn_maple`, `coastal_lean`, `birch_grove`, `stylized_pine`)—or do you want to use your own saved trunk / custom leaf PNG?
2. **Wind sway (opt-in):** Do you want lightweight client-side wind sway on the leaves? *(Default: No unless requested—keeps mobile FPS highest.)*
3. **Falling leaves (opt-in):** Do you want subtle drifting falling leaves/petals on this tree? *(Default: No unless requested—great for hero or sakura trees.)*
4. **Lighting mode:** `hero` (dual canopy PointLights for focal trees) or `forest` (no per-tree PointLights for dense forests)? *(Global world lighting is never touched unless explicitly requested.)*

If the user says **No** to wind sway, do **not** tag foliage with `"WindFoliage"` and do **not** install `wind_foliage_client.client.luau`. If they say **No** to falling leaves, do **not** create a `ParticleEmitter`.

---

## Token-Saver Rule: Check `ReplicatedStorage/TreeKit` First!

Before running Python, Blender, or Open Cloud uploads, **always inspect `ReplicatedStorage/TreeKit` in Roblox Studio first**:
- **If `BushCluster`, `roughness_white` ID, and the needed `Trunk_<variety>` already exist in `TreeKit`:**
  - **SKIP Phase 1, Phase 2, and Phase 3 completely!** Jump straight to Phase 4 (`studio_assemble_tree.luau`) and clone from `TreeKit`—changing only `SurfaceAppearance.Color` (or `ColorMap`), `seed`, position, and opt-in flags.
- **If only the leaf shape is new** (e.g., switching `oval` → `blossom`):
  - Run Phase 1 only, upload the new leaf PNG, reuse existing `BushCluster` + `roughness_white` from `TreeKit`, and jump to Phase 4.
- **If only the trunk silhouette is new** (e.g., switching `oak` → `pine`):
  - Reuse `BushCluster` + textures from `TreeKit`, run Phase 2 for the new trunk only, import it into `TreeKit`, and run Phase 4.
- **First run in a fresh place:** After Phase 3 imports succeed, save the clean master `BushCluster`, `Trunk_<variety>`, and a `TreeKitConfig` (attributes holding `LeafColorMapId`, `WhiteRoughnessId`, `BarkColorMapId`, `SingleLeafParticleId`) inside `ReplicatedStorage/TreeKit` so all future trees are instant and cheap.

---

## Non-Negotiable Anti-Fumble Rules

1. **NO chunky blobs or Roblox Parts for foliage:** Always use UV-mapped **leaf cards** clustered into a reusable `BushCluster` mesh.
2. **Keep Blender MCP alive:** Never call `bpy.ops.wm.read_factory_settings()`. Always clear objects/meshes/materials via `bpy.data` loops.
3. **Always run Alpha-Bleed (PixelFix):** Every transparent leaf PNG (auto-generated or custom user-supplied) MUST pass through `generate_leaf_textures.py` so transparent pixels carry bled RGB instead of black (eliminates Roblox black edge halos).
4. **Always transfer Custom Normals + keep leaf faces consistent:** In Blender, enforce outward/upward leaf-card orientation and apply a **Data Transfer** modifier (`Face Corner Data` → `Custom Normals`) onto `BushCluster` (`--canopy-normals sphere` by default, with `z = -0.25`, or `plane` / `tilted_plane`) and flat-plane normals onto trunks (`--trunk-shading anime_flat` by default) before exporting.
5. **Branches MUST connect cleanly into foliage:** Use the tucked-in anchors from `blender_build_tree.py` (with parallel-transport framing in `add_tapered_tube`) so every branch plugs cleanly into the heart of its leaf puff with zero twists, floating gaps, or poking stubs.
6. **Flat matte painted shading in Studio (leaves AND trunk):**
   - `BushCluster`: `DoubleSided = true`, `SurfaceAppearance.AlphaMode = Enum.AlphaMode.Transparency`, `RoughnessMap = <white_roughness_asset_id>`, and rich mid-deep `Color`.
   - `Trunk`: `Material = Enum.Material.Wood`, plus `SurfaceAppearance` with `manifest["bark_texture"]` (`ColorMap` — points to `bark_stylized_boosted.png` when bark contrast boost is enabled) and `white_roughness_asset_id` (`RoughnessMap`).
7. **Strip `PackageLink` before modifying:** Remove any `PackageLink` children from Open Cloud / Studio-imported models before scaling, recoloring, or cloning.
8. **Export conventions:** Export `.fbx` at `scale = 0.01` with bottom-center `(0, 0, 0)` pivot for trunks and centered `(0, 0, 0)` pivot for `BushCluster`.
9. **Never rewrite bundled scripts from scratch:** Execute the scripts in `scripts/` directly instead of regenerating Python or Luau code inline.

---

## 5-Phase Execution Workflow

### Phase 1: Prepare Leaf, Bark, Roughness & Particle Textures (Python)

*(Skip if required textures are already cached in `ReplicatedStorage/TreeKit`.)*

```bash
python scripts/generate_leaf_textures.py \
  --preset oval \
  --blur 1.8 \
  --out-dir "./exports/anime_oak"
```
Presets: `oval`, `blossom`, `maple`, `willow`. Add `--birch-bark` for white birch trunks, or `--input "path/to/custom.png"` for custom leaf art.

**Outputs:** `leaf_texture_fixed.png`, `roughness_white.png`, `bark_stylized.png`, `single_leaf_particle.png`.

### Phase 2: Build Bush Cluster & Tiered Trunk in Blender (Blender MCP)

*(Skip if `BushCluster` and the requested `Trunk_<variety>` already exist in `ReplicatedStorage/TreeKit`.)*

Execute `scripts/blender_build_tree.py` via Blender MCP or headless Blender:

```bash
blender --background --python scripts/blender_build_tree.py -- \
  --trunk oak \
  --trunk-shading anime_flat \
  --canopy-normals sphere \
  --seed 42 \
  --export-dir "./exports/anime_oak"
```

**CLI Flags (after `--`):**
- `--trunk <oak|sakura|leaning_anime|slender_birch|pine>`: Trunk silhouette preset.
- `--trunk-shading <anime_flat|standard>`: Default `anime_flat` (applies flat-plane `Data Transfer` normals to remove harsh 3D cylinder shadows); `standard` uses smooth 180° normals.
- `--canopy-normals <sphere|plane|tilted_plane>`: Default `sphere` (downward-offset spherical wrap); `plane` / `tilted_plane` for flat 2D anime canopy lighting.
- `--no-bark-boost`: Optional toggle to skip auto levels/contrast boost on `bark_stylized.png`.
- `--seed <int>`: Deterministic RNG seed (default `42`).
- `--skip-trunk`: Export `BushCluster` only when reusing a saved trunk in Studio.
- `--export-dir <path>`: Output directory for `.fbx` meshes, `bark_stylized_boosted.png`, and `tree_manifest.json`.
- *(Optional texture overrides: `--leaf-texture <path>`, `--bark-texture <path>`.)*

**Outputs:** `bush_cluster.fbx`, `trunk_<variety>.fbx`, `bark_stylized_boosted.png` (when enabled), `tree_manifest.json`.

### Phase 3: Import & Cache Assets in `ReplicatedStorage/TreeKit` (Studio / Open Cloud MCP)

1. Upload only new textures not yet cached in `TreeKit` (`single_leaf_particle.png` is only needed if `enableFallingLeaves = true`). For the trunk `ColorMap`, use `manifest["bark_texture"]` from `tree_manifest.json` (which automatically points to `bark_stylized_boosted.png` when contrast boost is enabled).
2. Import new `.fbx` meshes, strip any `PackageLink` children, and store clean masters inside `ReplicatedStorage/TreeKit`.

### Phase 4: Assemble Canopy, Optional Wind & Optional Falling Leaves (Roblox Studio MCP)

Run `scripts/studio_assemble_tree.luau` with:
- `enableWindSway`: `true` ONLY if the user opted in.
- `enableFallingLeaves`: `true` ONLY if the user opted in.
- `lightingMode`: `"hero"` (balanced dual PointLights) or `"forest"` (no per-tree PointLights).
- `applyWorldLighting`: `false` by default; `true` only on explicit request.

If `enableWindSway = true` and `StarterPlayerScripts/WindFoliageClient` does not exist yet, install `scripts/wind_foliage_client.client.luau` into `StarterPlayer.StarterPlayerScripts`.

*For ground bushes, ferns, grass clumps, and wildflowers around tree bases, use the companion `stylized-plant-builder` skill.*

---

## Species & Palette Presets

| Preset | Leaf Shape | Trunk Variety | Foliage `Color` (RGB) | `TopTintLight` (RGB) | `BottomShadowLight` (RGB) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `anime_oak` | `oval` | `oak` | `70, 148, 62` | `145, 215, 90` | `95, 155, 255` |
| `sakura` | `blossom` | `sakura` | `240, 148, 185` | `255, 195, 220` | `135, 155, 255` |
| `autumn_maple` | `maple` | `oak` | `215, 98, 38` | `255, 155, 65` | `110, 140, 225` |
| `coastal_lean` | `oval` | `leaning_anime` | `68, 145, 72` | `140, 215, 100` | `100, 165, 255` |
| `birch_grove` | `oval` | `slender_birch` | `105, 175, 64` | `165, 225, 95` | `100, 165, 255` |
| `stylized_pine` | `willow` | `pine` | `46, 112, 68` | `85, 165, 98` | `85, 140, 230` |

---

## Final Verification Checklist

- [ ] Checked `ReplicatedStorage/TreeKit` first to avoid redundant Blender/upload runs.
- [ ] Every branch tip plugs cleanly inside a foliage puff (zero floating gaps from underneath).
- [ ] Zero black halos around leaf edges (PixelFix alpha-bleed ran).
- [ ] Matte stylized trunk with zero plastic shine.
- [ ] `WindFoliage` & falling leaves added ONLY if the user opted in.
- [ ] No stray `PackageLink` instances left inside the tree `Model`.
