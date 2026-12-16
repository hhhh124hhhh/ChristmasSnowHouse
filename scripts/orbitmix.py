from pathlib import Path
s=Path("scripts/huntmix.py").read_text()
s=s.replace("for s in [0,2,9,12]:","for s in [0,2.6,5.3,9.8,12,15.4,18.8]:")
s=s.replace("L=audio.copy()", """# Slow bowed harmonics, a descending call, and hand-movement accents
for i,n in enumerate([50,46,53,48,50,46,48,53,50,46,53]):
    for detune in [-.07,.09]:
        tone(i*2,[n+detune,n+12+detune],.064,.62,2)
for moment in [0,3,7.5,11.25,16,18.75]:
    v=t-moment
    y=np.clip(v,0,3)
    phase=6.283185*118*y*(1.9-.55*y/3+.018*np.sin(7*y))
    audio+=.12*np.sin(phase)*np.sin(np.pi*y/3)**2
for moment in [1.2,4.2,7,10.1,14.9,18.6]:
    v=t-moment
    audio+=np.convolve(rng.normal(size=len(t)),np.ones(24)/24,'same')*.39*np.exp(-np.abs(v)*6)
L=audio.copy()""").replace('logs/huntmix.wav','logs/orbit.wav')
exec(s)
