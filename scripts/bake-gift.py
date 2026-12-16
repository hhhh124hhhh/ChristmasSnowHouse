"""Blender 4.3, run from repository root. Reproject the original sculpt onto one mobile mesh."""
import bpy as b, os, math
from pathlib import Path
root=Path.cwd()
ops=b.ops
ops.wm.read_factory_settings(use_empty=True)
ops.import_scene.gltf(filepath=str(root/'art/gift-v2/gift.glb'))
ctx=b.context
high=next(o for o in ctx.scene.objects if o.type=='MESH')
ctx.view_layer.objects.active=high
ops.object.select_all(action='DESELECT')
high.select_set(True)
ops.object.duplicate()
low=ctx.object
ops.object.editmode_toggle()
ops.mesh.select_all(action='SELECT')
ops.mesh.remove_doubles(threshold=.00001)
ops.object.editmode_toggle()
mod=low.modifiers.new('Mobile','DECIMATE')
mod.ratio=25600/len(low.data.polygons)
ops.object.modifier_apply(modifier=mod.name)
ops.object.shade_smooth()
print('Triangles',len(low.data.polygons),flush=True)
ops.object.editmode_toggle()
ops.mesh.select_all(action='SELECT')
ops.uv.smart_project(angle_limit=math.radians(68),island_margin=.002,margin_method='ADD',area_weight=.4)
ops.object.editmode_toggle()
low.data.materials.clear()
mat=b.data.materials.new('Velvet and brass')
mat.use_nodes=True
low.data.materials.append(mat)
nodes=mat.node_tree.nodes
links=mat.node_tree.links
shader=nodes.get('Principled BSDF')
s=ctx.scene
s.render.engine='CYCLES'
s.cycles.samples=1
s.render.bake.use_selected_to_active=True
s.render.bake.cage_extrusion=.009
s.render.bake.max_ray_distance=.034
s.render.bake.margin=5
high.select_set(True)
src=high.active_material.node_tree
color=src.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_socket
em=src.nodes.new('ShaderNodeEmission')
src.links.new(color,em.inputs[0])
src.links.new(em.outputs[0],src.nodes.get('Material Output').inputs[0])
for kind in ['NORMAL','EMIT']:
    tex=nodes.new('ShaderNodeTexImage')
    im=b.data.images.new(kind,2048,2048,alpha=False)
    tex.image=im
    if kind=='NORMAL': im.colorspace_settings.name='Non-Color'
    nodes.active=tex
    ops.object.bake(type=kind)
    im.filepath_raw=str(root/('logs/'+kind+'.png'))
    im.file_format='PNG'
    im.save()
    if kind=='NORMAL':
        norm=nodes.new('ShaderNodeNormalMap')
        links.new(tex.outputs[0],norm.inputs['Color'])
        links.new(norm.outputs[0],shader.inputs['Normal'])
    else: links.new(tex.outputs[0],shader.inputs['Base Color'])
high.select_set(False)
ops.export_scene.gltf(filepath=str(root/'logs/gift-low.glb'),use_selection=True,export_tangents=True)
