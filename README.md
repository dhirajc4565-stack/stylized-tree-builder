# Stylized Tree Builder `v4.0` (`stylized-tree-builder`)

![Version](https://img.shields.io/badge/version-v4.0-brightgreen)

An open-source AI agent skill for **Google Antigravity**, **Claude Code**, and **Gemini CLI** that builds **mobile-friendly anime / Ghibli-style painterly trees** for **Roblox Studio** using **Blender MCP** and **Roblox Studio MCP**.

> One `SKILL.md` standard works natively in **both Antigravity and Claude Code**—no separate codebases to maintain.

## What's New in v4.0

- **Flat-Lit Trunk Normals (`--trunk-shading anime_flat`):** Transfers flat-plane `Data Transfer` custom normals onto trunks to eliminate harsh 3D cylinder shadows and match 2D anime backgrounds (with `--trunk-shading standard` preserved as an option).
- **Auto Bark Contrast Boost (`bark_stylized_boosted.png`):** Automatically applies a levels/contrast boost so flat-lit anime bark stays crisp instead of muddy brown (skip anytime with `--no-bark-boost`).
- **Selectable Canopy Normal Modes (`--canopy-normals`):** Choose `sphere` (default downward-offset wrap), `plane`, or `tilted_plane` normal transfer per tree.
- **Consistent Leaf-Card Face Orientation:** Automatically aligns leaf-card front faces outward/upward before `Data Transfer` so normals never flip.
- **Parallel-Transport Anti-Twist Framing:** Uses parallel transport (`rotation_difference`) in `add_tapered_tube` to prevent 180° gimbal twists on `slender_birch` and leaning trunks.
- **Cleaner Tree Assembly:** Base bushes removed from `studio_assemble_tree.luau` so trees stay crisp and modular. *For ground bushes, ferns, grass clumps, and wildflowers around tree bases, use the companion `stylized-plant-builder` skill.*

## Built-In Tree Varieties

| Preset | Style |
| :--- | :--- |
| `anime_oak` | Tiered lush emerald-green oval leaf puffs + flared organic oak trunk |
| `sakura` | Soft pink 5-petal cherry blossom puffs + wide spreading trunk + optional drifting petals |
| `autumn_maple` | Fiery orange-amber pointed maple leaves + sturdy oak trunk |
| `coastal_lean` | Windswept leaning curved anime trunk + emerald foliage |
| `birch_grove` | Slender white birch trunk with dark horizontal bark marks + bright spring-green leaves |
| `stylized_pine` | Tall straight trunk + tiered conical deep forest-green needle puffs |

Also supports **custom user leaf PNGs** (automatically alpha-bled) and **reusable custom trunks**.

## Features

- **Token-Efficient `ReplicatedStorage/TreeKit` Caching:** Automatically checks `ReplicatedStorage/TreeKit` first—follow-up trees, recolors, and forests skip Python/Blender/uploads completely.
- **Automated Leaf, Bark & Particle Textures (`scripts/generate_leaf_textures.py`):**
  - Pure-white painterly leaf cards + built-in **PixelFix alpha-bleed** (eliminates dark/black halos in Roblox).
  - Pure-white `RoughnessMap` (kills plastic sun glare), stylized matte bark texture, and single-leaf particle sprites.
- **Flat-Lit Trunk & Canopy Normal Transfer (`scripts/blender_build_tree.py`):**
  - 20-card `BushCluster` with consistent leaf-card orientation and selectable **Data Transfer Custom Normals** (`sphere`, `plane`, `tilted_plane`).
  - Flat-plane `anime_flat` trunk normals + auto-boosted bark contrast (`bark_stylized_boosted.png`) + parallel-transport anti-twist tubes.
  - Pointed branch tips tucked flush inside foliage puffs so branches never stop short or poke through.
- **Mobile-First Studio Assembly (`scripts/studio_assemble_tree.luau` + `scripts/wind_foliage_client.client.luau`):**
  - Opt-in client-side wind sway using `CollectionService` + `workspace:BulkMoveTo`, distance culling, behind-camera culling, and 30 Hz throttling.
  - Opt-in gentle falling leaves (`Rate = 1.5`) auto-tinted to match each tree.
  - `hero` (balanced dual canopy `PointLight`s) vs `forest` (zero per-tree lights) modes.

## Installation

### For Google Antigravity
Copy the `stylized-tree-builder` folder into your Antigravity skills directory:
- **Global:** `~/.gemini/config/skills/stylized-tree-builder/`
- **Project-local:** `.agents/skills/stylized-tree-builder/`

### For Claude Code
Copy the exact same `stylized-tree-builder` folder into your Claude skills directory:
- **Global:** `~/.claude/skills/stylized-tree-builder/`
- **Project-local:** `.claude/skills/stylized-tree-builder/`

### Prerequisites
1. Python 3 with Pillow (`pip install pillow numpy`)
2. **Blender MCP** connected to Blender (2.92, 3.x, or 4.x+)
3. **Roblox Studio MCP** connected (use the **Balanced** MCP Permissions preset in Roblox Studio to avoid OAuth header length limits)

## Quick Start Prompt

> Use the `stylized-tree-builder` skill to build an `anime_oak` tree in `hero` mode with wind sway enabled and falling leaves enabled.

## License

MIT License — free to use, modify, and share in personal or commercial Roblox projects.
