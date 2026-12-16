from throwpad import gesture,api
import time,subprocess,sys
adb=[sys.argv[1],'-s','emulator-5554']
if api.get_state()['data']['interaction']['mode']!='eye_hand':api.set_mode('eye_hand')
take='gold-take.mp4' if sys.argv[2:]==['gold'] else 'stardust-take.mp4'
path='/sdcard/'+take
proc=subprocess.Popen(adb+['shell','screenrecord','--bit-rate','22000000','--size','1440x1438','--time-limit','28',path])
start=time.monotonic()
for t,side in [(1.5,'pull'),(7.4,'right'),(10.35,'left'),(13.3,'both'),(16.4,'right')]:
    time.sleep(max(0,t+start-time.monotonic()))
    assert proc.poll() is None
    print(side,gesture(side,0,.65,540),time.monotonic()-start,flush=True)
assert proc.wait(timeout=20)==0
subprocess.run(adb+['pull',path,'logs/'+take],check=True)

