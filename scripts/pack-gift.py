"""Pack mobile PBR textures into the Blender export, preserving MikkTSpace tangents."""
import struct,json,cv2
import numpy as np
from pathlib import Path
raw=Path('logs/gift-low.glb').read_bytes()
n=struct.unpack_from('<I',raw,12)[0]
g=json.loads(raw[20:20+n])
views=g['bufferViews']
data=bytearray(raw[28+n:28+n+views[5]['byteOffset']])
assert [im['bufferView'] for im in g['images']]==[5,6] and len(views)==7
del views[5:]
def pack(im,fmt='.png'):
    buf=cv2.imencode(fmt,im,[cv2.IMWRITE_JPEG_QUALITY,94] if fmt=='.jpg' else [])[1].tobytes()
    views.append(dict(buffer=0,byteLength=len(buf),byteOffset=len(data)))
    data.extend(buf+bytes(-len(buf)%4))
color=cv2.imread('logs/EMIT.png')
# Separate wine velvet from warm gold, soften the brighter champagne fabric.
b,y,r=cv2.split(color.astype(np.float32))
gold=np.clip((y-b+2)/9,0,1)
satin=np.clip((y-120)/65,0,1)
metal=gold*(.94-.69*satin)
rough=.83-gold*(.58-.15*satin)
mr=cv2.merge([metal,rough,np.ones_like(y)])
color[:,:,2]=np.clip(r*(1+.23*(1-gold)),0,255)
pack(cv2.imread('logs/NORMAL.png'))
pack(color,'.jpg')
pack(cv2.resize((mr*255).astype('uint8'),(1024,1024),interpolation=cv2.INTER_AREA))
g['images'][1]['mimeType']='image/jpeg'
g['images'].append(dict(bufferView=7,mimeType='image/png'))
g['textures'].append(dict(source=2))
mat=g['materials'][0]
mat['pbrMetallicRoughness'].update(metallicFactor=1,roughnessFactor=1,metallicRoughnessTexture=dict(index=2))
g['buffers'][0]['byteLength']=len(data)
j=json.dumps(g,separators=(',',':')).encode()
j+=b' '*(-len(j)%4)
Path('app/src/main/assets/heroGift.glb').write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(j)+len(data),len(j),b'JSON')+j+struct.pack('<I4s',len(data),b'BIN\0')+data)
