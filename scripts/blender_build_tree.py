"""
blender_build_tree.py (v4.0 — Anime Flat-Lit Trunk + Canopy Normal Modes + Parallel Transport)
Drop directly into `stylized-tree-builder/scripts/blender_build_tree.py`.

Run inside Blender (via Blender MCP or):
  blender --background --python scripts/blender_build_tree.py -- --trunk oak --canopy-normals sphere --trunk-shading anime_flat

v4.0 Upgrades (from DatBoiEle's "The RIGHT way in making Stylized Trees & Plants"):
  1. Flat-plane Data Transfer normals on trunks (`trunk_shading = "anime_flat" | "standard"`)
     to eliminate harsh 3D cylinder shadows and match 2D anime backgrounds.
  2. Automatic bark levels/contrast boost (`boost_bark_contrast`) saved to `*_boosted.png`
     so flattened trunks stay crisp and never look muddy brown.
  3. Selectable canopy normal transfer modes (`canopy_normal_mode = "sphere" | "plane" | "tilted_plane"`).
  4. Consistent leaf-card face orientation (all blue/front sides outward/upward) before Data Transfer.
  5. Parallel-transport tube framing in `add_tapered_tube` to eliminate 180° gimbal twists on `slender_birch` & leaning trunks.
"""

import json
import math
import os
import random
import sys
import bpy
import bmesh
from mathutils import Euler, Matrix, Quaternion, Vector

# ========================
# DEFAULT CONFIGURATION
# Override these variables before exec() in Blender MCP or via CLI flags after `--`
# ========================
CONFIG = {
    "export_dir": "./exports/anime_oak",
    "leaf_texture_path": "./exports/anime_oak/leaf_texture_fixed.png",
    "bark_texture_path": "./exports/anime_oak/bark_stylized.png",
    "trunk_variety": "oak",          # oak | sakura | leaning_anime | slender_birch | pine
    "trunk_shading": "anime_flat",   # anime_flat | standard
    "canopy_normal_mode": "sphere",  # sphere | plane | tilted_plane
    "boost_bark_contrast": True,     # Auto levels/contrast boost for anime flat-lit bark
    "bark_black_point": 0.08,
    "bark_white_point": 0.88,
    "bark_gamma": 0.92,
    "skip_trunk": False,             # True if using your own saved trunk in Studio
    "bush_card_count": 20,
    "bush_radius": 1.18,
    "card_size": 1.48,
    "normal_sphere_z_offset": -0.25,
    "seed": 42,
    "studs_per_blender_meter": 3.5714,
}


def safe_clear_scene():
    """Clears the Blender scene via bpy.data without disconnecting Blender MCP."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)
    for img in list(bpy.data.images):
        if img.users == 0:
            bpy.data.images.remove(img)


def enable_smooth_and_custom_normals(obj, angle_deg: float = 180.0):
    mesh = obj.data
    for poly in mesh.polygons:
        poly.use_smooth = True
    if hasattr(mesh, "use_auto_smooth"):
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = math.radians(angle_deg)


def apply_normal_transfer(target_obj, mode: str, radius: float = 1.5, z_offset: float = -0.25):
    """Applies Data Transfer custom normals from a UV sphere, flat plane, or tilted plane."""
    if mode == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=24,
            ring_count=16,
            radius=radius,
            location=(0.0, 0.0, z_offset),
        )
        proxy = bpy.context.active_object
        proxy.name = "NormalTransferSphere"
    elif mode == "plane":
        bpy.ops.mesh.primitive_plane_add(size=max(2.0, radius * 2.2), location=(0.0, 0.0, 0.0))
        proxy = bpy.context.active_object
        proxy.name = "NormalTransferPlane"
    elif mode == "tilted_plane":
        bpy.ops.mesh.primitive_plane_add(
            size=max(2.0, radius * 2.2),
            location=(0.0, 0.0, 0.0),
            rotation=(math.radians(28.0), math.radians(-18.0), 0.0),
        )
        proxy = bpy.context.active_object
        proxy.name = "NormalTransferTiltedPlane"
    else:
        raise ValueError(f"Unknown normal transfer mode '{mode}'. Use 'sphere', 'plane', or 'tilted_plane'.")

    for poly in proxy.data.polygons:
        poly.use_smooth = True

    enable_smooth_and_custom_normals(target_obj, 180.0)

    bpy.ops.object.select_all(action="DESELECT")
    target_obj.select_set(True)
    bpy.context.view_layer.objects.active = target_obj

    mod = target_obj.modifiers.new(name="NormalTransfer", type="DATA_TRANSFER")
    mod.object = proxy
    mod.use_loop_data = True
    mod.data_types_loops = {"CUSTOM_NORMAL"}
    mod.loop_mapping = "POLYINTERP_NEAREST"
    bpy.ops.object.modifier_apply(modifier=mod.name)

    bpy.data.objects.remove(proxy, do_unlink=True)


def boost_bark_texture_levels(
    src_path: str,
    out_path: str,
    black_pt: float = 0.08,
    white_pt: float = 0.88,
    gamma: float = 0.92,
) -> str:
    """Applies a Photopea-style Levels/contrast boost so anime flat-lit bark pops cleanly."""
    if not src_path or not os.path.exists(src_path):
        return src_path

    img = bpy.data.images.load(src_path, check_existing=False)
    pixels = list(img.pixels)
    span = max(0.01, white_pt - black_pt)
    inv_gamma = 1.0 / max(0.1, gamma)

    out_pixels = [0.0] * len(pixels)
    for i in range(0, len(pixels), 4):
        for c in range(3):
            v = (pixels[i + c] - black_pt) / span
            if v < 0.0:
                v = 0.0
            elif v > 1.0:
                v = 1.0
            out_pixels[i + c] = v ** inv_gamma
        out_pixels[i + 3] = pixels[i + 3]

    img.pixels = out_pixels
    img.filepath_raw = out_path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return out_path


def create_leaf_material(texture_path: str):
    mat = bpy.data.materials.new(name="StylizedLeafMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Roughness"].default_value = 1.0
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.0
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.0

    if texture_path and os.path.exists(texture_path):
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(texture_path)
        if bsdf:
            links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    if hasattr(mat, "blend_method"):
        mat.blend_method = "CLIP"
    return mat


def create_bark_material(variety: str, bark_texture_path: str):
    mat = bpy.data.materials.new(name=f"StylizedBark_{variety}")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Roughness"].default_value = 1.0
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.0
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.0
        if bark_texture_path and os.path.exists(bark_texture_path):
            tex = nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(bark_texture_path)
            links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        else:
            bark_color = (0.82, 0.80, 0.76, 1.0) if variety == "slender_birch" else (0.30, 0.21, 0.15, 1.0)
            bsdf.inputs["Base Color"].default_value = bark_color
    return mat


def build_bush_cluster(cfg):
    rng = random.Random(cfg["seed"])
    count = cfg["bush_card_count"]
    radius = cfg["bush_radius"]
    card_size = cfg["card_size"]
    half = card_size * 0.5
    normal_mode = cfg.get("canopy_normal_mode", "sphere")

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    golden_angle = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(count):
        y = 1.0 - (i / float(max(count - 1, 1))) * 2.0
        r_ring = math.sqrt(max(0.0, 1.0 - y * y))
        theta = golden_angle * i

        pos = Vector((
            math.cos(theta) * r_ring * radius * rng.uniform(0.40, 0.80),
            math.sin(theta) * r_ring * radius * rng.uniform(0.40, 0.80),
            y * radius * 0.88 * rng.uniform(0.40, 0.80),
        ))

        outward = pos.normalized() if pos.length > 0.01 else Vector((0.0, 0.0, 1.0))
        rot_q = outward.to_track_quat("Z", "Y")
        # Constrain tilt slightly so card front (blue) face orientation stays consistent outward/upward
        jitter = Euler((
            math.radians(rng.uniform(-24, 24)),
            math.radians(rng.uniform(-24, 24)),
            math.radians(rng.uniform(0, 360)),
        ), "XYZ").to_quaternion()
        scale_v = rng.uniform(0.84, 1.16)

        mat_xform = Matrix.Translation(pos) @ (rot_q @ jitter).to_matrix().to_4x4() @ Matrix.Scale(scale_v, 4)

        local_verts = [
            Vector((-half, -half, 0.0)),
            Vector((half, -half, 0.0)),
            Vector((half, half, 0.0)),
            Vector((-half, half, 0.0)),
        ]
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]

        verts = [bm.verts.new(mat_xform @ v) for v in local_verts]
        face = bm.faces.new(verts)
        face.normal_update()

        # v4.0: Enforce consistent blue/front face orientation outward (or upward for flat plane mode)
        ref_dir = Vector((0.0, 0.0, 1.0)) if normal_mode != "sphere" else outward
        if face.normal.dot(ref_dir) < 0.0:
            face.normal_flip()

        for loop, uv in zip(face.loops, uvs):
            loop[uv_layer].uv = uv

    mesh = bpy.data.meshes.new("BushClusterMesh")
    bm.to_mesh(mesh)
    bm.free()

    bush_obj = bpy.data.objects.new("BushCluster", mesh)
    bpy.context.collection.objects.link(bush_obj)
    bush_obj.data.materials.append(create_leaf_material(cfg["leaf_texture_path"]))

    apply_normal_transfer(
        bush_obj,
        mode=normal_mode,
        radius=radius * 1.50,
        z_offset=cfg.get("normal_sphere_z_offset", -0.25),
    )
    return bush_obj


def add_tapered_tube(bm, uv_layer, points, radii, rng, segments=9, root_flare=False, bark_jitter=0.05):
    """
    Uses parallel transport (`prev_tangent.rotation_difference(tangent)`) so vertical
    trunks like `slender_birch` NEVER suffer a 180-degree gimbal twist.
    """
    rings = []
    n_pts = len(points)
    prev_tangent = None
    frame_quat = Quaternion()

    for i, (pt, rad) in enumerate(zip(points, radii)):
        if i == 0:
            tangent = (points[1] - points[0]).normalized()
        elif i == n_pts - 1:
            tangent = (points[-1] - points[-2]).normalized()
        else:
            tangent = (points[i + 1] - points[i - 1]).normalized()

        if prev_tangent is None:
            frame_quat = tangent.to_track_quat("Z", "Y")
        else:
            delta = prev_tangent.rotation_difference(tangent)
            frame_quat = delta @ frame_quat
        prev_tangent = tangent

        rot = frame_quat.to_matrix()
        ring = []
        for s in range(segments):
            ang = (2.0 * math.pi * s) / segments
            local_r = rad * (1.0 + rng.uniform(-bark_jitter, bark_jitter))
            if root_flare and i == 0:
                local_r *= (1.0 + 0.28 * math.cos(ang * 4.0 + 0.5))
            offset = rot @ Vector((math.cos(ang) * local_r, math.sin(ang) * local_r, 0.0))
            ring.append(bm.verts.new(pt + offset))
        rings.append(ring)

    for i in range(len(rings) - 1):
        r1, r2 = rings[i], rings[i + 1]
        v0 = i / float(max(n_pts - 1, 1))
        v1 = (i + 1) / float(max(n_pts - 1, 1))
        for s in range(segments):
            s_next = (s + 1) % segments
            u0 = s / float(segments)
            u1 = (s + 1) / float(segments)
            face = bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))
            uv_coords = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
            for loop, uv in zip(face.loops, uv_coords):
                loop[uv_layer].uv = uv

    bm.faces.new(list(reversed(rings[0])))
    tip_dir = (points[-1] - points[-2]).normalized()
    tip_vert = bm.verts.new(points[-1] + tip_dir * max(radii[-1] * 1.1, 0.03))
    last_ring = rings[-1]
    for s in range(segments):
        s_next = (s + 1) % segments
        bm.faces.new((last_ring[s], last_ring[s_next], tip_vert))


def build_stylized_trunk(variety: str, bark_texture_path: str, seed: int = 42, trunk_shading: str = "anime_flat"):
    """
    Generates a UV-mapped organic stylized trunk + flush-connected canopy anchors.
    v4.0: Optionally applies flat-plane Data Transfer custom normals (`trunk_shading="anime_flat"`).
    """
    rng = random.Random(seed)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tips = []

    if variety == "oak":
        trunk_pts = [
            Vector((0.0, 0.0, 0.0)),
            Vector((0.08, 0.04, 0.85)),
            Vector((0.20, -0.05, 1.95)),
            Vector((0.06, -0.02, 3.05)),
            Vector((-0.05, 0.04, 4.10)),
            Vector((0.0, 0.0, 4.95)),
        ]
        trunk_r = [0.62, 0.34, 0.27, 0.22, 0.14, 0.03]
        add_tapered_tube(bm, uv_layer, trunk_pts, trunk_r, rng, segments=10, root_flare=True, bark_jitter=0.06)

        tips.append((Vector((0.0, 0.0, 5.05)), 1.18))
        tips.append((Vector((-0.65, 0.40, 4.85)), 0.92))
        tips.append((Vector((0.70, -0.30, 4.80)), 0.90))

        branch_specs = [
            (trunk_pts[3], Vector((1.75, 0.70, 4.10)), 0.16, 0.025, 1.08),
            (trunk_pts[3], Vector((-1.80, 0.45, 3.95)), 0.16, 0.025, 1.04),
            (trunk_pts[2], Vector((0.20, -1.65, 3.65)), 0.15, 0.025, 0.98),
            (trunk_pts[4], Vector((-0.85, -1.30, 4.65)), 0.12, 0.02, 0.94),
            (trunk_pts[4], Vector((1.15, 1.10, 4.75)), 0.12, 0.02, 0.90),
            (trunk_pts[4], Vector((-0.25, 1.50, 4.40)), 0.12, 0.02, 0.88),
            (trunk_pts[3], Vector((1.20, -1.20, 4.35)), 0.10, 0.02, 0.78),
        ]

    elif variety == "sakura":
        trunk_pts = [
            Vector((0.0, 0.0, 0.0)),
            Vector((0.24, 0.08, 0.85)),
            Vector((0.58, 0.14, 1.85)),
            Vector((0.36, 0.05, 2.80)),
            Vector((0.12, -0.05, 3.70)),
            Vector((0.05, -0.02, 4.30)),
        ]
        trunk_r = [0.64, 0.36, 0.29, 0.22, 0.13, 0.03]
        add_tapered_tube(bm, uv_layer, trunk_pts, trunk_r, rng, segments=10, root_flare=True, bark_jitter=0.06)
        tips.append((Vector((0.05, -0.02, 4.40)), 1.18))
        tips.append((Vector((-0.55, 0.45, 4.25)), 0.92))

        branch_specs = [
            (trunk_pts[2], Vector((2.30, 0.65, 3.60)), 0.17, 0.025, 1.12),
            (trunk_pts[3], Vector((-1.90, 0.85, 3.85)), 0.16, 0.025, 1.08),
            (trunk_pts[3], Vector((0.65, -2.00, 3.75)), 0.15, 0.025, 1.04),
            (trunk_pts[4], Vector((-1.05, -1.30, 4.40)), 0.12, 0.02, 0.94),
            (trunk_pts[4], Vector((1.35, 1.00, 4.55)), 0.12, 0.02, 0.92),
            (trunk_pts[4], Vector((-0.25, 1.70, 4.30)), 0.12, 0.02, 0.88),
            (trunk_pts[2], Vector((1.70, -1.05, 3.50)), 0.11, 0.02, 0.82),
        ]

    elif variety == "leaning_anime":
        trunk_pts = [
            Vector((0.0, 0.0, 0.0)),
            Vector((0.36, 0.05, 1.0)),
            Vector((0.90, 0.12, 2.2)),
            Vector((1.32, 0.10, 3.4)),
            Vector((1.50, 0.05, 4.4)),
            Vector((1.58, 0.02, 5.0)),
        ]
        trunk_r = [0.54, 0.31, 0.25, 0.19, 0.12, 0.025]
        add_tapered_tube(bm, uv_layer, trunk_pts, trunk_r, rng, segments=9, root_flare=True, bark_jitter=0.06)
        tips.append((Vector((1.60, 0.02, 5.10)), 1.15))
        tips.append((Vector((1.10, 0.50, 4.85)), 0.90))

        branch_specs = [
            (trunk_pts[3], Vector((2.75, 0.70, 4.45)), 0.15, 0.025, 1.08),
            (trunk_pts[3], Vector((0.15, -1.20, 4.15)), 0.14, 0.025, 1.00),
            (trunk_pts[4], Vector((0.80, 1.30, 5.00)), 0.12, 0.02, 0.96),
            (trunk_pts[4], Vector((2.25, -0.80, 4.90)), 0.12, 0.02, 0.92),
            (trunk_pts[3], Vector((2.15, 1.20, 4.10)), 0.10, 0.02, 0.82),
        ]

    elif variety == "slender_birch":
        trunk_pts = [
            Vector((0.0, 0.0, 0.0)),
            Vector((0.05, -0.04, 1.4)),
            Vector((-0.08, 0.06, 2.8)),
            Vector((0.04, 0.02, 4.2)),
            Vector((0.0, 0.0, 5.5)),
            Vector((0.0, 0.0, 6.1)),
        ]
        trunk_r = [0.34, 0.24, 0.18, 0.13, 0.08, 0.02]
        add_tapered_tube(bm, uv_layer, trunk_pts, trunk_r, rng, segments=8, root_flare=True, bark_jitter=0.04)
        tips.append((Vector((0.0, 0.0, 6.18)), 1.00))
        tips.append((Vector((0.35, 0.28, 5.88)), 0.82))

        branch_specs = [
            (trunk_pts[3], Vector((1.10, 0.48, 5.15)), 0.10, 0.02, 0.92),
            (trunk_pts[3], Vector((-1.05, -0.52, 4.95)), 0.10, 0.02, 0.88),
            (trunk_pts[4], Vector((-0.52, 0.95, 5.85)), 0.08, 0.02, 0.86),
            (trunk_pts[4], Vector((0.62, -0.85, 5.95)), 0.08, 0.02, 0.84),
            (trunk_pts[3], Vector((-0.25, 0.90, 4.80)), 0.08, 0.02, 0.76),
        ]

    elif variety == "pine":
        trunk_pts = [
            Vector((0.0, 0.0, 0.0)),
            Vector((0.03, 0.02, 1.6)),
            Vector((-0.02, 0.03, 3.2)),
            Vector((0.02, -0.02, 4.8)),
            Vector((0.0, 0.0, 6.3)),
        ]
        trunk_r = [0.46, 0.28, 0.22, 0.14, 0.025]
        add_tapered_tube(bm, uv_layer, trunk_pts, trunk_r, rng, segments=9, root_flare=True, bark_jitter=0.05)
        tips.append((Vector((0.0, 0.0, 6.38)), 0.76))
        branch_specs = [
            (trunk_pts[2], Vector((1.30, 0.28, 3.25)), 0.11, 0.02, 1.10),
            (trunk_pts[2], Vector((-1.15, 0.78, 3.25)), 0.11, 0.02, 1.10),
            (trunk_pts[2], Vector((-0.20, -1.30, 3.25)), 0.11, 0.02, 1.10),
            (trunk_pts[3], Vector((0.98, -0.44, 4.65)), 0.09, 0.02, 0.92),
            (trunk_pts[3], Vector((-0.88, -0.52, 4.65)), 0.09, 0.02, 0.92),
            (trunk_pts[3], Vector((0.05, 1.00, 4.65)), 0.09, 0.02, 0.92),
            (trunk_pts[4], Vector((0.46, 0.44, 5.75)), 0.07, 0.02, 0.78),
            (trunk_pts[4], Vector((-0.46, -0.36, 5.75)), 0.07, 0.02, 0.78),
        ]
    else:
        raise ValueError(f"Unknown trunk_variety '{variety}'")

    for start, end, r_start, r_end, bush_scale in branch_specs:
        mid = start.lerp(end, 0.5) + Vector((
            rng.uniform(-0.16, 0.16),
            rng.uniform(-0.16, 0.16),
            rng.uniform(0.05, 0.20),
        ))
        add_tapered_tube(
            bm, uv_layer,
            [start, mid, end],
            [r_start, (r_start + r_end) * 0.45, r_end],
            rng, segments=7, root_flare=False, bark_jitter=0.05,
        )
        branch_dir = (end - mid).normalized()
        flush_anchor = end - branch_dir * 0.14
        tips.append((flush_anchor, bush_scale))

    mesh = bpy.data.meshes.new(f"Trunk_{variety}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    trunk_obj = bpy.data.objects.new(f"Trunk_{variety}", mesh)
    bpy.context.collection.objects.link(trunk_obj)
    trunk_obj.data.materials.append(create_bark_material(variety, bark_texture_path))

    if trunk_shading == "anime_flat":
        apply_normal_transfer(trunk_obj, mode="plane", radius=3.5)
    else:
        enable_smooth_and_custom_normals(trunk_obj, 180.0)

    return trunk_obj, tips


def export_selected_fbx(obj, filepath: str):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=filepath,
        use_selection=True,
        global_scale=0.01,
        apply_unit_scale=True,
        bake_space_transform=True,
        mesh_smooth_type="FACE",
        use_custom_props=False,
        add_leaf_bones=False,
    )


def _parse_cli_overrides(cfg: dict) -> dict:
    out = dict(cfg)
    if "--" not in sys.argv:
        return out
    args = sys.argv[sys.argv.index("--") + 1:]
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--trunk" and i + 1 < len(args):
            out["trunk_variety"] = args[i + 1]
            i += 2
        elif a == "--trunk-shading" and i + 1 < len(args):
            out["trunk_shading"] = args[i + 1]
            i += 2
        elif a == "--canopy-normals" and i + 1 < len(args):
            out["canopy_normal_mode"] = args[i + 1]
            i += 2
        elif a == "--export-dir" and i + 1 < len(args):
            out["export_dir"] = args[i + 1]
            i += 2
        elif a == "--leaf-texture" and i + 1 < len(args):
            out["leaf_texture_path"] = args[i + 1]
            i += 2
        elif a == "--bark-texture" and i + 1 < len(args):
            out["bark_texture_path"] = args[i + 1]
            i += 2
        elif a == "--seed" and i + 1 < len(args):
            out["seed"] = int(args[i + 1])
            i += 2
        elif a == "--skip-trunk":
            out["skip_trunk"] = True
            i += 1
        elif a == "--no-bark-boost":
            out["boost_bark_contrast"] = False
            i += 1
        else:
            i += 1
    return out


def run(cfg=None):
    cfg = _parse_cli_overrides(cfg or CONFIG)
    os.makedirs(cfg["export_dir"], exist_ok=True)
    safe_clear_scene()

    bush_obj = build_bush_cluster(cfg)
    bush_fbx = os.path.join(cfg["export_dir"], "bush_cluster.fbx")
    export_selected_fbx(bush_obj, bush_fbx)

    bark_tex = cfg.get("bark_texture_path", "")
    if (
        not cfg["skip_trunk"]
        and cfg.get("boost_bark_contrast", True)
        and bark_tex
        and os.path.exists(bark_tex)
    ):
        boosted_path = os.path.join(cfg["export_dir"], "bark_stylized_boosted.png")
        bark_tex = boost_bark_texture_levels(
            bark_tex,
            boosted_path,
            black_pt=cfg.get("bark_black_point", 0.08),
            white_pt=cfg.get("bark_white_point", 0.88),
            gamma=cfg.get("bark_gamma", 0.92),
        )

    manifest = {
        "version": "4.0",
        "bush_fbx": bush_fbx,
        "leaf_texture": cfg["leaf_texture_path"],
        "bark_texture": bark_tex if bark_tex else None,
        "canopy_normal_mode": cfg.get("canopy_normal_mode", "sphere"),
        "trunk_shading": cfg.get("trunk_shading", "anime_flat"),
        "trunk_variety": None if cfg["skip_trunk"] else cfg["trunk_variety"],
        "trunk_fbx": None,
        "branch_anchors_studs": [],
    }

    if not cfg["skip_trunk"]:
        trunk_obj, tips = build_stylized_trunk(
            cfg["trunk_variety"],
            bark_tex,
            seed=cfg["seed"],
            trunk_shading=cfg.get("trunk_shading", "anime_flat"),
        )
        trunk_fbx = os.path.join(cfg["export_dir"], f"trunk_{cfg['trunk_variety']}.fbx")
        export_selected_fbx(trunk_obj, trunk_fbx)
        manifest["trunk_fbx"] = trunk_fbx

        s = cfg["studs_per_blender_meter"]
        for pt, bscale in tips:
            manifest["branch_anchors_studs"].append({
                "offset": [round(pt.x * s, 2), round(pt.z * s, 2), round(-pt.y * s, 2)],
                "scale": round(bscale, 2),
            })

    manifest_path = os.path.join(cfg["export_dir"], "tree_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"Exported BushCluster ({manifest['canopy_normal_mode']}) -> {bush_fbx}")
    if manifest["trunk_fbx"]:
        print(f"Exported Trunk ({manifest['trunk_shading']}) -> {manifest['trunk_fbx']}")
    print(f"Wrote manifest       -> {manifest_path}")


if __name__ == "__main__":
    run(CONFIG)
