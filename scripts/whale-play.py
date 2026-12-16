"""Interactive whale variants. Run from the project root after musicbox-assets.py."""
import numpy as np, trimesh as tr, wave
from pathlib import Path
from PIL import Image
root=Path('app/src/main')
def export(name,parts):
    tr.Scene(parts).export(root/'assets'/(name+'.glb'))
def jewel(mesh,color,light,metal=.45):
    mesh.visual=tr.visual.TextureVisuals(material=tr.visual.material.PBRMaterial(
        baseColorFactor=[*color,255],emissiveFactor=np.array(color)/255*light,metallicFactor=metal,roughnessFactor=.21))
    return mesh
gold=(255,181,56)
for name,color in [('honeyOrb',(249,146,33)),('prismOrb',(39,199,184))]:
    orb=tr.load(root/'assets/wishOrb.glb')
    core=min(orb.geometry.values(),key=lambda g:g.extents[1])
    jewel(core,color,.62)
    if name=='prismOrb':
        for i,c in enumerate([(127,62,255),(55,255,220),(255,178,42)]):
            ring=tr.creation.torus(1.035,.032,major_sections=64,minor_sections=8)
            ring.apply_transform(tr.transformations.rotation_matrix(.65+i*.37,[1,0,0]))
            ring.apply_transform(tr.transformations.rotation_matrix(i*2.094,[0,1,0]))
            orb.add_geometry(jewel(ring,c,1))
    orb.export(root/'assets'/(name+'.glb'))
star=next(iter(tr.load(root/'assets/star.glb').geometry.values())).copy()
parts=[jewel(star,(255,214,92),1)]
for i,c in enumerate([(74,255,224),(196,141,255)]):
    h=tr.creation.torus(.568+i*.078,.013,major_sections=40,minor_sections=6)
    h.apply_transform(tr.transformations.rotation_matrix(.48-i*.96,[0,1,0]))
    parts.append(jewel(h,c,1))
export('playStar',parts)
# One visible dome at a time. Identical UVs and phase avoid a jump on each hit.
for i in range(9):
    scene=tr.load(root/'assets/curtain.glb',process=False)
    material=next(iter(scene.geometry.values())).visual.material
    tex=np.asarray(material.baseColorTexture.resize((1024,192))).copy()
    tex[:,:,3]=np.clip(tex[:,:,3]*(.68+.074*i),0,255)
    material.baseColorTexture=material.emissiveTexture=Image.fromarray(tex)
    material.emissiveFactor=[.68+.035*i,.75+.03*i,.8+.025*i]
    scene.export(root/'assets'/('sky%d.glb'%i))
# A short upward whale call followed by two soft steam harmonics.
sr=24000
t=np.arange(sr)/sr
phase=2*np.pi*np.cumsum(340+185*np.sin(np.pi*t/.87)+28*np.sin(12*t))/sr
s=(np.sin(phase)+.22*np.sin(phase*2)+.15*np.sin(phase*3))*np.sin(np.pi*t)**2*np.exp(-3*t)
s+=.16*np.exp(-6*t)*np.sin(2*np.pi*1320*t)*np.minimum(t*200,1)
u=np.maximum(0,t-.22)
s+=.058*np.sin(np.pi*np.minimum(1,u/.48))**2*(np.sin(2*np.pi*770*u)+.54*np.sin(2*np.pi*1030*u))
with wave.open(str(root/'res/raw/reply.wav'),'wb') as f:
    f.setparams((1,2,sr,0,'NONE',''))
    f.writeframes((s*29000).astype('<i2').tobytes())

