"""Build a single transparent atlas batch for PICO. Local radius bounded by 1."""
from pathlib import Path
import numpy as np
from PIL import Image
import trimesh
from trimesh.visual.material import PBRMaterial

rng=np.random.default_rng(1225)
y,x=np.mgrid[-1:1:256j,-1:1:256j]
r=np.hypot(x,y)
star=np.clip(np.exp(-r*5)*.75+1.6*np.exp(-r*r*68)+
    .88*np.exp(-np.abs(x)*25-np.abs(y)*3)+.84*np.exp(-np.abs(y)*33-np.abs(x)*4),0,1)*(1-r.clip(0,1)**2)
t=(x+1)/2
tail=np.exp(-((y-.18*np.sin(t*np.pi))/(.12+.24*t))**2)*t**1.8*np.clip((1-t)*10,0,1)
tiles=[]
for rgb in [(255,202,104),(192,228,255)]:
    for alpha in (star,tail):
        tile=np.full((256,256,4),[*rgb,255],dtype=np.uint8)
        tile[:,:,3]=np.round(alpha*255)
        tiles.append(tile)
atlas=Image.fromarray(np.hstack(tiles))
verts,faces,uv=[],[],[]
def quad(p,a,w,h,slot):
    start=len(verts)
    for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]:
        z=p+np.exp(1j*a)*complex(u*w,v*h)
        verts.append((z.real,z.imag,0))
        uv.append(((slot+.5+.49*u)/4,.5+.49*v))
    faces.extend([[start,start+1,start+2],[start,start+2,start+3]])
for i in range(112):
    a=2.399963*i+rng.uniform(-.08,.08)
    radius=rng.uniform(.16,.91)
    axis=np.exp(1j*a)
    slot=2 if i%16==0 else 0
    size=rng.uniform(.022,.049) if i%4 else rng.uniform(.055,.078)
    quad(radius*axis,-.18,size*.82,size,slot)
    if i%3==0:
        # Half the old 27% radial stroke, with the dim end toward the centre.
        half=.0675*radius
        quad((radius-half)*axis,a,half,.012,slot+1)
        quad((radius-2.25*half)*axis,-.18,.013,.017,slot)
mat=PBRMaterial(baseColorTexture=atlas,emissiveTexture=atlas,emissiveFactor=[1,1,1],
                metallicFactor=0.,roughnessFactor=1.,alphaMode='BLEND',doubleSided=True)
mesh=trimesh.Trimesh(verts,faces,process=False,visual=trimesh.visual.TextureVisuals(uv=uv,material=mat))
assert np.linalg.norm(mesh.vertices,axis=1).max()<1
mesh.export('app/src/main/assets/stardust.glb',include_normals=True)


# Gift reveal uses a warm-only atlas and a brighter central star.
for tile in tiles[2:]:
    tile[:,:,:3]=(255,228,159)
quad(0j,0,.4,.51,2)
quad(0j,.785,.17,.22,0)
mat=PBRMaterial(baseColorTexture=Image.fromarray(np.hstack(tiles)),emissiveTexture=Image.fromarray(np.hstack(tiles)),
                emissiveFactor=[1,1,1],metallicFactor=0.,roughnessFactor=1.,alphaMode='BLEND',doubleSided=True)
mesh=trimesh.Trimesh(verts,faces,process=False,visual=trimesh.visual.TextureVisuals(uv=uv,material=mat))
mesh.export('app/src/main/assets/giftDust.glb',include_normals=True)
