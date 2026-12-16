"""Record a tracked PICO music box performance and its scene events."""
from throwpad import api,gesture
import subprocess,sys,time
from pathlib import Path
adb=[sys.argv[1],'-s',sys.argv[2]]
take=sys.argv[3]
pkg='com.trae.pico.christmas'
def shell(*args):
    return subprocess.check_output(adb+['shell',*args]).decode().strip()
pid=shell('pidof',pkg)
# A cold emulator can take over a minute to create the spatial scene.
deadline=time.monotonic()+120
while True:
    startup=subprocess.check_output(adb+['logcat','-d','--pid='+pid,'-s','Northlight:I']).decode('utf8','replace')
    if 'Northlight: Swim time=' in startup:
        time.sleep(3)
        break
    if time.monotonic()>=deadline:
        raise RuntimeError('Spatial scene did not start')
    time.sleep(1)
since=shell('date','+%s.000')
path='/sdcard/'+take+'.mp4'
mode=sys.argv[4] if len(sys.argv)>4 else 'gold'
if mode not in ('gold','rare','short'):
    raise SystemExit('Expected gold, rare or short')
if mode=='short':
    result=shell('am','broadcast','-n',pkg+'/.PreviewReceiver','--ei','key','4')
    if 'result=4' not in result:
        raise RuntimeError('Install the debug build with the short video route')
proc=subprocess.Popen(adb+['shell','screenrecord','--size','1080x1080','--bit-rate','19000000','--time-limit','32' if mode=='short' else '40',path])
start=time.monotonic()
def wait(at):
    time.sleep(max(0,start+at-time.monotonic()))
    assert proc.poll() is None
def reach(at,hand,points):
    wait(at)
    keys=[dict(atMs=ms,x=x,y=y,depthMeters=.54,gesture=g[0] if g else 'open') for ms,x,y,*g in points]
    keys.append(dict(atMs=keys[-1]['atMs']+150,x=keys[-1]['x'],y=.93,depthMeters=.48,gesture='release'))
    print(hand,at,api.hand_sequence([dict(hand=hand,keyframes=keys)],wait=True)['requestId'],flush=True)
wait(.22)
print(gesture('pull',0,.65,540),flush=True)
if mode=='short':
    reach(6.1,'left',[(0,.30,.9),(580,.37,.46),(970,.41,.24),(1260,.43,.19),(1500,.44,.20),(1890,.29,.90)])
    reach(10.05,'right',[(0,.64,.94),(350,.58,.48),(620,.54,.24),(920,.44,.22),(1220,.58,.24),(1680,.82,.92)])
    reach(15.93,'left',[(0,.22,.91),(570,.24,.48),(980,.31,.38),(1320,.38,.36),(1600,.45,.38),(2030,.25,.91)])
else:
    reach(6.1,'left',[(0,.3,.9),(600,.393,.59),(1020,.398,.43),(1330,.4,.42),(1700,.36,.58),(2310,.28,.9)])
    reach(10.05,'right',[(0,.64,.9),(430,.616,.72),(670,.60,.67),(1060,.692,.67),(1430,.775,.67),(1820,.637,.67),(2200,.805,.7),(2520,.87,.92)])
    reach(15.93,'left',[(0,.24,.89),(820,.16,.55),(1270,.19,.523),(1710,.282,.526),(2310,.409,.544),(2840,.4,.62),(3370,.27,.91)])
if mode=='rare':
    # Alternate across both landing lanes with an open hand. No scores are injected.
    reach(19.45,'right',[(0,.28,.77)]+[(400+500*i,.73 if i%2==0 else .27,.75) for i in range(24)])
if mode=='short':
    reach(25.0,'right',[(0,.76,.92),(300,.62,.645),(620,.52,.558),(820,.52,.558,'pinch'),(1260,.52,.56,'pinch'),(1450,.56,.64),(1680,.71,.9)])
else:
    reach(34.9,'right',[(0,.76,.92),(300,.62,.645),(560,.52,.558),(850,.52,.56),(1120,.56,.64),(1450,.71,.9)])
proc.wait(timeout=12)
subprocess.run(adb+['pull',path,'logs/'+take+'.mp4'],check=True)
log=subprocess.check_output(adb+['logcat','-d','-T',since,'--pid='+pid,'-s','Northlight:I','AndroidRuntime:E']).decode('utf8','replace')
Path('logs/'+take+'.log').write_text(log,encoding='utf8')
print(log)
subprocess.run(['ffmpeg','-v','error','-y','-i','logs/'+take+'.mp4','-vf','fps=1,scale=218:218,tile=6x5','-frames:v','1','logs/'+take+'.jpg'],check=True)

