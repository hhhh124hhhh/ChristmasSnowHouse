from throwpad import gesture,api
import time,subprocess,sys
adb=[sys.argv[1],'-s','emulator-5554']
path='/sdcard/bili-dock.mp4'
proc=subprocess.Popen(adb+['shell','screenrecord','--bit-rate','24000000','--size','1440x1438','--time-limit','61',path])
start=time.monotonic()
for index,t in enumerate([1.5,7.4,10.35,13.3,16.4,22.45,25.6,28.9,32,37.4,40.5,43.5,46.5,50.1]):
    side='pull right left both right both left right both left both right both both'.split()[index]
    time.sleep(max(0,t+start-time.monotonic()))
    assert proc.poll() is None
    print(side,gesture(side,0,.65,540),time.monotonic()-start,flush=True)
assert proc.wait(timeout=25)==0
subprocess.run(adb+['pull',path,'logs/bili-dock.mp4'],check=True)
