"""Cut a 30 s music-box take. Reproject the same PICO room into the margins."""
from pathlib import Path
import sys,subprocess as sp,wave
import numpy as np
take=sys.argv[1]
out=Path(sys.argv[2] if len(sys.argv)>2 else 'release/MusicBox2026')
out.mkdir(exist_ok=True)
log=Path('logs/'+take+'.log').read_text('utf8')
def timestamp(word):
    line=next(l for l in log.splitlines() if word in l)
    h,m,s=map(float,line.split()[1].split(':'))
    return 3600*h+60*m+s
origin=timestamp('Ribbon pulled')-2.12
def event(word):return timestamp('MusicBox '+word)-origin
fire,train,whale=[event('touch '+str(i)) for i in range(3)]
sky=event('finale')
wish=event('wish')
print(fire,train,whale,sky,wish,flush=True)
sr=48000
clock=np.arange(30*sr)/sr
mix=np.zeros((len(clock),2))
def add(name,at,gain,pan=0):
    src=next(Path('app/src/main/res/raw').glob(name+'.*'))
    x=np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',str(src),'-ar',str(sr),'-ac','2','-f','f32le','-']),'<f4').reshape(-1,2)
    i=int(sr*at)
    buf=mix[i:i+len(x)]
    buf+=x[:len(buf)]*gain*np.sqrt([1-pan,1+pan])
add('stardust',0,.56)
for e in [fire,train,whale,wish]:
    mix*=1-.35*(np.clip((clock-e+.25)/.25,0,1)*np.clip((e+4-clock)/1.7,0,1))[:,None]
add('wishbell',2.08,.46)
add('hearth',fire,.73,-.32)
add('train_whistle',train,.62,.33)
add('carousel',train+.27,.56,.1)
add('whalesong',whale,.51,-.19)
add('wishbell',sky+.22,.38)
add('wishbell',wish,.70)
# Sparkling accents cross the stereo field with the sleigh.
for i in range(36):
    at=sky+.6+i*.105
    u=np.arange(int(.59*sr))/sr
    p=2*np.pi*u*[1174,1479,1760,2217,2349][(i*7)%5]
    y=(np.sin(p)+.26*np.sin(p*2.41)+.15*np.sin(p*3.17))*np.exp(-10*u)*(1-np.exp(-500*u))
    pan=i/22-.82
    mix[round(sr*at):round(sr*at)+len(y)]+=.037*y[:,None]*np.sqrt([1-pan,1+pan])
mix*=np.clip((30-clock)/.67,0,1)[:,None]*np.clip(clock/.13,0,1)[:,None]
with wave.open('logs/boxmix.wav','wb') as f:
    f.setparams((2,2,sr,0,'NONE',''))
    f.writeframes((mix/np.max(abs(mix))*30400).astype('<i2').tobytes())

def render(vertical):
    w,h=(1080,1920) if vertical else (1920,1080)
    dim=1232 if vertical else 1080
    ratio=np.rad2deg(2*np.arctan(np.tan(np.deg2rad(40))*np.array([w,h])/dim))
    prefix='logs/mb'+('v' if vertical else 'h')
    def still(args,path):
        sp.run(['ffmpeg','-v','error','-y']+args+['-frames:v','1',path],check=True)
    still(['-i','release/Toyverse/Room.png','-vf',f'v360=e:flat:w={w}:h={h}:h_fov={ratio[0]}:v_fov={ratio[1]},gblur=sigma=2'],prefix+'room.png')
    coord='Y' if vertical else 'X'
    fade=154 if vertical else 182
    edge=f'0.5-0.5*cos(PI*clip(({dim//2}-abs({coord}-960))/{fade},0,1))'
    still(['-f','lavfi','-i',f"nullsrc=s={w}x{h},format=gray,geq=lum='255*({edge})'"],prefix+'mask.png')
    # Use the luminous top edge of the actual aurora to light the ceiling.
    if vertical:
        frame=f"scale={dim}:{dim},crop=1080:{dim},pad=1080:1920:0:(oh-ih)/2"
        glow=f"""[0:v]fps=30,crop=1080:98:0:2,scale={dim}:672,crop=1080:672,vflip,gblur=sigma=21,format=rgba,
        colorchannelmixer=aa=0.75,fade=in:st={sky:.3f}:d=1.3:alpha=1[light];
        [1:v][light]overlay=0:-130[room];"""
    else:
        frame=f"scale={dim}:{dim},crop={dim}:1080,pad=1920:1080:(ow-iw)/2:0"
        glow="[1:v]null[room];"
    graph=glow+f"""[room]setsar=1,format=gbrp[bg];
    [0:v]fps=30,{frame},setsar=1,format=gbrp[cam];
    [2:v]format=gbrp[mask];
    [bg][cam][mask]maskedmerge,format=yuv420p,eq=saturation=1.10:gamma=1.046:contrast=1.027,
    vignette=angle=PI/6:eval=init,fade=in:d=0.16,fade=out:st=29.72:d=0.28[v]"""
    dest=out/('鲸夜许愿-小红书.mp4' if vertical else '鲸夜许愿-B站.mp4')
    sp.run(['ffmpeg','-y','-v','error','-i','logs/'+take+'.mp4',
        '-framerate','30','-loop','1','-i',prefix+'room.png','-framerate','30','-loop','1','-i',prefix+'mask.png',
        '-i','logs/boxmix.wav','-filter_complex_threads','5','-filter_complex',graph,
        '-map','[v]','-map','3:a','-t','30','-c:v','libx264','-preset','veryfast','-crf','15','-threads','6','-c:a','aac','-b:a','256k',
        '-metadata','comment=PICO Emulator 6.3 / simulated hands / remixed game audio','-movflags','+faststart',dest],check=True)
    still(['-ss','20.48','-i',str(dest),'-vf','scale=560:-2'],prefix+'check.jpg')
for vertical in [True,False]:render(vertical)

