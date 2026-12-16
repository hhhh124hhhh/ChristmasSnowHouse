"""Procedural models and interaction sounds for the music box."""
from pathlib import Path
import numpy as np, trimesh as tr, wave
from PIL import Image
from scipy.signal import butter,sosfilt
from skimage.measure import marching_cubes
root=Path(__file__).resolve().parents[1]/'app/src/main'
# The baked village halos occlude the curtain even where their alpha is zero.
# Preserve all opaque geometry, textures and transforms in the original GLB.
import struct, json
data=(root/'assets/village.glb').read_bytes()
end=20+struct.unpack_from('<I',data,12)[0]
scene=json.loads(data[20:end])
for mesh in scene['meshes']:
    mesh['primitives']=[part for part in mesh['primitives']
        if scene['materials'][part['material']].get('name')!='bloom']
header=json.dumps(scene,separators=(',',':')).encode()
header+=b' '*(-len(header)%4)
tail=data[end:]
(root/'assets/villageClear.glb').write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(header)+len(tail),len(header),b'JSON')+header+tail)
rng=np.random.default_rng(2026)
def mat(m,c,em=.35,metal=.2):
    m.visual=tr.visual.TextureVisuals(material=tr.visual.material.PBRMaterial(
        baseColorFactor=[*c,255],emissiveFactor=np.array(c)/255*em,metallicFactor=metal,roughnessFactor=.29))
    return m
def save(name,parts):
    tr.Scene(parts).export(root/'assets'/(name+'.glb'))
def move(m,p):
    return m.apply_translation(p)
def ring(r,w,y):
    m=tr.creation.torus(r,w,major_sections=48,minor_sections=8)
    m.apply_transform(tr.transformations.rotation_matrix(np.pi/2,[1,0,0]))
    return move(m,[0,y,0])
gold=(255,184,67)
orb=mat(tr.creation.icosphere(4), (15,89,113),.37,.67)
trim=[ring(np.sqrt(1-y*y),w,y) for y,w in [(-.76,.025),(.76,.025),(.68,.012),(-.68,.012)]]
trim+=[move(tr.creation.cylinder(.19,.19).apply_transform(tr.transformations.rotation_matrix(np.pi/2,[1,0,0])),[0,1.05,0]),move(tr.creation.torus(.13,.025),[0,1.26,0])]
for a in np.arange(12)*np.pi/6:
    for b in range(3):
        m=tr.creation.icosphere(1)
        m.apply_scale([.038,.36 if b==0 else .28,.035])
        m.apply_transform(tr.transformations.rotation_matrix(b*np.pi/3,[0,0,1]))
        move(m,[0,0,1])
        m.apply_transform(tr.transformations.rotation_matrix(a,[0,1,0]))
        trim.append(m)
    for s in [-1,1]:
        trim.append(move(tr.creation.icosphere(1,.041),[.87*np.sin(a),s*.5,.87*np.cos(a)]))
save('wishOrb',[orb,mat(tr.util.concatenate(trim),gold,.87,.78)])
# Flowing light curtains wrap the player and converge overhead.
v=[];uv=[];f=[]
for i,a in enumerate(np.linspace(0,2*np.pi,161)):
    h=1.04+.24*np.sin(5*a)+.12*np.sin(9*a)
    for j in range(9):
        u=j/8
        r=(2.65+.28*np.cos(a*4))*(1-.86*u)
        v.append([r*np.sin(a),h+1.65*u,r*np.cos(a)])
        uv.append([i/160,u])
        q=len(v)-1
        if j*i:f.extend([(q-10,q-1,q),(q-10,q,q-9)])
m=tr.Trimesh(v,f,process=False)
y,x=np.mgrid[0:1:256j,0:1:1536j]
t=x*2*np.pi
rays=.62+.18*np.cos(t*127)+.11*np.cos(t*254)+.09*np.sin(t*68)
w=y+.05*np.sin(15*t)+.035*np.sin(31*t)
a=np.exp(-((w-.74)/.24)**2)*rays*np.sin(np.pi*y)**.6
# Feather the vertical rim and the seam of the wraparound texture.
def feather(d):
    v=np.clip(d,0,1)
    return v*v*(3-2*v)
a*=feather(np.minimum(x,1-x)/.045)*feather(np.minimum(y,1-y)/.24)
rgb=np.stack([92+72*np.sin(t*6+5*y),181+68*np.sin(5*t+2*y),220+33*np.cos(t*8)],axis=2)
im=Image.fromarray(np.dstack([rgb,a*232]).astype('uint8'))
m.visual=tr.visual.TextureVisuals(uv=uv,material=tr.visual.material.PBRMaterial(baseColorTexture=im,emissiveTexture=im,emissiveFactor=[.85,.98,1.],alphaMode='BLEND',doubleSided=True,metallicFactor=0.))
save('curtain',[m])
# Emulator-only hand proxies follow the actual tracked pinch pose.
for side in [-1,1]:
 for pinch in [0,1]:
    X,Y,Z=np.mgrid[-52:96:2,-202:22:2,-24:108:2].astype('f')
    field=np.full_like(X,99.)
    def segment(p,q,r,b):
        global field
        d=np.subtract(q,p)
        u=np.clip(((X-p[0])*d[0]+(Y-p[1])*d[1]+(Z-p[2])*d[2])/np.dot(d,d),0,1)
        val=np.sqrt((X-p[0]-u*d[0])**2+(Y-p[1]-u*d[1])**2+(Z-p[2]-u*d[2])**2)-r-u*(b-r)
        field=np.minimum(field,val)-np.maximum(4-abs(field-val),0)**2/16
    def finger(coords):
        for p,q in zip(coords,coords[1:]):segment(p[:3],q[:3],p[3],q[3])
    for i in range(4):
        k=20*i
        finger([(27+i*8,-144,68,16),(8+k,-94-i*4,43,13),(7+k,-68-i*4,39,11)])
        if i==0:finger([(7,-68,39,10),(1,-34,31,9),(0,-10,16,8),(0,0,3,7.5)])
        else:finger([(7+k,-68-i*4,39,10),(8+k,-40-i*5,24,9),(9+k,-45-i*5,4,8),(7+k,-63-i*5,-3,7)])
    finger([(13,-123,52,17),(-11,-84,35,14),(-23,-47,24,11),(-10 if pinch else -36,-12 if pinch else -28,6,9)])
    v,f,_,_=marching_cubes(field,0,spacing=(2,2,2))
    v+=np.array([-52,-202,-24])
    v[:,0]*=side
    hand=tr.Trimesh(v*.001,f)
    hand.fix_normals()
    tr.smoothing.filter_taubin(hand,iterations=4)
    sleeve=tr.creation.cylinder(.031,.32,32)
    sleeve.apply_transform(tr.geometry.align_vectors([0,0,1],[side*.25,-1,.60]))
    move(sleeve,[side*.081,-.303,.161])
    cuff=tr.creation.icosphere(2)
    cuff.apply_scale([.047,.035,.045])
    move(cuff,[side*.039,-.155,.073])
    save(('left' if side<0 else 'right')+('Pinch' if pinch else 'Touch'),[mat(hand,(237,165,126),.38,0.),mat(cuff,(255,231,190),.44),mat(sleeve,(133,16,22),.26)])
sr=24000
def write(name,s):
    with wave.open(str(root/'res/raw'/(name+'.wav')),'wb') as out:
        out.setparams((1,2,sr,0,'NONE',''))
        out.writeframes((s/max(abs(s)) * 23500).astype('<i2').tobytes())
def clock(d):return np.arange(int(d*sr))/sr
t=clock(5)
s=sosfilt(butter(3,440,fs=sr,output='sos'),rng.normal(size=len(t)))*.34
for k in range(74):
    u=clock(.09); i=rng.integers(len(s)-len(u))
    s[i:i+len(u)]+=rng.random()**2*np.exp(-u*125)*rng.normal(size=len(u))
write('hearth',s*np.minimum(1,t*8)*np.minimum(1,(5-t)*2))
u=clock(5);ph=2*np.pi*np.cumsum(163+77*np.sin(u*1.22)+19*np.sin(3.5*u)+4*np.sin(13*u))/sr
s=(np.sin(ph)+.36*np.sin(2*ph)+.16*np.sin(3.02*ph))*np.sin(np.pi*u/5)**1.4
write('whalesong',s+.37*np.roll(s,7400)+.18*np.roll(s,15000))
for name,seq,step in [('carousel',[79,83,86,91,90,86,83,79,81,84,88,93,91,88,84,81],.265),('wishbell',[76,79,83,86,91,95],.117)]:
    s=np.zeros(len(clock(len(seq)*step+2)))
    for i,n in enumerate(seq):
        u=clock(2);j=int(i*step*sr); p=2*np.pi*u*440*2**((n-69)/12)
        s[j:j+len(u)]+=(np.sin(p)+.34*np.sin(2.004*p)+.13*np.sin(4.02*p))*np.exp(-3*u)*(1-np.exp(-800*u))
    write(name,s)

parts=[]
for i in range(6):
    for sign in [-1,1]:
        bar=tr.creation.box([.066,.41,.032])
        bar.apply_transform(tr.transformations.rotation_matrix(sign*.76,[0,0,1]))
        move(bar,[sign*.139,.655,0])
        parts.append(bar)
    parts.append(move(tr.creation.box([.076,1,.045]),[0,.5,0]))
    for m in parts[-3:]:m.apply_transform(tr.transformations.rotation_matrix(i*np.pi/3,[0,0,1]))
save('crystal',[mat(tr.util.concatenate(parts),(199,246,255),.92)])

