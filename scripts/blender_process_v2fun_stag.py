"""Processes V2Fun's 500k-face stag_v2fun.glb in Blender 4.3:
- Decimates to ~17.5k faces while preserving UVs & PBR textures
- Rotates head (-X) to face +Z forward, centers XZ, grounds hooves at Y=0, scales height to 1.05
- Downscales textures to 1024x1024 & sets matte fur Roughness=0.74
- Exports peaceDeerBody.glb (seamless) and minimal peaceDeerHead.glb
"""
import math
from pathlib import Path
import bpy
from mathutils import Vector

ASSETS = Path(r"D:\ChristmasSnowHouse\app\src\main\assets")
SRC = ASSETS / "stag_v2fun.glb"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(SRC))

meshes = [ob for ob in bpy.context.scene.objects if ob.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for ob in meshes:
    ob.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
obj = bpy.context.active_object
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# Rotate +90 deg around Blender Z so -X (head) -> -Y (which exports as +Z forward in glTF)
obj.rotation_euler = (0.0, 0.0, math.radians(90))
bpy.ops.object.transform_apply(rotation=True)

# Compute bounds in Blender space (Z is up)
pts = [v.co for v in obj.data.vertices]
xs = [p.x for p in pts]
ys = [p.y for p in pts]
zs = [p.z for p in pts]
cx = 0.5 * (min(xs) + max(xs))
cy = 0.5 * (min(ys) + max(ys))
zmin = min(zs)
height = max(zs) - zmin
scale = 1.05 / max(height, 1e-4)

for v in obj.data.vertices:
    v.co.x = (v.co.x - cx) * scale
    v.co.y = (v.co.y - cy) * scale
    v.co.z = (v.co.z - zmin) * scale

# Decimate 500k -> ~17.5k faces
dec = obj.modifiers.new(name="Decimate", type="DECIMATE")
dec.ratio = 0.035
bpy.ops.object.modifier_apply(modifier=dec.name)
bpy.ops.object.shade_smooth()

# Calibrate materials (matte natural fur, no plastic glare) & cap texture size to 1024
for mat in bpy.data.materials:
    if mat.use_nodes:
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            if "Roughness" in bsdf.inputs:
                # Disconnect roughness map if too glossy or clamp via base value
                for link in list(mat.node_tree.links):
                    if link.to_socket == bsdf.inputs["Roughness"]:
                        mat.node_tree.links.remove(link)
                bsdf.inputs["Roughness"].default_value = 0.74
            if "Metallic" in bsdf.inputs:
                for link in list(mat.node_tree.links):
                    if link.to_socket == bsdf.inputs["Metallic"]:
                        mat.node_tree.links.remove(link)
                bsdf.inputs["Metallic"].default_value = 0.0

for img in bpy.data.images:
    w, h = img.size
    if w > 1024 or h > 1024:
        img.scale(min(w, 1024), min(h, 1024))

bpy.ops.object.select_all(action="DESELECT")
obj.select_set(True)
bpy.ops.export_scene.gltf(
    filepath=str(ASSETS / "peaceDeerBody.glb"),
    use_selection=True,
    export_yup=True,
    export_image_format="JPEG",
    export_jpeg_quality=88,
)

# Minimal tiny hidden placeholder for peaceDeerHead.glb so ChristmasScene.kt loads cleanly without neck seam
bpy.ops.object.select_all(action="DESELECT")
bpy.ops.mesh.primitive_cube_add(size=0.0001, location=(0, 0, 0))
dummy = bpy.context.active_object
dummy.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(ASSETS / "peaceDeerHead.glb"), use_selection=True, export_yup=True)

print("Processed stag_v2fun.glb -> peaceDeerBody.glb successfully!")
