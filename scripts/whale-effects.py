"""Bake a translucent steam sprite and the game's two-note train whistle."""
from pathlib import Path
import io, json, struct, wave
import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[1] / 'app/src/main'
y,x = np.mgrid[-1:1:128j,-1:1:128j]
alpha = np.zeros_like(x)
for cx,cy,w in [(-.26,.06,.32),(.23,.12,.34),(.05,-.25,.34),(0,0,.52)]:
    alpha += np.exp(-((x-cx)**2+(y-cy)**2)/w**2)
rgba = np.empty((*x.shape,4),np.uint8)
rgba[:,:,:3] = (221,232,251)
rgba[:,:,3] = 255*(1-np.exp(-.39*alpha))*np.maximum(0,1-x*x-y*y)
png = io.BytesIO()
Image.fromarray(rgba).save(png,format='PNG')
corners = [(-1,-1),(1,1),(1,-1),(-1,-1),(-1,1),(1,1)]
parts = [np.array(a,'<f4').tobytes() for a in (
    [(i,0,j) for i,j in corners],[(0,1,0)]*6,
    [((i+1)/2,(j+1)/2) for i,j in corners])] + [png.getvalue()]
views = []
buf = b''
for part in parts:
    views.append(dict(buffer=0,byteOffset=len(buf),byteLength=len(part)))
    buf += part + bytes(-len(part)%4)
acc = [dict(bufferView=i,componentType=5126,count=6,type=t)
       for i,t in enumerate(['VEC3','VEC3','VEC2'])]
acc[0].update(min=[-1,0,-1],max=[1,0,1])
g = dict(asset=dict(version='2.0'),scene=0,scenes=[dict(nodes=[0])],nodes=[dict(mesh=0)],
    meshes=[dict(primitives=[dict(attributes=dict(POSITION=0,NORMAL=1,TEXCOORD_0=2),material=0)])],
    materials=[dict(alphaMode='BLEND',doubleSided=True,emissiveFactor=[.68,.73,.8],
        emissiveTexture=dict(index=0),pbrMetallicRoughness=dict(baseColorTexture=dict(index=0),metallicFactor=0))],
    textures=[dict(source=0)],images=[dict(bufferView=3,mimeType='image/png')],
    accessors=acc,bufferViews=views,buffers=[dict(byteLength=len(buf))])
doc=json.dumps(g).encode()
doc+=b' '*(-len(doc)%4)
(root/'assets/vapor.glb').write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(doc)+len(buf),len(doc),b'JSON')+
    doc+struct.pack('<I4s',len(buf),b'BIN\0')+buf)

rate=22050
audio=np.zeros(rate)
for start,duration in [(0,.29),(.37,.57)]:
    u=np.arange(int(duration*rate))/rate
    env=np.minimum(1,u/.045)*np.minimum(1,(duration-u)/.105)
    pitch=1-.09*np.exp(-u*37)+.005*np.sin(34*u)-.055*(1-env)
    phase=2*np.pi*np.cumsum(pitch)/rate
    tone=sum(gain*np.sin(freq*phase) for freq,gain in [(621,1),(782,.68),(934,.48),(1242,.19)])
    i=round(start*rate)
    audio[i:i+len(u)]=env*tone*.24
with wave.open(str(root/'res/raw/train_whistle.wav'),'wb') as f:
    f.setparams((1,2,rate,0,'NONE',''))
    f.writeframes((audio*32767).astype('<i2').tobytes())
