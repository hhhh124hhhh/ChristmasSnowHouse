"""Render the selected emulator take with original score, chimes and vertical titles."""
from pathlib import Path
import numpy as np, subprocess, wave
out=Path('release/ChristmasWhale')
out.mkdir(exist_ok=True)
ass=Path('scripts/orbit.ass').read_text(encoding='utf-8-sig').split('Dialogue:')[0]
ass=ass.replace('20,20,248','20,20,245').replace('30,30,254','30,30,315').replace('30,30,123','30,30,158').replace('YaHei,79','YaHei,82').replace('YaHei,51','YaHei,50')
def stamp(t):return '0:00:%05.2f'%t
def line(a,b,style,s):return f'Dialogue: 0,{stamp(a)},{stamp(b)},{style},,0,0,0,,{{\\fad(90,100)}}{s}\n'
ass+=line(0,22,'Small','PICO 模拟器实录   /   合成手势')
for a,b,title,note in [
(0,1.6,r'{\fs69\fsp1}今年圣诞，我在客厅养了条鲸鱼','它只吃星星'),
(1.6,4.35,'圣诞礼盒里藏着什么？','捏住两个金环，向外拉'),
(4.35,7.65,'一条会飞的鲸鱼','等它游到手边'),
(7.65,10.6,'喂它第一颗星','轻轻抬手，松开'),
(10.6,13.65,'再喂一颗呢？','鲸背上的小屋亮了'),
(13.65,17.35,'这次，双手一起','两颗星星，会变出什么？'),
(17.35,19.5,'发条机器人来了','还有一辆小火车'),
(19.5,22,'把圣诞村带回家','午夜玩具奇境')]:
    ass+=line(a,b,'Head',title)+line(a,b,'Note',note)
# A few soft flakes restricted to the whale shots, below the game HUD.
rng=np.random.default_rng(2412)
for start,end in [(0,1.6),(5.1,17.35),(19.5,22)]:
    for j in range(14):
        x=86+int((j+.5)*65+rng.uniform(-22,22))
        y=int(rng.uniform(620,1100))
        a=start+rng.uniform(0,.55)
        while a<end-.45:
            b=min(end,a+rng.uniform(3.9,6.1))
            r=int(rng.choice([3,4,5,6]))
            dx=int(rng.uniform(-14,14)*(b-a))
            dy=int(rng.uniform(32,58)*(b-a))
            shape=f'm {-r} 0 b {-r} {-r} {r} {-r} {r} 0 b {r} {r} {-r} {r} {-r} 0'
            tags=fr'\an7\move({x},{y},{x+dx},{y+dy})\fad(340,400)\bord0\shad0\blur{r*.65:.1f}\1c&HFFFFFF&\1a&H42&\p1'
            ass+=f'Dialogue: 0,{stamp(a)},{stamp(b)},Small,,0,0,0,,{{{tags}}}{shape}\n'
            a=b+rng.uniform(.15,.85)
            y=int(rng.uniform(618,865))
Path('logs/christmas.ass').write_text(ass,encoding='utf8')
sr=48000
clock=np.arange(sr*22)/sr
audio=np.zeros((len(clock),2))
duck=np.zeros_like(clock)
def bell(at,n,amp,pan=0,decay=3.6):
    i=round(sr*at)
    buf=audio[i:i+2*sr]
    t=np.arange(len(buf))/sr
    phase=t*2*np.pi*440*2**((n-69)/12)
    bell=(np.sin(phase)+.29*np.sin(2.005*phase)*np.exp(-5*t)+
          .12*np.sin(3.98*phase)*np.exp(-14*t)+.068*np.sin(5.37*phase)*np.exp(-28*t))
    sig=amp*(1-np.exp(-630*t))*np.exp(-decay*t)*bell
    buf+=sig[:,None]*np.sqrt([1-pan,1+pan])
    for lag,gain in [(.079,.105),(.171,.065),(.262,.042)]:
        j=i+round(sr*lag)
        audio[j:j+len(sig)]+=sig[:len(audio)-j,None]*gain*np.sqrt([1+pan,1-pan])
def cue(at,notes,amp,step=.075,pan=0,depth=3.3):
    global duck
    for k,n in enumerate(notes):
        bell(at+step*k,n,amp*(1-.075*k),pan+.10*(-1)**k)
    dt=clock-at
    ramp=np.clip((dt+.075)/.075,0,1)*np.clip((.72+.05*len(notes)-dt)/.55,0,1)
    duck=np.maximum(duck,depth*ramp*ramp*(3-2*ramp))
cue(.03,[81,88],.14,depth=1)
cue(2.55,[88,93],.19,.105,-.24)
cue(3.15,[85,88],.16,.095,.28)
cue(4.04,[73,81,85,88,93],.215,.058,depth=4)
cue(9.33,[88,81],.235,.145)
cue(12.32,[93,85],.25,.16,depth=4)
bell(12.72,88,.115,.26)
cue(15.32,[81,88],.19,.095,-.32)
cue(15.49,[85,93],.20,.10,.32)
cue(18.02,[76,81,85],.14,depth=1.8)
cue(19.62,[69,76,81],.125,depth=1.5)
# Each shake excites a small cluster of bells with staggered inharmonic resonances.
def sleigh(at,pattern):
    rng=np.random.default_rng(int(at*1000))
    layer=np.zeros_like(audio)
    for delay,strength in pattern:
        for pitch in [1160,1480,1740,2110,2590,3070,3520]:
            pan=rng.uniform(-.56,.56)
            for tap,gain in [(0,1),(.043,.52),(.094,.22)]:
                i=int((at+delay+tap+rng.uniform(0,.042))*sr)
                buf=layer[i:i+int(.46*sr)]
                u=np.arange(len(buf))/sr
                w=2*np.pi*u*pitch*rng.uniform(.985,1.015)
                sound=sum(g*np.sin(w*f+rng.uniform(0,6.28))*np.exp(-u*d)
                          for f,g,d in [(1,.84,12),(1.47,.75,18),(2.09,.43,26),(2.65,.24,36)])
                sound+=rng.normal(size=len(u))*.14*np.exp(-u*180)
                buf+=((1-np.exp(-1200*u))*sound*gain*strength)[:,None]*np.sqrt([1-pan,1+pan])
    audio[:]+=.245*layer/np.max(abs(layer))
sleigh(3.12,[(0,.8),(.21,.5),(.47,1),(.72,.55),(.95,.88)])
sleigh(12.32,[(0,1),(.19,.55),(.43,.87)])
sleigh(19.53,[(0,.92),(.21,.51),(.46,1),(.74,.44),(.96,.86),(1.17,.4)])
music=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i','app/src/main/res/raw/stardust.ogg',
    '-t','22','-f','f32le','-ac','2','-ar',str(sr),'-']),dtype='<f4').reshape(-1,2)
mix=audio+music*.7*10**(-duck[:,None]/20)
print('Peak',abs(mix).max())
with wave.open('logs/christmas-mix.wav','wb') as f:
    f.setparams((2,2,sr,0,'NONE',''))
    f.writeframes((mix*min(1,.92/abs(mix).max())*32767).astype('<i2').tobytes())

# Feather the edges of the square viewport without cropping the in-game score.
graph="""[0:v]fps=30,split=4[a][b][c][d];
[a]trim=start=12.3:end=13.9,setpts=PTS-STARTPTS[hook];
[b]trim=start=1.6:end=17.35,setpts=PTS-STARTPTS[play];
[c]trim=start=18.8:end=20.95,setpts=PTS-STARTPTS[bot];
[d]trim=start=24.25:end=26.75,setpts=PTS-STARTPTS[end];
[hook][play][bot][end]concat=n=4:v=1:a=0,fps=30,scale=1080:1080,setsar=1,eq=saturation=1.07:gamma=1.04,split=2[fg][source];
[source]scale=144:144,boxblur=16:2,scale=1920:1920,crop=1080:1920,eq=brightness=-.15:saturation=.8[back];
nullsrc=size=1080x1080:rate=30:duration=22,format=gray,geq=lum='255*clip(min(Y,H-Y)/68,0,1)'[mask];
[fg][mask]alphamerge[view];
[back][view]overlay=x=0:y=410:shortest=1,subtitles=logs/christmas.ass,fade=t=out:st=21.6:d=0.4,format=yuv420p[v];

[1:a]alimiter=limit=0.90:level=0:latency=1,afade=t=out:st=20.8:d=1.2[audio]"""
movie=out/'StarWhale-Christmas-XHS.mp4'
subprocess.run(['ffmpeg','-loglevel','error','-y','-i','logs/gold-take.mp4','-i','logs/christmas-mix.wav','-filter_complex_threads','4','-filter_complex',graph,'-map','[v]','-map','[audio]','-c:v','libx264','-threads','6','-preset','veryfast','-crf','16','-c:a','aac','-b:a','192k','-movflags','+faststart',movie],check=True)
subprocess.run(['ffmpeg','-loglevel','error','-y','-ss','1.04','-i',movie,'-frames:v','1','-q:v','2',out/'Cover.jpg'],check=True)

