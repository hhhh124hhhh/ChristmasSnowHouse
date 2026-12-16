from pathlib import Path
import numpy as np,subprocess as sp,sys
from scipy.signal import butter,sosfilt
R=48000
rng=np.random.default_rng(2412)
T=np.arange(32*R)/R
fx=np.zeros((len(T),2))
def put(t,w,pan=0):
 i=int(t*R);a=w[:len(T)-i]
 fx[i:i+len(a)]+=a[:,None]*np.sqrt([1-pan,1+pan])
def bell(t,f,amp,d,pan=0):
 u=np.arange(int(R*d*5))/R
 s=np.zeros_like(u)
 for k,g in [(1,1),(2.01,.38),(3.98,.22),(5.41,.085)]:
  s+=g*np.sin(2*np.pi*k*f*u)*np.exp(-u*k/d)
 put(t,s*(1-np.exp(-u*600))*amp,pan)
def rush(t,d,lo,hi,amp,pan=0,click=False):
 u=np.arange(int(d*R))/R
 y=sosfilt(butter(3,[lo,hi],fs=R,btype='band',output='sos'),rng.standard_normal(len(u)))
 env=np.exp(-u*7/d) if click else np.sin(np.pi*u/d)**2
 put(t,y*env*amp/y.std(),pan)
def thud(t,v):
 u=np.arange(R//2)/R
 put(t,np.sin(6.283*(54*u+6*(1-np.exp(-u*26))))*np.exp(-11*u)*v)
for i in range(6):bell(.12+i*.275,880*2**(i/12),.022,.1)
for i in [-1,1]:
 rush(2.25,.94,640,7600,.014,.7*i)
 rush(5.96,.88,290,6800,.021,.7*i)
rush(6.81,.4,450,6400,.064,click=True)
thud(6.89,.36)
rush(6.65,1.55,100,2650,.032)
for j in range(17):
 bell(6.92+j*.049,587.33*2**([0,4,7,12,16,19,24][j%7]/12),.036,.37,rng.uniform(-.8,.8))
for at in (8.2,27.35):
 u=np.arange(R*2)/R
 put(at,.08*np.sin(6.283*(260*u-30*u*u+2*np.sin(5*u)))*np.sin(u*np.pi/2)**2)
for i,at in enumerate([16.13,18.92,21.73,24.54,27.51,30.38]):
 side=[.46,-.46,0][i%3]
 rush(at-1.13,.81,400,4800,.014,side)
 for j,f in enumerate([1174.66,1760,2349.32]):bell(at+j*.056,f,.079,.24,side)
 thud(at,.18)
for j in range(9):
 at=23.91+j*.298
 pan=.48*(-1)**j
 rush(at,.088,400,8200,.135,pan,True)
 rush(at+.044,.058,100,2200,.083,pan,True)
 bell(at,550+j*67,.068,.088,pan)
 thud(at,.18 if j<8 else .34)
for ch in range(2):
 for lag in [int(R*(.139+.034*ch)),int(R*.354)]:
  fx[lag:,ch]+=.14*fx[:-lag,1-ch]
out=Path('release/Guide')
for name in sys.argv[1:]:
 src=Path('logs/ace')/(name+'.wav')
 music=np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',src,'-ac','2','-ar',str(R),'-f','f32le','-']),dtype='<f4').reshape(-1,2)
 assert len(music)>=len(T)
 music=music[:len(T)]
 music=music*.138/np.sqrt(np.mean(music**2))
 gain=np.interp(T,[0,.065,5.9,6.64,6.85,7.2,10,13,16,21.5,24,26.4,27.3,30.65,32],[0,.87,.86,.35,.3,1.09,1,.86,.94,1,.78,.8,1.09,1,0])
 final=music*gain[:,None]+fx
 final*=np.clip((32-T)*2,0,1)[:,None]
 path=out/(name+'.wav')
 sp.run(['ffmpeg','-y','-loglevel','error','-f','f32le','-ar',str(R),'-ac','2','-i','-','-af','loudnorm=I=-14:TP=-1.6:LRA=9','-ar',str(R),'-c:a','pcm_s24le',path],input=final.astype('<f4').tobytes(),check=True)
 sp.run(['ffmpeg','-y','-loglevel','error','-i',out/'Guide.mp4','-i',path,'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','256k','-movflags','+faststart',out/('Guide-'+name+'.mp4')],check=True)

