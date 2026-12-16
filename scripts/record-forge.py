from pathlib import Path
from throwpad import api
import json,time,subprocess
out=Path('release/Forge')
out.mkdir(exist_ok=True)
def act(name):
    s=api.get_state()
    v=s['data']
    cap=v['capabilities']['spatial_hand_input_v1']
    assert s['protocolVersion']==1 and cap['supported'] and cap['version']==1 and v['uiControlEnabled']
    assert v['interaction']['mode']=='eye_hand' and not v['handInput']['active'] and not v['gazeInput']['active'] and not v['inputAction']['active']
    tracks=json.loads((Path(__file__).parent/'gestures'/(name+'.json')).read_text(encoding='utf-8-sig'))
    result=api.hand_sequence(tracks,wait=True)
    done=api.get_state()['data']['handInput']['sequenceAction']
    print(name,s['requestId'],result['requestId'],done,flush=True)
    (out/(name+'.json')).write_text(json.dumps(dict(state=s['requestId'],request=result['requestId'],action=done,tracks=tracks)),encoding='utf8')
    assert done['state']=='completed'
window="gfxcapture=window_title='^PICO Emulator - 6.3.0$':capture_cursor=0,hwdownload,format=bgra,fps=30,scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p"
rec=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-filter_complex',window,'-t','63','-c:v','libx264','-preset','veryfast','-crf','14','-movflags','+faststart',str(out/'PICO-Raw.mp4')],creationflags=subprocess.CREATE_NO_WINDOW)
time.sleep(7.2)
assert rec.poll() is None
act('first')
time.sleep(.42)
act('second')
assert rec.wait(timeout=35)==0



