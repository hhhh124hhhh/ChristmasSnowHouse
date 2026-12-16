import numpy as np, wave, sys
rate=48000
t=np.arange(rate*32)/rate
audio=np.zeros_like(t)
rng=np.random.default_rng(41)
def tone(at,notes,volume=.12,decay=2.6,attack=100,slide=0):
    u=t[max(0,int(at*rate)):][:int(min(6,12/decay)*rate)]
    a=u-at
    env=(1-np.exp(-attack*a))*np.exp(-decay*a)
    for n in notes:
        w=2*np.pi*440*2**((n-69)/12)*(a+slide*(1-np.exp(-a*2)))
        audio[int(at*rate):int(at*rate)+len(a)]+=volume*env*(np.sin(w)+.25*np.sin(2.002*w)+.09*np.sin(4.01*w))
for i,(bass,notes) in enumerate([(38,[62,65,69]),(34,[58,62,65]),(41,[60,65,69]),(36,[60,64,67]),(38,[62,65,69]),(34,[58,62,69]),(36,[60,64,67]),(41,[60,65,69]),(38,[62,65,69]),(34,[58,62,65]),(41,[60,65,69])]):
    tone(2*i,[bass-12,bass],.16,.9,14)
    tone(2*i,notes,.052,.72,3)
    for j,k in enumerate([0,1,2,1,0,2,1,2]):
        tone(i*2+j*.25,[notes[k]+12],.072,4)
        if j%2==0:tone(i*2+j*.25,[31],.17,13,100,1.9)
for s in [2,6.8,8,15,19,24,29]:
    tone(s,[45,57],.11,1.2,4,-.32)
for j,s in enumerate([*map(float,sys.argv[1:]),7.1]):
    for i,n in enumerate([77,81,84,89]):tone(s+i*.065,[n+(j%3)*2],.17,3.5,210)
    tone(s,[38],.36,5,160,1.45)
    audio+=np.convolve(rng.normal(size=len(t)),np.ones(18)/18,'same')*.28*np.exp(-abs(t-s)*6)
for i in range(5):
    base=[50,46,53,48,50][i]
    tone(22+2*i,[base-12,base],.16,.9,14)
    for j in range(8):tone(22+i*2+j*.25,[base+[24,31,36,31][j%4]],.1,4)
L=audio.copy()
R=audio.copy()
for i in range(1,9):
    for channel,delay in [(L,9831*i),(R,11729*i)]:
        channel[delay:]+=audio[:-delay]*.3*.8**i
with wave.open('logs/guide.wav','wb') as f:
    f.setparams((2,2,rate,0,'NONE','NONE'))
    f.writeframes((np.tanh(np.stack([L,R],1)*1.65)*np.clip((32-t)*2,0,1)[:,None]*31100).astype('<i2').tobytes())


