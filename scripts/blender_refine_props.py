"""Blender 4.3 headless asset refiner for 《鲸夜平安》:
1. Replaces cartoon deer with a graceful Subdivision-Surface Nordic Stag (body + articulated head pivot).
2. Refines the Nordic Log Cabin with beveled timber logs, layered shingles, sculpted snowdrifts, and stone chimney.
Preserves exact world origins, +Y up, +Z forward, and door/head pivots for ChristmasScene.kt.
"""
import math
import os
import random
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

ASSETS = Path(r"D:\ChristmasSnowHouse\app\src\main\assets")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_pbr_mat(name, base_rgba, roughness=0.75, metallic=0.0, emission_rgb=(0.0, 0.0, 0.0), use_vcol=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base_rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*emission_rgb, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 1.0 if any(c > 0 for c in emission_rgb) else 0.0
    if use_vcol:
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "Col"
        nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def add_subsurf(obj, levels=2):
    mod = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    return mod


def add_bevel(obj, width=0.008, segments=2):
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    return mod


def shade_smooth_auto(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    obj.select_set(False)


def apply_all_modifiers(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)


def create_tube_along_points(name, points, radii, mat, rings=10, cap=True):
    """Creates a smooth lofted organic tube along 3D points with per-point radii (in Y-up space)."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()

    ring_verts = []
    for idx, (pt, r) in enumerate(zip(points, radii)):
        p = Vector(pt)
        if idx == 0:
            tangent = (Vector(points[1]) - p).normalized()
        elif idx == len(points) - 1:
            tangent = (p - Vector(points[-2])).normalized()
        else:
            tangent = (Vector(points[idx + 1]) - Vector(points[idx - 1])).normalized()
        up = Vector((0, 1, 0)) if abs(tangent.y) < 0.92 else Vector((1, 0, 0))
        side = tangent.cross(up).normalized()
        up2 = side.cross(tangent).normalized()

        rx, ry = r if isinstance(r, tuple) else (r, r)
        verts = []
        for k in range(rings):
            ang = 2.0 * math.pi * k / rings
            vpos = p + side * (math.cos(ang) * rx) + up2 * (math.sin(ang) * ry)
            verts.append(bm.verts.new(vpos))
        ring_verts.append(verts)

    for i in range(len(ring_verts) - 1):
        r0, r1 = ring_verts[i], ring_verts[i + 1]
        for k in range(rings):
            kn = (k + 1) % rings
            bm.faces.new([r0[k], r0[kn], r1[kn], r1[k]])

    if cap and len(ring_verts) >= 2:
        bm.faces.new(list(reversed(ring_verts[0])))
        bm.faces.new(ring_verts[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat)
    return obj


def paint_deer_fur_vcol(obj, is_head=False, pivot=(0.0, 0.0, 0.0)):
    """Paints natural Nordic chestnut/walnut back -> warm cream chest & dark hooves onto vertex colors."""
    mesh = obj.data
    if "Col" not in mesh.color_attributes:
        mesh.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    col_layer = mesh.color_attributes["Col"]

    chestnut = Vector((0.32, 0.19, 0.11))
    taupe = Vector((0.56, 0.44, 0.32))
    cream = Vector((0.76, 0.67, 0.56))
    hoof = Vector((0.12, 0.09, 0.07))

    for poly in mesh.polygons:
        for loop_idx in poly.loop_indices:
            v = mesh.vertices[mesh.loops[loop_idx].vertex_index]
            p = v.co + Vector(pivot)
            n = v.normal
            # Top-down & chest-to-rump gradient
            top_w = max(0.0, min(1.0, (n.y + 0.5) * 0.7))
            c = taupe.lerp(chestnut, top_w)
            # Warm cream chest & tail underbelly
            if p.z > 0.08 and p.y > 0.30 and p.y < 0.66 and n.y < 0.25:
                c = c.lerp(cream, 0.72)
            if not is_head and p.y < 0.07:
                c = c.lerp(hoof, 1.0 - p.y / 0.07)
            # Subtle AO in crevices
            ao = 0.80 + 0.20 * max(0.0, n.y * 0.5 + 0.5)
            c = c * ao
            col_layer.data[loop_idx].color = (c.x, c.y, c.z, 1.0)


def build_blender_stag():
    """Sculpts a graceful Nordic stag split into peaceDeerBody.glb and peaceDeerHead.glb."""
    clear_scene()
    fur_mat = make_pbr_mat("StagFur", (0.38, 0.24, 0.14, 1.0), roughness=0.74, metallic=0.0, emission_rgb=(0.025, 0.016, 0.008), use_vcol=True)
    antler_mat = make_pbr_mat("StagAntler", (0.68, 0.58, 0.45, 1.0), roughness=0.62, metallic=0.0, emission_rgb=(0.02, 0.016, 0.01))
    eye_mat = make_pbr_mat("StagEye", (0.04, 0.04, 0.05, 1.0), roughness=0.08, metallic=0.0)
    nose_mat = make_pbr_mat("StagNose", (0.08, 0.06, 0.05, 1.0), roughness=0.28, metallic=0.0)
    collar_mat = make_pbr_mat("StagCollar", (0.42, 0.28, 0.16, 1.0), roughness=0.70, metallic=0.10, emission_rgb=(0.02, 0.012, 0.005))
    bell_mat = make_pbr_mat("StagBell", (0.88, 0.72, 0.36, 1.0), roughness=0.26, metallic=0.88, emission_rgb=(0.12, 0.08, 0.02))

    # --- 1. BODY (legs at Y=0, torso Y=0.38..0.56, Z=-0.22..0.18) ---
    body_objs = []
    # Torso loft from rump (-Z) to chest (+Z)
    torso_pts = [
        (0.0, 0.45, -0.22),
        (0.0, 0.47, -0.14),
        (0.0, 0.45, -0.02),
        (0.0, 0.46, 0.09),
        (0.0, 0.50, 0.16),
        (0.0, 0.58, 0.08),
    ]
    torso_rad = [
        (0.035, 0.040),
        (0.088, 0.095),
        (0.084, 0.092),
        (0.096, 0.108),
        (0.072, 0.082),
        (0.048, 0.054),
    ]
    torso = create_tube_along_points("StagTorso", torso_pts, torso_rad, fur_mat, rings=14)
    add_subsurf(torso, 2)
    apply_all_modifiers(torso)
    body_objs.append(torso)

    # Short raised tail
    tail = create_tube_along_points(
        "StagTail",
        [(0.0, 0.48, -0.20), (0.0, 0.52, -0.25), (0.0, 0.50, -0.28)],
        [0.022, 0.018, 0.008],
        fur_mat, rings=8,
    )
    add_subsurf(tail, 1)
    apply_all_modifiers(tail)
    body_objs.append(tail)

    # 4 slender articulated legs (hooves planted at Y = -0.005 so they embed cleanly)
    leg_specs = [
        ("LegFL", [(-0.052, 0.42, 0.11), (-0.055, 0.25, 0.12), (-0.052, 0.11, 0.11), (-0.052, 0.02, 0.12), (-0.052, -0.005, 0.125)],
         [0.036, 0.022, 0.017, 0.018, 0.021]),
        ("LegFR", [(0.052, 0.42, 0.11), (0.055, 0.25, 0.12), (0.052, 0.11, 0.11), (0.052, 0.02, 0.12), (0.052, -0.005, 0.125)],
         [0.036, 0.022, 0.017, 0.018, 0.021]),
        ("LegBL", [(-0.054, 0.44, -0.14), (-0.056, 0.28, -0.17), (-0.054, 0.15, -0.19), (-0.052, 0.02, -0.17), (-0.052, -0.005, -0.165)],
         [0.044, 0.025, 0.018, 0.018, 0.021]),
        ("LegBR", [(0.054, 0.44, -0.14), (0.056, 0.28, -0.17), (0.054, 0.15, -0.19), (0.052, 0.02, -0.17), (0.052, -0.005, -0.165)],
         [0.044, 0.025, 0.018, 0.018, 0.021]),
    ]
    for lname, lpts, lrad in leg_specs:
        leg = create_tube_along_points(lname, lpts, lrad, fur_mat, rings=10)
        add_subsurf(leg, 1)
        apply_all_modifiers(leg)
        body_objs.append(leg)

    for ob in body_objs:
        shade_smooth_auto(ob)
        paint_deer_fur_vcol(ob, is_head=False)

    # Woven collar & antique brass bell at neck base
    bpy.ops.mesh.primitive_torus_add(major_radius=0.064, minor_radius=0.013, major_segments=24, minor_segments=12,
                                    location=(0.0, 0.56, 0.09), rotation=(math.radians(58), 0, 0))
    collar = bpy.context.active_object
    collar.data.materials.append(collar_mat)
    shade_smooth_auto(collar)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.016, location=(0.0, 0.50, 0.155))
    bell = bpy.context.active_object
    bell.data.materials.append(bell_mat)
    shade_smooth_auto(bell)

    bpy.ops.object.select_all(action="DESELECT")
    for ob in body_objs + [collar, bell]:
        ob.select_set(True)
    # Convert Blender Z-up -> glTF Y-up automatically on export!
    # Wait: Blender's gltf exporter converts Z-up to Y-up when export_yup=True!
    # Since we built coordinates directly in Y-up, rotate -90 deg X so Blender's Z-up matches Y-up on export!
    for ob in body_objs + [collar, bell]:
        ob.matrix_world = Matrix.Rotation(math.radians(90), 4, "X") @ ob.matrix_world
    bpy.ops.export_scene.gltf(filepath=str(ASSETS / "peaceDeerBody.glb"), use_selection=True, export_yup=True)

    # --- 2. HEAD (pivoted around [0, 0.60, 0.055]) ---
    clear_scene()
    fur_mat = make_pbr_mat("StagFur", (0.38, 0.24, 0.14, 1.0), roughness=0.74, metallic=0.0, emission_rgb=(0.025, 0.016, 0.008), use_vcol=True)
    antler_mat = make_pbr_mat("StagAntler", (0.68, 0.58, 0.45, 1.0), roughness=0.62, metallic=0.0, emission_rgb=(0.02, 0.016, 0.01))
    eye_mat = make_pbr_mat("StagEye", (0.04, 0.04, 0.05, 1.0), roughness=0.08, metallic=0.0)
    nose_mat = make_pbr_mat("StagNose", (0.08, 0.06, 0.05, 1.0), roughness=0.28, metallic=0.0)

    head_objs = []
    # Neck + skull + tapered muzzle relative to pivot [0, 0.60, 0.055]
    neck_head = create_tube_along_points(
        "StagHead",
        [
            (0.0, -0.02, 0.00),
            (0.0, 0.08, 0.02),
            (0.0, 0.18, 0.03),
            (0.0, 0.22, 0.08),
            (0.0, 0.19, 0.15),
            (0.0, 0.16, 0.20),
        ],
        [
            (0.048, 0.054),
            (0.042, 0.046),
            (0.046, 0.050),
            (0.044, 0.046),
            (0.026, 0.028),
            (0.016, 0.018),
        ],
        fur_mat, rings=14,
    )
    add_subsurf(neck_head, 2)
    apply_all_modifiers(neck_head)
    paint_deer_fur_vcol(neck_head, is_head=True, pivot=(0.0, 0.60, 0.055))
    shade_smooth_auto(neck_head)
    head_objs.append(neck_head)

    # Alert pointed ears
    for s in (-1, 1):
        ear = create_tube_along_points(
            f"Ear_{s}",
            [(s * 0.035, 0.23, 0.01), (s * 0.075, 0.29, -0.01), (s * 0.105, 0.32, -0.02)],
            [(0.014, 0.008), (0.018, 0.006), (0.005, 0.003)],
            fur_mat, rings=8,
        )
        add_subsurf(ear, 1)
        apply_all_modifiers(ear)
        paint_deer_fur_vcol(ear, is_head=True, pivot=(0.0, 0.60, 0.055))
        shade_smooth_auto(ear)
        head_objs.append(ear)

        # Symmetrical branching antlers (main beam + brow tine + upper fork)
        beam = create_tube_along_points(
            f"AntlerBeam_{s}",
            [
                (s * 0.022, 0.25, 0.03),
                (s * 0.065, 0.33, 0.01),
                (s * 0.115, 0.42, 0.02),
                (s * 0.135, 0.49, 0.07),
                (s * 0.105, 0.54, 0.11),
            ],
            [0.010, 0.0085, 0.0075, 0.006, 0.003],
            antler_mat, rings=8,
        )
        brow = create_tube_along_points(
            f"AntlerBrow_{s}",
            [(s * 0.050, 0.30, 0.02), (s * 0.058, 0.33, 0.08), (s * 0.045, 0.37, 0.12)],
            [0.0065, 0.005, 0.0025],
            antler_mat, rings=7,
        )
        tine = create_tube_along_points(
            f"AntlerTine_{s}",
            [(s * 0.105, 0.40, 0.02), (s * 0.085, 0.46, 0.08), (s * 0.065, 0.50, 0.11)],
            [0.006, 0.0045, 0.0025],
            antler_mat, rings=7,
        )
        for aob in (beam, brow, tine):
            add_subsurf(aob, 1)
            apply_all_modifiers(aob)
            shade_smooth_auto(aob)
            head_objs.append(aob)

        # Glossy obsidian eyes
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.0085, location=(s * 0.035, 0.205, 0.105))
        eye = bpy.context.active_object
        eye.data.materials.append(eye_mat)
        shade_smooth_auto(eye)
        head_objs.append(eye)

    # Dark sculpted nose tip
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.013, location=(0.0, 0.162, 0.205))
    nose = bpy.context.active_object
    nose.scale = (1.0, 0.78, 0.85)
    nose.data.materials.append(nose_mat)
    shade_smooth_auto(nose)
    head_objs.append(nose)

    bpy.ops.object.select_all(action="DESELECT")
    for ob in head_objs:
        ob.matrix_world = Matrix.Rotation(math.radians(90), 4, "X") @ ob.matrix_world
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(ASSETS / "peaceDeerHead.glb"), use_selection=True, export_yup=True)


def build_blender_cabin():
    """Refines peaceHouse.glb in Blender with beveled timber logs, layered roof shingles, sculpted snowdrifts, and stone chimney."""
    clear_scene()
    wood_mat = make_pbr_mat("CabinTimber", (0.36, 0.20, 0.11, 1.0), roughness=0.76, metallic=0.0, emission_rgb=(0.015, 0.008, 0.003), use_vcol=True)
    trim_mat = make_pbr_mat("CabinTrim", (0.22, 0.12, 0.065, 1.0), roughness=0.78, metallic=0.0, emission_rgb=(0.01, 0.005, 0.002))
    snow_mat = make_pbr_mat("CabinSnow", (0.86, 0.90, 0.96, 1.0), roughness=0.72, metallic=0.0, emission_rgb=(0.05, 0.06, 0.08), use_vcol=True)
    stone_mat = make_pbr_mat("CabinStone", (0.38, 0.36, 0.35, 1.0), roughness=0.84, metallic=0.0, use_vcol=True)
    glass_mat = make_pbr_mat("CabinWarmGlass", (1.0, 0.80, 0.45, 1.0), roughness=0.14, metallic=0.0, emission_rgb=(0.95, 0.58, 0.18))
    icicle_mat = make_pbr_mat("CabinIcicle", (0.78, 0.90, 0.98, 1.0), roughness=0.12, metallic=0.0, emission_rgb=(0.08, 0.12, 0.16))

    objs = []
    # Stone foundation plinth
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.035, 0.0))
    plinth = bpy.context.active_object
    plinth.scale = (0.76, 0.07, 0.64)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(plinth, 0.012, 2)
    plinth.data.materials.append(stone_mat)
    objs.append(plinth)

    # Stacked horizontal beveled log walls (8 courses, leaving front door opening around x=-0.04..0.14, z=0.29)
    rng = random.Random(42)
    for course in range(8):
        cy = 0.085 + course * 0.056
        # Back wall
        bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.030, depth=0.76, location=(0.0, cy, -0.28), rotation=(0, math.pi / 2, 0))
        log_b = bpy.context.active_object
        add_bevel(log_b, 0.005, 1)
        log_b.data.materials.append(wood_mat)
        objs.append(log_b)
        # Side walls (already along Z in primitive_cylinder_add)
        for sx in (-0.34, 0.34):
            bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.030, depth=0.64, location=(sx, cy, 0.0), rotation=(0, 0, 0))
            log_s = bpy.context.active_object
            add_bevel(log_s, 0.005, 1)
            log_s.data.materials.append(wood_mat)
            objs.append(log_s)
        # Front wall (split around door if course < 5)
        if course < 5:
            for fx, fw in ((-0.22, 0.28), (0.24, 0.24)):
                bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.030, depth=fw, location=(fx, cy, 0.28), rotation=(0, math.pi / 2, 0))
                log_f = bpy.context.active_object
                add_bevel(log_f, 0.005, 1)
                log_f.data.materials.append(wood_mat)
                objs.append(log_f)
        else:
            bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.030, depth=0.76, location=(0.0, cy, 0.28), rotation=(0, math.pi / 2, 0))
            log_f = bpy.context.active_object
            add_bevel(log_f, 0.005, 1)
            log_f.data.materials.append(wood_mat)
            objs.append(log_f)

    # Corner vertical timber posts (along Y)
    for sx in (-0.34, 0.34):
        for sz in (-0.28, 0.28):
            bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.036, depth=0.50, location=(sx, 0.30, sz), rotation=(math.pi / 2, 0, 0))
            post = bpy.context.active_object
            add_bevel(post, 0.006, 1)
            post.data.materials.append(trim_mat)
            objs.append(post)

    # Gable triangles (front & back)
    for gz in (-0.28, 0.28):
        mesh = bpy.data.meshes.new(f"Gable_{gz}")
        gob = bpy.data.objects.new(f"Gable_{gz}", mesh)
        bpy.context.collection.objects.link(gob)
        bm = bmesh.new()
        v1 = bm.verts.new((-0.36, 0.51, gz - 0.02))
        v2 = bm.verts.new((0.36, 0.51, gz - 0.02))
        v3 = bm.verts.new((0.0, 0.85, gz - 0.02))
        v4 = bm.verts.new((-0.36, 0.51, gz + 0.02))
        v5 = bm.verts.new((0.36, 0.51, gz + 0.02))
        v6 = bm.verts.new((0.0, 0.85, gz + 0.02))
        bm.faces.new([v1, v2, v3])
        bm.faces.new([v6, v5, v4])
        bm.faces.new([v1, v4, v6, v3])
        bm.faces.new([v3, v6, v5, v2])
        bm.faces.new([v2, v5, v4, v1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        gob.data.materials.append(trim_mat)
        objs.append(gob)

    # Pitched timber roof planks + sculpted overhanging snowdrift
    for side in (-1, 1):
        ang = side * math.radians(43)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 0.22, 0.67, 0.0), rotation=(0, 0, -ang))
        roof_wood = bpy.context.active_object
        roof_wood.scale = (0.58, 0.032, 0.78)
        bpy.ops.object.transform_apply(scale=True)
        add_bevel(roof_wood, 0.008, 2)
        roof_wood.data.materials.append(trim_mat)
        objs.append(roof_wood)

        # Sculpted snow blanket on roof with subdivided organic waves
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 0.23, 0.70, 0.0), rotation=(0, 0, -ang))
        snow = bpy.context.active_object
        snow.scale = (0.60, 0.055, 0.81)
        bpy.ops.object.transform_apply(scale=True)
        add_subsurf(snow, 2)
        apply_all_modifiers(snow)
        for v in snow.data.vertices:
            w = 0.012 * math.sin(v.co.z * 9.0 + v.co.x * 7.0) + 0.007 * math.cos(v.co.z * 16.0)
            v.co.y += w
        shade_smooth_auto(snow)
        snow.data.materials.append(snow_mat)
        objs.append(snow)

        # Hanging icicles along roof eaves
        for k in range(7):
            iz = -0.34 + k * 0.11 + rng.uniform(-0.02, 0.02)
            ih = rng.uniform(0.045, 0.095)
            bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.012, radius2=0.001, depth=ih,
                                           location=(side * 0.43, 0.47 - ih * 0.5, iz), rotation=(math.pi, 0, 0))
            ic = bpy.context.active_object
            ic.data.materials.append(icicle_mat)
            objs.append(ic)

    # Stacked stone chimney (back-right)
    for k in range(6):
        cy = 0.56 + k * 0.065
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.20, cy, -0.18))
        st = bpy.context.active_object
        st.scale = (0.145 + rng.uniform(-0.01, 0.01), 0.058, 0.145 + rng.uniform(-0.01, 0.01))
        bpy.ops.object.transform_apply(scale=True)
        add_bevel(st, 0.010, 2)
        st.data.materials.append(stone_mat)
        objs.append(st)

    # Warm glowing recessed windows with wooden cross-mullions
    win_specs = [
        ((-0.23, 0.26, 0.295), (0.13, 0.13, 0.025), 0.0),
        ((0.23, 0.26, 0.295), (0.13, 0.13, 0.025), 0.0),
        ((-0.355, 0.26, 0.0), (0.025, 0.13, 0.15), 0.0),
        ((0.355, 0.26, 0.0), (0.025, 0.13, 0.15), 0.0),
    ]
    for wloc, wscale, _ in win_specs:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=wloc)
        w = bpy.context.active_object
        w.scale = wscale
        bpy.ops.object.transform_apply(scale=True)
        w.data.materials.append(glass_mat)
        objs.append(w)
        # Outer frame
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(wloc[0], wloc[1] - wscale[1] * 0.52, wloc[2]))
        sill = bpy.context.active_object
        sill.scale = (max(wscale[0], 0.045) * 1.15, 0.022, max(wscale[2], 0.045) * 1.15)
        bpy.ops.object.transform_apply(scale=True)
        add_bevel(sill, 0.004, 1)
        sill.data.materials.append(trim_mat)
        objs.append(sill)

    # Apply modifiers & paint subtle height/crevice AO vertex colors
    for ob in objs:
        apply_all_modifiers(ob)
        mesh = ob.data
        if mesh.materials and mesh.materials[0].name in ("CabinTimber", "CabinSnow", "CabinStone"):
            if "Col" not in mesh.color_attributes:
                mesh.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
            col_layer = mesh.color_attributes["Col"]
            base = Vector(mesh.materials[0].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value[:3])
            for poly in mesh.polygons:
                for li in poly.loop_indices:
                    v = mesh.vertices[mesh.loops[li].vertex_index]
                    ao = 0.72 + 0.28 * max(0.0, min(1.0, (v.co.y / 0.85) * 0.6 + (v.normal.y * 0.5 + 0.5) * 0.4))
                    col = base * ao
                    col_layer.data[li].color = (col.x, col.y, col.z, 1.0)
    # Apply all transforms in Y-up space first, then rotate +90 X so export_yup=True (-90 X) preserves Y-up/Z-fwd
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for ob in objs:
        ob.rotation_euler = (math.radians(90), 0, 0)
    bpy.ops.export_scene.gltf(filepath=str(ASSETS / "peaceHouse.glb"), use_selection=True, export_yup=True)


if __name__ == "__main__":
    build_blender_stag()
    build_blender_cabin()
    print("Blender 4.3 stag & cabin export complete!")
