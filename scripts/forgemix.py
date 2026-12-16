from pathlib import Path
import sys
sys.argv=['forgemix','1.03','2.25','8.13','10.82','15.65','18.96','19.92']
s=Path('scripts/orbitmix.py').read_text().replace('logs/orbit.wav','logs/forge.wav')
s=s.replace('1.2,4.2,7,10.1,14.9,18.6','1.03,2.25,6.89,9.83,11.64,16.45,18.35')
s=s.replace('\nL=audio.copy()', '''
# Springs winding, enamel clicks and resonant clockwork
for j in range(5):
    tone(.25+j*.115,[76+j*2,88+j*2],.099,27,400,-.08)
for j in range(9):
    at=12.98+j*.298
    tone(at,[50+j*2,65+j*2],.21,18,490,.2)
    tone(at+.032,[88+j%3,94+j%3],.085,14,810)
    i=int(rate*at)
    audio[i:i+2800]+=rng.normal(size=2800)*.22*np.exp(-np.arange(2800)/540)
for j in range(22):
    at=1.03+j*.028
    tone(at,[76+j*.9],.054,9,189,.04)
for j in range(2):
    tone(16.25+j*.2,[77,81],.134,6,85,-.07)
L=audio.copy()''')
exec(s)
