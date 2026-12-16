import numpy as np,wave
rate=48000
a=np.zeros(rate*16)
def note(start,m,d,vol,bell=True):
 i=int(start*rate)
 t=np.arange(min(int(d*rate),len(a)-i))/rate
 f=440*2**((m-69)/12)
 x=2*np.pi*f*t
 y=np.sin(x)+.29*np.sin(x*2.002)+.13*np.sin(x*(3.98 if bell else 3))
 env=(1-np.exp(-t*(360 if bell else 13)))*np.exp(-t*(4 if bell else 1.4))*np.minimum(1,(d-t)*6)
 a[i:i+len(t)]+=vol*env*y
melody=[76,79,83,86,84,83,79,76,74,78,81,86,83,81,79,74,76,79,84,88,86,83,81,79,78,81,86,90,91,86,83,79]
for j,ch in enumerate([[48,55,64],[43,50,59],[50,57,66],[47,54,62],[48,55,64],[52,59,67],[50,57,66],[43,50,59]]):
 for m in ch: note(j*2,m,2.7,.093,False)
 for k in range(8):
  t=j*2+k*.25
  note(t,ch[[0,1,2,1,0,2,1,2][k]]+12,1,.044)
  if k%2==0:note(t,melody[j*4+k//2],1.65,.135)
  if k%2:
   u=np.arange(5400)/rate
   a[int(t*rate):int(t*rate)+len(u)]+=.014*np.diff(np.random.default_rng(k).normal(size=len(u)+1))*np.exp(-u*29)
for s in [4.5,6,7.5,9.5,12,14]:
 for i,n in enumerate([79,83,86,91]):note(s+.068*i,n,1,.073)
with wave.open('logs/music.wav','wb') as f:
 f.setparams((2,2,rate,0,'NONE','NONE'))
 a[-24000:]*=np.linspace(1,0,24000)
 f.writeframes((np.tanh(np.stack([a+.19*np.roll(a,11600),a+.21*np.roll(a,18300)],1)*1.55)*31100).astype('<i2').tobytes())
