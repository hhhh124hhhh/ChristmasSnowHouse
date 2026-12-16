"""Generate the native reflection probe and bake the snow contact field."""
import struct
import zlib
import numpy as np


def probe(path):
    # KTX1 RGB11F/11F/10F. Keep diffuse irradiance dim, with bright narrow
    # window reflections. The six mip levels broaden the lobes with roughness.
    sh = b'sh\0' + b'0.09 0.075 0.064\n' + b'0 0 0\n'*8 + b'\0'
    meta = struct.pack('<I',len(sh)) + sh + bytes(-len(sh)%4)
    buf = bytearray(b'\xabKTX 11\xbb\r\n\x1a\n')
    buf += struct.pack('<13I',0x04030201,0x8c3a,1,6407,0x8c3a,0x8c3a,
                       256,256,0,0,6,6,len(meta)) + meta
    def pack(channel,shift):
        return channel.astype('<f2').view('<u2').astype('<u4') >> shift
    for level in range(6):
        n = 256 >> level
        buf += struct.pack('<I',n*n*4)
        u,v = np.meshgrid((np.arange(n)+.5)*2/n-1,(np.arange(n)+.5)*2/n-1)
        one = np.ones_like(u)
        for face in [(one,-v,-u),(-one,-v,u),(u,one,v),(u,-one,-v),(u,-v,one),(-u,-v,-one)]:
            x,y,z = np.stack(face)/np.sqrt(1+u*u+v*v)
            sky = np.clip(.5+1.4*y,0,1)[...,None]
            rgb = (1-sky)*[.11,.051,.022]+sky*[.052,.084,.14]
            for axis,width,height,color in [
                ((-.62,.54,.58),.16,.46,[15,11,6]),
                ((.85,.28,-.45),.09,.55,[5,6,8]),
                ((.25,.94,.22),.48,.15,[8,6.1,3.9]),
                ((-.2,-.13,-1),.54,.045,[6,3.4,1.4])]:
                a,b,c = np.array(axis)/np.linalg.norm(axis)
                horizontal = (x*c-z*a)/np.hypot(c,a)
                distance = 2*np.maximum(0,1-(a*x+b*y+c*z))
                blur = (level/5)**4*.42
                w,h = width**2+blur,height**2+blur
                lobe = np.exp(-.5*(horizontal**2/w+np.maximum(0,distance-horizontal**2)/h))
                rgb += lobe[...,None]*color*(width*height/np.sqrt(w*h))
            buf += (pack(rgb[:,:,0],4) | pack(rgb[:,:,1],4)<<11 | pack(rgb[:,:,2],5)<<22).tobytes()
    if not path.exists() or path.read_bytes()!=buf:
        path.write_bytes(buf)


def append_view(scene,data,block):
    data.extend(bytes(-len(data)%4))
    scene['bufferViews'].append(dict(buffer=0,byteOffset=len(data),byteLength=len(block)))
    data.extend(block)
    return len(scene['bufferViews'])-1


def finish(scene,data):
    data.extend(bytes(-len(data)%4))
    scene['buffers'][0]['byteLength']=len(data)
    return struct.pack('<I4s',len(data),b'BIN\0')+data


def snow_field(scene,tail):
    """Bake diffuse occlusion from sphere proxies and the cabin's warm colour bleed."""
    mesh=scene['meshes'][0]
    if scene['materials'][-1].get('name')=='Snow':
        return tail
    data=bytearray(tail[8:])
    # The first 34 ellipsoids in orrery.cjs are the bank. Keep foliage and lights separate.
    count=34*16*8*6
    src=mesh['primitives'][0]['attributes']
    bank={}
    for key,index in src.items():
        a=scene['accessors'][index]
        assert a['count']==29640 and scene['bufferViews'][a['bufferView']]['byteStride']==32
        bank[key]=len(scene['accessors'])
        scene['accessors'].append(dict(a,count=count))
        a['count']-=count
        a['byteOffset']=a.get('byteOffset',0)+32*count
    start=scene['bufferViews'][scene['accessors'][bank['POSITION']]['bufferView']]['byteOffset']
    vertices=np.ndarray((count,8),'<f4',data,start)
    x,y,z=vertices[:,:3].T
    vertices[:,6]=(x+.40)/.70
    vertices[:,7]=(.044-.285*x-y+.015)/.15
    del vertices,x,y,z
    x,depth=np.meshgrid((np.arange(256)+.5)*.70/256-.40,(np.arange(64)+.5)*.15/64-.015)
    ao=np.ones_like(x)
    for cx,r in [(-.214,.081),(-.055,.056),(.125,.038)]:
        ao*=1-.64*(r*r/((x-cx)**2+(r+np.maximum(depth,0))**2))**1.5
    warmth=(.99*np.exp(-((x+.214)/.097)**2)+.69*np.exp(-((x+.055)/.078)**2))
    warmth*=np.exp(-((depth-.017)/.05)**2)
    frost=np.clip((depth-.015)/.085,0,1)[...,None]
    tint=(1-frost)*[.83,.89,1]+frost*[.32,.46,.67]
    tint=tint*(1-warmth[...,None])+warmth[...,None]*[1,.52,.145]
    def texture(values):
        def chunk(tag,b):
            return struct.pack('>I',len(b))+tag+b+struct.pack('>I',zlib.crc32(tag+b))
        raw=b''.join(b'\0'+row.tobytes() for row in np.uint8(np.clip(values*255,0,255)))
        png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',256,64,8,2,0,0,0))
        png+=chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b'')
        scene['textures'].append(dict(source=len(scene['images']),sampler=0))
        scene['images'].append(dict(bufferView=append_view(scene,data,png),mimeType='image/png'))
        return dict(index=len(scene['textures'])-1)
    color=texture((tint*(.45+.55*ao[...,None]))**(1/2.2))
    mesh['primitives'].append(dict(attributes=bank,material=len(scene['materials']),mode=4))
    scene['materials'].append(dict(name='Snow',doubleSided=True,
        pbrMetallicRoughness=dict(baseColorTexture=color,metallicFactor=0,roughnessFactor=.96),
        emissiveFactor=[.54,.46,.39],emissiveTexture=color,
        occlusionTexture=texture(np.repeat(ao[...,None],3,axis=2))))
    return finish(scene,data)


def robot_normals(scene,tail):
    # All nine parts share a vertex stream, but each has its own index range.
    primitives = [m['primitives'][0] for m in scene['meshes']]
    if 'NORMAL' in primitives[0]['attributes']:
        return tail
    data=bytearray(tail[8:])
    def read(i,channels,dtype):
        a=scene['accessors'][i]
        v=scene['bufferViews'][a['bufferView']]
        return np.ndarray((a['count'],channels),dtype,data,v.get('byteOffset',0)+a.get('byteOffset',0),
                          (v.get('byteStride',4*channels),4)).copy()
    pos=read(0,3,'<f4')
    normals=np.zeros_like(pos)
    for p in primitives:
        assert p['attributes']['POSITION']==0
        ids=read(p['indices'],1,'<u4').reshape(-1,3)
        a,b,c=pos[ids].transpose(1,0,2)
        cross=np.cross(b-a,c-a)
        for i in ids.T:
            np.add.at(normals,i,cross)
    lengths=np.linalg.norm(normals,axis=1)
    normals[lengths<1e-12]=[0,1,0]
    normals/=np.linalg.norm(normals,axis=1)[:,None]
    for p in primitives:
        p['attributes']['NORMAL']=len(scene['accessors'])
    scene['accessors'].append(dict(bufferView=append_view(scene,data,normals.tobytes()),
                                   type='VEC3',componentType=5126,count=len(pos)))
    return finish(scene,data)
