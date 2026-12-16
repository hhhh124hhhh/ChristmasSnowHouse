"""Build game loops from the clean ACE instrumental, without the video's timed effects."""
from pathlib import Path
import subprocess as sp
import numpy as np
src=Path("release/Guide/Stardust-Music.wav")
rate=48000
x=np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',src,'-ac','2','-ar',str(rate),'-f','f32le','-']),dtype='<f4').reshape(-1,2)
# Balance the celesta intro against the electronic section, keeping transients intact.
t=np.arange(len(x))/rate
y=x*np.interp(t,[0,15.76,16.03,32],[1.55,1.55,.385,.385])[:,None]
# Crossfade the decaying last chord into the opening pickup.
n=32*rate
k=int(.24*rate)
a=np.linspace(0,np.pi/2,k)[:,None]
y[:k]=y[n:n+k]*np.cos(a)+y[:k]*np.sin(a)
y=y[:n]
y=.83*np.tanh(y/.83)
for path,encoder,quality in [('app/src/main/res/raw/stardust.ogg','libvorbis','6'),('web/stardust.mp3','libmp3lame','1')]:
 sp.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(rate),'-ac','2','-i','-','-c:a',encoder,'-q:a',quality,path],input=y.astype('<f4').tobytes(),check=True)
