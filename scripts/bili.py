"""One uncut simulator round. Times refer to logs/bili-dock.mp4."""
from pathlib import Path
import math,subprocess,wave
import numpy as np
from PIL import Image,ImageDraw,ImageFont
out=Path('release/Bilibili')
out.mkdir(exist_ok=True)
source='logs/bili-dock.mp4'
gold='#f5ce87'
cream='#fff4d9'
soft='#b0c4d4'
def font(size,face='msyh'):
    return ImageFont.truetype('C:/Windows/Fonts/'+face+('.ttc' if face.startswith('msyh') else '.ttf'),size)
def label(d,x,y,title,size,color=cream,face='msyh'):
    d.text((x,y),title,font=font(size,face),fill=color,anchor='mm')
def star(d,x,y,r,c):
    d.polygon([(x+math.cos(a*math.pi/4)*r*(.2 if a%2 else 1),y+math.sin(a*math.pi/4)*r*(.2 if a%2 else 1)) for a in range(8)],fill=c)
rng=np.random.default_rng(24)
y,x=np.mgrid[:1080,:1920]
light=np.exp(-((y-440)**2+(np.minimum(x,1920-x)-400)**2)/180000)
base=Image.fromarray(np.clip([6,14,28]+light[:,:,None]*[17,28,39]+rng.normal(0,1.45,light.shape)[:,:,None],0,255).astype('uint8'))
d=ImageDraw.Draw(base)
for side in [0,1500]:
    for j in range(240):
        x,y=rng.integers([side,0],[side+420,1080])
        star(d,x,y,rng.choice([1,1,1,2,3]),rng.choice(['#445872','#617488','#967d53']))
    x=side+210
    for y in [-164,1244]:
        for r in [295,310,347]:
            d.ellipse((x-r,y-r,x+r,y+r),outline='#786044')
        for i in range(120):
            a=i*math.pi/60
            d.line([(x+r*math.sin(a),y+r*math.cos(a)) for r in (310,330 if i%5==0 else 319)],fill='#9e8056')
        star(d,x,183 if y<0 else 897,12,gold)
for x in (413,1506):d.line((x,0,x,1080),fill='#b18a57')
label(d,210,283,'MIDNIGHT  WHALE',23,gold,'georgia')
label(d,210,365,'鲸夜平安',75,cream,'STKAITI')
for a,b in [(75,188),(232,345)]:d.line((a,457,b,457),fill='#a58457')
star(d,210,457,13,gold)
label(d,210,812,'PICO 模拟器  ·  合成手势',23,soft)
label(d,1710,278,'一局全程',39,cream,'msyhbd')
label(d,1710,343,'45 秒   /   3 波投喂',25,gold)
stages=['拆开礼盒','第一波','第二波','第三波','本局结算']
shots=[
 (0,0,'圣诞礼盒','双手捏住金环','向两侧拉开'),
 (4.25,0,'星鲸现身','它只吃星星','试着喂它一颗'),
 (7.1,1,'摘一颗星','捏住金星往上抬','松手，送到鲸鱼嘴边'),
 (10,1,'鲸背上的家','松林和驯鹿出现了','再来一颗，点亮雪屋'),
 (12.65,1,'双星连击','双手各捏一颗星','同时松手'),
 (15.05,1,'发条伙伴','看左下角的金光','机器人来迎接列车了'),
 (22.3,2,'飞天雪橇','抬头看右上方','雪橇飞过来了'),
 (27.5,2,'接住节奏','两次命中间隔不到','4 秒就能接上连击'),
 (33.1,2,'绕场一周','鲸鱼游出视野时','也能继续投喂'),
 (37.3,3,'最后一波','金星起伏更快了','试试左右手交替'),
 (43.8,3,'冲刺时刻','连击倍率最高 5 倍','双星还有额外加分'),
 (49,3,'最后两颗','双手一起松开','等它游回来'),
 (52.6,4,'11,750 分','成功投喂 19 颗星','圣诞村亮起来了')]
timeline=['ffconcat version 1.0']
for i,(t,k,title,a,b) in enumerate(shots):
    panel=base.copy()
    d=ImageDraw.Draw(panel)
    label(d,210,550,title,49,gold,'msyhbd')
    for j,s in enumerate([a,b]):label(d,210,642+50*j,s,30)
    d.line((1589,438,1589,790),fill='#86765a',width=2)
    for j,s in enumerate(stages):
        y=438+88*j
        color=gold if j==k else soft if j<k else '#869bab'
        d.ellipse((1581,y-8,1597,y+8),fill='#102032',outline=color,width=2)
        if j<=k:star(d,1589,y,17 if j==k else 7,gold)
        label(d,1735,y,s,37 if j==k else 31,color,'msyhbd' if j==k else 'msyh')
    name=f'bili-{i}.png'
    panel.save('logs/'+name)
    timeline+=[f'file {name}',f'duration {(shots[i+1][0] if i+1<len(shots) else 58)-t:.3f}']
Path('logs/bili.ffconcat').write_text('\n'.join(timeline+[f'file {name}'])+'\n')

sr=48000
clock=np.arange(sr*58)/sr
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

cue(.06,[81,88],.14,depth=1)
cue(2.48,[88,93],.19,.105,-.24)
cue(3.10,[85,88],.16,.095,.28)
cue(3.78,[73,81,85,88,93],.215,.058,depth=4)
sleigh(3.12,[(0,.8),(.21,.5),(.47,1),(.72,.55),(.95,.88)])
for i,at in enumerate([9.29,12.24,15.17,18.43,24.44,27.46,30.77,33.98,39.38,42.5,45.37,48.46,52.07]):
    if i in (2,4,7,9,11,12):
        cue(at,[81,88],.18,.095,-.32)
        cue(at+.13,[85,93],.18,.10,.32)
    else:cue(at,[88,81] if i%2==0 else [93,85],.21,.145)
sleigh(12.24,[(0,1),(.19,.55),(.43,.87)])
cue(15.62,[76,81,85],.155,.09,-.54,depth=1.8)
cue(53.12,[69,76,81,85,88],.152,.17,depth=3)
sleigh(53.08,[(0,.92),(.21,.51),(.46,1),(.74,.44),(.96,.86),(1.17,.4)])
music=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-stream_loop','1','-i','app/src/main/res/raw/stardust.ogg',
    '-t','58','-f','f32le','-ac','2','-ar',str(sr),'-']),dtype='<f4').reshape(-1,2)
music=np.resize(music,audio.shape)
mix=audio+music*.7*10**(-duck[:,None]/20)
print('Peak',abs(mix).max())
with wave.open('logs/bili-mix.wav','wb') as f:
    f.setparams((2,2,sr,0,'NONE',''))
    f.writeframes((mix*min(1,.92/abs(mix).max())*32767).astype('<i2').tobytes())


graph='''[0:v]fps=30,scale=1080:1080,setsar=1,eq=saturation=1.08:gamma=1.045[fg];
[1:v]fps=30,format=yuv420p[frame];
[frame][fg]overlay=420:0:shortest=1,fade=out:st=57.1:d=.9,format=yuv420p[v];
[2:a]volume=1.23,alimiter=limit=0.87:level=0:latency=1,afade=out:st=56:d=2[a]'''.replace('d=.9','d=0.9')
movie=out/'StarWhale-Bilibili-V2.mp4'
subprocess.run(['ffmpeg','-v','error','-y','-i',source,'-f','concat','-safe','0','-i','logs/bili.ffconcat','-i','logs/bili-mix.wav','-filter_complex_threads','4','-filter_complex',graph,'-map','[v]','-map','[a]','-t','58','-c:v','libx264','-threads','6','-preset','veryfast','-crf','16','-c:a','aac','-b:a','256k','-movflags','+faststart',movie],check=True)
