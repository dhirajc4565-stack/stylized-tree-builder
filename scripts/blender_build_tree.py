"""
blender_build_tree.py (v3)
Run inside Blender (via Blender MCP or `blender --background --python blender_build_tree.py`).

v3 Fixes & Upgrades:
  - Fixes disconnected branch tips: every canopy bush cluster is now anchored
    flush/tucked right onto its branch tip (slightly inward along the branch direction)
    so branches visibly plug cleanly into the heart of each leaf puff from every angle
    including looking straight up from underneath.
  - Portable default paths (ready for GitHub sharing).
  - Compact 20-card BushCluster with downward-offset NormalTransferSphere (z = -0.25).
  - 5 stylized trunk varieties: oak, sakura, leaning_anime, slender_birch, pine.
"""

import json
import math
import os
import random
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

# ========================
# DEFAULT CONFIGURATION
# Override these variables before exec() in Blender MCP
# ========================
CONFIG = {
    "export_dir": "./exports/anime_oak",
    "leaf_texture_path": "./exports/anime_oak/leaf_texture_fixed.png",
    "bark_texture_path": "./exports/anime_oak/bark_stylized.png",
    "trunk_variety": "oak",        # oak | sakura | leaning_anime | slender_birch | pine
    "skip_trunk": False,           # True if using your own saved trunk in Studio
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


def enable_smooth_and_custom_normals(obj):
    mesh = obj.data
    for poly in mesh.polygons:
        poly.use_smooth = True
    if hasattr(mesh, "use_auto_smooth"):
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = math.radians(180.0)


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
        jitter = Euler((
            math.radians(rng.uniform(-32, 32)),
            math.radians(rng.uniform(-32, 32)),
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
        for loop, uv in zip(face.loops, uvs):
            loop[uv_layer].uv = uv

    mesh = bpy.data.meshes.new("BushClusterMesh")
    bm.to_mesh(mesh)
    bm.free()

    bush_obj = bpy.data.objects.new("BushCluster", mesh)
    bpy.context.collection.objects.link(bush_obj)
    bush_obj.data.materials.append(create_leaf_material(cfg["leaf_texture_path"]))
    enable_smooth_and_custom_normals(bush_obj)

    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=24,
        ring_count=16,
        radius=radius * 1.50,
        location=(0.0, 0.0, cfg.get("normal_sphere_z_offset", -0.25)),
    )
    sphere_obj = bpy.context.active_object
    sphere_obj.name = "NormalTransferSphere"
    for poly in sphere_obj.data.polygons:
        poly.use_smooth = True

    bpy.ops.object.select_all(action="DESELECT")
    bush_obj.select_set(True)
    bpy.context.view_layer.objects.active = bush_obj

    mod = bush_obj.modifiers.new(name="NormalTransfer", type="DATA_TRANSFER")
    mod.object = sphere_obj
    mod.use_loop_data = True
    mod.data_types_loops = {"CUSTOM_NORMAL"}
    mod.loop_mapping = "POLYINTERP_NEAREST"
    bpy.ops.object.modifier_apply(modifier=mod.name)

    bpy.data.objects.remove(sphere_obj, do_unlink=True)
    return bush_obj


def add_tapered_tube(bm, uv_layer, points, radii, rng, segments=9, root_flare=False, bark_jitter=0.05):
    rings = []
    n_pts = len(points)
    prev_tangent = None
    rot = None
    for i, (pt, rad) in enumerate(zip(points, radii)):
        if i == 0:
            tangent = (points[1] - points[0]).normalized()
        elif i == n_pts - 1:
            tangent = (points[-1] - points[-2]).normalized()
        else:
            tangent = (points[i + 1] - points[i - 1]).normalized()

        # Parallel transport prevents 180-degree ring flips when curving across vertical
        if i == 0:
            rot = tangent.to_track_quat("Z", "Y").to_matrix()
        else:
            delta = prev_tangent.rotation_difference(tangent).to_matrix()
            rot = delta @ rot
        prev_tangent = tangent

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


def build_stylized_trunk(variety: str, bark_texture_path: str, seed: int = 42):
    """
    Generates a UV-mapped organic stylized trunk + flush-connected canopy anchors.
    v3: Every bush puff is centered flush/slightly tucked onto its branch tip
    (anchor = end - branch_dir * 0.14) so NO branch ever stops short of leaves.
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

        # Crown sits flush over the top trunk tip (4.95)
        tips.append((Vector((0.0, 0.0, 5.05)), 1.18))
        tips.append((Vector((-0.65, 0.40, 4.85)), 0.92))
        tips.append((Vector((0.70, -0.30, 4.80)), 0.90))

        # (start, end, r_start, r_end, bush_scale) — bush centers flush on `end` (tucked -0.14 inward)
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
            Vector((0.02, -0.02, 0.5)),
            Vector((0.05, -0.04, 1.4)),
            Vector((-0.08, 0.06, 2.8)),
            Vector((0.04, 0.02, 4.2)),
            Vector((0.0, 0.0, 5.5)),
            Vector((0.0, 0.0, 6.1)),
        ]
        trunk_r = [0.34, 0.24, 0.20, 0.16, 0.12, 0.07, 0.02]
        add_tapered_tube(bm, uv_layer, trunk_pts, trunk_r, rng, segments=8, root_flare=True, bark_jitter=0.04)
        tips.append((Vector((0.0, 0.0, 6.18)), 1.00))
        tips.append((Vector((0.35, 0.28, 5.88)), 0.82))

        branch_specs = [
            (trunk_pts[4], Vector((1.10, 0.48, 5.15)), 0.10, 0.02, 0.92),
            (trunk_pts[4], Vector((-1.05, -0.52, 4.95)), 0.10, 0.02, 0.88),
            (trunk_pts[5], Vector((-0.52, 0.95, 5.85)), 0.08, 0.02, 0.86),
            (trunk_pts[5], Vector((0.62, -0.85, 5.95)), 0.08, 0.02, 0.84),
            (trunk_pts[4], Vector((-0.25, 0.90, 4.80)), 0.08, 0.02, 0.76),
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
        # v3 FIX: Tuck puff slightly inward onto the branch tip so branch visibly connects into leaves
        branch_dir = (end - mid).normalized()
        flush_anchor = end - branch_dir * 0.14
        tips.append((flush_anchor, bush_scale))

    mesh = bpy.data.meshes.new(f"Trunk_{variety}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    trunk_obj = bpy.data.objects.new(f"Trunk_{variety}", mesh)
    bpy.context.collection.objects.link(trunk_obj)
    trunk_obj.data.materials.append(create_bark_material(variety, bark_texture_path))
    enable_smooth_and_custom_normals(trunk_obj)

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


def run(cfg=None):
    cfg = cfg or CONFIG
    os.makedirs(cfg["export_dir"], exist_ok=True)
    safe_clear_scene()

    bush_obj = build_bush_cluster(cfg)
    bush_fbx = os.path.join(cfg["export_dir"], "bush_cluster.fbx")
    export_selected_fbx(bush_obj, bush_fbx)

    manifest = {
        "bush_fbx": bush_fbx,
        "leaf_texture": cfg["leaf_texture_path"],
        "bark_texture": cfg.get("bark_texture_path"),
        "trunk_variety": None if cfg["skip_trunk"] else cfg["trunk_variety"],
        "trunk_fbx": None,
        "branch_anchors_studs": [],
    }

    if not cfg["skip_trunk"]:
        trunk_obj, tips = build_stylized_trunk(
            cfg["trunk_variety"],
            cfg.get("bark_texture_path", ""),
            seed=cfg["seed"],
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

    print(f"Exported BushCluster -> {bush_fbx}")
    if manifest["trunk_fbx"]:
        print(f"Exported Trunk       -> {manifest['trunk_fbx']}")
    print(f"Wrote manifest       -> {manifest_path}")


if __name__ == "__main__":
    run(CONFIG)
